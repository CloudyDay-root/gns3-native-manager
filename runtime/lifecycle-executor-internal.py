#!/usr/bin/python3
import os, sys, stat, fcntl, subprocess, signal, time, select
from pathlib import Path
LOCK='/var/lib/gns3-manager/operation.lock'
GUARD='/var/lib/gns3-manager/storage-expansion.pending'
UNITS={k:'gns3-'+k+'.service' for k in ('server','gui')}
def reject(msg,code=1):
    print("[FAIL] "+msg,file=sys.stderr,flush=True); print("[STOP] Inspect service state before retrying; no automatic retry.",file=sys.stderr,flush=True); raise SystemExit(code)
def ctl(*args):
    return subprocess.run(['/usr/bin/systemctl','--user',*args],capture_output=True,text=True,stdin=subprocess.DEVNULL)
def properties(unit):
    r=ctl('show',unit,'-p','ActiveState','-p','MainPID','-p','ControlGroup','-p','Result','-p','SubState','-p','Job','-p','ActiveEnterTimestampMonotonic')
    if r.returncode: reject('Unable to inspect '+unit)
    p=dict(x.split('=',1) for x in r.stdout.splitlines() if '=' in x)
    if not p.get('ActiveState'): reject('Missing service state')
    return p
def processes(group):
    if not group.startswith('/') or not group.endswith('/gns3.slice') or '..' in Path(group).parts: reject('Unexpected control group')
    root=Path('/sys/fs/cgroup')/group.lstrip('/')
    if not root.is_dir(): reject('Cannot inspect GNS3 processes')
    pids=set()
    def err(e): raise e
    for directory,_,files in os.walk(root,onerror=err):
        if 'cgroup.procs' not in files: reject('Incomplete process accounting')
        pids.update(map(int,(Path(directory)/'cgroup.procs').read_text().split()))
    return pids
def snapshot():
    s={k:properties(u) for k,u in UNITS.items()}; g=properties('gns3.slice'); cg=g.get('ControlGroup','')
    for p in s.values():
        if p['ActiveState'] not in ('active','inactive','failed') or p.get('Job','0') not in ('','0'): reject('Service transitioning; retry later')
    if cg: pids=processes(cg)
    elif g['ActiveState']=='inactive' and all(p['ActiveState']!='active' for p in s.values()): pids=set()
    else: reject('Cannot verify GNS3 processes')
    allowed={int(p.get('MainPID','0')) for p in s.values() if p['ActiveState']=='active'}-{0}
    if pids-allowed or not allowed<=pids: reject('Stop appliances or residual GNS3 processes first; inspect diagnostics')
    for p in s.values():
        if p['ActiveState']!='active' and int(p.get('MainPID','0')): reject('Residual service process; inspect diagnostics')
    return s
def preflight(target,action):
    if not os.path.ismount('/gns3'): reject('GNS3 storage not mounted')
    if action!='stop' and os.path.lexists(GUARD): reject('Storage recovery required before startup')
    s=snapshot()
    if target=='gui' and action in ('stop','restart') and s['gui']['ActiveState']=='active':
        age=int(time.monotonic()*1000000)-int(s['gui'].get('ActiveEnterTimestampMonotonic','0'))
        if age<30000000: reject('GUI startup grace period: wait 30 seconds and confirm GUI is ready')
    if target=='server' and action in ('stop','restart') and s['gui']['ActiveState']=='active': reject('Close GUI first')
    if target=='gui' and action!='stop' and s['server']['ActiveState']!='active': reject('Start server first')
    if action=='start' and s[target]['ActiveState']=='active': reject('Service already running')
    return s
def request_gui_close(gui):
    # GNS3 handles SIGTERM via Qt closeAllWindows. Do not start a systemd
    # stop job while a user can still decline the native project prompt.
    print("[RUNNING] Verify GUI identity for graceful close",flush=True)
    pid = int(gui['MainPID'])
    if pid <= 0:
        reject('Missing GUI MainPID')
    fd = os.pidfd_open(pid)
    try:
        cg = properties('gns3.slice').get('ControlGroup', '')
        group = gui.get('ControlGroup', '')
        if not cg or group != cg + '/gns3-gui.service':
            reject('Unexpected GUI cgroup')
        proc = Path('/proc') / str(pid)
        if (proc / 'cgroup').read_text().strip() != '0::' + group:
            reject('GUI process moved')
        args = (proc / 'cmdline').read_bytes().split(b'\0')
        if args[:2] != [b'/gns3/venv/bin/python', b'/gns3/venv/bin/gns3']:
            reject('Unexpected GUI command')
        caught = next((line.split()[1] for line in (proc / 'status').read_text().splitlines()
                       if line.startswith('SigCgt:')), '0')
        if not int(caught, 16) & (1 << (signal.SIGTERM - 1)):
            reject('GNS3 is not ready for a graceful close. Close the GUI manually.')
        current = preflight('gui', 'stop')['gui']
        if current['ActiveState'] != 'active' or any(
                current.get(k) != gui.get(k) for k in ('MainPID', 'ControlGroup', 'ActiveEnterTimestampMonotonic')):
            reject('GUI changed during close request')
        poll = select.poll()
        poll.register(fd, select.POLLIN)
        print('[WARNING] Check the GNS3 window for an exit prompt. Save your work before confirming.', flush=True)
        print('[RUNNING] Request graceful GUI close and await exit',flush=True)
        signal.pidfd_send_signal(fd, signal.SIGTERM)
        if not poll.poll(8000):
            reject('GUI still open. Resolve the GNS3 prompt or close it manually. No automatic retry or restart.')
    finally:
        os.close(fd)
    for _ in range(30):
        state = properties(UNITS['gui'])
        if state['ActiveState'] == 'inactive' and state.get('Result') == 'success':
            snapshot()
            print("[PASS] GUI exit and service state verified",flush=True)
            return state
        time.sleep(0.1)
    reject('GUI exit could not be verified. No restart attempted.')

