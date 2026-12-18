# Development roadmap

These are possible contributions. No delivery dates are promised. Start with a small proposal and define how a reviewer can verify the result.

| Area | First contribution | Evidence of success |
|---|---|---|
| Upgrade and rollback | Specify which versions can be upgraded and how to detect an incompatible installation. | A dry run explains each change. A failed test migration leaves a recoverable previous version. |
| Backup and restore | Add a preview of files included, excluded or requiring separate handling. | A synthetic project round trip preserves device state and permissions without exporting live credentials. |
| QEMU and KVM | Exercise a small topology using an image the tester is permitted to use. | Devices boot, links pass traffic and resource limits apply. No device images enter Git. |
| Packet capture | Verify capture on an isolated test link. | The desktop user can capture authorized test traffic without running the GUI as root. |
| Installation coverage | Test the documented setup on a clean target system. | Record prerequisite checks, setup, reboot, removal and data retention for each mode. |

Check the [existing limitations](../README.md#testing-and-limitations) and [test plan](TESTING.md) before choosing a task. Keep changes compatible with the supported release or document the migration explicitly.
