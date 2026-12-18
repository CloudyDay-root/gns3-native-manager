#!/usr/bin/python3

import os
import re
import sys
import tempfile
from pathlib import Path

def main():
    config = Path("/gns3/config/cpu-affinity.conf")

    if not os.path.ismount("/gns3"):
        print("ERROR: GNS3 storage is not mounted.")
        return 1

    if len(sys.argv) != 2:
        print("Usage: set-cores-internal.sh <CPU list|all>")
        return 64

    available = os.sched_getaffinity(0)
    value = sys.argv[1]

    if not available:
        print("ERROR: No available CPUs.")
        return 1

    if value == "all":
        requested = set(available)
    else:
        if len(value) > 65536 or not re.fullmatch(
            r"[0-9]+(?:-[0-9]+)?(?:,[0-9]+(?:-[0-9]+)?)*",
            value
        ):
            print("ERROR: Invalid CPU list.")
            return 1

        requested = set()

        for part in value.split(","):
            try:
                bounds = list(map(int, part.split("-")))
            except ValueError:
                print("ERROR: Invalid CPU number.")
                return 1

            start, end = bounds[0], bounds[-1]

            if start > end or end > max(available):
                print("ERROR: Invalid CPU range.")
                return 1

            requested.update(range(start, end + 1))

    if not requested or not requested <= available:
        print("ERROR: Requested CPUs are unavailable.")
        return 1

    normalized = ",".join(map(str, sorted(requested)))
    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            dir=config.parent,
            prefix=".cpu-affinity-",
            delete=False
        ) as f:
            temporary = Path(f.name)
            os.fchmod(f.fileno(), 0o600)
            f.write(normalized + "\n")
            f.flush()
            os.fsync(f.fileno())

        os.replace(temporary, config)

        directory = os.open(config.parent, os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)

    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

    print("Available CPUs:", ",".join(map(str, sorted(available))))
    print("CPU affinity saved:", normalized)
    print("Restart GNS3 server and GUI to apply changes.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
