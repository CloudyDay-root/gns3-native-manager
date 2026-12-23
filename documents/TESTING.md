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
    if path.suffix.lower() in (".pdf", ".png"):
        continue  # Binary documentation is covered by the checksum manifest.
    text = path.read_text()
    first = text.splitlines()[0]
    if path.suffix == '.py' or (first.startswith('#!') and 'python' in first):
        compile(text, str(path), 'exec')
    elif first.startswith('#!') and first.endswith(('bash', '/sh')):
        subprocess.run(['bash' if first.endswith('bash') else 'sh', '-n', str(path)], check=True)
    elif path.suffix in ('.policy', '.svg'):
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

The isolated tests exercise the actual password prompt function (mocked input), length boundaries, mismatch retry, no-echo fallback refusal, shell stage and failure handling, invalid arguments and checksum refusal. They call the desktop removal phase only on disposable synthetic files with mocked identity and service checks; they verify previews are read-only, selected settings retention and unknown-file refusal for all modes, and exact tagged mount-entry checks. The desktop fixture also checks that purge/complete remove an empty manager override directory and preserve unrelated files, nested directories, parent directories and symlinks; uninstall keeps its resource overrides. No administrator removal, real service call, disk operation or package installation is performed. Test fixture passes do not certify production readiness.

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
| Storage | On a clean disposable host, verify full physical coverage immediately after installation, then resize 15→16→15 GiB with appliances and services stopped. Check after each remount, after idle time and after reboot; verify no recovery guard and the expected capacity. Check a scheduled-trim dry run excludes /gns3. Do not deliberately corrupt the managed disk. |
| Recovery | Use fixtures to verify wrong process, missing mount, busy lock, wrong disk and insufficient capacity refusals. Confirm failed verification retains the guard. |
| Cleanup | Apply complete removal on a disposable unchanged RC.7 or v1.0.0 installation, verify the managed override directory is absent when empty, and confirm the next clean-install preview no longer refuses it. Check unrelated files and symlinks in fixtures; nonempty paths must be preserved. |
| Data | Back up a synthetic lab including hidden files. Restore a separate copy and verify hashes and device state. Test each removal mode from a fresh snapshot against the [retention table](../REMOVE.md); verify terminal previews distinguish proposed actions from completed checks and privileged checks appear only during apply. |

This is a reusable plan for contributors. See [published testing limits](../README.md#testing-and-limitations) for the evidence available with this version.

## v1.0.0 release acceptance — 20 December 2026

Operator-reported development-host evidence (Ubuntu Desktop 24.04, native GNS3 3.0.6, dashboard v9.29.6):

- RC.6 native GUI/Web UI and VPCS lab, changed/default resource readback and reboot persistence/reset passed. RC.6 expansion reservation failed; RC.7 fixes that defect.
- RC.7 clean install, 15→16→15 GiB resize with full physical extent verification, reboot at 15 GiB, no pending guard, scheduled TRIM exclusion in dry run and eight runtime regression checks passed.
- All four host-independent fixture suites passed. Cleanup fixtures cover empty directories, nonempty unrelated contents, symlinks, ownership and parent preservation.
- v1.0.0 corrected remover: CPU-weight override present before apply; preview read-only; actual complete removal automatically deleted the now-empty managed override directory, removed the backing disk and managed paths, and retained shared dependencies. Backing allocation before deletion was 15 GiB. No manual cleanup required.
- Subsequent fresh-install preflight and installation completed, HTTP/version verification passed, and the operator reported all final storage and browser smoke tests passed. No raw credentials or personal logs are distributed.
- Stable publication refreshes text documentation, printable guide and checksums only. Executable and test files are byte-identical to the accepted candidate.

Not independently or live-certified: actual scheduled TRIM invocation, exceptional recovery of a real failed disk operation or hung GNS3 process, live uninstall/purge apply and retention, cross-host compatibility, long-term operation, enterprise suitability, or a comprehensive security audit. No new mandatory functionality remains in this release.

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

## Documentation revision 2

The [R2 guide](native-lab-manager-1.0.0-user-guide-docs-r2.pdf) preserves the 17 stable manual pages and appends six new pages. R1 remains available for comparison. R2 does not require an installation, service restart or live lab.

1. From the repository root compare the [decision table](../README.md#why-use-native-lab-manager) with [Linux controls](ARCHITECTURE.md#how-the-controls-reach-linux) and pages 18–21 of the guide. Check the aggregate CPU example and the 6 GiB example against the slice and setter. Preserve the distinction between lab and host measurements.
2. The editable SVGs in [diagrams](diagrams/) define the R2 artwork. Edit text and shapes directly in a vector editor or text editor. Retain the title, description, viewBox and readable contrast. The matching `.mmd` files preserve the original editable Mermaid graphs. Keep their component relationships aligned when changing the design. R2 uses a hand-laid-out SVG, so rendering the graphs alone will not reproduce its typography or layout.
3. Render each SVG to a PNG at twice the intrinsic dimensions. Compare the labels, arrows and spacing in both formats and open both Markdown pages to check relative paths. No Mermaid runtime or external fonts are required to view the PNGs.
4. For a new edition, keep the stable manual intact and append an A4 supplement covering the decision, comparison, controls, operations and two figures in that order. Review exported pages at normal size and zoom. Verify selectable body text, page bounds and the preserved manual links. Do not overwrite the release PDF.

Example checks from the repository root with librsvg and Poppler tools available. Render into a temporary directory for review. Compare visually because encoders may produce different bytes.

```bash
preview=$(mktemp -d)
for name in native-architecture deployment-stacks; do
  rsvg-convert -w 2400 -h 1680 "documents/diagrams/$name.svg" -o "$preview/$name.png"
done
guide=documents/native-lab-manager-1.0.0-user-guide-docs-r2.pdf
pdfinfo "$guide"
pdfinfo -url "$guide"
pdftotext -f 18 -l 23 -layout "$guide" -
pdftoppm -f 18 -l 23 -scale-to 1200 -png "$guide" "$preview/page"
sha256sum -c --quiet SHA256SUMS
```
