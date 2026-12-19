# Software used by Native Lab Manager

This source package contains manager scripts, service definitions, configuration templates, policies and documentation. The installer obtains third-party packages separately. Their authors retain their rights. The manager does not supply a license to device images or vendor appliances.

## Python software

| Component | How it is used | License information |
|---|---|---|
| [GNS3 server 3.0.6](https://pypi.org/project/gns3-server/3.0.6/) | The manager imports the logger and main entry point. It wraps logging in memory to redact credentials. | GPLv3. The reviewed logger and main module headers permit later versions. |
| [GNS3 GUI 3.0.6](https://pypi.org/project/gns3-gui/3.0.6/) | The desktop launcher starts the installed GUI. | GPLv3. The reviewed main module header permits later versions. |
| [PyQt6 6.12.1](https://www.riverbankcomputing.com/software/pyqt/intro/) | Python bindings for the GUI. | The reviewed package declares GPL-3.0-only. Riverbank offers a separate commercial license. |
| Qt runtime and PyQt6-sip | Resolved by pip through PyQt6. | Installed PyQt6-Qt6 6.12.1 declares LGPLv3. PyQt6-sip 13.13.1 declares BSD-2-Clause. Check individual Qt components before repackaging. |
| [bcrypt 5.0.0](https://pypi.org/project/bcrypt/5.0.0/) | GNS3 server dependency used by the native password reset helper. | Apache-2.0. |

The installer specifies exact versions for the first three packages. Other versions can vary. Consult the installed packages’ license files for the complete terms.

## Host software and device files

Ubuntu supplies system tools separately, including Python, Bash, systemd, Polkit, QEMU, filesystem tools and network utilities. Obtain uBridge and VPCS from trusted sources. The upstream GNS3 PPA is a documented option for Ubuntu 24.04. mtools is a separately installed host utility for QEMU configuration disk access; libcap2-bin provides the capability inspection tool. These packages are not redistributed in this source release. See the [prerequisite instructions](INSTALL.md#system-prerequisites). Check each package’s copyright file under `/usr/share/doc` or its upstream terms. Supply only images you have permission to use. Keep personal projects, credentials, backups and device images out of release archives.

If you redistribute dependencies, a virtual environment, a disk image or binaries, review the exact contents for attribution, license text and corresponding source requirements before sharing. This inventory covers the source installer only.

## Trademark attribution

Native Lab Manager is an independent community project, not affiliated with, endorsed by or sponsored by SolarWinds or GNS3. GNS3 is a registered trademark of SolarWinds; its name identifies the compatible upstream software only. Other third-party marks belong to their respective owners. See the [upstream trademark list](https://www.solarwinds.com/legal/trademarks). The software licenses govern software use and redistribution; they do not convey ownership of third-party brands.
