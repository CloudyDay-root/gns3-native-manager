"""Removal for fresh installations carrying this release's ownership receipt."""
import argparse
import fcntl
import re
import os
from pathlib import Path
import pwd
import shutil
import stat
import subprocess
import sys
import tempfile

ROOT = Path('/gns3')
STATE = Path('/var/lib/gns3-manager')
IMAGE = Path('/var/lib/gns3-storage/gns3-disk.img')
FSTAB = Path('/etc/fstab')
HERE = Path(__file__).resolve().parent
MODES = ('uninstall', 'purge', 'complete')
os.umask(0o077)
os.environ['PATH'] = '/usr/sbin:/usr/bin:/sbin:/bin'


def require(ok, reason):
    if not ok:
        raise SystemExit('Stopped: ' + reason)


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def regular(path, uid):
    info = path.lstat()
    require(path.resolve() == path and stat.S_ISREG(info.st_mode)
            and info.st_uid == uid and info.st_nlink == 1, f'unexpected file {path}')
    return info


def identify(uid):
    require(uid > 0 and ROOT.is_mount() and ROOT.stat().st_uid == uid,
            'expected a private installation owned by this desktop account')
    receipt = STATE / 'installation.uuid'
    require(receipt.is_file(), 'no installer receipt. Existing or legacy installation protected')
    require(STATE.stat().st_uid == 0 and not STATE.stat().st_mode & 0o022, 'unsafe state directory')
    require(not regular(receipt, 0).st_mode & 0o022, 'unsafe receipt')
    require(not os.path.lexists(STATE / 'storage-expansion.pending'), 'storage recovery pending')
    owner, uuid = receipt.read_text().split()
    require(owner == str(uid) and re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', uuid), 'unexpected owner or UUID')
    require(output('findmnt', '-nR', '-M', ROOT, '-o', 'TARGET') == str(ROOT), 'nested mounts')
    require(output('findmnt', '-n', '-M', ROOT, '-o', 'FSTYPE') == 'ext4', 'unexpected filesystem')
    return uuid


def stopped(uid):
    for unit in ('gns3-server.service', 'gns3-gui.service'):
        info = dict(line.split('=', 1) for line in output(
            'systemctl', '--user', 'show', unit, '-p', 'ActiveState', '-p', 'MainPID', '-p', 'Job').splitlines())
        require(info.get('ActiveState') == 'inactive' and info.get('MainPID') == '0'
                and info.get('Job', '') in ('', '0'), 'stop appliances, GUI and server first')
    group = Path(f'/sys/fs/cgroup/user.slice/user-{uid}.slice/user@{uid}.service/gns3.slice')
    require(not any(p.read_text().strip() for p in group.rglob('cgroup.procs')), 'lab processes remain')


def user_files(mode, home):
    units = home / '.config/systemd/user'
    names = ('gns3.slice','gns3-gui.service','gns3-server.service','gns3-dashboard.service')
    sources = [(HERE / 'units' / n, units / n) for n in names]
    sources.append((HERE / 'gns3-management.desktop', home / '.local/share/applications/gns3-management.desktop'))
    sources.extend((HERE / 'runtime' / n, ROOT / 'scripts' / n)
                   for n in (HERE / 'runtime.list').read_text().splitlines())
    files = []
    for source, target in sources:
        regular(target, os.getuid())
        require(source.read_bytes() == target.read_bytes(), f'changed file {target}')
        files.append(target)
    # Preserve unrelated user overrides. Only manager-created resource properties qualify.
    control = home / '.config/systemd/user.control/gns3.slice.d'
    for prop in ('CPUQuota','CPUWeight','MemoryHigh','MemoryMax','MemorySwapMax'):
        override = control / ('50-'+prop+'.conf')
        if mode != 'uninstall' and os.path.lexists(override):
            regular(override, os.getuid())
            lines = override.read_text().splitlines()
            require(all(not line.strip() or line.startswith(('#','[Slice]',prop+'=')) for line in lines),
                    'unexpected user resource override')
            files.append(override)
    if mode == 'purge':
        for name in ('dashboard-auth.json', 'cpu-affinity.conf', 'gns3_server.conf', 'GNS3/3.0/gns3_gui.conf'):
            target = ROOT / 'config' / name
            if os.path.lexists(target):
                regular(target, os.getuid())
                files.append(target)
    return files


def user_phase(mode, apply):
    uid = os.getuid()
    identify(uid)
    stopped(uid)
    files = user_files(mode, Path(pwd.getpwuid(uid).pw_dir))
    env = ROOT / 'venv'
    require(env.is_dir() and env.resolve() == env and env.stat().st_uid == uid
            and (env / 'pyvenv.cfg').is_file(), 'unrecognized Python environment')
    inventory = ROOT / '.manager-venv-files'
    regular(inventory, uid)
    known = set(inventory.read_text().splitlines())
    for path in env.rglob('*'):
        require(str(path.relative_to(env)) in known or (path.name=='__pycache__' and path.is_dir()) or
                (path.suffix == '.pyc' and path.parent.name == '__pycache__'),
                'extra files in venv. Review and back up before removal')
    if not apply:
        return
    subprocess.run(['systemctl','--user','disable','--now','gns3-dashboard.service'], check=True)
    require(output('systemctl','--user','show','gns3-dashboard.service','-p','ActiveState','--value')
            == 'inactive', 'dashboard still running')
    stopped(uid)
    require(files == user_files(mode, Path(pwd.getpwuid(uid).pw_dir)), 'file list changed')
    identify(uid)
    for path in files:
        path.unlink()
    if mode != 'complete':
        require(identify(uid), 'mount changed')
        shutil.rmtree(env)
        inventory.unlink()
    subprocess.run(['systemctl','--user','daemon-reload'], check=True)
    require(all(not os.path.lexists(p) for p in files), 'file removal incomplete')


def untag(text, uuid):
    line = f'{IMAGE} /gns3 ext4 loop,nosuid,nodev,nodiscard,nofail 0 0 # gns3-native-{uuid}\n'
    relevant = [s for s in text.splitlines(keepends=True) if not s.lstrip().startswith('#')
                and (str(IMAGE) in s or any(field == '/gns3' or field.startswith('/gns3/') for field in s.split()) or uuid in s)]
    require(relevant == [line], 'unexpected mount entries')
    return ''.join(s for s in text.splitlines(keepends=True) if s != line)


def admin(mode, uid):
    uuid = identify(uid)
    lock = STATE / 'operation.lock'
    regular(lock, 0)
    with lock.open('r+') as fd:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(identify(uid) == uuid, 'mount changed')
        require(IMAGE.parent.stat().st_uid == 0 and not IMAGE.parent.stat().st_mode & 0o022,
                'unsafe storage directory')
        disk = regular(IMAGE, 0)
        require(disk.st_mode & 0o777 == 0o600, 'unexpected disk permissions')
        def validate():
            dev = output('findmnt','-n','-M',ROOT,'-o','SOURCE')
            require(dev.startswith('/dev/loop') and output('losetup','-j',IMAGE,'-n','-O','NAME') == dev
                    and output('findmnt','-n','-M',ROOT,'-o','UUID') == uuid
                    and output('blkid','-p','-s','UUID','-o','value',IMAGE) == uuid, 'disk identity mismatch')
        validate()
        require(set(p.name for p in IMAGE.parent.iterdir()) == {IMAGE.name},'unexpected backing directory contents')
        require(set(p.name for p in STATE.iterdir()) <= {'operation.lock','installation.uuid','fstab.before','storage-expansion.log'},'unexpected state directory contents')
        helpers = []
        for name in ('gns3-storage-browser.in','gns3-dashboard-recovery-authorize',
                     'org.gns3native.storage.policy','org.gns3native.dashboard.recovery.policy'):
            source = HERE / 'admin' / name
            dest = (Path('/usr/share/polkit-1/actions') if source.suffix == '.policy'
                    else Path('/usr/local/libexec')) / source.name.removesuffix('.in')
            regular(dest, 0)
            require(dest.read_text() == source.read_text().replace('@DISK_UUID@',uuid), 'changed helper or policy')
            helpers.append(dest)
        entry = pwd.getpwuid(uid)
        runtime = f'/run/user/{uid}'
        def desktop(apply):
            sys.stdout.flush()
            child = os.fork()
            if child == 0:
                try:
                    os.initgroups(entry.pw_name,entry.pw_gid)
                    os.setgid(entry.pw_gid)
                    os.setuid(uid)
                    os.environ.update(HOME=entry.pw_dir,XDG_RUNTIME_DIR=runtime,
                                      DBUS_SESSION_BUS_ADDRESS='unix:path='+runtime+'/bus')
                    user_phase(mode,apply)
                except BaseException as failure:
                    print(failure,file=sys.stderr,flush=True)
                    os._exit(1)
                os._exit(0)
            require(os.waitpid(child,0)[1]==0,'desktop phase failed. Inspect before retrying')
        desktop(False)
        require(input('Type '+('DELETE ALL GNS3 DATA' if mode=='complete' else mode.upper())+' to confirm: ')
                == ('DELETE ALL GNS3 DATA' if mode=='complete' else mode.upper()), 'cancelled')
        if mode == 'complete':
            info = regular(FSTAB, 0)
            with FSTAB.open('r+') as table:
                fcntl.flock(table, fcntl.LOCK_EX | fcntl.LOCK_NB)
                before = table.read()
                after = untag(before, uuid)
                desktop(True)
                validate()
                require(identify(uid) == uuid, 'installation changed')
                subprocess.run(['umount',ROOT],check=True)
                subprocess.run(['udevadm','settle'],check=True)
                require(not ROOT.is_mount() and not output('losetup','-j',IMAGE), 'disk still attached')
                require(FSTAB.stat().st_ino == info.st_ino and FSTAB.read_text() == before, 'fstab changed')
                with tempfile.NamedTemporaryFile(dir=FSTAB.parent, mode='w',delete=False) as f:
                    f.write(after)
                    f.flush()
                    os.fchown(f.fileno(),0,info.st_gid)
                    os.fchmod(f.fileno(),stat.S_IMODE(info.st_mode))
                    os.fsync(f.fileno())
                os.replace(f.name,FSTAB)
                subprocess.run(['systemctl','daemon-reload'],check=True)
                require(FSTAB.read_text() == after and not ROOT.is_mount() and not output('losetup','-j',IMAGE)
                        and regular(IMAGE,0).st_ino == disk.st_ino, 'disk retained after verification failure')
                ROOT.rmdir()
                IMAGE.unlink()
                IMAGE.parent.rmdir()
        else:
            desktop(True)
            validate()
        for path in helpers:
            path.unlink()
        if mode == 'complete':
            for name in ('installation.uuid','fstab.before','storage-expansion.log','operation.lock'):
                (STATE/name).unlink(missing_ok=True)
            STATE.rmdir()
            require(not IMAGE.exists() and not ROOT.exists(), 'verify storage manually')
        print('Completed',mode)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode',choices=MODES)
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument('--dry-run',action='store_true')
    flags.add_argument('--apply',action='store_true')
    args = parser.parse_args()
    require(not HERE.is_relative_to(ROOT), 'use a verified release copy outside /gns3')
    if os.geteuid()==0:
        require(args.apply and 'SUDO_UID' in os.environ,'use uninstall.sh as the desktop user')
        admin(args.mode,int(os.environ['SUDO_UID']))
        return
    print('Remove application, private venv, services, shortcut, helpers and policies.')
    print({'uninstall':'Keep configuration, data and mounted disk.',
           'purge':'Also remove manager settings and GUI and server preferences. Retain database and user files.',
           'complete':'PERMANENTLY ERASE the entire managed disk, including projects, images and internal backups.'}[args.mode])
    print('Shared dependencies stay installed. Verify an external backup first.')
    user_phase(args.mode,False)
    if args.apply:
        require(input('Type BACKUP VERIFIED to continue: ')=='BACKUP VERIFIED','cancelled')
        subprocess.run(['sudo','/usr/bin/python3','-IB',str(HERE/'remove.py'),args.mode,'--apply'],check=True)


if __name__ == '__main__':
    try:
        main()
    except (OSError,subprocess.CalledProcessError,EOFError,ValueError) as error:
        sys.exit(f'Stopped. Inspect for partial changes before retrying. {error}')
