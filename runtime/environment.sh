#!/bin/bash

export GNS3_ROOT=/gns3

if [ -z "${XAUTHORITY:-}" ] && [ -f "$HOME/.Xauthority" ]; then
    export XAUTHORITY="$HOME/.Xauthority"
fi

export HOME=/gns3/home
export XDG_CONFIG_HOME=/gns3/config
export XDG_DATA_HOME=/gns3/data
export XDG_CACHE_HOME=/gns3/cache
export PIP_CACHE_DIR=/gns3/cache/pip

source /gns3/venv/bin/activate

cd /gns3/config
