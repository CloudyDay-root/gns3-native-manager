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

## Integration test plan

Use an isolated system with disposable data and a rollback snapshot. Record versions, expected behavior, observations and any skipped checks. Stop if a command points to a production disk or account.

| Test | Expected result |
|---|---|
| Installer | Preflight refuses an existing installation, missing mtools commands or unexpected uBridge ownership/capabilities. Changing a listed file invalidates the checksum. A clean install starts only the dashboard automatically and confirms v9.29.3. |
| Authentication | The manager uses username `admin` and the password chosen during installation. Anonymous requests cannot change settings. Cancelled authorization leaves credentials unchanged. A successful native login remains separate from the dashboard session. |
| Branding | Login, authenticated dashboard, notification label, desktop shortcut and authorization dialogs identify Native Lab Manager. GNS3 remains only the upstream product or technical integration name. |
| Monitoring | Charts remain readable, timestamps match samples, and pause and resume preserve the expected time range. Diagnostics gets fresh excerpts after a successful sample; historic messages can remain and a stopped server need not append logs. Seven navigation links remain functional. |
| Alerts | Compare normal live readings with the category labels. Verify preferences with synthetic data; warning suppression must not hide critical escalation. Do not stress real hardware or intentionally corrupt storage. |
| Resources | After reboot, compare saved limits with the active slice. Check CPU affinity using visible positive process IDs and verified service membership. PID zero can refer to the checker itself. |
| Lifecycle | A normal GUI close records success while the server stays active. Cancelling an exit must not trigger forced recovery. |
| Recovery | Use fixtures to verify wrong process, missing mount, busy lock, wrong disk and insufficient capacity refusals. Confirm failed verification retains the guard. |
| Data | Back up a synthetic lab including hidden files. Restore a separate copy and verify hashes and device state. Test each removal mode from a fresh snapshot against the [retention table](../REMOVE.md). |

This is a plan for contributors. See [published testing limits](../README.md#testing-and-limitations) for the evidence available with this candidate.
