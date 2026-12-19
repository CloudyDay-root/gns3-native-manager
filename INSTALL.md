# Basic installation on Ubuntu Desktop 24.04

This v1.0.0-rc.5 release candidate (dashboard v9.29.3) targets one desktop account on a clean machine. Native Lab Manager is an independent dashboard compatible with GNS3 and is intended for personal use, education, research, experimentation and network laboratories. It has not undergone enterprise-grade stabilization, long-term or scalability testing, a comprehensive security audit, or production-readiness certification. Commercial, enterprise-production and mission-critical deployments are not recommended; their suitability has not been established. This is an intended-use and readiness statement, not a restriction on the rights granted by GPL-3.0-only. Read the [testing limits](README.md#testing-and-limitations) first. Review the [disclaimer](DISCLAIMER.md), [third-party dependencies](THIRD_PARTY.md) and installer before use. Use a disposable machine with hardware virtualization for the first trial. Keep a verified external backup. Do not run this inside an existing GNS3 installation.

AI tools helped develop the installer and its instructions. Review the [AI disclosure](DISCLAIMER.md#ai-assisted-development) and verify the proposed storage paths before authorizing installation.

## Supported versions

Use the native GNS3 Server 3.0.6 and GNS3 GUI 3.0.6 pair on Ubuntu Desktop 24.04 with KVM. The installer also pins PyQt6 6.12.1. Other versions and GNS3 VM installations are outside this build’s verified scope. See [supported GNS3 version](README.md#supported-gns3-version).

## Requirements

Use a logged-in desktop account with sudo access, a private primary group, working user systemd and Polkit, cgroup v2, at least four available logical CPUs, usable /dev/kvm and sufficient RAM for the 10 GiB lab ceiling plus the desktop. Reserve 26 GiB free on the filesystem holding /var/lib. The installer allocates a 15 GiB ext4 disk and leaves at least 10 GiB free at creation. It uses the system Python 3.12 to build a private virtual environment. Network access is needed for Python packages.

### System prerequisites

Use trusted Ubuntu repositories and the upstream GNS3 PPA where required. Review any repository addition and package changes. The manager installs GNS3 Server and GUI itself into an isolated virtual environment: **do not install competing system gns3-server or gns3-gui packages** as part of these steps.

On the supported Ubuntu release, install the shared host tools:

```bash
sudo apt update
sudo apt install software-properties-common python3-venv qemu-system-x86 qemu-utils mtools lm-sensors libxcb-cursor0 libxkbcommon-x11-0 libgl1 libegl1 xdg-utils pkexec e2fsprogs util-linux iproute2 libcap2-bin
```

mtools provides `mcopy` and `mformat` for native GNS3 QEMU configuration disks. It is a prerequisite even if the first lab does not use a configuration disk.

### uBridge and VPCS

Check available packages with `apt-cache policy ubridge vpcs`. If the required packages are not available from your configured trusted sources, add the official GNS3 PPA for Ubuntu using the upstream [Linux installation instructions](https://docs.gns3.com/docs/getting-started/installation/linux), then refresh package metadata:

```bash
sudo add-apt-repository ppa:gns3/ppa
sudo apt update
```

Install the two helpers, not the system GNS3 GUI or server.

```bash
sudo apt install ubridge vpcs
```

When the package asks whether unprivileged users may use uBridge, select Yes for the supported desktop setup. These permissions allow authorized users to perform raw-network and network-administration operations; grant access only to accounts that need it. Add the installing desktop account to the required groups if not already present:

```bash
sudo usermod -aG ubridge,kvm "$(id -un)"
```

Log out of the desktop session completely and back in before checking effective group membership. Optionally install Wireshark and configure its distribution-managed group permissions if you intend to test packet capture. Docker, IOU and external controllers are not supplied or verified by this installer.

Verify using the normal desktop session:

```bash
dpkg-query -W ubridge vpcs mtools
command -v ubridge vpcs mcopy mformat
ls -l /usr/bin/ubridge
getcap /usr/bin/ubridge
id -nG
test -x /usr/bin/ubridge && test -x /usr/bin/vpcs
test -r /dev/kvm && test -w /dev/kvm
```

Expect the package-owned root-owned executable `/usr/bin/ubridge` to be runnable by the desktop account, and `getcap` to show both `cap_net_admin` and `cap_net_raw` with effective and permitted flags (the reviewed package reports `=eip`; `=ep` is also supported). If permissions or group membership are missing, reconfigure the trusted package according to its prompt and sign in again; do not make the executable world-writable or run the dashboard or GUI as root. For configuration disk information see [upstream GNS3 documentation](https://docs.gns3.com/docs/using-gns3/advanced/configuration-transfer-qemu-vms).

The preflight checks the required commands, executable ownership and uBridge capabilities. It does not grant permissions or install packages automatically.

## Install

Use an independently verified copy of the complete installer directory outside /gns3. The included checksums detect changes to the package but do not prove who supplied it. Run from that directory as the desktop user.

    sha256sum --check --quiet SHA256SUMS
    ./install.sh --dry-run

Stop on any checksum or preflight failure. After both checks pass, review the proposed changes and run

    ./install.sh --install

The installer asks for INSTALL and uses sudo only for the reviewed storage and policy script. It creates /var/lib/gns3-storage/gns3-disk.img, the /gns3 mount, a tagged /etc/fstab entry, /var/lib/gns3-manager with its shared lock, two helpers in /usr/local/libexec and two Polkit policies. No existing GNS3 installation is supported. The script installs GNS3 server and GUI 3.0.6 and PyQt6 6.12.1 into /gns3/venv, installs the manager, creates a desktop menu entry and starts the dashboard at login. Supply a unique dashboard password of 12–256 characters twice. CPU affinity includes all available CPUs. Initial limits are four CPUs, weight 50, 9 GiB memory high, 10 GiB maximum and 2 GiB swap ceiling.

## Installed files and locations

Most application files and lab data live under /gns3. Native Lab Manager is the public product name. The existing internal GNS3-related service, storage, policy, configuration, launcher and script identifiers are retained deliberately so the installation, recovery and removal procedures remain consistent. They are technical references to the managed GNS3 environment, not a claim of upstream affiliation. System integration uses the standard Linux paths listed below. The installer downloads GNS3 Server and GUI automatically. Install the listed system prerequisites first.

| Location | Contents |
|---|---|
| /gns3/scripts | Manager runtime scripts |
| /gns3/venv | Python environment containing GNS3 Server, GUI and PyQt6 |
| /gns3/config | Settings, credentials and controller database |
| /gns3/projects and /gns3/images | Personal projects, saved device state and device images |
| Other data directories under /gns3 | See the [full data inventory](README.md#where-data-lives) |
| /gns3/logs, /gns3/cache and /gns3/backup | Logs, cached files and any internal backups |
| /var/lib/gns3-storage/gns3-disk.img | The backing file mounted at /gns3 |
| /var/lib/gns3-manager | Installation receipt, operation lock, mount-table backup and recovery records |
| ~/.config/systemd/user | Manager service definitions and resource slice |
| ~/.config/systemd/user.control/gns3.slice.d | Resource overrides saved by systemd |
| ~/.local/share/applications/gns3-management.desktop | Desktop menu shortcut |
| /usr/local/libexec/gns3-storage-browser | Privileged storage helper |
| /usr/local/libexec/gns3-dashboard-recovery-authorize | Dashboard recovery authorization helper |
| /usr/share/polkit-1/actions/org.gns3native.*.policy | Manager administrator authorization policies |
| /etc/fstab | Tagged entry for mounting the managed disk |

System prerequisites such as QEMU, VPCS, uBridge and mtools use their distribution package locations. Shared packages remain installed when the manager is removed. Keep the matching release directory outside /gns3 for removal and recovery.

## Verify and secure the first session

1. Check the mount and dashboard with the commands below. Open Native Lab Manager or http://127.0.0.1:8765/ and sign in as `admin` using the dashboard password set during installation.
2. Start the server from the dashboard. Open the [native GNS3 Web UI](http://127.0.0.1:3080/). On a fresh controller with default settings, the username is `admin` and the initial password is `admin`. Change it immediately to a unique password. The desktop GUI uses the same native account. The manager dashboard uses username `admin` and the separate password you created during installation. Existing controller accounts keep their configured passwords.
3. With the server running, launch the GUI. In the first-run wizard select the existing remote controller on 127.0.0.1, HTTP port 3080, and sign in. Avoid starting a second local server.
4. Save a small VPCS project, reopen it, verify resource limits and close normally. Check the server and GUI stay on demand at the next login. After reboot, check that the disk mounts before the dashboard starts. Launch GNS3 and compare the effective values below with the saved limits. Reboot persistence has been checked on the development system only. Check the eight notification categories, last-sample timestamp, and seven-page navigation in the new installation; see [notification behavior](README.md#manager-notifications). The browser has no automated Backup & Restore page.

    findmnt -M /gns3
    systemctl --user status gns3-dashboard.service
    systemctl --user show gns3.slice -p CPUQuotaPerSecUSec -p CPUWeight -p MemoryHigh -p MemoryMax -p MemorySwapMax

## Native administrator password recovery

If you cannot sign in after the controller database has been initialized, save your work, stop all appliances, close the GUI and stop the server. As the installing desktop user, run `/gns3/scripts/reset-admin-password.py` and enter the new password at the prompts. Restart the server and sign in again. This helper targets the native `admin` account. Keep the controller database intact and never share either password.

## If installation stops

A conflict during preflight is a reason to inspect the existing machine. Do not delete directories to bypass it. After administrator setup starts, a failure can leave a partial installation. Preserve the backing file, check the mount, the tagged fstab entry, /var/lib/gns3-manager/installation.uuid and the original fstab backup in that directory. Do not overwrite fstab with a stale backup. On a disposable test host revert the clean snapshot before retrying. Never reformat or truncate an existing disk. This build has no automatic upgrade or rollback. For backup and restoration, use the [manual procedure](README.md#manual-backup) with independent storage. Never copy an old authentication or signing key into a fresh installation merely to bypass login setup.
