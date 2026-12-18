#!/bin/bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
    echo "Usage: set-resource-internal.sh <operation> <value>"
    exit 64
fi

COMMAND="$1"
VALUE="$2"
SLICE=gns3.slice

if ! mountpoint -q /gns3; then
    echo "ERROR: GNS3 storage is not mounted."
    exit 1
fi

if [[ ! "$VALUE" =~ ^(0|[1-9][0-9]?)$ ]]; then
    echo "Usage: $COMMAND <integer>"
    exit 1
fi

case "$COMMAND" in

    gns3-set-ram)
        if (( VALUE < 1 || VALUE > 24 )); then
            echo "Allowed RAM range: 1-24 GiB"
            exit 1
        fi

        CGROUP=$(systemctl --user show "$SLICE" \
            -p ControlGroup --value)

        if [[ -n "$CGROUP" && -r "/sys/fs/cgroup${CGROUP}/memory.current" ]]; then
            CURRENT=$(cat "/sys/fs/cgroup${CGROUP}/memory.current")

            if (( CURRENT >= VALUE * 1073741824 )); then
                echo "Memory usage too high. Stop appliances first."
                exit 1
            fi
        fi

        HIGH=$(( VALUE * 1024 * 90 / 100 ))

        systemctl --user set-property "$SLICE" \
            MemoryMax="${VALUE}G" \
            MemoryHigh="${HIGH}M"

        echo "RAM hard limit: ${VALUE} GiB"
        echo "RAM soft limit: ${HIGH} MiB"
        ;;

    gns3-set-cpu)
        MAX=$(nproc)

        if (( VALUE < 1 || VALUE > MAX )); then
            echo "Allowed CPU range: 1-$MAX"
            exit 1
        fi

        systemctl --user set-property "$SLICE" \
            CPUQuota="$((VALUE * 100))%"

        echo "CPU quota: $((VALUE * 100))%"
        echo "Logical CPU equivalents: $VALUE"
        ;;

    gns3-set-swap)
        if (( VALUE > 8 )); then
            echo "Allowed swap range: 0-8 GiB"
            exit 1
        fi

        CGROUP=$(systemctl --user show "$SLICE" \
            -p ControlGroup --value)

        if [[ -n "$CGROUP" && -r "/sys/fs/cgroup${CGROUP}/memory.swap.current" ]]; then
            CURRENT=$(cat "/sys/fs/cgroup${CGROUP}/memory.swap.current")

            if (( CURRENT > VALUE * 1073741824 )); then
                echo "Swap usage too high. Stop appliances first."
                exit 1
            fi
        fi

        systemctl --user set-property "$SLICE" \
            MemorySwapMax="${VALUE}G"

        echo "Swap limit: ${VALUE} GiB"
        ;;

    *)
        echo "Unknown command: $COMMAND"
        exit 1
        ;;
esac
