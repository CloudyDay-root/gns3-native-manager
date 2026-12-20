#!/usr/bin/env python3
"""Host-independent password, terminal progress and removal preview tests.

Only disposable temporary files are used. No service, sudo, mount or real disk
operations are executed. Run with python3 -IB tests/installation-fixture.py.
"""
import ast
import contextlib
import getpass
import importlib.util
import io
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
import warnings

HERE = Path(__file__).resolve().parents[1]

# Exercise the password prompt in isolation, not the server or auth store.
tree = ast.parse((HERE/'runtime/gns3-health-web.py').read_text())
prompt = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
              and n.name == 'prompt_dashboard_password')
ns = {'getpass': getpass, 'warnings': warnings}
exec(compile(ast.Module(body=[prompt], type_ignores=[]), '<password-fixture>', 'exec'), ns)
short, long, valid, other = 'x'*11, 'x'*257, 'a'*16, 'b'*16
with patch.object(getpass, 'getpass', side_effect=[short, long, valid, other, valid, valid]) as ask:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert ns['prompt_dashboard_password']() == valid
    assert ask.call_count == 6
    assert out.getvalue().count('[WARNING] Password must contain') == 2
    assert '[WARNING] Passwords differ' in out.getvalue()
    assert not any(x in out.getvalue() for x in (short, long, valid, other))
for bound in ('a'*12, 'b'*256):
    with patch.object(getpass, 'getpass', side_effect=[bound, bound]):
        assert ns['prompt_dashboard_password']() == bound
for error in (KeyboardInterrupt, EOFError):
    with patch.object(getpass, 'getpass', side_effect=error):
        try:
            ns['prompt_dashboard_password']()
        except error:
            pass
        else:
            raise AssertionError('Interrupted prompt did not stop')
def no_tty(prompt):
    warnings.warn('No secure terminal', getpass.GetPassWarning)
    raise AssertionError('Echo fallback reached')
with patch.object(getpass, 'getpass', side_effect=no_tty):
    try:
        ns['prompt_dashboard_password']()
    except getpass.GetPassWarning:
        pass
    else:
        raise AssertionError('Echo fallback was not rejected')
print('[PASS] Password length boundaries, mismatch retry, cancellation and no-echo fallback refusal')

# Run only the shell status functions and trap, using harmless test commands.
def shell_status(name, apply=False):
    source = (HERE/name).read_text()
    start = source.index('STEP=')
    end = source.index('stage "$STEP"', start)
    prefix = source[start:end]
    test = prefix + '\n'
    if apply:
        test += 'PHASE=apply\n'
    test += "stage 'fixture success'\ntrue\npass\nstage 'fixture failure'\nfalse\necho UNREACHABLE\n"
    result = subprocess.run(['bash','-e','-u','-o','pipefail','-c',test],
                            capture_output=True,text=True)
    assert result.returncode == 1
    assert '[RUNNING] fixture success' in result.stdout
    assert '[PASS] fixture success' in result.stdout
    assert '[RUNNING] fixture failure' in result.stdout
    assert '[FAIL] fixture failure (exit 1)' in result.stderr
    assert '[STOP]' in result.stderr
    assert 'UNREACHABLE' not in result.stdout
    if apply:
        assert 'Installation incomplete' in result.stderr
    elif name == 'install.sh':
        assert 'No installation changes made' in result.stderr
shell_status('install.sh')
shell_status('install.sh', apply=True)
shell_status('prepare-storage.sh')
print('[PASS] Installer and administrator progress, failure stage and stop guidance')

# The real entry point exits before system operations if arguments or manifest are invalid.
result = subprocess.run(['bash', str(HERE/'install.sh'), '--invalid'],
                        capture_output=True, text=True)
assert result.returncode != 0 and '[FAIL] Verify release and arguments' in result.stderr
assert '[STOP]' in result.stderr
with tempfile.TemporaryDirectory(prefix='nlm-fixture-') as tmp:
    copy = Path(tmp)/'release'
    shutil.copytree(HERE, copy)
    (copy/'README.md').write_text('intentional fixture manifest mismatch')
    for command in (['bash', str(copy/'install.sh'), '--dry-run'],
                    ['bash', str(copy/'uninstall.sh'), 'uninstall', '--dry-run']):
        result = subprocess.run(command,capture_output=True,text=True)
        assert result.returncode != 0 and '[STOP]' in result.stderr
        assert 'Preflight passed' not in result.stdout
        assert 'Preview complete' not in result.stdout
print('[PASS] Invalid arguments and changed manifest refuse installation/removal')

# Use the actual desktop removal routines on a disposable synthetic directory.
# Only system/identity checks and systemctl are mocked. Never call admin().
spec = importlib.util.spec_from_file_location('nlm_remove_fixture', HERE/'remove.py')
remove = importlib.util.module_from_spec(spec)
spec.loader.exec_module(remove)

def write(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)

