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
