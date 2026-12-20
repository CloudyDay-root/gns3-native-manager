#!/bin/bash
set -euo pipefail
umask 077
export PATH=/usr/bin:/bin
cd -- "$(dirname -- "$0")"
echo '[RUNNING] Verify removal account and release integrity'
[[ $EUID != 0 ]] || { echo '[STOP] Use the installing desktop account.' >&2; exit 1; }
sha256sum --quiet -c SHA256SUMS || { echo '[STOP] Release checksum failed; no removal performed.' >&2; exit 1; }
echo '[PASS] Removal account and release integrity verified'
exec /usr/bin/python3 -IB remove.py "$@"
