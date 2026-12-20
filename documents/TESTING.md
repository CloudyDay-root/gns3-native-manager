# Testing

## Source checks

Run from the repository root. These checks parse the files without importing application code or starting services. Use the shebang to select the interpreter because a filename ending in .sh can contain Python.

```bash
python3 - <<'PY'
from pathlib import Path
import ast, re, subprocess
import xml.etree.ElementTree as ET

files = [Path(line[66:]) for line in Path('SHA256SUMS').read_text().splitlines()]
for path in files:
    text = path.read_text()
    first = text.splitlines()[0]
    if path.suffix == '.py' or (first.startswith('#!') and 'python' in first):
        compile(text, str(path), 'exec')
    elif first.startswith('#!') and first.endswith(('bash', '/sh')):
        subprocess.run(['bash' if first.endswith('bash') else 'sh', '-n', str(path)], check=True)
    elif path.suffix == '.policy':
        ET.parse(path)
names = Path('runtime.list').read_text().splitlines()
assert sorted(names) == sorted(p.name for p in Path('runtime').iterdir())
tree = ast.parse(Path('runtime/gns3-health-web.py').read_text())
html = next(ast.literal_eval(n.value) for n in tree.body
            if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'HTML')
scripts = re.findall(r'<script>(.*?)</script>', html, re.S)
assert scripts
for script in scripts:
    subprocess.run(['node', '--check', '-'], input=script, text=True, check=True)
print('Source checks passed')
PY
```

After updating the [manifest](DEVELOPMENT.md#updating-the-manifest), run `sha256sum --check --quiet SHA256SUMS`. The manifest covers only listed files. Compare it with the tracked files as a separate check.

## Synthetic notification and navigation checks

From the source root, run

```bash
node tests/notification-fixture.js
```

The fixture executes isolated dashboard alert logic using fictional CPU, RAM, swap, disk, temperature and service/operation samples. It checks thresholds, throttling and memory events, stale/unavailable data, warning mute, dismiss, timed snooze, critical escalation, desktop notification deduplication and the seven-page navigation fallback. It performs no resource stress, service operation, filesystem resize, password change or native GNS3 request. A fixture pass is not a live integration or security audit.

## Installer and removal fixtures

Run from the repository root:

```bash
python3 -IB tests/installation-fixture.py
```

The isolated tests exercise the actual password prompt function (mocked input), length boundaries, mismatch retry, no-echo fallback refusal, shell stage and failure handling, invalid arguments and checksum refusal. They call the desktop removal phase only on disposable synthetic files with mocked identity and service checks; they verify previews are read-only, selected settings retention and unknown-file refusal for all modes, and exact tagged mount-entry checks. No administrator removal, real service call, disk operation or package installation is performed. Test fixture passes do not certify production readiness.

## Management progress fixture

Run from the source root:

```bash
python3 -IB tests/management-progress-fixture.py
```

This fixture uses temporary files and fictional state to test the actual reporting paths. It covers server start/restart and blocked stop, simulated graceful GUI close/cancellation and separate emergency recovery; RAM, CPU quota, swap and weight arguments and readbacks; invalid resource and CPU-affinity refusal; affinity save; resource reset preview, verification and rollback; storage expansion, shrinking, allocation recovery and retained guard on failed allocation; native password retry, byte limit and secure-input refusal. System commands, mount identity/capacity, process signals and service states are simulated, not applied to a host. It does not test native database writes, real privileged disk operations, real GUI hangs or live kernel enforcement. The exact recovery-journal text remains compatible.

## Storage allocation fixture

Run on an ext4 development filesystem with FIEMAP and hole-punch support:

```bash
python3 -IB tests/storage-allocation-fixture.py
```

Tests include complete and missing block groups, inode initialization flags, mocked mappings with gaps or ambiguous flags, and real temporarily allocated and hole-punched files. The management fixture checks retained guards and the installer fixture checks the exact TRIM-excluded mount entry. These do not run a real filesystem resize.

## Integration test plan

Use an isolated system with disposable data and a rollback snapshot. Record versions, expected behavior, observations and any skipped checks. Stop if a command points to a production disk or account.

| Test | Expected result |
|---|---|
| Installer | Preflight refuses an existing installation, missing mtools commands or unexpected uBridge ownership/capabilities. Changing a listed file invalidates the checksum. A clean install starts only the dashboard automatically and confirms v9.29.6. Enter an invalid short password and a mismatched confirmation before choosing a valid password; the prompt must retry without restarting storage creation. Verify every named terminal stage, dry-run skips and failure guidance. |
| Authentication | The manager uses username `admin` and the password chosen during installation. Anonymous requests cannot change settings. Cancelled authorization leaves credentials unchanged. A successful native login remains separate from the dashboard session. Exercise invalid and mismatched native recovery input on a disposable initialized database and verify resulting database/backup state. |
| Branding | Login, authenticated dashboard, notification label, desktop shortcut and authorization dialogs identify Native Lab Manager. GNS3 remains only the upstream product or technical integration name. |
| Monitoring | Charts remain readable, timestamps match samples, and pause and resume preserve the expected time range. Diagnostics gets fresh excerpts after a successful sample; historic messages can remain and a stopped server need not append logs. Seven navigation links remain functional. |
| Alerts | Compare normal live readings with the category labels. Verify preferences with synthetic data; warning suppression must not hide critical escalation. Do not stress real hardware or intentionally corrupt storage. |
| Resources | After reboot, compare saved limits with the active slice. Check prior/requested/observed settings and distinguish unavailable readback from valid values. Check CPU affinity using visible positive process IDs and verified service membership. PID zero can refer to the checker itself. |
| Lifecycle | A normal GUI close records success while the server stays active. Cancelling an exit must not trigger forced recovery. Check named lifecycle steps and explicit failure status. |
| Storage | On a clean RC.7 disposable host, verify full physical coverage immediately after installation, then resize 15→16→15 GiB with appliances and services stopped. Check after each remount, after idle time and after reboot; verify no recovery guard and the expected capacity. Check a scheduled-trim dry run excludes /gns3. Do not deliberately corrupt the managed disk. |
| Recovery | Use fixtures to verify wrong process, missing mount, busy lock, wrong disk and insufficient capacity refusals. Confirm failed verification retains the guard. |
| Data | Back up a synthetic lab including hidden files. Restore a separate copy and verify hashes and device state. Test each removal mode from a fresh snapshot against the [retention table](../REMOVE.md); verify terminal previews distinguish proposed actions from completed checks and privileged checks appear only during apply. |

This is a plan for contributors. See [published testing limits](../README.md#testing-and-limitations) for the evidence available with this candidate.

### Read-only storage acceptance checks

With the managed disk mounted and no resize running, run these checks from the desktop account:

```bash
findmnt --fstab --mountpoint /gns3
findmnt --mountpoint /gns3
sudo /usr/bin/python3 -I -c 'import runpy,os; h=runpy.run_path("/usr/local/libexec/gns3-storage-browser"); p=h["D"]; h["verify_allocation"](p,os.stat(p).st_size)'
sudo test ! -e /var/lib/gns3-manager/storage-expansion.pending
sudo fstrim --dry-run --listed-in /etc/fstab:/proc/self/mountinfo --verbose --quiet-unsupported
```

The verifier loads the installed helper definitions without invoking its mutation entry point. Expect a physical coverage PASS, no pending marker, and no managed /gns3 entry in the trim dry-run output. A dry run does not verify the behavior of an actual timer invocation. Do not manually trim /gns3. If verification fails, stop managed workloads and preserve the disk; do not delete a guard or retry blindly.
