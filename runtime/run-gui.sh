#!/bin/bash
set -e

source /gns3/scripts/environment.sh

CORES=$(cat /gns3/config/cpu-affinity.conf)

exec taskset -c "$CORES" gns3
