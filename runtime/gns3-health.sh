#!/usr/bin/env bash
# Interactive wrapper with adjustable refresh interval.
valid_interval() { [[ "$1" =~ ^[1-9][0-9]{0,3}$ ]] && (( $1 <= 3600 )); }
interval=3
live=0
snapshot=0
args=()
while (( $# )); do
    case "$1" in
        --interval) if [[ $# -lt 2 ]] || ! valid_interval "$2"; then echo '[FAIL] Interval must be 1-3600 seconds.' >&2; exit 2; fi; interval=$2; shift;;
        --live) live=1;;
        --snapshot) snapshot=1;;
        *) args+=("$1");;
    esac
    shift
done
if (( ! snapshot )) && [[ -t 0 && -t 1 ]]; then
    trap 'printf "\n"; exit 0' INT TERM
    view=compact
    while true; do
        start=$SECONDS
        printf '\033[H\033[2J'
        if (( live )); then
            bash "$0" --snapshot --no-logs "${args[@]}" ${view:+--compact}
            printf '\nLIVE: ON | Interval: %ss | L: pause | S: interval | R: refresh | D: details | Q: quit\n' "$interval"
            wait_seconds=$((interval - (SECONDS-start)))
            (( wait_seconds < 1 )) && wait_seconds=1
            key=''; read -rsn1 -t "$wait_seconds" key || true
        else
            bash "$0" --snapshot "${args[@]}" ${view:+--compact}
            printf '\nLIVE: OFF | Interval: %ss | L: start | S: interval | R: refresh | D: details | Q: quit\n' "$interval"
            key=''; read -rsn1 key || exit 0
        fi
        case "$key" in
            d|D) if [[ -n "$view" ]]; then view=; else view=compact; fi;;
            l|L) live=$((1-live));;
            s|S) printf '\n'; read -r -p "Refresh interval (1-3600 seconds): " new || exit 0
                if valid_interval "$new"; then interval=$new; else printf '[WARNING] Invalid interval; keeping %ss.\n' "$interval"; sleep 2; fi;;
            q|Q) printf '\n'; exit 0;;
        esac
    done
fi
if (( live && ! snapshot )); then echo '[FAIL] Live mode requires an interactive terminal.' >&2; exit 2; fi
set -- "${args[@]}"
# Read-only monitor for native GNS3 systemd slice.
exec python3 - "$@" <<'PY'
import os, time, subprocess, shutil, re, sys
from pathlib import Path
import io,json
out=io.StringIO(); real=sys.stdout; sys.stdout=out
rows=[]
G=1024**3
root=Path('/gns3'); warnings=[]
def read(p):
    try: return Path(p).read_text().strip()
    except OSError: return ''
def cmd(*a):
    try: return subprocess.check_output(a,text=True,stderr=subprocess.DEVNULL,timeout=10).strip()
    except (OSError,subprocess.SubprocessError): return 'Unavailable'
def kv(p):
    return {a:int(b) for line in read(p).splitlines() if len(line.split())==2 for a,b in [line.split()] if b.isdigit()}
def num(p):
    s=read(p); return int(s) if s.isdigit() else None
def fmt(v): return 'Unavailable/unlimited' if v is None else f'{v/G:.2f} GiB'
def redact(s):
    import sys
    if '/gns3/scripts' not in sys.path:
        sys.path.insert(0, '/gns3/scripts')
    from credential_redaction import redact as secure_redact
    return secure_redact(s)
def section(s): print('\n===== '+s+' =====')
def cpu():
    a=list(map(int,read('/proc/stat').splitlines()[0].split()[1:9])); return sum(a),a[3]+a[4]
def ratio(label,v,limit):
    print(f'{label}: {fmt(v)} / {fmt(limit)}'+(f' ({100*v/limit:.1f}%)' if v is not None and limit else ''))
    if v is not None and limit is not None and (v>=limit*.85 and v>0): warnings.append(label+' near or at limit')
