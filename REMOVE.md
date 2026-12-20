# Removal manual

This guide applies to Native Lab Manager. The v1.0.0 complete removal and subsequent clean installation passed on the development host, including automatic empty resource override directory cleanup. Live uninstall and purge apply outcomes remain unverified; their retention behavior is covered by isolated fixtures. Use the existing managed-service and storage identifiers shown below; the rebrand does not change installed paths. Read the [risk and liability notice](DISCLAIMER.md). You are responsible for verifying backups before removal. Use the same verified release directory that installed this system, outside /gns3, as the original desktop account. Legacy installations without a matching installer receipt are protected. There is no in-place conversion or automatic reinstall over retained storage. Version 1.0.0 and RC.7 verify the exact tagged mount entry, including nodiscard and X-fstrim.notrim. As a narrowly supported exception, v1.0.0 can remove an unchanged RC.7 installation because the installed runtime, units, policies, helper and mount contract are byte-identical. All identity and file checks still apply. Use the original verified release remover for RC.6 or older; do not edit its mount entry to satisfy a newer remover.

AI tools helped develop the removal process and its instructions. Read the [AI disclosure](DISCLAIMER.md#ai-assisted-development). Check the selected mode and its effect on your data before confirming.

1. Complete and verify the [external backup](README.md#manual-backup). Preserve personal files and check custom paths. Move any private work out of the application scripts or Python environment.
2. Stop appliances, close the GUI and stop the server. Do not proceed while storage recovery is pending.
3. Choose one mode. The manager does not provide automated backup or restoration; use the manual procedure. Run its preview first. The preview checks user files and the receipt. Administrator checks of the backing disk, mounted UUID and system helpers take place only during application. A preview never authorizes deletion.
4. Run the corresponding apply command only if the result matches your intent. Type BACKUP VERIFIED, authenticate with sudo and confirm the requested mode. Applying the change disables the dashboard. Complete removal destroys the managed disk even if some files were omitted from your backup. Check the backup contents and test recovery before confirming. Leave shared system packages (including QEMU, VPCS, uBridge and mtools) installed.

| Mode | Preview | Apply | Effect |
|---|---|---|---|
| Uninstall | `./uninstall.sh uninstall --dry-run` | `./uninstall.sh uninstall --apply` | Type UNINSTALL. Removes manager programs, private Python environment, services, shortcut, policies and helpers. Settings, mounted disk and user data stay. |
| Purge | `./uninstall.sh purge --dry-run` | `./uninstall.sh purge --apply` | Type PURGE. Also removes dashboard authentication, affinity, known resource overrides and server and GUI preferences. Projects, images, templates, mixed account database, signing material and other user files remain private on the mounted disk. |
| Complete removal | `./uninstall.sh complete --dry-run` | `./uninstall.sh complete --apply` | Type DELETE ALL GNS3 DATA. Permanently removes the entire verified managed disk including personal files and internal backups. Removes the tagged mount entry and reclaims the backing allocation. |

## Terminal progress

All three modes use the same stage reporting as installation: RUNNING, PASS, INFO, SKIP, FAIL and STOP. The preview lists the exact selected desktop files, validates the private Python-environment inventory and describes the planned administrator steps. It does not authorize or execute them. Administrator-side disk identity, policy ownership and mount-table checks are performed only during apply after sudo; a preview explicitly marks them as skipped.

Apply repeats the desktop checks, confirms the backup and mode, checks the ownership receipt and shared lock, validates the backing device and helpers, then reports dashboard shutdown, the individual selected files removed, private environment handling, systemd reload, and final absence or retention checks. Complete removal also reports tagged mount-table validation, unmount and loop detachment, verified backing-file deletion, the prior allocated size, host available space when readable, and state cleanup. Retained-storage modes explicitly skip unmounting and disk deletion. Shared host packages are always retained. In purge and complete modes the remover also attempts to remove only the empty, real, desktop-user-owned managed resource override directory. Uninstall retains overrides. Nonempty or unexpected directories and symlinks are preserved; no recursive deletion of user override directories occurs. A warning or skip identifies retained paths; a subsequent clean install may refuse them. Inspect such paths rather than bypassing preflight.

No password or credential value is logged by these progress messages. Local file paths are shown to help users review removal; do not publish unredacted output. A FAIL or STOP includes the affected stage and is not a rollback guarantee. Inspect the current state before retrying. Do not use a newer release's removal commands for an older installation merely to bypass validation.

## Personal files

Uninstall and purge retain project folders, images and the controller database containing user templates. Purge removes the specific preferences and authentication files listed above. Files stored inside the application scripts or private Python environment are part of the application removal scope. Move personal work from those locations before proceeding.

Complete removal deletes everything on the managed disk, including projects, images and backups under /gns3. Ordinary files in the desktop user's Documents, Downloads or other directories outside the managed paths are outside that disk deletion scope. Manager service files and shortcuts in the home directory are still removed as listed in the [installation paths](INSTALL.md#installed-files-and-locations).

Custom project or image locations outside /gns3 need a separate backup. A backup outside /gns3 on the same physical drive can survive removal of the managed disk, but it cannot protect against failure of that drive. Follow the [backup procedure](README.md#manual-backup) and verify the contents before confirming removal.

For retained storage verify /gns3 is still mounted and inspect your project and image folders. For complete removal verify /gns3 is unmounted, the tagged entry is gone and the backing file is absent. Check the service and menu entries have been removed. Independent backups and other paths outside the verified managed disk must remain intact.

If a check fails, stop. Some earlier changes can already have taken effect. Keep the disk and backup intact, check the message and inspect the mount and service state before further action. Never manually delete the lock, disk or mount entry to bypass a refusal.

The removal status markers use the same meanings as [installation and other manager maintenance operations](INSTALL.md#terminal-progress-and-password-setup). A PASS applies to its named step; a failed or stopped apply can have completed earlier steps. Do not assume an automatic rollback or repeat a destructive action without inspection.
