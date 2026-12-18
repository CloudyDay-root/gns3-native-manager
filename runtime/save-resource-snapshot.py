#!/usr/bin/python3

import os
import sys
import json
import tempfile
import subprocess
from pathlib import Path
from datetime import datetime, timezone

def main():
    os.umask(0o077)

    if not os.path.ismount("/gns3"):
        raise RuntimeError("GNS3 storage is not mounted.")

    directory = Path("/gns3/backup/resource-recovery")
    directory.mkdir(mode=0o700, exist_ok=True)

    if directory.is_symlink():
        raise RuntimeError("Invalid recovery directory.")

    directory.chmod(0o700)

    output = subprocess.check_output(
        ["/gns3/scripts/resource-snapshot.py"],
        text=True
    )

    snapshot = json.loads(output)

    snapshot["created_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            dir=directory,
            prefix=".snapshot-",
            delete=False
        ) as f:
            temporary = Path(f.name)
            os.fchmod(f.fileno(), 0o600)
            json.dump(snapshot, f, indent=4)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())

        filename = datetime.now().strftime(
            "resource-%Y%m%d-%H%M%S-%f.json"
        )

        destination = directory / filename

        os.replace(temporary, destination)

        fd = os.open(directory, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

        print(destination)

    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