def fixture(mode, extra=False, unrelated=False):
    with tempfile.TemporaryDirectory(prefix='nlm-remove-fixture-') as tmp:
        base = Path(tmp).resolve()
        root, home = base/'managed', base/'home'
        for unit in ('gns3.slice','gns3-gui.service','gns3-server.service','gns3-dashboard.service'):
            write(home/'.config/systemd/user'/unit, (HERE/'units'/unit).read_bytes())
        write(home/'.local/share/applications/gns3-management.desktop',
              (HERE/'gns3-management.desktop').read_bytes())
        for name in (HERE/'runtime.list').read_text().splitlines():
            write(root/'scripts'/name, (HERE/'runtime'/name).read_bytes())
        prefs = ['dashboard-auth.json','cpu-affinity.conf','gns3_server.conf','GNS3/3.0/gns3_gui.conf']
        for name in prefs:
            write(root/'config'/name, b'fictional fixture')
        override = home/'.config/systemd/user.control/gns3.slice.d/50-CPUWeight.conf'
        write(override,b'[Slice]\nCPUWeight=50\n')
        if unrelated:
            write(override.parent/'99-custom.conf', b'[Slice]\nIOWeight=40\n')
            write(override.parent/'nested/keep', b'private')
        project = root/'projects/example/fictional.gns3'
        write(project,b'fictional')
        write(root/'venv/pyvenv.cfg',b'fictional')
        write(root/'.manager-venv-files',b'pyvenv.cfg\n')
        if extra:
            write(root/'venv/extra',b'not inventoried')
        snapshot = {p: p.read_bytes() for p in base.rglob('*') if p.is_file()}
        with patch.object(remove,'ROOT',root), patch.object(remove,'identify',return_value='fixture-uuid'), \
             patch.object(remove,'stopped'), patch.object(remove.pwd,'getpwuid',return_value=SimpleNamespace(pw_dir=str(home))), \
             patch.object(remove.subprocess,'run') as run, patch.object(remove,'output',return_value='inactive'), \
             contextlib.redirect_stdout(io.StringIO()) as out:
            if extra:
                try:
                    remove.user_phase(mode,False)
                except SystemExit as err:
                    assert 'extra files in venv' in str(err)
                    assert '[FAIL]' in str(err) and '[STOP]' in str(err)
                else:
                    raise AssertionError('Extra files were accepted')
                assert not run.called
                assert all(p.read_bytes() == b for p,b in snapshot.items())
                return
            remove.user_phase(mode,False)
            assert not run.called
            assert all(p.read_bytes() == b for p,b in snapshot.items())
            assert 'Desktop preview verified; no files changed' in out.getvalue()
            assert override.parent.is_dir()
            remove.user_phase(mode,True)
            assert all(c.args[0][0]=='systemctl' for c in run.call_args_list)
            assert run.call_count==2
            assert not (root/'scripts/gns3-health-web.py').exists()
            assert project.read_bytes()==b'fictional'
            assert (root/'venv').exists() == (mode=='complete')
            assert (root/'config/dashboard-auth.json').exists() == (mode!='purge')
            assert override.exists() == (mode=='uninstall')
            assert override.parent.exists() == (mode=='uninstall' or unrelated)
            assert override.parent.parent.is_dir()
            if unrelated:
                assert (override.parent/'99-custom.conf').read_bytes()==b'[Slice]\nIOWeight=40\n'
                assert (override.parent/'nested/keep').read_bytes()==b'private'
            assert '[PASS] Removed' in out.getvalue()
for mode in remove.MODES:
    fixture(mode)
    fixture(mode, unrelated=True)
fixture('uninstall',extra=True)
print('[PASS] All three desktop removal previews are read-only; simulated application retains expected user data')
print('[PASS] Unknown private environment file blocks removal before service calls')

with tempfile.TemporaryDirectory(prefix='nlm-empty-override-') as tmp:
    home = Path(tmp).resolve()/'home'
    home.mkdir()
    path = home/'.config/systemd/user.control/gns3.slice.d'
    target = Path(tmp)/'outside'
    target.mkdir()
    with contextlib.redirect_stdout(io.StringIO()):
        # Absent path / repeated cleanup is harmless.
        remove.cleanup_resource_directory(home, os.getuid())
        path.mkdir(parents=True)
        remove.cleanup_resource_directory(home, os.getuid())
        assert not path.exists() and path.parent.is_dir()
        remove.cleanup_resource_directory(home, os.getuid())
        # An independently created symlink must not be followed.
        path.symlink_to(target, target_is_directory=True)
        remove.cleanup_resource_directory(home, os.getuid())
        assert path.is_symlink() and target.is_dir()
        path.unlink()
        path.mkdir()
        # Unexpected ownership is preserved.
        remove.cleanup_resource_directory(home, os.getuid()+1)
        assert path.is_dir()
        path.rmdir()
        path.parent.rmdir()
        outside_parent = target/'gns3.slice.d'
        outside_parent.mkdir()
        path.parent.symlink_to(target, target_is_directory=True)
        remove.cleanup_resource_directory(home, os.getuid())
        assert outside_parent.is_dir() and path.parent.is_symlink()
print('[PASS] Empty managed override directory removed; unrelated contents, symlinks, parents and unexpected ownership preserved')

uuid = '12345678-1234-1234-1234-123456789abc'
line = f'{remove.IMAGE} /gns3 ext4 loop,nosuid,nodev,nodiscard,nofail,X-fstrim.notrim 0 0 # gns3-native-{uuid}\n'
other = '# fixture\nUUID=example / ext4 defaults 0 1\n'
assert remove.untag(other+line,uuid)==other
for bad in (other, other+line+line, other+line.replace('nodiscard,',''), other+line.replace(',X-fstrim.notrim',''), other+line+'example /gns3/nested ext4 defaults 0 0\n'):
    try:
        remove.untag(bad,uuid)
    except SystemExit as err:
        assert '[STOP]' in str(err)
    else:
        raise AssertionError('Unverified mount entry accepted')
print('[PASS] Verified tagged mount entry removal; missing, duplicate, changed or nested entries rejected')
print('[PASS] Host-independent fixtures complete. No live privileged removal or installation performed.')
