#!/bin/bash
set -e

source /gns3/scripts/environment.sh

CORES=$(cat /gns3/config/cpu-affinity.conf)

exec taskset -c "$CORES" /gns3/venv/bin/python /gns3/scripts/secure-gns3-server.py \
    --config /gns3/config/gns3_server.conf \
    --host 127.0.0.1 \
    --port 3080 \
    --logfile /gns3/logs/server.log
