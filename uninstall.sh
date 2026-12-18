#!/bin/bash
set -euo pipefail
umask 077
export PATH=/usr/bin:/bin
cd -- "$(dirname -- "$0")"
[[ $EUID != 0 ]] || { echo 'Use the installing desktop account.'; exit 1; }
sha256sum --quiet -c SHA256SUMS
exec /usr/bin/python3 -IB remove.py "$@"
