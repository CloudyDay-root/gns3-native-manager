#!/usr/bin/python3

import json
import os
import subprocess
import sys
from pathlib import Path

PROPERTIES = (
    "MemoryMax",
    "MemoryHigh",
    "MemorySwapMax",
    "CPUQuotaPerSecUSec",
    "CPUWeight"
)

def snapshot():
    if not os.path.ismount("/gns3"):
        raise RuntimeError("GNS3 storage is not mounted.")

    command = [
        "/usr/bin/systemctl",
        "--user", "show", "gns3.slice"
    ]

    for prop in PROPERTIES:
        command.extend(["-p", prop])

    output = subprocess.check_output(command, text=True)

    settings = dict(
        line.split("=", 1)
        for line in output.splitlines()
        if "=" in line
    )

    for prop in PROPERTIES:
        if not settings.get(prop):
            raise RuntimeError(
                f"Missing resource property: {prop}"
            )

    config = Path("/gns3/config/cpu-affinity.conf")

    if not config.is_file() or config.is_symlink():
        raise RuntimeError("Affinity configuration unavailable.")

    affinity = config.read_text().strip()

    if not affinity:
        raise RuntimeError("Empty CPU affinity configuration.")

    return {
        "systemd": settings,
        "affinity": affinity
    }

if __name__ == "__main__":
    try:
        print(json.dumps(snapshot(), indent=4))
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
