#!/usr/bin/python3
"""Host-independent management progress regression tests. No host changes."""
import ast
import contextlib
import io
import os
from pathlib import Path
import subprocess
import stat
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]

def functions(path, definitions_only=False):
    # Load definitions, not entry points/top-level privileged environment changes.
    tree=ast.parse((ROOT/path).read_text())
    body=[n for n in tree.body if isinstance(n,(ast.Import,ast.ImportFrom,ast.FunctionDef))]
    ns={'__name__':'fixture'}
    exec(compile(ast.Module(body=body,type_ignores=[]),str(path),'exec'),ns)
    return ns

def capture(fn):
    out,err=io.StringIO(),io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        fn()
    return out.getvalue()+err.getvalue()

# Lifecycle: actual preflight and main with inert lock/systemctl state.
life=functions('runtime/lifecycle-executor-internal.py')
life.update(LOCK='fixture-lock',GUARD='fixture-guard',UNITS={k:'gns3-'+k+'.service' for k in ('server','gui')})
life['os']=SimpleNamespace(
    path=SimpleNamespace(ismount=lambda p:True,lexists=lambda p:False),
    fstat=lambda fd:SimpleNamespace(st_dev=1,st_ino=1),
    stat=lambda *a,**kw:SimpleNamespace(st_dev=1,st_ino=1,st_uid=0,st_mode=stat.S_IFREG),
)
life['fcntl']=SimpleNamespace(flock=lambda *a:None,LOCK_EX=1,LOCK_NB=2)
states={'server':'inactive','gui':'inactive'}
actions=[]
def snapshot():
    return {k:{'ActiveState':v} for k,v in states.items()}
def ctl(action,unit):
    actions.append((action,unit))
    states[unit.split('-')[1].split('.')[0]]='inactive' if action=='stop' else 'active'
    return SimpleNamespace(returncode=0,stderr='')
life.update(snapshot=snapshot,ctl=ctl,properties=lambda u:{'ActiveState':states[u.split('-')[1].split('.')[0]],'Result':'success'})
def lifecycle_main(args):
    with patch.object(life['sys'],'argv',['fixture',*args]):
        return capture(life['main'])
out=lifecycle_main(['server','start','--check'])
assert '[SKIP]' in out and not actions
out=lifecycle_main(['server','start'])
assert '[PASS] server start: active' in out and actions==[('start','gns3-server.service')]
out=lifecycle_main(['server','restart'])
assert actions[-2:]==[('stop','gns3-server.service'),('start','gns3-server.service')]
states['gui']='active'
def reject_server():
    try: lifecycle_main(['server','stop'])
    except SystemExit as e: assert e.code==1
    else: raise AssertionError('Server stop permitted with GUI active')
before=actions.copy()
reject_server()
assert actions==before
print('[PASS] Lifecycle progress, check-only mode, restart order and blocked server stop')

# Actual Bash setter with fake systemctl/mountpoint, only temporary state.
setter=(ROOT/'runtime/set-resource-internal.sh').read_text()
with tempfile.TemporaryDirectory(prefix='nlm-resource-report-') as d:
    state=Path(d)/'state'
    fake=r'''
mountpoint() { return 0; }
nproc() { echo 12; }
systemctl() {
    if [[ "$2" == show ]]; then
        case "$5" in
            ControlGroup) echo "" ;;
            MemoryMax) if [[ -f "$STATE" ]]; then cat "$STATE"; else echo 10737418240; fi ;;
            MemoryHigh) if [[ -f "$STATE" ]]; then echo 11596152832; else echo 9663676416; fi ;;
            CPUQuotaPerSecUSec) echo 4s ;;
            MemorySwapMax) echo 2147483648 ;;
            *) return 1 ;;
        esac
    elif [[ "$2" == set-property ]]; then
        printf '%s\n' 12884901888 > "$STATE"
        return 0
    else
        return 1
    fi
}
'''
    env=dict(os.environ,STATE=str(state))
    command=['bash','-c',fake+setter,'fixture','gns3-set-ram','12']
    result=subprocess.run(command,env=env,capture_output=True,text=True)
    assert result.returncode==0,result.stderr
    assert '[INFO] Previous MemoryMax: 10737418240' in result.stdout
    assert '[PASS] MemoryMax readback matches request' in result.stdout
    assert '[WARNING] MemoryHigh readback differs' in result.stdout  # rounding/mismatch is not labelled verified
    assert state.read_text().strip()=='12884901888'
    result=subprocess.run(command[:-1]+['25'],env=env,capture_output=True,text=True)
    assert result.returncode!=0 and '[STOP]' in result.stderr and '[FAIL]' in result.stdout
    assert state.read_text().strip()=='12884901888'
