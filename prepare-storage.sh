#!/bin/bash
# Administrator phase. Only create brand new paths. Never format a device.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
umask 077
[[ $EUID == 0 && ${SUDO_UID:-} =~ ^[1-9][0-9]*$ && ${SUDO_GID:-} =~ ^[0-9]+$ ]]
disk=/var/lib/gns3-storage/gns3-disk.img
state=/var/lib/gns3-manager
[[ -z $(findmnt --fstab -n -M /gns3) ]]
[[ ! -e /etc/systemd/system/gns3.mount && ! -L /etc/systemd/system/gns3.mount ]]
(( $(df -B1 --output=avail /var/lib | tail -1) >= 26*1024**3 ))
[[ $(id -gn "$SUDO_UID") == "$(id -nu "$SUDO_UID")" ]] || exit 1
for dest in /usr/local/libexec/gns3-{storage-browser,dashboard-recovery-authorize} /usr/share/polkit-1/actions/org.gns3native.{storage,dashboard.recovery}.policy; do
    [[ ! -e "$dest" && ! -L "$dest" ]]
done
mkdir -m 0710 "$state"
chgrp "$SUDO_GID" "$state"
set -C
: > "$state/operation.lock"
chgrp "$SUDO_GID" "$state/operation.lock"
chmod 0660 "$state/operation.lock"
exec 9<>"$state/operation.lock"
flock -n 9
mkdir -m 0700 /gns3 /var/lib/gns3-storage
fallocate -l 15G "$disk"
mkfs.ext4 -F -q -E nodiscard "$disk"
fallocate -l 15G "$disk"
(( $(stat -c %b "$disk")*512 >= 15*1024**3 ))
(( $(df -B1 --output=avail /var/lib | tail -1) >= 10*1024**3 ))
uuid=$(blkid -p -s UUID -o value "$disk")
[[ $uuid =~ ^[0-9a-f-]{36}$ ]]
echo "$SUDO_UID $uuid" > "$state/installation.uuid"
chgrp "$SUDO_GID" "$state/installation.uuid"
chmod 0640 "$state/installation.uuid"
# Serialize with other fstab writers and refuse existing definitions.
exec 8<>/etc/fstab
flock -n 8
! grep -Eq '^[[:space:]]*[^#[:space:]]+[[:space:]]+/gns3/?[[:space:]]|^/var/lib/gns3-storage/gns3-disk.img' /etc/fstab || exit 1
cat /etc/fstab > "$state/fstab.before"
printf '\n%s /gns3 ext4 loop,nosuid,nodev,nodiscard,nofail 0 0 # gns3-native-%s\n' "$disk" "$uuid" >> /etc/fstab
flock -u 8
systemctl daemon-reload
mount /gns3
[[ $(findmnt -n -M /gns3 -o UUID) == "$uuid" ]]
[[ $(findmnt -n -M /gns3 -o SOURCE) == "$(losetup -j "$disk" -n -O NAME)" ]]
chmod 0700 /gns3
chown "$SUDO_UID:$SUDO_GID" /gns3
mkdir -p -m 0755 /usr/local/libexec
sed "s/@DISK_UUID@/$uuid/" admin/gns3-storage-browser.in > /usr/local/libexec/gns3-storage-browser
cat admin/gns3-dashboard-recovery-authorize > /usr/local/libexec/gns3-dashboard-recovery-authorize
chmod 0755 /usr/local/libexec/gns3-{storage-browser,dashboard-recovery-authorize}
for name in org.gns3native.{storage,dashboard.recovery}.policy; do
    cat "admin/$name" > "/usr/share/polkit-1/actions/$name"
    chmod 0644 "/usr/share/polkit-1/actions/$name"
done
