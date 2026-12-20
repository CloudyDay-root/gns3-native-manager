#!/bin/bash

echo "===== GNS3 RESOURCE LIMITS ====="

systemctl --user show gns3.slice \
    -p CPUQuotaPerSecUSec \
    -p CPUWeight \
    -p MemoryHigh \
    -p MemoryMax \
    -p MemorySwapMax \
    -p MemoryCurrent

echo
echo "===== KERNEL RESOURCE LIMITS ====="

CGROUP=$(systemctl --user show gns3.slice \
    -p ControlGroup --value)

if [[ -n "$CGROUP" && -d "/sys/fs/cgroup${CGROUP}" ]]; then
    for FILE in cpu.max cpu.weight memory.max memory.high memory.current memory.swap.max memory.swap.current; do
        echo "$FILE: $(cat "/sys/fs/cgroup${CGROUP}/$FILE")"
    done
else
    echo "[SKIP] GNS3 resource slice is inactive."
fi

echo
echo "===== GNS3 STORAGE ====="

if mountpoint -q /gns3; then
    df -h /gns3
    findmnt /gns3
else
    echo "[WARNING] GNS3 storage is not mounted."
fi

echo
echo "===== UBUNTU STORAGE ====="
df -h /

echo
echo "===== HOST MEMORY ====="
free -h

echo
echo "===== CPU TOPOLOGY ====="
lscpu -e=CPU,CORE,SOCKET,ONLINE

echo
echo "===== GNS3 CPU AFFINITY ====="

echo "Configured CPUs: $(cat /gns3/config/cpu-affinity.conf)"

PID=$(systemctl --user show gns3-server.service \
-p MainPID --value)

if [[ "$PID" -gt 0 ]]; then
    echo "Server PID: $PID"
    taskset -pc "$PID"
    grep Cpus_allowed_list /proc/"$PID"/status
else
    echo "[SKIP] GNS3 server is stopped."
fi

echo
echo "Host online CPUs: $(cat /sys/devices/system/cpu/online)"
