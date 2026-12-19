# Changelog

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
