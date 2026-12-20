# Development roadmap

These are optional future contributions to Native Lab Manager, not features promised by v1.0.0. The initial development-host release acceptance is complete. Broader clean-host verification, exceptional recovery, and live uninstall/purge retention tests remain opportunities for contributors. Host-independent test passes are not replacements for live acceptance. No delivery dates are promised. Start with a small proposal and define how a reviewer can verify the result.

| Area | First contribution | Evidence of success |
|---|---|---|
| Portable installation, upgrade and rollback | Specify which versions can be upgraded and how to detect an incompatible installation. | A dry run explains each change. A failed test migration leaves a recoverable previous version. |
| Automated backup, restore and migration | Add a preview of files included, excluded or requiring separate handling. Manual instructions already exist; there is no automated backup page. | A synthetic project round trip preserves device state and permissions without exporting live credentials. |
| QEMU and KVM | Exercise a small topology using an image the tester is permitted to use. | Devices boot, links pass traffic and resource limits apply. No device images enter Git. |
| Packet capture | Verify capture on an isolated test link. | The desktop user can capture authorized test traffic without running the GUI as root. |
| Installation coverage | Test the documented setup on a clean target system. | Record prerequisite checks, setup, reboot, removal and data retention for each mode. |

Check the [existing limitations](../README.md#testing-and-limitations) and [test plan](TESTING.md) before choosing a task. Keep changes compatible with the supported release or document the migration explicitly.
