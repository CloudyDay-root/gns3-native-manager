#!/bin/bash
# Administrator phase. Only create brand new paths. Never format a device.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
umask 077
STEP='Storage: check administrator session'
stage() { STEP=$1; printf '\n[RUNNING] %s\n' "$STEP"; }
pass() { printf '[PASS] %s\n' "$STEP"; }
on_error() {
    local status=$?
    trap - ERR
    printf '[FAIL] %s (exit %s)\n' "$STEP" "$status" >&2
    printf '[STOP] Preserve any created storage; see INSTALL.md.\n' >&2
    exit "$status"
}
trap on_error ERR
stage "$STEP"
[[ $EUID == 0 && ${SUDO_UID:-} =~ ^[1-9][0-9]*$ && ${SUDO_GID:-} =~ ^[0-9]+$ ]]
disk=/var/lib/gns3-storage/gns3-disk.img
state=/var/lib/gns3-manager
pass
stage 'Storage: recheck mount conflicts, free space, account and policy paths'
[[ -z $(findmnt --fstab -n -M /gns3) ]]
[[ ! -e /etc/systemd/system/gns3.mount && ! -L /etc/systemd/system/gns3.mount ]]
[[ $(findmnt -n -T /var/lib -o FSTYPE) == ext4 ]]
(( $(df -B1 --output=avail /var/lib | tail -1) >= 26*1024**3 ))
[[ $(id -gn "$SUDO_UID") == "$(id -nu "$SUDO_UID")" ]]
for dest in /usr/local/libexec/gns3-{storage-browser,dashboard-recovery-authorize} /usr/share/polkit-1/actions/org.gns3native.{storage,dashboard.recovery}.policy; do
    [[ ! -e "$dest" && ! -L "$dest" ]]
done
pass
stage 'Storage: create private management state and shared lock'
mkdir -m 0710 "$state"
chgrp "$SUDO_GID" "$state"
set -C
: > "$state/operation.lock"
chgrp "$SUDO_GID" "$state/operation.lock"
chmod 0660 "$state/operation.lock"
exec 9<>"$state/operation.lock"
flock -n 9
pass
stage 'Storage: create new mount point and backing directory'
mkdir -m 0700 /gns3 /var/lib/gns3-storage
pass
stage 'Storage: preallocate new 15 GiB backing file'
fallocate -l 15G "$disk"
pass
stage 'Storage: format only the new backing file as ext4'
mkfs.ext4 -F -q -E nodiscard,lazy_itable_init=0,lazy_journal_init=0 "$disk"
pass
stage 'Storage: verify physical allocation, host reserve and filesystem UUID'
fallocate -l 15G "$disk"
# Reuse the actual verifier; this loads definitions only, not the helper entry point.
verify_storage() {
    /usr/bin/python3 -I - "$1" <<'PYVERIFY'
import runpy,sys
ns=runpy.run_path('admin/gns3-storage-browser.in')
if sys.argv[1]=='offline': ns['verify_inode_tables'](ns['D'])
ns['verify_allocation'](ns['D'],15*1024**3)
PYVERIFY
}
verify_storage offline
(( $(df -B1 --output=avail /var/lib | tail -1) >= 10*1024**3 ))
uuid=$(blkid -p -s UUID -o value "$disk")
[[ $uuid =~ ^[0-9a-f-]{36}$ ]]
pass
stage 'Storage: record installation ownership receipt'
echo "$SUDO_UID $uuid" > "$state/installation.uuid"
chgrp "$SUDO_GID" "$state/installation.uuid"
chmod 0640 "$state/installation.uuid"
pass
stage 'Storage: lock and back up mount table, append verified tagged entry'
# Serialize with other fstab writers and refuse existing definitions.
exec 8<>/etc/fstab
flock -n 8
! grep -Eq '^[[:space:]]*[^#[:space:]]+[[:space:]]+/gns3/?[[:space:]]|^/var/lib/gns3-storage/gns3-disk.img' /etc/fstab || { printf '[FAIL] %s: existing mount definition\n' "$STEP" >&2; exit 1; }
cat /etc/fstab > "$state/fstab.before"
printf '\n%s /gns3 ext4 loop,nosuid,nodev,nodiscard,nofail,X-fstrim.notrim 0 0 # gns3-native-%s\n' "$disk" "$uuid" >> /etc/fstab
flock -u 8
pass
stage 'Storage: mount and verify loop device and UUID'
systemctl daemon-reload
mount /gns3
[[ $(findmnt -n -M /gns3 -o UUID) == "$uuid" ]]
[[ $(findmnt -n -M /gns3 -o SOURCE) == "$(losetup -j "$disk" -n -O NAME)" ]]
verify_storage mounted
pass
stage 'Storage: set private mount access and ownership'
chmod 0700 /gns3
chown "$SUDO_UID:$SUDO_GID" /gns3
pass
stage 'Storage: install privileged storage and password authorization helpers'
mkdir -p -m 0755 /usr/local/libexec
sed "s/@DISK_UUID@/$uuid/" admin/gns3-storage-browser.in > /usr/local/libexec/gns3-storage-browser
cat admin/gns3-dashboard-recovery-authorize > /usr/local/libexec/gns3-dashboard-recovery-authorize
chmod 0755 /usr/local/libexec/gns3-{storage-browser,dashboard-recovery-authorize}
pass
stage 'Storage: install administrator authorization policies'
for name in org.gns3native.{storage,dashboard.recovery}.policy; do
    cat "admin/$name" > "/usr/share/polkit-1/actions/$name"
    chmod 0644 "/usr/share/polkit-1/actions/$name"
    printf '[PASS] Installed policy %s\n' "$name"
done
pass
