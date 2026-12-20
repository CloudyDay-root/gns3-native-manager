#!/bin/bash
set -euo pipefail
STEP='Validate resource value and storage'
trap 'status=$?; if (( status != 0 )); then printf "[FAIL] %s (exit %s)\n[STOP] Inspect resource settings before retrying.\n" "$STEP" "$status" >&2; fi' EXIT
printf '[RUNNING] %s\n' "$STEP"
report_property() {
    local label=$1 prop=$2 result
    if result=$(systemctl --user show "$SLICE" -p "$prop" --value); then
        printf '[INFO] %s %s: %s\n' "$label" "$prop" "$result"
    else
        printf '[WARNING] %s %s unavailable\n' "$label" "$prop"
    fi
}
verify_property() {
    local prop=$1 expected=$2 observed
    if observed=$(systemctl --user show "$SLICE" -p "$prop" --value); then
        printf '[INFO] Observed systemd %s: %s\n' "$prop" "$observed"
        if [[ "$observed" == "$expected" ]]; then
            printf '[PASS] %s readback matches request\n' "$prop"
        else
            printf '[WARNING] %s readback differs; inspect resource verification\n' "$prop"
        fi
    else
        printf '[WARNING] %s readback unavailable\n' "$prop"
    fi
}

if [[ $# -ne 2 ]]; then
    echo "[FAIL] Usage: set-resource-internal.sh <operation> <value>"
    exit 64
fi

COMMAND="$1"
VALUE="$2"
SLICE=gns3.slice

if ! mountpoint -q /gns3; then
    echo "[FAIL] GNS3 storage is not mounted."
    exit 1
fi

if [[ ! "$VALUE" =~ ^(0|[1-9][0-9]?)$ ]]; then
    echo "[FAIL] Usage: $COMMAND <integer>"
    exit 1
fi

case "$COMMAND" in

    gns3-set-ram)
        if (( VALUE < 1 || VALUE > 24 )); then
            echo "[FAIL] Allowed RAM range: 1-24 GiB"
            exit 1
        fi

        CGROUP=$(systemctl --user show "$SLICE" \
            -p ControlGroup --value)

        if [[ -n "$CGROUP" && -r "/sys/fs/cgroup${CGROUP}/memory.current" ]]; then
            CURRENT=$(cat "/sys/fs/cgroup${CGROUP}/memory.current")

            if (( CURRENT >= VALUE * 1073741824 )); then
                echo "[FAIL] Memory usage too high. Stop appliances first."
                exit 1
            fi
        fi

        HIGH=$(( VALUE * 1024 * 90 / 100 ))
        report_property Previous MemoryMax
        report_property Previous MemoryHigh
        printf '[INFO] Requested RAM: %s GiB hard / %s MiB soft\n' "$VALUE" "$HIGH"
        STEP='Apply RAM limits'
        printf '[RUNNING] %s\n' "$STEP"

        systemctl --user set-property "$SLICE" \
            MemoryMax="${VALUE}G" \
            MemoryHigh="${HIGH}M"

        printf '[PASS] RAM limit command completed\n'
        verify_property MemoryMax "$((VALUE * 1073741824))"
        verify_property MemoryHigh "$((HIGH * 1048576))"
        ;;

    gns3-set-cpu)
        MAX=$(nproc)

        if (( VALUE < 1 || VALUE > MAX )); then
            echo "[FAIL] Allowed CPU range: 1-$MAX"
            exit 1
        fi

        report_property Previous CPUQuotaPerSecUSec
        printf '[INFO] Requested CPU quota: %s%% (%s CPU equivalents)\n' "$((VALUE * 100))" "$VALUE"
        STEP='Apply CPU quota'
        printf '[RUNNING] %s\n' "$STEP"
        systemctl --user set-property "$SLICE" \
            CPUQuota="$((VALUE * 100))%"

        printf '[PASS] CPU quota command completed\n'
        # systemd can format times in different units; display its exact readback.
        report_property Observed CPUQuotaPerSecUSec
        ;;

    gns3-set-swap)
        if (( VALUE > 8 )); then
            echo "[FAIL] Allowed swap range: 0-8 GiB"
            exit 1
        fi

        CGROUP=$(systemctl --user show "$SLICE" \
            -p ControlGroup --value)

        if [[ -n "$CGROUP" && -r "/sys/fs/cgroup${CGROUP}/memory.swap.current" ]]; then
            CURRENT=$(cat "/sys/fs/cgroup${CGROUP}/memory.swap.current")

            if (( CURRENT > VALUE * 1073741824 )); then
                echo "[FAIL] Swap usage too high. Stop appliances first."
                exit 1
            fi
        fi

        report_property Previous MemorySwapMax
        printf '[INFO] Requested swap: %s GiB\n' "$VALUE"
        STEP='Apply swap limit'
        printf '[RUNNING] %s\n' "$STEP"
        systemctl --user set-property "$SLICE" \
            MemorySwapMax="${VALUE}G"

        printf '[PASS] Swap limit command completed\n'
        verify_property MemorySwapMax "$((VALUE * 1073741824))"
        ;;

    *)
        echo "[FAIL] Unknown command: $COMMAND"
        exit 1
        ;;
esac
