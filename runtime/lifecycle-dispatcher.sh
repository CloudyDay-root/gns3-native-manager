#!/bin/bash
set -euo pipefail

LOCK=/var/lib/gns3-manager/operation.lock
STEP='Validate lifecycle operation'
report_exit() {
    local status=$?
    if (( status != 0 )); then
        printf '[FAIL] %s (exit %s)\n[STOP] Inspect service state and diagnostics before retrying.\n' "$STEP" "$status" >&2
    fi
}
trap report_exit EXIT
printf '[RUNNING] %s\n' "$STEP"

if [ "$#" -ne 2 ]; then
    echo "Usage: lifecycle-dispatcher TARGET ACTION"
    exit 64
fi

if ! mountpoint -q /gns3; then
    echo "GNS3 storage is not mounted."
    exit 1
fi

if [[ ! -f "$LOCK" || -L "$LOCK" ]]; then
    echo "Shared operation lock unavailable."
    exit 1
fi

case "$1:$2" in
    server:start|server:stop|server:restart|gui:start|gui:stop|gui:restart)
        AUDIT_ACTION="$1-$2"
        ;;
    *)
        echo "Unsupported lifecycle operation."
        exit 64
        ;;
esac

AUDIT_VALUE=""

audit_activity() {
    local result="$1"
    local logger=/gns3/scripts/activity-logger.py

    if [[ -n "$AUDIT_VALUE" ]]; then
        if timeout 3 "$logger" terminal "$AUDIT_ACTION" "$result" "$AUDIT_VALUE" 2>/dev/null; then
            return 0
        fi
    fi

    timeout 3 "$logger" terminal "$AUDIT_ACTION" "$result" 2>/dev/null ||
        echo "[WARNING] Management activity logging failed." >&2

    return 0
}

printf '[PASS] Lifecycle request and storage checked\n'
STEP='Acquire shared operation lock'
printf '[RUNNING] %s\n' "$STEP"
exec 9<>"$LOCK"

if ! /usr/bin/flock -n 9; then
    echo "Another management operation is running."
    audit_activity conflict
    exit 75
fi

printf '[PASS] Shared operation lock acquired\n'
STEP='Execute lifecycle operation'
if /gns3/scripts/lifecycle-executor-internal.py "$@"; then
    RC=0
else
    RC=$?
fi

case "$RC" in
    0) RESULT=success ;;
    75) RESULT=conflict ;;
    64) RESULT=rejected ;;
    *) RESULT=failure ;;
esac

audit_activity "$RESULT"
if (( RC == 0 )); then
    printf '[PASS] Lifecycle operation completed\n'
fi
exit "$RC"
