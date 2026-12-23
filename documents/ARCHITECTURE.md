# Architecture

Native Lab Manager release v1.0.0 uses dashboard v9.29.6. The public name is independent; the existing internal paths, service names, browser preference keys and authorization identifiers are intentionally unchanged to avoid changing the safety and removal contract. The manager runs on one Ubuntu desktop account. The browser talks to the manager on loopback port 8765. The GNS3 GUI and native Web UI use the controller on loopback port 3080. These interfaces have separate authentication.

| Area | Source | Responsibility |
|---|---|---|
| Dashboard | [gns3-health-web.py](../runtime/gns3-health-web.py) | Python request handlers, sessions, embedded HTML, CSS, charts and browser actions |
| Monitoring | [gns3-health.sh](../runtime/gns3-health.sh) and [gns3-limits.sh](../runtime/gns3-limits.sh) | Host and workload measurements |
| Service lifecycle | [dispatcher](../runtime/lifecycle-dispatcher.sh) and [executor](../runtime/lifecycle-executor-internal.py) | Terminal requests, service state checks, normal GUI close and guarded recovery |
| Resources | [resource executor](../runtime/resource-executor-internal.sh) and [slice](../units/gns3.slice) | Quota, priority, affinity, memory and swap |
| Storage | [setup](../prepare-storage.sh) and [helper template](../admin/gns3-storage-browser.in) | Create the managed disk, bind the helper to its UUID and verify storage operations |
| Activity and logs | [activity logger](../runtime/activity-logger.py) and [server wrapper](../runtime/secure-gns3-server.py) | Management events and native server log redaction |
| Installation | [installer](../install.sh) and [removal logic](../remove.py) | Install listed files and check ownership and receipt before removal |

