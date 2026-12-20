#!/bin/bash
set -euo pipefail
STEP='Validate resource request, storage and lock'
report_exit() {
    local status=$?
    if (( status != 0 )); then
        printf '[FAIL] %s (exit %s)\n[STOP] Read current settings and any recovery result before retrying.\n' "$STEP" "$status" >&2
    fi
}
trap report_exit EXIT
printf '[RUNNING] %s\n' "$STEP"

if [[ $# -ne 2 ]]; then
    echo "[FAIL] Usage: resource-executor-internal.sh <operation> <value>"
    exit 64
fi

if ! mountpoint -q /gns3; then
    echo "[FAIL] GNS3 storage is not mounted."
    exit 1
fi

if [[ ! -f /var/lib/gns3-manager/operation.lock || \
      -L /var/lib/gns3-manager/operation.lock ]]; then
    echo "[FAIL] Operation lock unavailable."
    exit 1
fi

if [[ ! /proc/$$/fd/9 -ef /var/lib/gns3-manager/operation.lock ]]; then
    echo "[FAIL] Valid operation lock descriptor required."
    exit 75
fi

if ! /usr/bin/flock -n 9; then
    echo "[FAIL] Operation lock unavailable."
    exit 75
fi

KEY="$1"
VALUE="$2"

case "$KEY" in
    ram|cpu|swap|cores|weight|reset) ;;
    *)
        echo "[FAIL] Unsupported resource operation."
        exit 64
        ;;
esac

printf '[PASS] Resource request and shared lock checked\n'
printf '[INFO] Requested resource: %s\n' "$KEY"
STEP='Check resource safety and apply requested configuration'
printf '[RUNNING] %s\n' "$STEP"
case "$KEY" in
    ram|cpu|swap)
        if [[ "$KEY" == ram ]]; then
            /gns3/scripts/reset-preflight.py --require-stopped || exit 1
        elif [[ "$KEY" == swap && "$VALUE" =~ ^[0-8]$ ]]; then
            current=$(/usr/bin/systemctl --user show gns3.slice -p MemorySwapMax --value) || exit 1
            if [[ ! "$current" =~ ^[0-9]+$ ]] || (( VALUE * 1073741824 < current )); then
                /gns3/scripts/reset-preflight.py --require-stopped || exit 1
            fi
        fi
        /gns3/scripts/set-resource-internal.sh             "gns3-set-$KEY" "$VALUE"
        ;;
    cores)
        /gns3/scripts/reset-preflight.py --require-stopped || exit 1
        /gns3/scripts/set-cores-internal.sh "$VALUE"
        ;;
    weight)
        if [[ ! "$VALUE" =~ ^[1-9][0-9]{0,4}$ ]]; then
            echo "[FAIL] Invalid CPU weight."
            exit 64
        fi

        if (( VALUE > 10000 )); then
            echo "[FAIL] CPU weight must be between 1 and 10000."
            exit 64
        fi

        if previous=$(/usr/bin/systemctl --user show gns3.slice -p CPUWeight --value); then
            printf '[INFO] Previous CPU weight: %s\n' "$previous"
        else
            printf '[WARNING] Previous CPU weight unavailable\n'
        fi
        printf '[INFO] Requested CPU weight: %s\n[RUNNING] Apply CPU weight\n' "$VALUE"
        /usr/bin/systemctl --user set-property gns3.slice CPUWeight="$VALUE"
        printf '[PASS] CPU weight command completed\n'
        if observed=$(/usr/bin/systemctl --user show gns3.slice -p CPUWeight --value); then
            printf '[INFO] Observed systemd CPU weight: %s\n' "$observed"
            if [[ "$observed" == "$VALUE" ]]; then
                printf '[PASS] CPU weight readback matches request\n'
            else
                printf '[WARNING] CPU weight readback does not match; inspect Resources verification\n'
            fi
        else
            printf '[WARNING] CPU weight readback unavailable\n'
        fi
        ;;
    reset)
        if [[ "$VALUE" != "defaults" ]]; then
            echo "[FAIL] Use reset defaults."
            exit 64
        fi

        /gns3/scripts/reset-resource-internal.py --apply
        ;;
esac
# Read-only observations: never substitute configured values for live kernel data.
if cg=$(/usr/bin/systemctl --user show gns3.slice -p ControlGroup --value); then
    if [[ "$cg" == /*/gns3.slice && "$cg" != *..* && -d "/sys/fs/cgroup$cg" ]]; then
        printf '[RUNNING] Read live kernel resource limits\n'
        for metric in cpu.max cpu.weight memory.max memory.high memory.swap.max; do
            if [[ -r "/sys/fs/cgroup$cg/$metric" ]] && observed=$(cat "/sys/fs/cgroup$cg/$metric"); then
                printf '[INFO] Live kernel %s: %s\n' "$metric" "$observed"
            else
                printf '[WARNING] Live kernel %s unavailable\n' "$metric"
            fi
        done
    else
        printf '[SKIP] No active verified slice path for live kernel readback\n'
    fi
else
    printf '[WARNING] Cannot inspect live resource slice\n'
fi
printf '[INFO] Check the resource verification panel for configured and live kernel limits.\n'
printf '[PASS] Resource operation command completed\n'
