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

## Deployment architecture and comparison

Native Lab Manager is an independent management layer for a native GNS3 installation on Ubuntu Desktop. On a physical Linux host, this is already a bare-metal deployment: GNS3 runs without an intermediate GNS3 VM, and compatible QEMU workloads use the host's KVM acceleration. Standard GNS3 also supports native Linux and dedicated physical servers. Native Lab Manager does not introduce a hypervisor, change GNS3's simulation engine or require a GNS3 VM.

### Detailed system architecture

```mermaid
flowchart TD
  subgraph UI["Local operator interfaces"]
    M["Manager browser :8765"]
    W["Native GNS3 Web UI :3080"]
    G["GNS3 Desktop GUI"]
  end
  subgraph HOST["Ubuntu Desktop 24.04 - physical Linux host"]
    D["Manager Python service<br/>Session, request token, validation, monitoring"]
    E["Lifecycle and resource executors<br/>Shared operation lock"]
    P["Polkit authorization<br/>Privileged storage helper"]
    S["systemd user services<br/>gns3.slice / cgroup v2"]
    C["Native GNS3 Server 3.0.6<br/>Controller and compute"]
    Q["QEMU appliance processes"]
    V["VPCS processes"]
    U["uBridge / virtual links"]
    T["Dedicated ext4 at /gns3<br/>Projects, images, configs, logs"]
    K["Linux kernel<br/>KVM, scheduling, memory, networking, VFS"]
    B["Preallocated backing file<br/>Host ext4 filesystem"]
  end
  H["Physical CPU / RAM / SSD / NIC"]
  M --> D
  W --> C
  G --> C
  D --> E --> S
  D --> P --> T
  D -. "read-only observations" .-> K
  S -. "limits and lifecycle" .-> C
  S -. "managed GUI service" .-> G
  C --> Q
  C --> V
  C --> U
  C --> T
  Q -->|"KVM acceleration"| K
  V --> K
  U --> K
  T --> B --> K
  K --> H
```

Manager commands control host services, resource settings and the dedicated storage. GNS3's native interfaces communicate with the controller separately. Virtual lab packets use the native GNS3 link mechanisms, not the manager dashboard. QEMU appliances still run as individual virtual machines; the absent intermediate VM is the *GNS3 server VM*, not the individual appliance VMs. VPCS and uBridge run as ordinary host processes. The 15 GiB initial allocation is a backing-file capacity, not an appliance RAM reservation. The manager dashboard is not in the appliance data path.

### Virtualization stack comparison

```mermaid
flowchart TB
  subgraph A["Native Lab Manager"]
    direction TB
    A1["QEMU virtual appliances"] --> A2["Native GNS3 Server"]
    AM["Native Lab Manager"] -. "host management" .-> A2
    A2 --> A3["Ubuntu Desktop + host KVM"] --> A4["Physical hardware"]
  end
  subgraph B["Standard native / bare-metal GNS3"]
    direction TB
    B1["QEMU virtual appliances"] --> B2["Native GNS3 Server"]
    B2 --> B3["Linux + host KVM"] --> B4["Physical hardware"]
  end
  subgraph C["GNS3 VM on hosted hypervisor"]
    direction TB
    C1["QEMU virtual appliances"] --> C2["GNS3 Server"]
    C2 --> C3["GNS3 VM - guest Linux / guest KVM"]
    C3 --> C4["VMware Workstation / VirtualBox"] --> C5["Host OS"] --> C6["Physical hardware"]
  end
  subgraph D["Bare-metal EVE-NG"]
    direction TB
    D1["QEMU virtual appliances"] --> D2["EVE-NG platform"]
    D2 --> D3["Linux + host KVM"] --> D4["Physical hardware"]
  end
```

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

**Upstream references:** [GNS3 local-server setup](https://docs.gns3.com/docs/getting-started/setup-wizard-local-server), [GNS3 on a remote server](https://docs.gns3.com/docs/getting-started/installation/remote-server), [GNS3 VM deployment options](https://docs.gns3.com/docs-3.1-en/gns3-vm/gns3-vm-usage), [EVE-NG Professional Cookbook, system requirements](https://www.eve-ng.net/wp-content/uploads/2025/12/EVE-PE-BOOK-6.4-5-2025.pdf#page=12).