print('GNS3 HEALTH v5 | '+time.strftime('%F %T'))
cg=cmd('systemctl','--user','show','gns3.slice','-p','ControlGroup','--value')
base=Path('/sys/fs/cgroup')/cg.lstrip('/') if cg.startswith('/') and cg.endswith('/gns3.slice') else None
if base is not None and not base.is_dir(): base=None
n=os.cpu_count() or 1
s0=kv(base/'cpu.stat') if base else {}; a=cpu(); t=time.monotonic(); time.sleep(1); b=cpu(); s1=kv(base/'cpu.stat') if base else {}; dt=time.monotonic()-t
hostcpu=100*(1-(b[1]-a[1])/max(1,b[0]-a[0])); mem={k:int(v.split()[0])*1024 for k,v in (l.split(':',1) for l in read('/proc/meminfo').splitlines()) if v.strip().split()[0].isdigit()}
section('HOST'); print(cmd('lscpu').split('Flags:')[0] if '--hardware' in sys.argv else f'Logical CPUs: {n}'); print(f'CPU: {hostcpu:.1f}% | Load: {os.getloadavg()}'); ratio('RAM used',mem['MemTotal']-mem['MemAvailable'],mem['MemTotal']); print('Available RAM:',fmt(mem['MemAvailable'])); ratio('Host swap',mem['SwapTotal']-mem['SwapFree'],mem['SwapTotal'])
if hostcpu>=85: warnings.append('Host CPU >=85%')
if mem['MemAvailable']<max(2*G,.15*mem['MemTotal']): warnings.append('Low host available RAM')
section('SERVER AND GUI'); print('Server:',cmd('systemctl','--user','show','gns3-server.service','-p','ActiveState','--value')); print(cmd('ss','-lntp','sport = :3080')); print('KVM accessible:',os.access('/dev/kvm',os.R_OK|os.W_OK)); print('Configured affinity:',read(root/'config/cpu-affinity.conf') or 'Unavailable')
ram=lim=swap=sl=quota=used=None
section('SLICE RESOURCE USAGE')
if base:
    print('Cgroup:',cg); ram=num(base/'memory.current'); lim=num(base/'memory.max'); high=num(base/'memory.high'); swap=num(base/'memory.swap.current'); sl=num(base/'memory.swap.max'); ratio('RAM',ram,lim); print('RAM soft limit:',fmt(high)); ratio('Swap',swap,sl); print('CPU weight:',read(base/'cpu.weight')); q=read(base/'cpu.max').split(); quota=int(q[0])/int(q[1]) if len(q)==2 and q[0].isdigit() else None
    print('CPU quota:',f'{quota:.2f} logical CPU equivalents' if quota is not None else 'Unlimited/unavailable')
    if 'usage_usec' in s0 and 'usage_usec' in s1:
        used=max(0,s1['usage_usec']-s0['usage_usec'])/1e6/dt; print(f'CPU usage: {used:.2f} CPU equivalents | {100*used/n:.1f}% of host'+(f' | {100*used/quota:.1f}% of quota' if quota else ''))
        if quota and used>=.85*quota: warnings.append('GNS3 CPU near quota')
        print('Throttled periods during sample:',s1.get('nr_throttled',0)-s0.get('nr_throttled',0)); print('Lifetime throttled periods:',s1.get('nr_throttled','Unavailable'))
    print('Memory events:',read(base/'memory.events').replace('\n','; ')); print('Ancestor limits (may further restrict slice):')
    for p in base.parents:
        if not str(p).startswith('/sys/fs/cgroup'): break
        vals=[f'{f}={read(p/f)}' for f in ('cpu.max','memory.max','memory.swap.max') if read(p/f)]
        if vals: print(str(p)+': '+', '.join(vals))
    section('SLICE PROCESSES AND APPLIANCES'); pids=set()
    for p in base.rglob('cgroup.procs'):
        pids.update(int(x) for x in read(p).split() if x.isdigit())
    for pid in sorted(pids):
        try:
            args=Path(f'/proc/{pid}/cmdline').read_bytes().decode(errors='replace').strip('\0').split('\0'); name=read(f'/proc/{pid}/comm'); aff=next((x.split(':',1)[1].strip() for x in read(f'/proc/{pid}/status').splitlines() if x.startswith('Cpus_allowed_list:')),'Unavailable'); print(f'{pid} {name} | CPUs: {aff}')
            if any('qemu-system' in x for x in args[:1]):
                def arg(k): return args[args.index(k)+1] if k in args and args.index(k)+1<len(args) else 'default/unknown'
                print(f'  QEMU configured RAM: {arg("-m")} | vCPU: {arg("-smp")} | Name: {arg("-name")}')
        except OSError: pass
else: print('Active GNS3 slice unavailable; start server to inspect live limits.')
section('LIVE RESOURCE ALLOCATION AND UTILIZATION')
def allocation(label, unit, total, limit, consumed, host_used, host_free):
    print('\n'+label)
    def f(x): return 'N/A' if x is None else f'{x:.2f} {unit}'
    def row(name, cap, use):
        left=cap-use if cap is not None and use is not None else None
        pct=f'{100*use/cap:.1f}%' if cap is not None and cap>0 and use is not None else 'N/A'
        rows.append(dict(resource=label,group=name,total=cap,used=use,free=left,unit=unit))
        print(f'{name}: capacity {f(cap)} | used {f(use)} | headroom {f(left)} | utilization {pct}')
    row('GNS3 limit',limit,consumed)
    row('Other host (planning budget, estimated usage)',max(0,total-limit) if limit is not None else None,max(0,host_used-consumed) if consumed is not None else None)
    row('Whole laptop',total,host_used)
    print('Actual whole-host available:',f(host_free))
