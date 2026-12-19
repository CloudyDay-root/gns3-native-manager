# GNS3 Native Manager

Run GNS3 directly on Ubuntu Desktop. The local dashboard starts and stops the GNS3 server and desktop GUI, shows resource use and temperatures, and manages CPU, memory, swap and a dedicated storage disk.

**v1.0.0-rc.4 · Release candidate**
This build is for evaluation on a clean test system. Installation allocates a 15 GiB disk and changes the system mount configuration. Complete removal deletes that disk and everything on it.

[Installation](INSTALL.md) · [First login](#first-login) · [Manual backup](#manual-backup) · [Removal](REMOVE.md) · [Testing and limitations](#testing-and-limitations) · [License](LICENSE)

**Want to develop the manager?** Start with the [developer handover](documents/AI_INDEPENDENT_HANDOVER.md) or read [how to contribute](documents/CONTRIBUTING.md).

**AI-assisted development.** AI tools helped build this software and write its documentation. Review the [AI disclosure and precautions](DISCLAIMER.md#ai-assisted-development) before running any commands.

**Use at your own risk.** You are responsible for your system and backups. Read the warranty and liability limits before proceeding.

Start with [installation](INSTALL.md) and the [disclaimer](DISCLAIMER.md). Keep the complete verified package outside /gns3 for removal. Read the [testing limits](#testing-and-limitations) before choosing a machine.

## Supported GNS3 version

This build targets **GNS3 Server 3.0.6 and GNS3 GUI 3.0.6** running natively on Ubuntu Desktop 24.04 with KVM. The installer pins both versions and PyQt6 6.12.1. The manager dashboard has its own version, v9.28. Other GNS3 versions, mixed versions, external controllers and GNS3 VM deployments have not been verified.

## First login

| Interface | How to sign in |
|---|---|
| [Manager dashboard](http://127.0.0.1:8765/) | Use the password you set during installation. There is no username or preset password. |
| [Native GNS3 Web UI](http://127.0.0.1:3080/) and desktop GUI | Start the server first. Both use the native controller account. Only a new controller database with unchanged defaults starts with username `admin` and password `admin`. Change that password immediately. |

Existing installations retain their configured credentials. See [first session setup](INSTALL.md#verify-and-secure-the-first-session) for password recovery.

## Everyday use

Open GNS3 Management Console at http://127.0.0.1:8765/. Sign in with the dashboard password. Start the server, then launch the GUI and sign in with the native account. Use the dashboard to manage the server and GUI, view activity and diagnostics, and check resource and storage limits. The overview charts count down minutes to the latest reading at zero. Point to a reading for the exact time. Pause freezes updates. Save changes in each node before closing a lab. Stop appliances, close the GUI, confirm its exit prompt and then stop the server. Cancelling the exit leaves the GUI running.

Stop workloads before lowering memory or swap. Restart managed processes after changing CPU affinity. Before resizing storage, verify an independent backup and stop appliances, GUI and server. Check the preview and administrator prompt. A pending recovery guard means the last operation needs attention. Never force a mount, truncate the disk or delete the guard to get past an error.

## Where data lives

| Directory | What to keep |
|---|---|
| /gns3/projects | Entire project folders including topology, node disks, startup configurations and project-files |
| /gns3/images | Device base images including IOS and QCOW2 files and their subdirectories |
| /gns3/configs | Saved configuration files |
| /gns3/appliances | Appliance definitions |
| /gns3/symbols and /gns3/resources | Custom artwork and supporting assets |
| /gns3/data and /gns3/home | Additional user files stored in the managed environment |
| /gns3/config | Sensitive server and GUI settings, resource preferences and controller database with templates and accounts |

Keep original image downloads and personal documents on independent storage. Follow appliance licenses. Include custom file paths outside these defaults separately. Files under /gns3/backup are on the managed disk and will be lost in complete removal.

## Manual backup

1. Save startup configurations inside the devices and save the project. Shut down the lab, GUI and server as above. Stop the dashboard with `systemctl --user stop gns3-dashboard.service`. Confirm all three units report inactive with `systemctl --user is-active gns3-{server,gui,dashboard}.service` and no appliances remain. Abort if anything is writing files.
2. Mount a private encrypted Linux backup drive. Use Files to confirm its path and free space. In Bash, replace the example mount path below. Use a new destination for each backup. The example copies the eight data directories listed in the script and the controller database with its sidecar files. It skips other files in `/gns3/config`, including dashboard credentials and signing keys. Review custom configuration and private files separately. Links are copied as links, so back up external targets separately. The offline controller database can contain account information. Protect the backup as strictly as the original.
3. Run this block as the desktop user. It requires GNU tools and a destination that preserves permissions. A failed command stops the block. Check for custom paths and links to external files separately.

```bash
(
    set -euo pipefail
    umask 077
    drive="/media/$USER/PRIVATE_BACKUP"
    mountpoint -q /gns3
    mountpoint -q "$drive"
    [[ $(stat -c %d "$drive") != $(stat -c %d /gns3) ]]
    exec 9</var/lib/gns3-manager/operation.lock
    flock -n 9
    guard=/var/lib/gns3-manager/storage-expansion.pending
    [[ ! -e $guard && ! -L $guard ]]
    for service in gns3-{server,gui,dashboard}.service; do
        [[ $(systemctl --user show "$service" -p ActiveState --value) == inactive ]]
    done
    dest="$drive/GNS3-$(date +%Y%m%d-%H%M%S)"
    mkdir -m 700 "$dest"
    cd /gns3
    items=(projects images configs appliances symbols resources data home)
    for folder in "${items[@]}" config; do
        [[ -d $folder && ! -L $folder ]]
    done
    if [[ -f config/gns3_controller.db ]]; then
        for part in config/gns3_controller.db{,-wal,-shm,-journal}; do
            [[ ! -L $part ]]
            if [[ -f $part ]]; then items+=("$part"); fi
        done
    fi
    find "${items[@]}" -type f -print0 | xargs -0 -r sha256sum > "$dest/SHA256SUMS"
    # Check each regular file against the original after copying.
    cp -a --parents -- "${items[@]}" "$dest/"
    find "${items[@]}" -type f -print0 | xargs -0 -r sha256sum | cmp - "$dest/SHA256SUMS"
    cd "$dest"
    if [[ -s SHA256SUMS ]]; then sha256sum --check --quiet SHA256SUMS; fi
    echo "Copied and checked regular files in $dest"
)
```

4. Record resource limits and preferences privately. Never publish configuration, logs, account data or backups. Do not copy old signing keys into a new installation. Check the destination for all project directories, hidden files and required images. Verify a separate test copy on a compatible isolated installation before removing any original. Keep at least one independent backup. Restart the dashboard with `systemctl --user start gns3-dashboard.service` when continuing normal use.

## Recovery and troubleshooting

Keep the original archive untouched. From inside the backup folder run `sha256sum --check --quiet SHA256SUMS` if the manifest is nonempty. Stop on any failure. An empty manifest means no regular files were recorded. Investigate before removal if you expected files. Check symlinks, permissions and empty directories separately. On a separate same-version test installation with services stopped, copy required image folders and whole project directories into the matching empty paths. Restore supporting files with their directory structure. Avoid overwriting existing projects. Start the dashboard, server and GUI, open the copied topology and check devices and links. Recreate preferences and missing templates. Keep the offline database for controlled recovery only. Replacing a live database may overwrite users or revive old credentials. This is a file backup, not an automated migration.

For a missing dashboard check `findmnt -M /gns3` and `systemctl --user status gns3-dashboard.service`. For login problems distinguish the dashboard password from native authentication. For missing devices verify the correct image files and permissions. If the original disk is unavailable, stop before creating files on the empty mount path. Use [removal instructions](REMOVE.md) for planned removal.

## Testing and limitations

On an existing Ubuntu installation, the operator confirmed chart readability, native GNS3 access and a saved project. Post-boot checks confirmed mount order, dashboard startup, CPU quota and weight, memory and swap limits, and process affinity. The dashboard recorded a successful GUI close. The administrator authorization helper handled both cancellation and approval.

Three recovery checks used temporary test resources on the same machine.

| Check | Evidence | Still unverified |
|---|---|---|
| GUI recovery | The recovery code stopped a temporary Qt process and rejected an identity mismatch. | A genuine GNS3 service timeout and recovery |
| Missing storage | Startup guards rejected an unmounted test directory. | Booting with the managed disk unavailable |
| Storage recovery | A temporary ext4 image passed two filesystem checks and retained its contents after allocation. | Privileged unmount, reallocation and remount of the managed disk |

Installation and removal tests used simulated system operations. A clean Ubuntu install, privileged removal, disk reclamation and full database restore have not been tested end to end. Do not use the installer to upgrade or replace an existing GNS3 installation.

## Security and licensing

Keep both services on loopback and keep the storage private. Never upload personal configurations, tokens, device images or the controller database. The project is independent of upstream vendors. See [third-party software and device image terms](THIRD_PARTY.md).

Copyright © 2026 GNS3 Native Manager contributors.

The original manager code and documentation in this package are licensed under the [GNU General Public License version 3 only](LICENSE) (SPDX `GPL-3.0-only`). You may redistribute and modify them under those terms. Preserve applicable notices and provide the license with copies. Third-party materials remain under their respective licenses.

This software comes without warranty, including any implied warranty of merchantability or fitness for a particular purpose. Read the [risk and liability notice](DISCLAIMER.md) and sections 15–17 of the license.
