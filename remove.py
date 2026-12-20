"""Removal for fresh installations carrying this release's ownership receipt."""
import argparse
import errno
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


STEP = 'Select removal mode'


def stage(label):
    global STEP
    STEP = label
    print(f'[RUNNING] {label}', flush=True)


def passed():
    print(f'[PASS] {STEP}', flush=True)


def require(ok, reason):
    if not ok:
        raise SystemExit(f'[FAIL] {STEP}: {reason}\n[STOP] Inspect the current state before retrying; do not bypass safeguards.')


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



def cleanup_resource_directory(home, uid):
    """Remove only an empty, real, user-owned managed override directory."""
    label = home / '.config/systemd/user.control/gns3.slice.d'
    descriptors = []
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    try:
        # Anchor every component without following symlinks. The desktop
        # phase runs as the user's UID, never as the privileged administrator.
        descriptors.append(os.open(home, flags))
        for part in ('.config', 'systemd', 'user.control'):
            descriptors.append(os.open(part, flags, dir_fd=descriptors[-1]))
        parent = descriptors[-1]
        name = 'gns3.slice.d'
        info = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != uid:
            print(f'[SKIP] Preserve unexpected override path: {label}', flush=True)
            return
        # rmdir is atomic and refuses nonempty directories; never recurse.
        os.rmdir(name, dir_fd=parent)
        print(f'[PASS] Removed empty resource override directory: {label}', flush=True)
    except FileNotFoundError:
        print(f'[SKIP] Resource override directory absent: {label}', flush=True)
    except OSError as error:
        if error.errno in (errno.ENOTEMPTY, errno.EEXIST, errno.ENOTDIR, errno.ELOOP):
            print(f'[SKIP] Preserve nonempty or unexpected override path: {label}', flush=True)
        else:
            print(f'[WARNING] Override directory retained ({error.strerror}): {label}', flush=True)
    finally:
        for fd in reversed(descriptors):
            os.close(fd)

def user_phase(mode, apply):
    uid = os.getuid()
    stage('Desktop: verify installation receipt, mount and recovery guard')
    identify(uid)
    passed()
    stage('Desktop: verify services stopped and lab processes absent')
    stopped(uid)
    passed()
    stage('Desktop: verify installed files and allowed resource overrides')
    home = Path(pwd.getpwuid(uid).pw_dir)
    files = user_files(mode, home)
    for path in files:
        print(f'[INFO] Selected for removal: {path}', flush=True)
    passed()
    stage('Desktop: verify private Python environment inventory')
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
    passed()
    if not apply:
        if mode != 'uninstall':
            print('[INFO] Planned: remove the managed resource override directory only if empty and safe.', flush=True)
        print('[PASS] Desktop preview verified; no files changed.', flush=True)
        return
    stage('Desktop: disable and stop dashboard')
    subprocess.run(['systemctl','--user','disable','--now','gns3-dashboard.service'], check=True)
    require(output('systemctl','--user','show','gns3-dashboard.service','-p','ActiveState','--value')
            == 'inactive', 'dashboard still running')
    passed()
    stage('Desktop: recheck stopped services, file list and mount identity')
    stopped(uid)
    require(files == user_files(mode, home), 'file list changed')
    identify(uid)
    passed()
    stage('Desktop: remove selected manager files, unit files and shortcut')
    for path in files:
        path.unlink()
        print(f'[PASS] Removed {path}', flush=True)
    passed()
    if mode != 'uninstall':
        stage('Desktop: clean empty resource override directory')
        cleanup_resource_directory(home, uid)
        passed()
    if mode != 'complete':
        stage('Desktop: remove private Python environment and inventory')
        require(identify(uid), 'mount changed')
        shutil.rmtree(env)
        inventory.unlink()
        passed()
    else:
        print('[INFO] Private Python environment will be removed with the verified managed disk.', flush=True)
    stage('Desktop: reload user systemd and verify selected files absent')
    subprocess.run(['systemctl','--user','daemon-reload'], check=True)
    require(all(not os.path.lexists(p) for p in files), 'file removal incomplete')
    passed()


