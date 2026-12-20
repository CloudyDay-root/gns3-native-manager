#!/usr/bin/python3

import os
import re
import sys
import json
import subprocess

from pathlib import Path
from decimal import Decimal

ROOT = Path("/gns3/scripts")
GIB = 1024 ** 3

DEFAULTS = {
    "MemoryMax": str(10 * GIB),
    "MemoryHigh": str(9 * GIB),
    "MemorySwapMax": str(2 * GIB),
    "CPUQuotaPerSecUSec": "4s",
    "CPUWeight": "50"
}

def run(*args):
    subprocess.run(args, check=True)

def snapshot():
    return json.loads(subprocess.check_output(
        [str(ROOT / "resource-snapshot.py")],
        text=True
    ))

def quota_percent(value):
    if value == "infinity":
        return ""

    units = {
        "h": Decimal(3600),
        "min": Decimal(60),
        "s": Decimal(1),
        "ms": Decimal("0.001"),
        "us": Decimal("0.000001")
    }

    pattern = r"(\d+(?:\.\d+)?)\s*(min|ms|us|h|s)"
    matches = list(re.finditer(pattern, value))

    remainder = re.sub(pattern, "", value).strip()

    if not matches or remainder:
        raise RuntimeError(
            "Unsupported CPU quota format: " + value
        )

    seconds = sum(
        Decimal(m.group(1)) * units[m.group(2)]
        for m in matches
    )

    percent = seconds * 100
    if percent <= 0 or percent != percent.to_integral_value():
        raise RuntimeError("Cannot safely restore a fractional CPU quota.")
    return f"{int(percent)}%"

def properties(settings):
    result = []

    for key in (
        "MemoryMax",
        "MemoryHigh",
        "MemorySwapMax",
        "CPUWeight"
    ):
        value = settings[key]

        if not re.fullmatch(r"\d+|infinity", value):
            raise RuntimeError(
                "Unsupported property: " + key
            )

        result.append(f"{key}={value}")

    result.append(
        "CPUQuota=" +
        quota_percent(settings["CPUQuotaPerSecUSec"])
    )

    return result

def apply_settings(settings):
    run(
        "/usr/bin/systemctl",
        "--user",
        "set-property",
        "gns3.slice",
        *properties(settings)
    )

def apply_affinity(value):
    run(
        str(ROOT / "set-cores-internal.sh"),
        value
    )

def affinity_set(value):
    available = os.sched_getaffinity(0)
    if value == "all":
        return available
    if not available or not re.fullmatch(r"[0-9]+(?:-[0-9]+)?(?:,[0-9]+(?:-[0-9]+)?)*", value):
        raise RuntimeError("Invalid saved CPU affinity.")
    selected = set()
    for part in value.split(","):
        bounds = list(map(int, part.split("-")))
        start, end = bounds[0], bounds[-1]
        if start > end or end > max(available):
            raise RuntimeError("Invalid saved CPU range.")
        selected.update(range(start, end + 1))
    if not selected <= available:
        raise RuntimeError("Saved CPUs unavailable for rollback.")
    return selected


def verify(expected):
    actual = snapshot()

    if actual["systemd"] != expected["systemd"]:
        raise RuntimeError(
            "Systemd resource verification failed."
        )

    if affinity_set(actual["affinity"]) != affinity_set(expected["affinity"]):
        raise RuntimeError(
            "CPU affinity verification failed."
        )

def main():
    if sys.argv[1:] not in (["--check"], ["--apply"]):
        raise RuntimeError("Use --check or --apply.")

    mode = sys.argv[1]

    print("[RUNNING] Verify reset safety",flush=True)
    run(str(ROOT / "reset-preflight.py"))

    print("[RUNNING] Read previous settings",flush=True)
    previous = snapshot()
    affinity_set(previous["affinity"])

    print("\n===== CURRENT SETTINGS =====")
    print(json.dumps(previous, indent=4))

    print("\n===== PROPOSED SYSTEMD COMMAND =====")
    print("systemctl --user set-property gns3.slice")
    for prop in properties(DEFAULTS):
        print(" ", prop)

    print("\n===== ROLLBACK COMMAND PROPERTIES =====")
    for prop in properties(previous["systemd"]):
        print(" ", prop)

    available = sorted(os.sched_getaffinity(0))

    print("\n===== PROPOSED CPU AFFINITY =====")
    print(",".join(map(str, available)))

    if mode == "--apply":
        expected = {
            "systemd": DEFAULTS.copy(),
            "affinity": ",".join(map(str, available))
        }

        print("[RUNNING] Save and verify recovery snapshot",flush=True)
        recovery = subprocess.check_output(
            [str(ROOT / "save-resource-snapshot.py")],
            text=True
        ).strip()

        saved = json.loads(Path(recovery).read_text())

        if (
            saved["systemd"] != previous["systemd"]
            or saved["affinity"] != previous["affinity"]
        ):
            raise RuntimeError(
                "Configuration changed during snapshot collection."
            )

        print("[PASS] Recovery snapshot:", recovery)

        run(str(ROOT / "reset-preflight.py"))

        try:
            print("[RUNNING] Restore default systemd settings",flush=True)
            apply_settings(DEFAULTS)
            print("[PASS] Default systemd settings applied")

            print("[RUNNING] Restore default CPU affinity",flush=True)
            apply_affinity(expected["affinity"])
            print("[PASS] Default CPU affinity saved")

            print("[RUNNING] Verify all saved settings",flush=True)
            verify(expected)
            print("[PASS] Complete reset verified")
            print("[INFO] Storage capacity remains unchanged.")
            return

        except BaseException as error:
            print(
                f"[FAIL] Reset failed: {error}",
                file=sys.stderr
            )
            print("[RUNNING] Attempt rollback to previous settings",flush=True)

            failures = []

            try:
                apply_settings(previous["systemd"])
            except Exception as rollback_error:
                failures.append(str(rollback_error))

            try:
                apply_affinity(previous["affinity"])
            except Exception as rollback_error:
                failures.append(str(rollback_error))

            try:
                verify(previous)
            except Exception as rollback_error:
                failures.append(str(rollback_error))

            if failures:
                print("[FAIL] Rollback incomplete.")
                for failure in failures:
                    print(failure, file=sys.stderr)
                print("[INFO] Recovery snapshot:", recovery)
            else:
                print("[PASS] Previous settings restored")

            raise RuntimeError(
                "Reset failed; inspect rollback result."
            ) from error

    print("\n[PASS] Reset execution plan validated")
    print("[PASS] Rollback properties validated")
    print("[SKIP] Resource changes (check only)")

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"[FAIL] {error}", file=sys.stderr)
        print("[STOP] Inspect current settings and rollback result before retrying.",file=sys.stderr)
        sys.exit(1)
