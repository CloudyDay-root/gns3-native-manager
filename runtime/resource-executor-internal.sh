#!/bin/bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
    echo "Usage: resource-executor-internal.sh <operation> <value>"
    exit 64
fi

if ! mountpoint -q /gns3; then
    echo "ERROR: GNS3 storage is not mounted."
    exit 1
fi

if [[ ! -f /var/lib/gns3-manager/operation.lock || \
      -L /var/lib/gns3-manager/operation.lock ]]; then
    echo "ERROR: Operation lock unavailable."
    exit 1
fi

if [[ ! /proc/$$/fd/9 -ef /var/lib/gns3-manager/operation.lock ]]; then
    echo "ERROR: Valid operation lock descriptor required."
    exit 75
fi

if ! /usr/bin/flock -n 9; then
    echo "ERROR: Operation lock unavailable."
    exit 75
fi

KEY="$1"
VALUE="$2"

case "$KEY" in
    ram|cpu|swap|cores|weight|reset) ;;
    *)
        echo "ERROR: Unsupported resource operation."
        exit 64
        ;;
esac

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
            echo "ERROR: Invalid CPU weight."
            exit 64
        fi

        if (( VALUE > 10000 )); then
            echo "ERROR: CPU weight must be between 1 and 10000."
            exit 64
        fi

        /usr/bin/systemctl --user set-property gns3.slice CPUWeight="$VALUE"

        echo "CPU weight: $VALUE"
        ;;
    reset)
        if [[ "$VALUE" != "defaults" ]]; then
            echo "ERROR: Use reset defaults."
            exit 64
        fi

        /gns3/scripts/reset-resource-internal.py --apply
        ;;
esac