def untag(text, uuid):
    line = f'{IMAGE} /gns3 ext4 loop,nosuid,nodev,nodiscard,nofail,X-fstrim.notrim 0 0 # gns3-native-{uuid}\n'
    relevant = [s for s in text.splitlines(keepends=True) if not s.lstrip().startswith('#')
                and (str(IMAGE) in s or any(field == '/gns3' or field.startswith('/gns3/') for field in s.split()) or uuid in s)]
    require(relevant == [line], 'unexpected mount entries')
    return ''.join(s for s in text.splitlines(keepends=True) if s != line)


def admin(mode, uid):
    stage('Administrator: validate installation receipt and recovery guard')
    uuid = identify(uid)
    passed()
    stage('Administrator: verify and acquire shared operation lock')
    lock = STATE / 'operation.lock'
    regular(lock, 0)
    with lock.open('r+') as fd:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(identify(uid) == uuid, 'mount changed')
        passed()
        stage('Administrator: verify backing file ownership, permissions, UUID and state inventory')
        require(IMAGE.parent.stat().st_uid == 0 and not IMAGE.parent.stat().st_mode & 0o022,
                'unsafe storage directory')
        disk = regular(IMAGE, 0)
        require(disk.st_mode & 0o777 == 0o600, 'unexpected disk permissions')
        print(f'[INFO] Backing capacity: {disk.st_size / 1024**3:.2f} GiB; physically allocated: {disk.st_blocks * 512 / 1024**3:.2f} GiB.', flush=True)
        def validate():
            dev = output('findmnt','-n','-M',ROOT,'-o','SOURCE')
            require(dev.startswith('/dev/loop') and output('losetup','-j',IMAGE,'-n','-O','NAME') == dev
                    and output('findmnt','-n','-M',ROOT,'-o','UUID') == uuid
                    and output('blkid','-p','-s','UUID','-o','value',IMAGE) == uuid, 'disk identity mismatch')
        validate()
        require(set(p.name for p in IMAGE.parent.iterdir()) == {IMAGE.name},'unexpected backing directory contents')
        require(set(p.name for p in STATE.iterdir()) <= {'operation.lock','installation.uuid','fstab.before','storage-expansion.log'},'unexpected state directory contents')
        passed()
        stage('Administrator: verify installed privileged helpers and authorization policies')
        helpers = []
        for name in ('gns3-storage-browser.in','gns3-dashboard-recovery-authorize',
                     'org.gns3native.storage.policy','org.gns3native.dashboard.recovery.policy'):
            source = HERE / 'admin' / name
            dest = (Path('/usr/share/polkit-1/actions') if source.suffix == '.policy'
                    else Path('/usr/local/libexec')) / source.name.removesuffix('.in')
            regular(dest, 0)
            require(dest.read_text() == source.read_text().replace('@DISK_UUID@',uuid), 'changed helper or policy')
            helpers.append(dest)
            print(f'[INFO] Selected for removal: {dest}', flush=True)
        passed()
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
        stage('Administrator: repeat desktop preflight before confirmation')
        desktop(False)
        passed()
        stage('Administrator: confirm selected removal mode')
        require(input('Type '+('DELETE ALL GNS3 DATA' if mode=='complete' else mode.upper())+' to confirm: ')
                == ('DELETE ALL GNS3 DATA' if mode=='complete' else mode.upper()), 'cancelled')
        passed()
        if mode == 'complete':
            stage('Administrator: lock mount table and verify exact tagged entry')
            info = regular(FSTAB, 0)
            with FSTAB.open('r+') as table:
                fcntl.flock(table, fcntl.LOCK_EX | fcntl.LOCK_NB)
                before = table.read()
                after = untag(before, uuid)
                passed()
                stage('Administrator: apply verified desktop removal')
                desktop(True)
                passed()
                stage('Administrator: revalidate disk identity before unmount')
                validate()
                require(identify(uid) == uuid, 'installation changed')
                passed()
                stage('Administrator: unmount managed storage and verify loop detachment')
                subprocess.run(['umount',ROOT],check=True)
                subprocess.run(['udevadm','settle'],check=True)
                require(not ROOT.is_mount() and not output('losetup','-j',IMAGE), 'disk still attached')
                passed()
                stage('Administrator: atomically remove only the verified tagged mount entry')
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
                passed()
                stage('Administrator: remove empty mount point and verified backing file')
                ROOT.rmdir()
                IMAGE.unlink()
                IMAGE.parent.rmdir()
                passed()
                print(f'[INFO] Removed backing allocation (before deletion: {disk.st_blocks * 512 / 1024**3:.2f} GiB).', flush=True)
                try:
                    free = shutil.disk_usage(IMAGE.parent.parent).free
                    print(f'[INFO] Host available space now: {free / 1024**3:.2f} GiB.', flush=True)
                except OSError:
                    print('[WARNING] Unable to read host available space after removal.', flush=True)
        else:
            stage('Administrator: apply verified desktop removal')
            desktop(True)
            passed()
            stage('Administrator: verify retained mounted storage')
            validate()
            passed()
            print('[SKIP] Unmount, mount-table edit and disk deletion (retained storage).', flush=True)
        stage('Administrator: remove verified helpers and administrator policies')
        for path in helpers:
            path.unlink()
            print(f'[PASS] Removed {path}', flush=True)
        passed()
        if mode == 'complete':
            stage('Administrator: remove installation receipt, lock and recovery records')
            for name in ('installation.uuid','fstab.before','storage-expansion.log','operation.lock'):
                (STATE/name).unlink(missing_ok=True)
            STATE.rmdir()
            require(not IMAGE.exists() and not ROOT.exists(), 'verify storage manually')
            passed()
        else:
            print('[SKIP] Remove installation state and recovery records (retained storage).', flush=True)
        print('[INFO] Shared host packages are retained.', flush=True)
        print('[PASS] Completed removal mode:',mode, flush=True)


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
    print(f'[INFO] Selected mode: {args.mode}; {"apply" if args.apply else "preview"}', flush=True)
    print('Remove application, private venv, services, shortcut, helpers and policies.')
    print({'uninstall':'Keep configuration, data and mounted disk.',
           'purge':'Also remove manager settings and GUI and server preferences. Retain database and user files.',
           'complete':'PERMANENTLY ERASE the entire managed disk, including projects, images and internal backups.'}[args.mode])
    print('Shared dependencies stay installed. Verify an external backup first.')
    user_phase(args.mode,False)
    print('[INFO] Planned administrator checks: receipt, lock, backing UUID, installed helpers and policies.', flush=True)
    if args.mode == 'complete':
        print('[INFO] Planned: verify tagged fstab entry, unmount, remove backing disk and installation state.', flush=True)
    else:
        print('[INFO] Planned: retain mounted backing disk and installation state.', flush=True)
    print('[INFO] Planned: remove the verified storage and dashboard authorization helpers and policies.', flush=True)
    if args.apply:
        stage('Confirm external backup before administrator authorization')
        require(input('Type BACKUP VERIFIED to continue: ')=='BACKUP VERIFIED','cancelled')
        passed()
        stage('Request administrator authorization and apply removal')
        subprocess.run(['sudo','/usr/bin/python3','-IB',str(HERE/'remove.py'),args.mode,'--apply'],check=True)
        passed()
    else:
        print('[SKIP] Administrator checks and all destructive actions (dry run).', flush=True)
        print('[PASS] Preview complete. No removal performed.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (OSError,subprocess.CalledProcessError,EOFError,ValueError) as error:
        sys.exit(f'[FAIL] {STEP}: {error}\n[STOP] Inspect for partial changes before retrying.')
    except KeyboardInterrupt:
        sys.exit(f'[STOP] Interrupted during {STEP}. Inspect current state before retrying.')