[Illustrated user guide, R2](native-lab-manager-1.0.0-user-guide-docs-r2.pdf) · [Diagram editing and checks](TESTING.md#documentation-revision-2)

## Dashboard and observations

The seven pages are Overview, Management, Resources, Storage, Activity logs, Diagnostics and Settings. There is no automated Backup & Restore page. The dashboard periodically calls the authenticated read-only sampling endpoint and renders resource/temperature graphs, management state, configuration verification and diagnostics. Logs are bounded excerpts from the native server log and are not a manager incident history. Activity records are separate.

The browser derives the eight [notification categories](../README.md#manager-notifications) from sampled data and current-session management results. A dismiss is in memory; warning mutes and timed snoozes use browser-local storage per origin. Escalation is reevaluated on each successful sample. Optional browser notifications are session-dependent. No separate monitoring service, background alert daemon or upstream GNS3 event ingestion is added. Alerts do not grant privileges or control resources.

## Follow a request

A dashboard settings request passes origin, session, request token and value checks. The dashboard takes the shared operation lock and passes its file descriptor to the lifecycle or resource executor. Terminal lifecycle requests use the dispatcher. Executors verify the lock before making changes. A successful request should agree with the observed service state and activity log.

The server and GUI run as separate user services in the managed slice. The dashboard has its own service. Keep a graceful GUI exit distinct from emergency recovery. A timeout alone cannot establish which process is safe to stop.

Storage changes cross a separate administrator authorization boundary. The privileged helper checks the caller, mounted filesystem, backing disk, available space and stopped workloads. The backing host is ext4. Fresh mkfs disables lazy inode and journal initialization, resize requests offline inode initialization and checks every group descriptor, and FIEMAP verifies complete allocation before success. The managed mount excludes scheduled TRIM and continuous discard. A pending recovery marker prevents normal startup. Preserve the marker when verification fails. Never use an automatic retry to bypass a failed safety check.

The [installation guide](../INSTALL.md) describes system locations. The [data inventory](../README.md#where-data-lives) explains which paths can contain personal work. Keep all installed data outside the source tree.

Human-facing operation progress uses named stages and truthful status markers. Helper stdout/stderr is captured for browser responses (not streamed). New observations do not authorize operations or substitute for live kernel enforcement. Keep snapshot JSON, internal paths and recovery journal records unchanged; the storage recovery predicate depends on exact journal text. See [terminal operation feedback](../README.md#terminal-operation-feedback).

The stable release preserves the accepted RC.7 installed architecture; the v1.0.0 removal correction is restricted to safe empty-directory cleanup.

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

**Check fit before installing.** Allow at least four available logical CPUs, enough RAM for the initial 10 GiB ceiling plus the desktop, and 26 GiB free on the filesystem holding `/var/lib`. Lowering a limit later does not waive the prerequisites. See the [installation requirements](../INSTALL.md#requirements).

### When to keep a standalone installation

An existing, well-tuned Linux installation may already have suitable service units, storage and monitoring. This installer expects a clean system. It introduces a dashboard account, user services, a privileged storage workflow and an up-front disk commitment. A tight cap can lengthen boot or disrupt timing-sensitive labs. Slow storage, limited RAM and unsupported sensors still matter. Use fewer or smaller appliances if the lab cannot fit. No comparative performance gain has been measured.

## How the controls reach Linux

The GUI and server units specify `Slice=gns3.slice`. Children normally inherit membership. Check the observed group when diagnosing a process launched elsewhere. The dashboard runs in its own unit. A parent cgroup or the machine itself can impose a lower effective ceiling. The manager cannot enforce these settings on a remote compute host.

| Control | Implementation and initial configuration | What to verify |
|---|---|---|
| Aggregate CPU | [Slice defaults](../units/gns3.slice) set `CPUQuota=400%`. The [resource setter](../runtime/set-resource-internal.sh) converts whole CPU units to percent. | In `cpu.max`, divide quota by period for the time budget. Compare throttling with actual load. |
| Placement | The [GUI](../runtime/run-gui.sh) and [server](../runtime/run-server.sh) launchers use `taskset`. Initially all available CPUs are eligible. | Compare configured affinity with the process mask after a managed restart. |
| Contention | The [executor](../runtime/resource-executor-internal.sh) sets `CPUWeight` from 1 to 10000. Initial weight is 50. | Inspect `cpu.weight` alongside quota and the competing sibling groups. |
| Resident workload pressure | Initial `MemoryHigh=9G` and `MemoryMax=10G`. Accounting includes charged memory such as file cache. | Check `memory.current`, `memory.high`, `memory.max` and `memory.events` for pressure or kills. |
| Swap | Initial `MemorySwapMax=2G`. Host swap provisioning is separate. | Compare `memory.swap.current` with `memory.swap.max` and host swap availability. |

Read the [Linux cgroup v2 reference](https://docs.kernel.org/admin-guide/cgroup-v2.html) for controller semantics. The [limits report](../runtime/gns3-limits.sh) shows selected properties and kernel values. A saved setting, a successful command and a verified live value are different observations.

### Expansion and reduction

For either direction, back up to independent storage and verify the backup. Stop appliances, GUI and server. Review the target size and administrator request. The [storage helper](../admin/gns3-storage-browser.in) checks identity, usage and free space before going offline. Growth extends the backing allocation before enlarging ext4. Reduction checks the offline minimum, shrinks ext4 and verifies its geometry before shortening the backing file. Usable space is less than the allocation because of filesystem overhead.

After remount, verify the expected capacity and allocation. If a recovery marker remains, preserve the disk and follow the [recovery guidance](../README.md#recovery-and-troubleshooting). Copying a live backing file, manually trimming the mount or bypassing the guard can compromise recovery. The dedicated filesystem shares the host disk's failure risk.

## Deployment architecture and comparison

Native Lab Manager is an independent management layer for a native GNS3 installation on Ubuntu Desktop. On a physical Linux host, this is already a bare-metal deployment: GNS3 runs without an intermediate GNS3 VM, and compatible QEMU workloads use the host's KVM acceleration. Standard GNS3 also supports native Linux and dedicated physical servers. Native Lab Manager does not introduce a hypervisor, change GNS3's simulation engine or require a GNS3 VM.

### Detailed system architecture

![Local dashboard, Linux services, native GNS3 and managed storage](diagrams/native-architecture.svg)

[PNG fallback](diagrams/native-architecture.png) · [Editable source](diagrams/native-architecture.mmd)

Manager commands control host services, resource settings and the dedicated storage. GNS3's native interfaces communicate with the controller separately. Virtual lab packets use the native GNS3 link mechanisms, not the manager dashboard. QEMU appliances still run as individual virtual machines; the absent intermediate VM is the *GNS3 server VM*, not the individual appliance VMs. VPCS and uBridge run as ordinary host processes. The 15 GiB initial allocation is a backing-file capacity, not an appliance RAM reservation. The manager dashboard is not in the appliance data path.

### Virtualization stack comparison

![Four deployment stacks showing where a server VM and KVM sit](diagrams/deployment-stacks.svg)

[PNG fallback](diagrams/deployment-stacks.png) · [Editable source](diagrams/deployment-stacks.mmd)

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
