#!/bin/bash
# Run as the desktop user from an unpacked, reviewed release.
set -euo pipefail
umask 077
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
cd -- "$(dirname -- "$0")"
STEP='Verify release and arguments'
PHASE=preflight
stage() { STEP=$1; printf '\n[RUNNING] %s\n' "$STEP"; }
pass() { printf '[PASS] %s\n' "$STEP"; }
stop_guidance() {
    if [[ $PHASE == apply ]]; then
        printf '[STOP] Installation incomplete. Preserve the disk; see INSTALL.md before retrying.\n' >&2
    else
        printf '[STOP] Preflight failed or cancelled. No installation changes made.\n' >&2
    fi
}
fail() { printf '[FAIL] %s: %s\n' "$STEP" "$*" >&2; stop_guidance; exit 1; }
on_error() {
    local status=$?
    trap - ERR
    printf '[FAIL] %s (exit %s)\n' "$STEP" "$status" >&2
    stop_guidance
    exit "$status"
}
trap on_error ERR
stage "$STEP"
[[ $# == 1 && ( $1 == --dry-run || $1 == --install ) ]] || fail 'Usage: ./install.sh --dry-run | --install'
sha256sum --quiet -c SHA256SUMS || fail 'Release files changed'
pass
cat DISCLAIMER.md
echo 'Native Lab Manager plan: fresh 15 GiB private storage, GNS3 3.0.6 and dashboard v9.29.6. No existing installation will be replaced.'
stage 'Check for conflicting installation paths'
for target in /gns3 /var/lib/gns3-storage /var/lib/gns3-manager /etc/systemd/system/gns3.mount /usr/local/libexec/gns3-{storage-browser,dashboard-recovery-authorize} /usr/share/polkit-1/actions/org.gns3native.{storage,dashboard.recovery}.policy "$HOME"/.config/systemd/user/gns3{.slice,-*.service*,.slice.d} "$HOME"/.config/systemd/user.control/gns3.slice.d "$HOME"/.local/share/applications/gns3-management.desktop; do
    [[ ! -e "$target" && ! -L "$target" ]] || fail "Existing path $target"
done
pass
stage 'Check desktop account, Ubuntu version, mount table, KVM and CPU availability'
[[ $EUID != 0 ]] || fail 'Run as the desktop account'
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 ]] || fail 'Requires Ubuntu 24.04'
[[ -z $(findmnt --fstab -n -M /gns3) ]] || fail 'Existing fstab entry'
[[ -x /usr/bin/ubridge && -x /usr/bin/vpcs ]] || fail "Install ubridge and VPCS in /usr/bin"
[[ -w /dev/kvm && -r /dev/kvm && -e /sys/fs/cgroup/cgroup.controllers ]] || fail 'Check KVM and cgroup v2'
(( $(nproc) >= 4 )) || fail 'Requires four available logical CPUs'
pass
stage 'Check required host commands'
for cmd in python3 sudo pkexec systemctl qemu-system-x86_64 qemu-img vpcs ubridge mcopy mformat getcap xdg-open taskset ss sensors flock fallocate mkfs.ext4 e2fsck resize2fs dumpe2fs blkid losetup; do
    command -v "$cmd" >/dev/null || fail "Missing $cmd"
    printf '[PASS] Found %s\n' "$cmd"
done
pass
stage 'Check uBridge ownership and network capabilities'
[[ -f /usr/bin/ubridge && ! -L /usr/bin/ubridge && $(stat -c %u /usr/bin/ubridge) == 0 && ! -w /usr/bin/ubridge ]] || fail 'Expected trusted root-owned uBridge executable; see INSTALL.md'
caps=$(getcap /usr/bin/ubridge) || fail 'Unable to verify uBridge capabilities'
case "$caps" in
    '/usr/bin/ubridge cap_net_admin,cap_net_raw=ep'|'/usr/bin/ubridge cap_net_admin,cap_net_raw=eip') ;;
    *) fail 'uBridge needs permitted/effective network capabilities; see INSTALL.md' ;;
