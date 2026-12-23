# Changelog

## Documentation revision 2 · 23 December 2026

- Explain [why to use the manager](../README.md#why-use-native-lab-manager), when standalone Linux administration may fit better and how an aggregate lab budget differs from appliance settings.
- Document Linux resource controls, resize order, monitoring and operational limits in [Architecture](ARCHITECTURE.md#how-the-controls-reach-linux). Replace embedded diagrams with local SVGs, PNG alternatives and editable sources.
- Add the [23-page R2 guide](native-lab-manager-1.0.0-user-guide-docs-r2.pdf). Keep the R1 guide and original stable assets. This revision changes documentation only.

## Documentation revision 1 · 21 December 2026

- Add detailed management and virtualization diagrams, native GNS3 / hosted GNS3 VM / bare-metal EVE-NG comparison and a PDF architecture addendum. Correctly identify native GNS3 as an existing bare-metal option; no performance claims.
- Documentation-only commit on main, not a new release. The v1.0.0 tag, original release assets, executable files, tests and deployment remain unchanged.

## v1.0.0 · 20 December 2026

- Correct empty managed resource override directory cleanup after purge and complete removal. Preserve nonempty or unexpected paths, symlinks and parent directories. Uninstall retains resource overrides. Add regression coverage.
- Preserve the installed RC.7 dashboard (v9.29.6), storage code, units and administrator helpers byte-for-byte. Document narrowly compatible removal of unchanged RC.7 installs. RC.7 operator-reported install, storage and runtime checks passed; corrected live complete removal, automatic override-directory cleanup, clean preflight, fresh installation and final operator-reported smoke checks passed. Stable publication updates documentation and checksums only; no further runtime change.

## v1.0.0-rc.7 · 20 December 2026

- Dashboard v9.29.6 identifies the storage-safety candidate. RC.6 live expansion left a 16 MiB unallocated region associated with ext4 inode tables.
- Initialize inode tables and journal eagerly at creation; force offline inode-table initialization on resize and check all expected groups. Reallocate before remount and verify complete physical extent coverage. Reject ambiguous or incomplete mappings.
- Exclude the managed ext4 mount from standard scheduled TRIM and continuous discard; require an ext4 backing host. Match the exact revised tagged entry during removal. Preserve existing authorization, journal and startup guard behavior.
- Update public installation, removal, testing and development documentation. Add allocation-specific tests. Live RC.7 acceptance is pending; no optional scope added.

## v1.0.0-rc.6 · 20 December 2026

- Added explicit terminal stages for installer preflight, storage preparation, package deployment, authentication, service setup, final readiness, all removal previews and all three removal modes. Output identifies the failed stage and skipped actions; no credential values are reported.
- Dashboard v9.29.5 extends named progress to lifecycle and separate GUI recovery, RAM/CPU/swap/weight/affinity and reset rollback, storage resizing and allocation-only recovery, and dashboard/native password recovery. Both interactive password prompts retry invalid length or mismatched confirmation and stop on unsafe input. Existing password limits, hashing, locks, confirmation, authorization and backing-disk guards remain unchanged. Added read-only systemd/kernel observations; unavailable or differing observations are not reported as verified. Preserved machine-readable outputs and exact persistent recovery journal records.
- Added host-independent installation/removal and management-progress fixtures (including simulated resource reset rollback, GUI shutdown/recovery, resize/recovery and guard retention), updated public documentation and printable user guide. The RC.5 trial was interrupted at password validation; RC.6 live clean-install/removal acceptance is still pending.

## v1.0.0-rc.5 · 20 December 2026

- Renamed the independent project to Native Lab Manager; updated dashboard, login, notifications, desktop shortcut, administrator prompts, release artifacts and public documentation. Retained the internal integration identifiers and upstream product names. The rebuilt candidate uses dashboard v9.29.3; the prior v9.29.2 draft was not published as rc.5.
- Added clear trademark attribution and corrected the dashboard login instructions to specify username `admin`.
- Includes eight Native Lab Manager alert categories, explicit thresholds, warning-only persistent ignore, separate immediate dismissal and timed snooze controls, critical escalation and preference reset.
- Removed the unfinished Backup & Restore page. Manual backup and restoration instructions remain; automated backup/migration is optional roadmap work.
- Clarified Diagnostics refresh behavior and historical native GNS3 log excerpts. Existing collector, authentication, lifecycle, resource and storage operation logic is preserved.
- Added mtools and capability-tool preflight checks, root-owned uBridge permission verification, upstream prerequisite instructions and the correct dashboard readiness version.
- Updated usage, installation, removal, security, development and testing documentation; clarified personal/educational/lab intended use without restricting GPL rights.
- Included a synthetic, host-independent notification fixture and seven-page navigation regression check. Clean-host installation and removal verification remain pending.

## v1.0.0-rc.4

- Documented application and Linux integration paths, automatic GNS3 installation, and personal-data retention across removal modes.
- Documentation only. Runtime and installer behavior are unchanged.

## v1.0.0-rc.3

- Refined contributor setup and manifest regeneration instructions. No application behavior changes.

## v1.0.0-rc.2

- Added a public [developer handover](AI_INDEPENDENT_HANDOVER.md), setup and contribution guides, architecture notes, test plan, security guidance and development roadmap.
- Updated README navigation and package checksums. Runtime behavior, installer logic and dashboard version remain unchanged.

## v1.0.0-rc.1

- Prepared the initial release candidate for native GNS3 Server and GUI 3.0.6 on Ubuntu Desktop 24.04.
- Included dashboard v9.28, monitoring, resource and storage controls, installation and removal tools, manual backup guidance, licensing and AI disclosure.
- Documented [testing limitations](../README.md#testing-and-limitations). These candidates have not completed an end-to-end clean-host installation and removal trial.