print('[PASS] Resource request/readback, mismatch warning and invalid limit refusal')

# Storage simulator: real helper logic, no real mount, loop, resize, root or service operations.
def storage_case(mode,fail_allocation=False,fail_itable=False,fail_extent=False):
    with tempfile.TemporaryDirectory(prefix='nlm-storage-report-') as d:
        base=Path(d); disk=base/'disk'; mount=base/'mount'; marker=base/'guard'; lock=base/'lock'; journal=base/'journal'
        g=4096
        initial=20*g if mode=='shrink' else 15*g
        target=16*g if mode=='shrink' else 20*g
        if mode=='recover': target=initial
        disk.write_bytes(b'\0'*initial); lock.touch(); mount.mkdir()
        uid=1000; block=4096; uuid='fixture-uuid'
        st={'mounted':True,'geometry':initial,'allocation':initial,'calls':[]}
        if mode=='recover':
            st['allocation']=initial-g
            marker.write_text(f'{uid} {initial}\n')
            journal.write_text('FAILURE: Allocation verification failed\nIf expansion began, guard retained; inspect before restarting GNS3. Do not manually truncate backing disk.\n')
        source=(ROOT/'admin/gns3-storage-browser.in').read_text()
        for old,new in {'/var/lib/gns3-manager/operation.lock':str(lock),
                        '/var/lib/gns3-manager/storage-expansion.log':str(journal),
                        '@DISK_UUID@':uuid,
                        f'/sys/fs/cgroup/user.slice/user-{{uid}}.slice/user@{{uid}}.service/gns3.slice':str(base/'empty-cgroup')}.items():
            source=source.replace(old,new)
        tree=ast.parse(source)
        ns={'__name__':'fixture'}
        exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,(ast.Import,ast.ImportFrom,ast.FunctionDef))],type_ignores=[]),'fixture','exec'),ns)
        class OSProxy:
            def __getattr__(self,key): return getattr(os,key)
            def stat(self,p):
                if str(p)==str(mount): return SimpleNamespace(st_uid=uid)
                return SimpleNamespace(st_mode=stat.S_IFREG|0o600,st_uid=0,st_nlink=1,
                    st_size=os.stat(p).st_size,st_blocks=st['allocation']//512)
            lstat=stat
            def fstat(self,fd): return SimpleNamespace(st_mode=stat.S_IFREG|0o600,st_uid=0)
            def statvfs(self,p):
                capacity=st['geometry'] if str(p)==str(mount) else 100*g
                return SimpleNamespace(f_blocks=capacity//block,f_frsize=block,f_bavail=max(0,capacity//block-1))
            def geteuid(self):return 0
            environ={'PKEXEC_UID':str(uid)}
        ns.update(allocation_ok=lambda path,size: st['allocation']>=size and not fail_extent,os=OSProxy(),MARK=str(marker),D=str(disk),M=str(mount),G=g,mounted=lambda:st['mounted'])
        ns['pwd']=SimpleNamespace(getpwuid=lambda u:SimpleNamespace(pw_name='fixture'))
        ns['fcntl']=SimpleNamespace(flock=lambda *a:None,LOCK_EX=1,LOCK_NB=2)
        def simulate(args,**kwargs):
            cmd=Path(args[0]).name
            st['calls'].append(cmd)
            stdout=''
            if cmd=='runuser': stdout='inactive'
            elif cmd=='findmnt':
                key=args[args.index('-o')+1]
                stdout={'SOURCE':'fixture-loop','FSTYPE':'ext4','UUID':uuid,'OPTIONS':'rw,nodiscard,X-fstrim.notrim'}[key]
            elif cmd=='losetup': stdout='fixture-loop' if st['mounted'] else ''
            elif cmd=='blkid': stdout=uuid
            elif cmd=='umount': st['mounted']=False
            elif cmd=='mount': st['mounted']=True
            elif cmd=='dumpe2fs':
                stdout=f"Block count: {st['geometry']//block}\nBlock size: {block}\nFirst block: 0\nBlocks per group: 100\nGroup 0: (Blocks 0-99) {'[INODE_UNINIT]' if fail_itable else '[ITABLE_ZEROED]'}"
            elif cmd=='resize2fs':
                if args[1]=='-P': stdout='Estimated minimum size of the filesystem: 1'
                else: st['geometry']=int(args[2])*block if len(args)==3 else disk.stat().st_size
            elif cmd=='fallocate':
                length=int(args[2])
                with disk.open('r+b') as f: f.truncate(length)
                st['allocation']=length-(g if fail_allocation else 0)
            elif cmd not in ('e2fsck','udevadm'): raise AssertionError(cmd)
            return SimpleNamespace(returncode=0,stdout=stdout)
        ns['subprocess']=SimpleNamespace(run=simulate,DEVNULL=-1,PIPE=-1,STDOUT=-1)
        arg='--recover-allocation' if mode=='recover' else str(target//g)
        with patch.object(ns['sys'],'argv',['fixture',arg]),contextlib.redirect_stdout(io.StringIO()) as out:
            result=ns['main']()
        report=out.getvalue()
        assert '[RUNNING] Verify backing ownership' in report
        assert '[INFO] Current backing allocation:' in report
        assert disk.stat().st_size==target
        if fail_allocation or fail_extent or fail_itable:
            assert result==1 and marker.exists()
            if fail_itable:
                assert 'FAILURE: Uninitialized inode tables; offline initialization not verified' in journal.read_text().splitlines()
                assert journal.read_text().splitlines()[-1]=='If expansion began, guard retained; inspect before restarting GNS3. Do not manually truncate backing disk.'
            else:
                assert journal.read_text().splitlines()[-2:]==[
                    'FAILURE: Allocation verification failed',
                    'If expansion began, guard retained; inspect before restarting GNS3. Do not manually truncate backing disk.'
                ]
            assert '[STOP]' in report
        else:
            assert result==0 and not marker.exists() and st['mounted']
            assert '[PASS]' in report
            assert st['geometry']==target
        assert all(x in st['calls'] for x in ('umount','mount','e2fsck','fallocate'))
storage_case('expand')
storage_case('shrink')
storage_case('recover')
storage_case('expand',fail_allocation=True)
storage_case('expand',fail_extent=True)
storage_case('expand',fail_itable=True)
print('[PASS] Simulated expansion, reduction and allocation recovery; exact failure journal and retained guard')
print('[PASS] No real services, administrator commands or managed disks accessed')

# Native password prompt is distinct from dashboard authentication; test UTF-8 byte limit.
import getpass
import warnings
native=functions('runtime/reset-admin-password.py')
def expect_native(expected):
    assert native['prompt_native_password']()==expected
short,wide,valid,other='a'*11,'界'*25,'x'*12,'y'*12
with patch.object(getpass,'getpass',side_effect=[short,short,wide,wide,valid,other,valid,valid]) as ask:
    out=capture(lambda:expect_native(valid))
    assert ask.call_count==8 and out.count('[WARNING]')==3
    assert all(x not in out for x in (short,wide,valid,other))
bound='b'*72
with patch.object(getpass,'getpass',side_effect=[bound,bound]):
    capture(lambda:expect_native(bound))
for error in (KeyboardInterrupt,EOFError,getpass.GetPassWarning):
    with patch.object(getpass,'getpass',side_effect=error):
        try:
            capture(native['prompt_native_password'])
        except error:
            pass
        else:
            raise AssertionError('Native prompt did not stop on unsafe input')
print('[PASS] Native password length and byte boundaries, mismatch retry, cancellation and no-echo refusal')

# CPU/swap setters: fake systemctl preserves the actual mutation command and
# returns a deliberate readback value. Never call host systemctl.
with tempfile.TemporaryDirectory(prefix='nlm-setter-report-') as d:
    state=Path(d)/'commands'
    fake=r'''
mountpoint() { return 0; }
nproc() { echo 12; }
systemctl() {
    if [[ "$2" == show ]]; then
        case "$5" in
            ControlGroup) echo "" ;;
            CPUQuotaPerSecUSec) if [[ -f "$STATE" ]]; then echo 3s; else echo 4s; fi ;;
            MemorySwapMax) if [[ -f "$STATE" ]]; then echo 1073741824; else echo 2147483648; fi ;;
            *) return 1 ;;
        esac
    elif [[ "$2" == set-property ]]; then
        printf '%s\n' "$@" > "$STATE"
    else
        return 1
    fi
}
'''
    for operation,value,expected,observed in (
        ('cpu','3','CPUQuota=300%','[INFO] Observed CPUQuotaPerSecUSec: 3s'),
        ('swap','1','MemorySwapMax=1G','[PASS] MemorySwapMax readback matches request')):
        state.unlink(missing_ok=True)
        result=subprocess.run(['bash','-c',fake+setter,'fixture','gns3-set-'+operation,value],
                              env=dict(os.environ,STATE=str(state)),capture_output=True,text=True)
        assert result.returncode==0,result.stderr
        assert expected in state.read_text().splitlines()
        assert observed in result.stdout
print('[PASS] CPU quota and swap request, exact mutation arguments and readback')

# Actual affinity setter writing a temporary file only, including refusal.
with tempfile.TemporaryDirectory(prefix='nlm-affinity-report-') as d:
    file=Path(d)/'affinity'; file.write_text('0,1\n')
    source=(ROOT/'runtime/set-cores-internal.sh').read_text().replace('/gns3/config/cpu-affinity.conf',str(file))
    ns={'__name__':'fixture'}
    exec(compile(source,'affinity-fixture','exec'),ns)
    class AffinityOS:
        path=SimpleNamespace(ismount=lambda p:True)
        def sched_getaffinity(self,pid):return {0,1,2,3}
        def __getattr__(self,name):return getattr(os,name)
    ns['os']=AffinityOS()
    with patch.object(ns['sys'],'argv',['fixture','2-3']):
        def apply_affinity_fixture(): assert ns['main']()==0
        out=capture(apply_affinity_fixture)
    assert '[INFO] Previous affinity: 0,1' in out and '[PASS] CPU affinity saved: 2,3' in out
    assert file.read_text()=='2,3\n'
    with patch.object(ns['sys'],'argv',['fixture','4']):
        def refuse_affinity_fixture(): assert ns['main']()==1
        out=capture(refuse_affinity_fixture)
    assert '[FAIL]' in out and file.read_text()=='2,3\n'
print('[PASS] CPU affinity save and invalid CPU refusal on disposable files')

# Reset exercise: actual plan and rollback routines with simulated mutations.
import copy
import json
reset=functions('runtime/reset-resource-internal.py')
reset.update(ROOT=Path('/fixture'),GIB=1024**3,DEFAULTS={
    'MemoryMax':str(10*1024**3),'MemoryHigh':str(9*1024**3),
    'MemorySwapMax':str(2*1024**3),'CPUQuotaPerSecUSec':'4s','CPUWeight':'50'})
reset['os']=SimpleNamespace(sched_getaffinity=lambda pid:{0,1,2,3})
previous={'systemd':dict(reset['DEFAULTS'],CPUWeight='100'),'affinity':'0,1'}
current=copy.deepcopy(previous)
writes=[]
def apply_settings(settings):
    writes.append(('systemd',copy.deepcopy(settings)))
    current['systemd']=copy.deepcopy(settings)
def apply_affinity(value):
    writes.append(('affinity',value))
    current['affinity']=value
reset.update(run=lambda *args:None,snapshot=lambda:copy.deepcopy(current),
             apply_settings=apply_settings,apply_affinity=apply_affinity)
with tempfile.TemporaryDirectory(prefix='nlm-reset-report-') as d:
    recovery=Path(d)/'snapshot';recovery.write_text(json.dumps(previous))
    reset['subprocess']=SimpleNamespace(check_output=lambda *args,**kw:str(recovery)+'\n')
    with patch.object(reset['sys'],'argv',['fixture','--check']):
        out=capture(reset['main'])
    assert '[SKIP]' in out and not writes and current==previous
    with patch.object(reset['sys'],'argv',['fixture','--apply']):
        out=capture(reset['main'])
    assert '[PASS] Complete reset verified' in out
    assert current['affinity']=='0,1,2,3' and current['systemd']==reset['DEFAULTS']
    current.clear();current.update(copy.deepcopy(previous))
    real_verify=reset['verify']
    def fail_once(expected):
        if expected['systemd']==reset['DEFAULTS']:raise RuntimeError('synthetic readback mismatch')
        real_verify(expected)
    reset['verify']=fail_once
    with patch.object(reset['sys'],'argv',['fixture','--apply']):
        def reset_failure():
            try:reset['main']()
            except RuntimeError as e:assert 'inspect rollback result' in str(e)
            else:raise AssertionError('Reset failure not reported')
        out=capture(reset_failure)
    assert '[FAIL] Reset failed:' in out and '[PASS] Previous settings restored' in out
    assert current==previous
print('[PASS] Simulated resource reset preview, verified apply and rollback reporting')

# Weight via the existing dispatcher and a temporary lock; explicit path
# substitutions are fixture-only and leave installed paths untouched.
with tempfile.TemporaryDirectory(prefix='nlm-weight-report-') as d:
    lock=Path(d)/'lock';lock.touch()
    state=Path(d)/'weight'
    source=(ROOT/'runtime/resource-executor-internal.sh').read_text()
    source=source.replace('/var/lib/gns3-manager/operation.lock',str(lock))
    source=source.replace('/usr/bin/systemctl','fixture_systemctl')
    fake=r'''
mountpoint() { return 0; }
fixture_systemctl() {
    if [[ "$2" == show ]]; then
        case "$5" in
            CPUWeight) if [[ -f "$STATE" ]]; then cat "$STATE"; else echo 50; fi ;;
            ControlGroup) echo "" ;;
            *) return 1 ;;
        esac
    elif [[ "$2" == set-property ]]; then
        printf '%s\n' "${4#CPUWeight=}" > "$STATE"
    else
        return 1
    fi
}
exec 9<>"$LOCK"
'''
    env=dict(os.environ,LOCK=str(lock),STATE=str(state))
    command=['bash','-c',fake+source,'fixture','weight','75']
    result=subprocess.run(command,env=env,capture_output=True,text=True)
    assert result.returncode==0,result.stderr
    assert '[INFO] Previous CPU weight: 50' in result.stdout
    assert '[PASS] CPU weight readback matches request' in result.stdout
    assert '[SKIP] No active verified slice path' in result.stdout
    assert state.read_text()=='75\n'
    result=subprocess.run(command[:-1]+['10001'],env=env,capture_output=True,text=True)
    assert result.returncode==64 and '[STOP]' in result.stderr and state.read_text()=='75\n'
print('[PASS] CPU weight and inactive live-readback skip; invalid request refused')

# GUI close and recovery branches: verify the exact identity and signal
# selection, with entirely fictional cgroup/proc files and inert signal/poll.
with tempfile.TemporaryDirectory(prefix='nlm-gui-report-') as d:
    base=Path(d)
    group='/user.slice/fixture/gns3.slice'; gui_group=group+'/gns3-gui.service'
    p=base/'proc/123';p.mkdir(parents=True)
    (p/'cgroup').write_text('0::'+gui_group+'\n')
    (p/'cmdline').write_bytes(b'/gns3/venv/bin/python\0/gns3/venv/bin/gns3\0')
    (p/'status').write_text('SigCgt:\t0000000000004000\n')
    c=base/'cgroup'/gui_group.lstrip('/');c.mkdir(parents=True)
    (c/'cgroup.procs').write_text('123\n')
    def fixture_path(value):
        value=str(value)
        if value.startswith('/proc'):return base/'proc'/value.removeprefix('/proc').lstrip('/')
        if value.startswith('/sys/fs/cgroup'):return base/'cgroup'/value.removeprefix('/sys/fs/cgroup').lstrip('/')
        return Path(value)
    sent=[]
    ready={'poll':True}
    gui={'ActiveState':'active','MainPID':'123','ControlGroup':gui_group,'ActiveEnterTimestampMonotonic':'1'}
    server={'ActiveState':'active','MainPID':'456'}
    def send(fd,sig):
        sent.append(sig)
        if ready['poll']:
            (c/'cgroup.procs').write_text('')
            gui.update(ActiveState='inactive',Result='success',MainPID='0')
    def prop(unit):
        if unit=='gns3.slice':return {'ControlGroup':group}
        return dict(gui if unit=='gns3-gui.service' else server)
    def control(action,unit):
        assert action=='reset-failed' and unit=='gns3-gui.service'
        gui['ActiveState']='inactive'
        return SimpleNamespace(returncode=0)
    life.update(Path=fixture_path,properties=prop,preflight=lambda *a:{'gui':dict(gui),'server':dict(server)},
                snapshot=lambda:{'gui':dict(gui),'server':dict(server)},ctl=control,
                processes=lambda cg:({123} if (c/'cgroup.procs').read_text().strip() else set())|{456})
    life['os']=SimpleNamespace(path=SimpleNamespace(ismount=lambda p:True,lexists=lambda p:False),
                               pidfd_open=lambda pid:42,close=lambda fd:None)
    life['signal']=SimpleNamespace(SIGTERM=15,SIGKILL=9,pidfd_send_signal=send)
    life['select']=SimpleNamespace(POLLIN=1,poll=lambda:SimpleNamespace(register=lambda *a:None,poll=lambda t:ready['poll']))
    out=capture(lambda:life['request_gui_close'](dict(gui)))
    assert '[PASS] GUI exit and service state verified' in out and sent==[15]
    # Cancel or fail to close: no forced termination, leave state active.
    gui.update(ActiveState='active',MainPID='123');ready['poll']=False
    def blocked_close():
        try:life['request_gui_close'](dict(gui))
        except SystemExit as e:assert e.code==1
        else:raise AssertionError('Unclosed GUI accepted')
    out=capture(blocked_close)
    assert '[STOP]' in out and sent==[15,15]
    # Explicit emergency recovery is a separate verified operation.
    ready['poll']=True
    gui.update(ActiveState='failed',Result='timeout',MainPID='0')
    (c/'cgroup.procs').write_text('123\n')
    capture(lambda:life['recover_gui'](True))
    assert sent==[15,15]
    out=capture(life['recover_gui'])
    assert '[WARNING] Force termination' in out and '[PASS] GUI recovery completed' in out
    assert sent==[15,15,9] and server['ActiveState']=='active'
print('[PASS] Simulated GUI graceful exit, cancellation and separate emergency recovery')
