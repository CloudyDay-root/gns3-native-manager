# Removal manual

Read the [risk and liability notice](DISCLAIMER.md). You are responsible for verifying backups before removal. Use the same verified release directory that installed this system, outside /gns3, as the original desktop account. Legacy installations without a matching installer receipt are protected. There is no in-place conversion or automatic reinstall over retained storage.

AI tools helped develop the removal process and its instructions. Read the [AI disclosure](DISCLAIMER.md#ai-assisted-development). Check the selected mode and its effect on your data before confirming.

1. Complete and verify the [external backup](README.md#manual-backup). Preserve personal files and check custom paths. Move any private work out of the application scripts or Python environment.
2. Stop appliances, close the GUI and stop the server. Do not proceed while storage recovery is pending.
3. Choose one mode. Run its preview first. The preview checks user files and the receipt. Administrator checks of the backing disk, mounted UUID and system helpers take place only during application. A preview never authorizes deletion.
4. Run the corresponding apply command only if the result matches your intent. Type BACKUP VERIFIED, authenticate with sudo and confirm the requested mode. Applying the change disables the dashboard. Complete removal destroys the managed disk even if some files were omitted from your backup. Check the backup contents and test recovery before confirming. Leave shared system packages installed.

| Mode | Preview | Apply | Effect |
|---|---|---|---|
| Uninstall | `./uninstall.sh uninstall --dry-run` | `./uninstall.sh uninstall --apply` | Type UNINSTALL. Removes manager programs, private Python environment, services, shortcut, policies and helpers. Settings, mounted disk and user data stay. |
| Purge | `./uninstall.sh purge --dry-run` | `./uninstall.sh purge --apply` | Type PURGE. Also removes dashboard authentication, affinity, known resource overrides and server and GUI preferences. Projects, images, templates, mixed account database, signing material and other user files remain private on the mounted disk. |
| Complete removal | `./uninstall.sh complete --dry-run` | `./uninstall.sh complete --apply` | Type DELETE ALL GNS3 DATA. Permanently removes the entire verified managed disk including personal files and internal backups. Removes the tagged mount entry and reclaims the backing allocation. |

For retained storage verify /gns3 is still mounted and inspect your project and image folders. For complete removal verify /gns3 is unmounted, the tagged entry is gone and the backing file is absent. Check the service and menu entries have been removed. External backups including /gns3-original-backup must remain intact.

If a check fails, stop. Some earlier changes can already have taken effect. Keep the disk and backup intact, check the message and inspect the mount and service state before further action. Never manually delete the lock, disk or mount entry to bypass a refusal.