def recover_gui(check_only=False):
    print("[RUNNING] Verify failed GUI and residual processes",flush=True)
    # Only the failed GUI's single verified process; never signal server or appliances.
    if not os.path.ismount('/gns3') or os.path.lexists(GUARD): reject('Storage not ready')
    g=properties(UNITS['gui']); b=properties(UNITS['server']); sl=properties('gns3.slice')
    if g['ActiveState']!='failed' or g.get('Result')!='timeout' or g.get('MainPID')!='0': reject('GUI is not in a recoverable timeout state')
    if any(x.get('Job','0') not in ('','0') for x in (g,b)): reject('Service job pending')
    if b['ActiveState'] not in ('active','inactive'): reject('Server not stable')
    cg=sl.get('ControlGroup',''); gc=g.get('ControlGroup','')
    if not cg or gc!=cg+'/gns3-gui.service': reject('Unexpected GUI control group')
    root=Path('/sys/fs/cgroup')/gc.lstrip('/')
    def gui_pids():
        if not root.exists(): return set()
        return {int(pid) for f in root.rglob('cgroup.procs') for pid in f.read_text().split()}
    gp=gui_pids(); bp={int(b['MainPID'])} if b['ActiveState']=='active' and int(b['MainPID']) else set()
    if len(gp)>1 or processes(cg)!=gp|bp or gp&bp: reject('Unexpected processes; stop appliances first')
    if gp:
        pid=next(iter(gp)); fd=os.pidfd_open(pid)
        try:
            if gui_pids()!={pid} or Path(f'/proc/{pid}/cgroup').read_text().strip()!='0::'+gc: reject('GUI identity changed')
            args=Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
            if args[:2]!=[b'/gns3/venv/bin/python',b'/gns3/venv/bin/gns3']: reject('Unexpected GUI command')
            if check_only: return
            print('[WARNING] Force termination of the single verified GUI process; unsaved GUI changes may be lost.',flush=True)
            print('[RUNNING] Terminate verified residual GUI process',flush=True)
            signal.pidfd_send_signal(fd,signal.SIGKILL)
            poll=select.poll(); poll.register(fd,select.POLLIN)
            if not poll.poll(10000): reject('GUI did not exit; no further signal sent')
        finally: os.close(fd)
    elif check_only: return
    else: print('[SKIP] No residual GUI process to terminate',flush=True)
    print('[RUNNING] Verify GUI process exit and clear failed state',flush=True)
    for _ in range(20):
        if not gui_pids(): break
        time.sleep(.1)
    if gui_pids(): reject('Residual GUI processes remain')
    r=ctl('reset-failed',UNITS['gui'])
    if r.returncode or properties(UNITS['gui'])['ActiveState']!='inactive': reject('GUI exited but failed state could not be cleared')
    snapshot()
    print('[PASS] GUI recovery completed; server unchanged')

def main():
    print("[RUNNING] Validate lifecycle request and shared lock",flush=True)
    if len(sys.argv) not in (3,4): reject('Invalid arguments',64)
    target,action=sys.argv[1:3]
    if target not in UNITS or action not in ('start','stop','restart','recover') or (action=='recover' and target!='gui') or (len(sys.argv)==4 and sys.argv[3]!='--check'): reject('Invalid arguments',64)
    a=os.fstat(9); b=os.stat(LOCK,follow_symlinks=False)
    if not stat.S_ISREG(b.st_mode) or b.st_uid!=0 or (a.st_dev,a.st_ino)!=(b.st_dev,b.st_ino): reject('Shared operation lock required',75)
    fcntl.flock(9,fcntl.LOCK_EX|fcntl.LOCK_NB)
    print('[PASS] Shared operation lock acquired',flush=True)
    print(f'[INFO] Requested operation: {target} {action}',flush=True)
    if action=='recover':
        recover_gui(len(sys.argv)==4)
        if len(sys.argv)==4: print('[PASS] Recovery preflight verified; [SKIP] No changes made',flush=True)
        return
    print('[RUNNING] Check mount, recovery guard, service state and running processes',flush=True)
    initial=preflight(target,action)
    print('[INFO] Current state: '+', '.join(k+'='+v['ActiveState'] for k,v in initial.items()),flush=True)
    print('[PASS] Lifecycle safety checks',flush=True)
    if len(sys.argv)==4:
        print('[SKIP] Service changes (check only)',flush=True)
        return
    for step in (('stop','start') if action=='restart' else (action,)):
        print(f"[RUNNING] Recheck safety before {target} {step}",flush=True)
        state=preflight(target,step)
        if target=='gui' and step=='stop' and state['gui']['ActiveState']=='active':
            p=request_gui_close(state['gui'])
            continue
        print(f"[RUNNING] {step.capitalize()} {target} service",flush=True)
        r=ctl(step,UNITS[target]); p=properties(UNITS[target])
        expected='inactive' if step=='stop' else 'active'
        if r.returncode or p['ActiveState']!=expected or p.get('Result')!='success': reject(f"{target} {step}: {p['ActiveState']}/{p.get('SubState')}; result={p.get('Result')}. No automatic retry. {r.stderr.strip()}")
        snapshot()
        print(f"[PASS] {target} {step}: {p['ActiveState']}; state and processes verified",flush=True)
    print(f'[PASS] {target}: {p["ActiveState"]}',flush=True)
if __name__=='__main__':
    try: main()
    except BlockingIOError: reject('Another operation is running',75)
    except (OSError,ValueError,subprocess.SubprocessError) as e: reject(str(e))
