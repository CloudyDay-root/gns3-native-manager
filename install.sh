#!/bin/bash
# Run as the desktop user from an unpacked, reviewed release.
set -euo pipefail
umask 077
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
cd -- "$(dirname -- "$0")"
fail() { printf 'Stopped: %s\n' "$*" >&2; exit 1; }
[[ $# == 1 && ( $1 == --dry-run || $1 == --install ) ]] || fail 'Usage: ./install.sh --dry-run | --install'
sha256sum --quiet -c SHA256SUMS || fail 'Release files changed'
cat DISCLAIMER.md
echo 'Native Lab Manager plan: fresh 15 GiB private storage, GNS3 3.0.6 and dashboard v9.29.3. No existing installation will be replaced.'
for target in /gns3 /var/lib/gns3-storage /var/lib/gns3-manager /etc/systemd/system/gns3.mount /usr/local/libexec/gns3-{storage-browser,dashboard-recovery-authorize} /usr/share/polkit-1/actions/org.gns3native.{storage,dashboard.recovery}.policy "$HOME"/.config/systemd/user/gns3{.slice,-*.service*,.slice.d} "$HOME"/.config/systemd/user.control/gns3.slice.d "$HOME"/.local/share/applications/gns3-management.desktop; do
    [[ ! -e "$target" && ! -L "$target" ]] || fail "Existing path $target"
done
[[ $EUID != 0 ]] || fail 'Run as the desktop account'
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 ]] || fail 'Requires Ubuntu 24.04'
[[ -z $(findmnt --fstab -n -M /gns3) ]] || fail 'Existing fstab entry'
[[ -x /usr/bin/ubridge && -x /usr/bin/vpcs ]] || fail "Install ubridge and VPCS in /usr/bin"
[[ -w /dev/kvm && -r /dev/kvm && -e /sys/fs/cgroup/cgroup.controllers ]] || fail 'Check KVM and cgroup v2'
(( $(nproc) >= 4 )) || fail 'Requires four available logical CPUs'
for cmd in python3 sudo pkexec systemctl qemu-system-x86_64 qemu-img vpcs ubridge mcopy mformat getcap xdg-open taskset ss sensors flock; do
    command -v "$cmd" >/dev/null || fail "Missing $cmd"
done
[[ -f /usr/bin/ubridge && ! -L /usr/bin/ubridge && $(stat -c %u /usr/bin/ubridge) == 0 && ! -w /usr/bin/ubridge ]] || fail 'Expected trusted root-owned uBridge executable; see INSTALL.md'
caps=$(getcap /usr/bin/ubridge) || fail 'Unable to verify uBridge capabilities'
case "$caps" in
    '/usr/bin/ubridge cap_net_admin,cap_net_raw=ep'|'/usr/bin/ubridge cap_net_admin,cap_net_raw=eip') ;;
    *) fail 'uBridge needs permitted/effective network capabilities; see INSTALL.md' ;;
esac
python3 -IB -c 'import venv,ensurepip'
systemctl --user show -p Version >/dev/null
[[ -z $(ss -H -lnt 'sport = :3080 or sport = :8765') ]] || fail 'Port 3080 or 8765 already in use'
(( $(df -B1 --output=avail /var/lib | tail -1) >= 26*1024**3 )) || fail 'Need 26 GiB free under /var/lib'
if [[ $1 == --dry-run ]]; then echo 'Preflight passed. No changes.'; exit 0; fi
read -r -p 'Read INSTALL.md and DISCLAIMER.md. Type INSTALL to accept and proceed: ' answer
[[ $answer == INSTALL ]] || fail 'Cancelled'
trap 'echo "Installation incomplete. Preserve the disk and inspect INSTALL.md before retrying." >&2' ERR
sudo /bin/bash ./prepare-storage.sh
mountpoint -q /gns3
[[ -O /gns3 && ! -L /gns3 && ! -e /var/lib/gns3-manager/storage-expansion.pending ]] || fail 'Unexpected mount or guard'
exec 9<>/var/lib/gns3-manager/operation.lock
flock -n 9 || fail 'Operation in progress'
mkdir /gns3/{scripts,projects,images,configs,appliances,symbols,resources,config,home,data,cache,logs,backup}
while IFS= read -r script; do
    install -m 700 "runtime/$script" "/gns3/scripts/$script"
done < runtime.list
install -m 600 gns3_server.conf /gns3/config/
python3 -IB -c 'import os; print(",".join(map(str,sorted(os.sched_getaffinity(0)))))' > /gns3/config/cpu-affinity.conf
python3 -m venv /gns3/venv
/gns3/venv/bin/python -Im pip install --no-cache-dir gns3-server==3.0.6 gns3-gui==3.0.6 PyQt6==6.12.1
/gns3/venv/bin/python -Im pip check
/gns3/venv/bin/python -IB -c 'import gns3,gns3server,bcrypt; from PyQt6 import QtWidgets'
(cd /gns3/venv && find . -mindepth 1 -printf '%P\n') > /gns3/.manager-venv-files
flock -u 9
/gns3/scripts/gns3-health-web.py --set-password
flock -n 9 || fail 'Operation in progress'
units="$HOME/.config/systemd/user"
mkdir -p "$units" "$HOME/.local/share/applications"
for unit in units/gns3{.slice,-server.service,-gui.service,-dashboard.service}; do install -m 600 "$unit" "$units/"; done
install -m 600 gns3-management.desktop "$HOME/.local/share/applications/"
systemctl --user daemon-reload
systemctl --user enable --now gns3-dashboard.service
python3 -IB - <<'PY'
import http.client,time
for _ in range(25):
    try:
        c=http.client.HTTPConnection('127.0.0.1',8765,timeout=2)
        c.request('GET','/')
        response=c.getresponse()
        if response.status==200 and b'v9.29.3' in response.read():
            break
    except OSError:
        pass
    time.sleep(.3)
else:
    raise SystemExit('Dashboard check failed')
PY
echo 'Native Lab Manager dashboard ready at http://127.0.0.1:8765/. Complete native administrator setup in INSTALL.md.'
