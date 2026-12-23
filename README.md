# Native Lab Manager

An independent, open-source management dashboard for native GNS3 installations on Ubuntu Linux. Run GNS3 directly on Ubuntu Desktop. The local dashboard starts and stops the GNS3 server and desktop GUI, shows resource use and temperatures, and manages CPU, memory, swap and a dedicated storage disk.

**v1.0.0 · 20 December 2026**

Native Lab Manager is an independent community project, not affiliated with, endorsed by or sponsored by SolarWinds or GNS3. GNS3 is a registered trademark of SolarWinds; its name identifies the compatible upstream software only. Other third-party marks belong to their respective owners.

This build is for evaluation on a clean test system. Native Lab Manager is intended for personal use, education, research, experimentation and network laboratories. It has not undergone enterprise-grade stabilization, long-term or scalability testing, a comprehensive security audit, or production-readiness certification. Commercial, enterprise-production and mission-critical deployments are not recommended; their suitability has not been established. This is an intended-use and readiness statement, not a restriction on the rights granted by GPL-3.0-only. Installation allocates a 15 GiB disk and changes the system mount configuration. Complete removal deletes that disk and everything on it.

[Why use the manager?](#why-use-native-lab-manager) · [R2 user guide](documents/native-lab-manager-1.0.0-user-guide-docs-r2.pdf) · [Installation](INSTALL.md) · [First login](#first-login) · [Notifications](#manager-notifications) · [Manual backup](#manual-backup) · [Removal](REMOVE.md) · [Testing and limitations](#testing-and-limitations) · [License](LICENSE)

**Want to develop the manager?** Start with the [developer handover](documents/AI_INDEPENDENT_HANDOVER.md) or read [how to contribute](documents/CONTRIBUTING.md).

**AI-assisted development.** AI tools helped build this software and write its documentation. Review the [AI disclosure and precautions](DISCLAIMER.md#ai-assisted-development) before running any commands.

**Use at your own risk.** You are responsible for your system and backups. Read the warranty and liability limits before proceeding.

Start with [installation](INSTALL.md) and the [disclaimer](DISCLAIMER.md). Installation, removal and manager maintenance operations report named stages, explicit checks, skipped work and failures. Initial dashboard password setup allows retry for invalid length or mismatched confirmation. Keep the complete verified package outside /gns3 for removal. Read the [testing limits](#testing-and-limitations) before choosing a machine.

## Why use Native Lab Manager?

A desktop running a lab may also be running your browser, terminal and course material. When several appliances boot together, the practical question is **how much of the computer can the whole lab use?** Native Lab Manager gives you one place to set that budget, see whether it took effect and stop the managed services before maintenance.

GNS3 already runs directly on Linux, builds topologies and launches appliances. Keep using its GUI or Web UI to configure nodes, connect links and operate projects. Linux provides scheduling, memory accounting, swap and filesystems. The manager connects these tools through a local dashboard, a shared service group and checked maintenance procedures. The native execution path and available physical capacity stay the same.

### Standalone native GNS3 or a managed installation?

Both columns assume a physical Linux host. The left column includes work an administrator can do with ordinary Linux tools. The right describes this project's supported Ubuntu deployment.

| Task | Standalone native GNS3 | GNS3 with Native Lab Manager |
|---|---|---|
| Build and run a topology | Choose templates, configure appliance RAM and vCPUs where supported, and start nodes in GNS3. | Same GNS3 workflow. Host limits apply across processes in the managed group. |
| Limit total CPU time | An administrator can group workloads and set a Linux CPU quota. Per-node vCPU counts alone do not cap the group. | Set one aggregate quota for `gns3.slice` and compare it with observed limits. |
| Choose logical CPUs | Apply affinity using Linux tools or service configuration. | Save an allowed CPU list for managed launches. Stop the workloads before changing it. |
| Share CPU under contention | Configure scheduler weights on sibling cgroups. | Change the slice's relative CPU weight from Resources. |
| Manage RAM pressure | Size appliances and configure host memory controls separately. | Set a hard maximum. The manager also derives a lower pressure threshold. |
| Limit swap | Manage host swap and any per-group limits in Linux. | Set a separate ceiling on the group's swap consumption. |
| Store and resize labs | Choose data paths and administer filesystem space, backups and resizing. | Start with a preallocated 15 GiB backing file. Preview expansion or reduction and run an authorized offline resize. |
| Investigate load | Combine GNS3 status and logs with host tools for CPU, memory, sensors and disk use. | Compare host and managed measurements with service state, configuration checks and recent log excerpts. |
| Notice trouble | Use native messages and any host monitoring you configure. | Eight manager alert categories cover resources, temperature, storage and operations while the dashboard samples data. |
| Start, stop and recover | Use the native interface and your own server launch or service setup. | Separate server and GUI user services, a shared operation lock, graceful close and distinct guarded recovery actions. |

### Set a budget on a small computer

- **CPU time.** A quota of 2 means `CPUQuota=200%`. Over a scheduling period the group can consume about two logical CPUs' worth of time in total. Four busy threads can exhaust that budget early and wait. A quota neither reserves cores nor promises a particular throughput.
- **CPU placement.** Affinity selects where a process may run. An allowed list of `0,1` permits those two logical CPUs when available. Other applications can still use them. The launchers apply the saved list on start. Check the running processes after restarting.
- **CPU weight.** Under contention a weight of 50 gets roughly half the proportional share of a competing sibling at 100, assuming equally runnable work on the same CPUs and no tighter limits. Spare time can still be used up to the quota. Weight 50 does not mean a 50% cap.
- **RAM.** The manager calculates `MemoryHigh` at 90% of the requested `MemoryMax`, rounded down to whole MiB. Above the high threshold Linux increases reclaim pressure and may throttle work. At the hard ceiling, failed reclaim can trigger an out-of-memory kill in the group. Save work and stop appliances before reducing limits.
- **Swap.** `MemorySwapMax` bounds swap charged to the group. Zero prevents additional swap use. A higher ceiling creates no swap space and slow disk access can stall appliances. Check actual host availability first.

**Example.** On a four-logical-CPU desktop with 16 GiB RAM, suppose other applications need about 8 GiB while you study. After installation, try a small lab with a two-CPU quota and a 6 GiB maximum (5,529 MiB high). Start one appliance at a time. Check host pressure, throttling and node behavior before adding another. The arithmetic leaves about 2 GiB of margin if those estimates hold. Linux does not reserve that margin.

**Check fit before installing.** Allow at least four available logical CPUs, enough RAM for the initial 10 GiB ceiling plus the desktop, and 26 GiB free on the filesystem holding `/var/lib`. Lowering a limit later does not waive the prerequisites. See the [installation requirements](INSTALL.md#requirements).

### When to keep a standalone installation

An existing, well-tuned Linux installation may already have suitable service units, storage and monitoring. This installer expects a clean system. It introduces a dashboard account, user services, a privileged storage workflow and an up-front disk commitment. A tight cap can lengthen boot or disrupt timing-sensitive labs. Slow storage, limited RAM and unsupported sensors still matter. Use fewer or smaller appliances if the lab cannot fit. No comparative performance gain has been measured.

## Deployment architecture and comparison

Native Lab Manager is an independent management layer for a native GNS3 installation on Ubuntu Desktop. On a physical Linux host, this is already a bare-metal deployment: GNS3 runs without an intermediate GNS3 VM, and compatible QEMU workloads use the host's KVM acceleration. Standard GNS3 also supports native Linux and dedicated physical servers. Native Lab Manager does not introduce a hypervisor, change GNS3's simulation engine or require a GNS3 VM.

### Detailed system architecture

![Local dashboard, Linux services, native GNS3 and managed storage](documents/diagrams/native-architecture.svg)

[PNG fallback](documents/diagrams/native-architecture.png) · [Editable source](documents/diagrams/native-architecture.mmd)

Manager commands control host services, resource settings and the dedicated storage. GNS3's native interfaces communicate with the controller separately. Virtual lab packets use the native GNS3 link mechanisms, not the manager dashboard. QEMU appliances still run as individual virtual machines; the absent intermediate VM is the *GNS3 server VM*, not the individual appliance VMs. VPCS and uBridge run as ordinary host processes. The 15 GiB initial allocation is a backing-file capacity, not an appliance RAM reservation. The manager dashboard is not in the appliance data path.

### Virtualization stack comparison

![Four deployment stacks showing where a server VM and KVM sit](documents/diagrams/deployment-stacks.svg)

[PNG fallback](documents/diagrams/deployment-stacks.png) · [Editable source](documents/diagrams/deployment-stacks.mmd)

The following compares representative deployment models, not every available installation or configuration. The hosted-hypervisor column specifically means a **GNS3 server inside a GNS3 VM** on VMware Workstation or VirtualBox. A GNS3 GUI on the host can still talk to that server. If using KVM inside the guest, hardware-assisted nested virtualization must be exposed and supported by the host stack; other appliance types can have different requirements.

| Property | Native Lab Manager | Standard native GNS3 | GNS3 VM on hosted hypervisor | Bare-metal EVE-NG |
|---|---|---|---|---|
| Intermediate lab server VM | None | None | Present | None |
| KVM for QEMU appliances | Host KVM | Host KVM | Guest KVM if supported | Host KVM |
| Nested virtualization for KVM appliances | Not required on a physical host | Not required on a physical host | Required for guest KVM | Not required on a physical host |
| General-purpose Ubuntu desktop | Target deployment | Possible | Host-dependent | Not the typical dedicated server deployment |
| Infrastructure management | Manager dashboard, systemd/cgroups and privileged helper | GNS3 plus host administration | GNS3 plus VM and host administration | EVE-NG plus host administration |
| Resource controls | Managed host quotas, affinity, weight, memory and swap | Host-level administration | VM allocations and optional guest controls | Platform / host administration |
| Storage | Dedicated preallocated ext4 backing file with guarded resizing | Host-managed storage | Guest filesystem on virtual disks | Host-managed storage |
| Management activity | Manager-specific logs and diagnostics | GNS3 and host tools | GNS3, VM and host tools | EVE-NG and host tools |

The Native Lab Manager contribution is the integrated installation and removal workflow, browser-based lifecycle and resource controls, monitoring, dedicated storage and management safety checks. Avoiding an intermediate server VM avoids that deployment layer, but actual CPU, RAM, storage and network performance depend on workloads, versions, settings and hardware. No comparative benchmark has been performed. Standard native GNS3 and bare-metal EVE-NG can already use host KVM; no superiority, scalability or production-readiness claim is made. References describe supported deployment models, not verification of all platforms or appliances by this project.

**Upstream references:** [GNS3 local-server setup](https://docs.gns3.com/docs/getting-started/setup-wizard-local-server), [GNS3 on a remote server](https://docs.gns3.com/docs/getting-started/installation/remote-server), [GNS3 VM deployment options](https://docs.gns3.com/docs-3.1-en/gns3-vm/gns3-vm-usage), [EVE-NG supported systems](https://www.eve-ng.net/index.php/supported-hardware-and-software-systems/).

[R2 illustrated user guide](documents/native-lab-manager-1.0.0-user-guide-docs-r2.pdf) · [Linux controls and resizing](documents/ARCHITECTURE.md#how-the-controls-reach-linux) · [Earlier R1 guide](documents/native-lab-manager-1.0.0-user-guide-docs-r1.pdf). The original v1.0.0 release assets remain unchanged.

## Supported GNS3 version

This build targets **GNS3 Server 3.0.6 and GNS3 GUI 3.0.6** running natively on Ubuntu Desktop 24.04 with KVM. The installer pins both versions and PyQt6 6.12.1. The manager dashboard has its own version, v9.29.6. Other GNS3 versions, mixed versions, external controllers and GNS3 VM deployments have not been verified.

## First login

| Interface | How to sign in |
|---|---|
| [Manager dashboard](http://127.0.0.1:8765/) | Sign in with username `admin` and the separate dashboard password you set during installation. There is no preset dashboard password. |
| [Native GNS3 Web UI](http://127.0.0.1:3080/) and desktop GUI | Start the server first. Both use the native controller account. Only a new controller database with unchanged defaults starts with username `admin` and password `admin`. Change that password immediately. |

Existing installations retain their configured credentials. See [first session setup](INSTALL.md#verify-and-secure-the-first-session) for password recovery.

## Everyday use

Open Native Lab Manager at http://127.0.0.1:8765/. Sign in as `admin` with the dashboard password. Start the server, then launch the GUI and sign in with the native account. Use the dashboard to manage the server and GUI, view activity and diagnostics, and check resource and storage limits. The seven dashboard pages are Overview, Management, Resources, Storage, Activity logs, Diagnostics and Settings. The overview charts count down minutes to the latest reading at zero. Point to a reading for the exact time. Pause freezes updates. Save changes in each node before closing a lab. Stop appliances, close the GUI, confirm its exit prompt and then stop the server. Cancelling the exit leaves the GUI running.

Stop workloads before lowering memory or swap. Restart managed processes after changing CPU affinity. Before resizing storage, verify an independent backup and stop appliances, GUI and server. Check the preview and administrator prompt. A pending recovery guard means the last operation needs attention. Never force a mount, truncate the disk or delete the guard to get past an error.

## Dedicated storage allocation safety

Expansion grows the backing file before ext4. Reduction checks the safe minimum and verifies the smaller filesystem before shortening the file. Both require downtime and administrator authorization. Check the resulting mount and usable space before restarting. A separate mount on the same physical drive cannot replace an independent backup.

The managed 15 GiB backing disk is reserved on an ext4 host filesystem under /var/lib. RC.7 initializes inode tables and the journal at creation, requires offline inode-table initialization during resize, and verifies that every filesystem group reports initialized inode tables before remount. The physical allocation check includes both allocated block count and complete FIEMAP logical extent coverage, including allocated unwritten extents. Missing or ambiguous mappings fail verification. A failed resize retains the startup guard.

The mount uses `nodiscard` and `X-fstrim.notrim` to prevent continuous discard and exclude the managed filesystem from the standard scheduled trim. Do not directly run fstrim on /gns3, punch holes in its backing file or alter these mount options. Normal host filesystem trim is not disabled. These safeguards do not protect against arbitrary privileged modifications or hardware failures.

## Terminal operation feedback

Routine management is browser-based; terminal commands are for installation, removal, development, diagnostics and documented emergency recovery. Native Lab Manager v9.29.6 uses consistent status markers in its human-facing installation, removal, lifecycle, resource, storage and password recovery operations. Browser requests capture the operation result; they do not stream a live terminal. Long or upstream output may be abbreviated in the browser result.

| Operation | Reported information |
|---|---|
| Install / removal | Preflight, selected action, actual stages, skipped actions and completion or refusal |
| Server and GUI | Current state, safety checks, action, state/process verification and failure guidance |
| GUI emergency recovery | Separate recovery preflight, verified process termination warning and final state |
| CPU, memory, swap and affinity | Previous and requested settings, applied command, observed settings and any available kernel limits |
| Resource reset | Current and proposed values, recovery snapshot, verified reset or rollback result |
| Dedicated storage | Caller, lock, identity, current/requested capacity, filesystem and backing steps, remount and guard verification |
| Dashboard/native password setup or recovery | Secure input, validation/retry, backup or secure save, outcome without credential values |

The markers are RUNNING, PASS, INFO, WARNING, SKIP, FAIL and STOP. A successful command is not necessarily proof of matching live values: mismatches or unavailable readbacks are reported as warnings. CPU quota is reported in the systemd readback format and live kernel values separately when available. An inactive slice may have no live readback; affinity becomes effective for newly started processes. Never treat a partial success as complete verification. Terminal output must not expose passwords, tokens or authentication hashes. Machine-readable JSON and internal snapshot path output remain unchanged; third-party tools and raw system logs keep their own formats. See [terminal progress](INSTALL.md#terminal-progress-and-password-setup) and [removal progress](REMOVE.md#terminal-progress).

## Manager notifications

Open **Alerts** in the header to view the eight monitored categories. The bell counts unsuppressed notifications; category status still displays the measured condition even if its notification is suppressed. These are generated by Native Lab Manager for the desktop operator managing this local host and GNS3 workload. They do not replace native GNS3 controller, GUI or appliance alarms.

| Category | Warning | Critical |
|---|---|---|
| CPU (GNS3 and Ubuntu total) | ≥ 85% | ≥ 95% |
| RAM (GNS3 and Ubuntu total) | ≥ 85% | ≥ 95% |
| Swap (GNS3 and Ubuntu total) | ≥ 80% | ≥ 95% |
| Dedicated GNS3 storage used | ≥ 85% | ≥ 95% or a reported missing mount |
| Ubuntu root available storage | Below 10 GiB | Below 5 GiB |
| CPU temperature (maximum supported CPU sensor) | ≥ 75 °C | ≥ 85 °C |
| Service lifecycle | Observed transition lasts 60 seconds or more | Server or GUI service reports failed |
| Management operations | Blocked, unsuccessful, uncertain or incomplete running-configuration verification | HTTP 5xx request failure or storage recovery required |

Each resource percentage uses its own measured capacity or limit. GNS3 and whole-system figures overlap; do not add them. Disabled swap and unavailable readings are not fabricated as usage. CPU throttling during a sample and increases in cgroup memory-event counters can also generate alerts. Normal intentional service stops do not trigger service failure alerts. Operation results are held in the current dashboard session; they are distinct from persistent activity records.

- **Dismiss:** stop notifications for the current occurrence until a fresh sample no longer reports it, the severity changes, or the page reloads.
- **Snooze:** temporarily suppress an alert for 15 minutes, 30 minutes, 1 hour, 4 hours or 24 hours. Critical alerts permit only 15 minutes. A fresh clearing sample or severity change ends the snooze earlier.
- **Don't notify again:** persistently suppress future warnings of that type in this browser only. It cannot permanently suppress critical alerts. Re-enable a type from its category or reset notification preferences in Settings.
- The duration selector applies **only** to Snooze. Suppression never changes the actual measurements, limits or management actions.
- Optional desktop notifications require browser permission and a live dashboard session. Closing or pausing the dashboard does not provide continuous alert delivery. Stale or unavailable samples are labeled; they are not evidence that conditions are healthy.

## Diagnostics and activity logs

Monitoring fetches a fresh snapshot when live, including the latest 12 lines of the native server log and a filtered excerpt of warnings and errors from the last 500 lines (limited to 4,000 characters). Historic entries can remain after an issue is resolved. Use **Last sample** and **Refresh now** to confirm collection. A stopped or idle server may have no new entries. GNS3-generated log messages are separate from manager health advisories, manager alerts and the persisted management activity log. Activity logs can be viewed and downloaded as JSON; treat them as private even when credential redaction is applied.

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

Automated browser-based backup, restoration and migration are optional future work. There is no Backup & Restore page in this release. Use these manual instructions to preserve projects, images, templates, configuration and supporting data; reinstall the application and dependencies rather than treating them as user data.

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

RC.6 completed a desktop clean-install trial, native GUI/Web UI and a VPCS lab, resource settings/readback, reboot persistence and default reset, as reported by the test operator. A live expansion from 15 to 16 GiB completed, but subsequent extent inspection found 16 MiB of unallocated inode-table regions. Physical reservation therefore did not pass. RC.7 addresses this defect with offline inode initialization, full extent verification and scheduled TRIM exclusion. Four isolated fixture suites cover alerts, installer/removal, manager operations and storage allocation. The storage fixture also checks genuine allocation and hole detection using disposable files on a compatible filesystem. The RC.7 test operator reported a successful clean installation, full allocation at 15 GiB and after 15→16→15 GiB resize, full extent coverage after reboot, no recovery marker, scheduled TRIM exclusion in a dry run, and all eight runtime spot checks. The RC.6 complete remover left an empty managed resource override directory, which blocked RC.7 preflight until it was removed. Version 1.0.0 retains byte-identical installed RC.7 code and fixes the removal directory cleanup; isolated tests cover empty directories, unrelated files, symlinks and ownership. On 20 December 2026 the operator verified corrected complete removal of an unchanged RC.7 installation with a real CPU-weight override, automatic removal of its empty directory, absence of managed installation paths, and reclaim of the 15 GiB backing disk. The next preflight and clean v1.0.0 installation succeeded; dashboard HTTP/version checks passed and the operator reported all final storage and browser smoke checks passed. The stable release contains the same executable code and tests as that candidate; only documentation and its checksum manifest were refreshed. Individual live uninstall/purge outcomes, exceptional recovery, actual scheduled TRIM execution and long-term operation are not certified. See the [test plan and acceptance record](documents/TESTING.md). No performance or production-readiness guarantee is made. Do not use the installer to upgrade or replace an existing GNS3 installation.

## Security and licensing

Keep both services on loopback and keep the storage private. Never upload personal configurations, tokens, device images or the controller database. The project is independent of upstream vendors. See [third-party software and device image terms](THIRD_PARTY.md).

Copyright © 2026 Native Lab Manager contributors.

The original manager code and documentation in this package are licensed under the [GNU General Public License version 3 only](LICENSE) (SPDX `GPL-3.0-only`). You may redistribute and modify them under those terms. Preserve applicable notices and provide the license with copies. Third-party materials remain under their respective licenses.

This software comes without warranty, including any implied warranty of merchantability or fitness for a particular purpose. Read the [risk and liability notice](DISCLAIMER.md) and sections 15–17 of the license.