esac
pass
stage 'Check Python environment support, user systemd and port availability'
python3 -IB -c 'import venv,ensurepip'
systemctl --user show -p Version >/dev/null
[[ -z $(ss -H -lnt 'sport = :3080 or sport = :8765') ]] || fail 'Port 3080 or 8765 already in use'
pass
stage 'Check ext4 backing host and space for dedicated storage'
[[ $(findmnt -n -T /var/lib -o FSTYPE) == ext4 ]] || fail 'Requires an ext4 filesystem under /var/lib for physical allocation'
(( $(df -B1 --output=avail /var/lib | tail -1) >= 26*1024**3 )) || fail 'Need 26 GiB free under /var/lib'
pass
if [[ $1 == --dry-run ]]; then echo '[PASS] Preflight passed. No changes.'; echo '[SKIP] Storage creation, installation and service startup (dry run).'; exit 0; fi
stage 'Review installation plan and confirm'
read -r -p 'Read INSTALL.md and DISCLAIMER.md. Type INSTALL to accept and proceed: ' answer
[[ $answer == INSTALL ]] || fail 'Cancelled'
pass
PHASE=apply
stage 'Administrator storage preparation and policy installation'
sudo /bin/bash ./prepare-storage.sh
pass
stage 'Verify mounted storage and acquire shared operation lock'
mountpoint -q /gns3
[[ -O /gns3 && ! -L /gns3 && ! -e /var/lib/gns3-manager/storage-expansion.pending ]] || fail 'Unexpected mount or guard'
exec 9<>/var/lib/gns3-manager/operation.lock
flock -n 9 || fail 'Operation in progress'
pass
stage 'Create managed directory layout'
mkdir /gns3/{scripts,projects,images,configs,appliances,symbols,resources,config,home,data,cache,logs,backup}
pass
stage 'Install manager runtime scripts'
while IFS= read -r script; do
    install -m 700 "runtime/$script" "/gns3/scripts/$script"
    printf '[PASS] Installed %s\n' "$script"
done < runtime.list
pass
stage 'Install initial server settings and CPU affinity'
install -m 600 gns3_server.conf /gns3/config/
python3 -IB -c 'import os; print(",".join(map(str,sorted(os.sched_getaffinity(0)))))' > /gns3/config/cpu-affinity.conf
pass
stage 'Create private Python environment'
python3 -m venv /gns3/venv
pass
stage 'Download and install pinned GNS3 and PyQt6 packages'
/gns3/venv/bin/python -Im pip install --no-cache-dir gns3-server==3.0.6 gns3-gui==3.0.6 PyQt6==6.12.1
pass
stage 'Verify Python dependency consistency and imports'
/gns3/venv/bin/python -Im pip check
/gns3/venv/bin/python -IB -c 'import gns3,gns3server,bcrypt; from PyQt6 import QtWidgets'
pass
stage 'Record private Python environment inventory'
(cd /gns3/venv && find . -mindepth 1 -printf '%P\n') > /gns3/.manager-venv-files
pass
stage 'Configure manager dashboard password'
flock -u 9
/gns3/scripts/gns3-health-web.py --set-password
flock -n 9 || fail 'Operation in progress'
pass
stage 'Install user systemd units'
units="$HOME/.config/systemd/user"
mkdir -p "$units" "$HOME/.local/share/applications"
for unit in units/gns3{.slice,-server.service,-gui.service,-dashboard.service}; do
    install -m 600 "$unit" "$units/"
    printf '[PASS] Installed %s\n' "$(basename "$unit")"
done
pass
stage 'Install desktop shortcut'
install -m 600 gns3-management.desktop "$HOME/.local/share/applications/"
pass
stage 'Reload user systemd and enable/start dashboard only'
systemctl --user daemon-reload
systemctl --user enable --now gns3-dashboard.service
pass
stage 'Verify dashboard HTTP response and version'
python3 -IB - <<'PY'
import http.client,time
for _ in range(25):
    try:
        c=http.client.HTTPConnection('127.0.0.1',8765,timeout=2)
        c.request('GET','/')
        response=c.getresponse()
        if response.status==200 and b'v9.29.6' in response.read():
            break
    except OSError:
        pass
    time.sleep(.3)
else:
    raise SystemExit('Dashboard check failed')
PY
pass
echo '[PASS] Installation completed. Server and GUI remain on demand.'
echo 'Native Lab Manager dashboard ready at http://127.0.0.1:8765/. Complete native administrator setup in INSTALL.md.'
