#!/usr/bin/python3

import os
import runpy
import sys
from pathlib import Path

CONFIG = Path("/gns3/config/cpu-affinity.conf")

def check():
    print("[RUNNING] Check reset prerequisites",flush=True)
    if not os.path.ismount("/gns3"):
        raise RuntimeError("GNS3 storage is not mounted.")

    available = os.sched_getaffinity(0)

    if len(available) < 4:
        raise RuntimeError("At least four logical CPUs required.")

    print("[PASS] CPU availability:", len(available))

    if not CONFIG.is_file() or CONFIG.is_symlink():
        raise RuntimeError("Affinity configuration unavailable.")

    if not os.access(CONFIG, os.R_OK | os.W_OK):
        raise RuntimeError("Affinity configuration inaccessible.")

    if not CONFIG.read_text().strip():
        raise RuntimeError("Affinity configuration is empty.")

    print("[PASS] Affinity configuration accessible")

    lifecycle = require_stopped()
    group = lifecycle["properties"]("gns3.slice")
    cg = group.get("ControlGroup", "")
    if cg:
        if not cg.endswith("/gns3.slice") or ".." in Path(cg).parts:
            raise RuntimeError("Unexpected GNS3 slice path.")
        root = Path("/sys/fs/cgroup") / cg.lstrip("/")
        if int((root / "memory.current").read_text()) >= 10 * 1024**3:
            raise RuntimeError("RAM usage too high for reset.")
        if int((root / "memory.swap.current").read_text()) > 2 * 1024**3:
            raise RuntimeError("Swap usage too high for reset.")
    print("[PASS] Reset preflight completed")


def require_stopped():
    print("[RUNNING] Verify storage, stopped services and empty GNS3 slice",flush=True)
    if not os.path.ismount("/gns3") or os.path.lexists("/var/lib/gns3-manager/storage-expansion.pending"):
        raise RuntimeError("Storage is not ready.")
    # Reuse the lifecycle executor's read-only MainPID and recursive cgroup checks.
    lifecycle = runpy.run_path("/gns3/scripts/lifecycle-executor-internal.py")
    services = lifecycle["snapshot"]()
    if any(unit["ActiveState"] != "inactive" or unit.get("MainPID") != "0"
           for unit in services.values()):
        raise RuntimeError("Save projects and stop appliances, GUI and server first.")
    print("[PASS] Stopped services and empty slice verified",flush=True)
    return lifecycle


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--require-stopped"]:
            require_stopped()
        elif len(sys.argv) == 1:
            check()
        else:
            raise RuntimeError("Unexpected arguments.")
    except Exception as error:
        print(f"[FAIL] {error}", file=sys.stderr)
        print("[STOP] Resolve the failed safety check before retrying.",file=sys.stderr)
        sys.exit(1)