allocation('RAM','GiB',mem['MemTotal']/G,lim/G if lim is not None else None,ram/G if ram is not None else None,(mem['MemTotal']-mem['MemAvailable'])/G,mem['MemAvailable']/G)
allocation('CPU','CPU equivalents',n,quota,used,hostcpu*n/100,n*(1-hostcpu/100))
allocation('SWAP','GiB',mem['SwapTotal']/G,sl/G if sl is not None else None,swap/G if swap is not None else None,(mem['SwapTotal']-mem['SwapFree'])/G,mem['SwapFree']/G)
print('Planning budgets are not reservations. Negative headroom means budget exceeded.')
print('RAM estimate mixes MemAvailable and cgroup accounting (including cache); CPU samples may differ slightly. Other-host estimates are clamped at zero.')
print('GNS3 headroom is not guaranteed physical availability.')
section('STORAGE'); print(cmd('df','-h','/')); disk=shutil.disk_usage('/'); print('Root free:',fmt(disk.free));
if disk.free<10*G: warnings.append('Ubuntu free space below 10 GiB reserve')
if os.path.ismount(root):
    d=shutil.disk_usage(root); print(cmd('findmnt','--mountpoint',str(root))); print(cmd('df','-h',str(root))); ratio('GNS3 filesystem used',d.used,d.total); print('GNS3 free:',fmt(d.free)); print('Approximate expansion headroom above 10 GiB root reserve:',fmt(max(0,disk.free-10*G))); print('Backing file reservation: verify with sudo stat/du; not assumed from mount.')
    if d.free<max(G,.1*d.total): warnings.append('Low GNS3 storage')
else: warnings.append('GNS3 dedicated storage not mounted')
section('LIVE STORAGE COMPARISON')
if os.path.ismount(root):
    print(f'GNS3: usable {fmt(d.total)} | used {fmt(d.used)} | available {fmt(d.free)} | {100*d.used/d.total:.1f}% used')
print(f'Ubuntu root: usable {fmt(disk.total)} | used {fmt(disk.used)} | available {fmt(disk.free)} | {100*disk.used/disk.total:.1f}% used')
print('Root usage includes GNS3 backing file; do not add the two usage figures. Root-only usage excluding backing file is not verified.')
section('TEMPERATURES'); sensors=cmd('sensors'); print(sensors)
if any(float(x)>=85 for x in re.findall(r'(?:Tctl|Tdie|Package id \d+):\s*\+?([\d.]+)°C',sensors)): warnings.append('CPU temperature >=85 C')
if '--no-logs' not in sys.argv:
    section('RECENT SERVER LOG'); print(redact(cmd('tail','-n','12',str(root/'logs/server.log')))); section('RECENT WARNINGS / ERRORS (may be historical)'); recent=redact(cmd('tail','-n','500',str(root/'logs/server.log'))); print('\n'.join(l for l in recent.splitlines() if re.search(r'\b(error|warning|critical|exception)\b',l,re.I))[-4000:] or 'None matched')
section('HEALTH ADVISORIES'); print('\n'.join('! '+w for w in warnings) or 'No sampled thresholds crossed.'); print('Read-only snapshot; process affinity is not strict cpuset isolation. QEMU arguments are best-effort; no appliance connectivity test performed.')

for group, ds in [('Whole laptop',disk),('GNS3 limit',d if os.path.ismount(root) else None)]:
    rows.append(dict(resource='Storage',group=group,total=ds.total/G if ds else None,used=ds.used/G if ds else None,free=ds.free/G if ds else None,unit='GiB'))
report=out.getvalue(); sys.stdout=real
if '--json' in sys.argv:
    print(json.dumps(dict(rows=rows,report=report,warnings=warnings,time=time.strftime('%F %T'),temperatures=sensors)))
else:
    print('GNS3 HEALTH v5 | '+time.strftime('%F %T'))
    for group in ('GNS3 limit','Whole laptop','Other host (planning budget, estimated usage)'):
        print('\n'+group.upper())
        print(f'{"Resource":10} {"Total":>9} {"Used":>9} {"Remaining":>10}  Utilization')
        for r in rows:
            if r['group']!=group: continue
            def f(v): return 'N/A' if v is None else f'{v:.2f}'
            pct=100*r['used']/r['total'] if r['total'] and r['used'] is not None else None
            k=max(0,min(20,round(pct/5))) if pct is not None else 0
            bar='█'*k+'░'*(20-k)
            if sys.stdout.isatty(): bar=('\033[31m' if pct is not None and pct>=85 else '\033[32m')+bar+'\033[0m'
            print(f"{r['resource']:10} {f(r['total']):>9} {f(r['used']):>9} {f(r['free']):>10}  {bar} {f(pct)}% ({r['unit']})")
    print('Budgets are estimates, not reservations. Root storage includes GNS3 backing disk.')
    print('Temperatures:', '; '.join(re.findall(r'(?:Tctl|edge|Composite|temp1):\s*\+?[\d.]+°C',sensors)) or 'Unavailable')
    print('Health:', '; '.join(warnings) or 'No sampled thresholds crossed.')
    if '--compact' not in sys.argv: print(report,end='')

PY
