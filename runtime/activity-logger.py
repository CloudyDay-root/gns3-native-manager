#!/usr/bin/python3

import os
import sys
import json
import stat
import re
import fcntl
from datetime import datetime
from pathlib import Path

ROOT = Path("/gns3/logs")
LOG = ROOT / "management.log"
LOCK = ROOT / ".management-log.lock"

MAX_SIZE = 1024 * 1024
BACKUPS = 3

SOURCES = {
    "dashboard", "terminal", "storage", "recovery", "test"
}

ACTIONS = {
    "login", "logout", "password-change",
    "password-recovery", "server-start",
    "server-stop", "server-restart",
    "gui-start", "gui-stop", "gui-restart",
    "ram", "cpu", "swap", "cores", "weight",
    "reset", "storage-expand", "storage-resize", "verification",
    "storage-recovery", "gui-recovery",
    "dashboard-password-recovery",
    "native-password-recovery"
}

RESULTS = {
    "success", "failure", "rejected", "conflict"
}

def secure_open(path, flags):
    fd = os.open(
        path,
        flags | os.O_NOFOLLOW | os.O_NONBLOCK,
        0o600
    )

    info = os.fstat(fd)

    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_nlink != 1
    ):
        os.close(fd)
        raise OSError("Unsafe log file")

    os.fchmod(fd, 0o600)
    return fd

def normalize_value(action, value):
    if value is None:
        return None

    if not isinstance(value, str) or len(value) > 4096:
        raise ValueError("Invalid resource value")

    limits = {
        "ram": (1, 24),
        "cpu": (1, 12),
        "swap": (0, 8),
        "weight": (1, 10000),
        "storage-expand": (5, 999),
        "storage-resize": (5, 999)
    }

    if action in limits:
        if not re.fullmatch(r"[0-9]{1,5}", value):
            raise ValueError("Invalid numeric value")

        number = int(value)
        low, high = limits[action]

        if not low <= number <= high:
            raise ValueError("Value outside allowed range")

        return number

    if action == "cores":
        if value == "all":
            return "all"

        if not re.fullmatch(r"[0-9]{1,4}(?:-[0-9]{1,4})?(?:,[0-9]{1,4}(?:-[0-9]{1,4})?)*", value):
            raise ValueError("Invalid CPU affinity")

        allowed = os.sched_getaffinity(0)
        selected = set()

        for part in value.split(","):
            bounds = list(map(int, part.split("-")))
            start, end = bounds[0], bounds[-1]

            if start > end or end > max(allowed):
                raise ValueError("Invalid CPU range")

            selected.update(range(start, end + 1))

        if not selected or not selected <= allowed:
            raise ValueError("CPU unavailable")

        return ",".join(map(str, sorted(selected)))

    if action == "reset" and value == "defaults":
        return "defaults"

    raise ValueError("Value not permitted for this action")


def record(source, action, result, value=None):
    if source not in SOURCES:
        raise ValueError("Invalid source")

    if action not in ACTIONS:
        raise ValueError("Invalid action")

    if result not in RESULTS:
        raise ValueError("Invalid result")

    if not os.path.ismount("/gns3"):
        raise OSError("Storage unavailable")

    entry = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "source": source,
        "action": action,
        "result": result
    }

    normalized = normalize_value(action, value)

    if normalized is not None:
        entry["requested_value"] = normalized

    payload = (
        json.dumps(entry, separators=(",", ":")) + "\n"
    ).encode()

    lock_fd = secure_open(
        LOCK, os.O_CREAT | os.O_RDWR
    )

    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)

        fd = secure_open(
            LOG, os.O_CREAT | os.O_WRONLY | os.O_APPEND
        )

        try:
            rotate = (
                os.fstat(fd).st_size + len(payload)
                > MAX_SIZE
            )
        finally:
            os.close(fd)

        if rotate:
            for i in range(BACKUPS, 0, -1):
                source_path = (
                    LOG if i == 1
                    else Path(f"{LOG}.{i-1}")
                )
                target_path = Path(f"{LOG}.{i}")

                if source_path.exists():
                    os.replace(source_path, target_path)

        fd = secure_open(
            LOG, os.O_CREAT | os.O_WRONLY | os.O_APPEND
        )

        with os.fdopen(fd, "ab") as output:
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())

    finally:
        os.close(lock_fd)

if __name__ == "__main__":
    try:
        if len(sys.argv) not in (4, 5):
            raise ValueError("Invalid argument count")

        record(*sys.argv[1:])

    except (ValueError, OSError):
        print("Activity logging failed.", file=sys.stderr)
        sys.exit(1)
