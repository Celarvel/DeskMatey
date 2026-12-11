"""Keep one GPU under a utilisation cap by duty-cycling a process tree.

Usage: python gpu_governor.py --luid 0x00019925 --cap 80 --pid 1234 [--log file]
       python gpu_governor.py --luid ... --cap 80 -- <command ...>   (starts the command, exits with its code)

Measures adapter utilisation from the Windows "GPU Engine" counters (busiest engine,
summed over all processes), and when it runs above the cap it suspends the target
process tree for part of each 1 s period. Also logs dedicated VRAM for the adapter.
"""
import argparse, json, subprocess, sys, time, threading
import psutil

PS = r"""
$luid = '{luid}'
while ($true) {{
  try {{
    $e = (Get-Counter "\GPU Engine(*luid_0x00000000_$luid*)\Utilization Percentage" -ErrorAction SilentlyContinue).CounterSamples
    $g = @{{}}
    foreach ($s in $e) {{ $k = ($s.InstanceName -replace '^pid_\d+_',''); $g[$k] = $g[$k] + $s.CookedValue }}
    $u = 0; foreach ($v in $g.Values) {{ if ($v -gt $u) {{ $u = $v }} }}; if ($u -gt 100) {{ $u = 100 }}
    $m = (Get-Counter "\GPU Adapter Memory(luid_0x00000000_$($luid)_phys_0)\Dedicated Usage" -ErrorAction SilentlyContinue).CounterSamples[0].CookedValue
    [Console]::Out.WriteLine(("{{0:N1}} {{1}}" -f $u, $m)); [Console]::Out.Flush()
  }} catch {{ [Console]::Out.WriteLine("-1 0"); [Console]::Out.Flush(); Start-Sleep 1 }}
}}
"""


def tree(pid):
    try:
        p = psutil.Process(pid)
        return [p] + p.children(recursive=True)
    except psutil.NoSuchProcess:
        return []


def set_state(procs, run):
    for p in procs:
        try:
            p.resume() if run else p.suspend()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--luid", required=True, help="low part, e.g. 0x00019925")
    ap.add_argument("--cap", type=float, required=True, help="target max utilisation, percent")
    ap.add_argument("--pid", type=int)
    ap.add_argument("--log")
    ap.add_argument("--min-duty", type=float, default=0.2)
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    child = None
    if a.cmd:
        cmd = a.cmd[1:] if a.cmd[0] == "--" else a.cmd
        child = subprocess.Popen(cmd)
        a.pid = child.pid
    if not a.pid:
        sys.exit("need --pid or a command")

    mon = subprocess.Popen(["powershell", "-NoProfile", "-Command", PS.format(luid=a.luid.lower())],
                           stdout=subprocess.PIPE, text=True, bufsize=1)
    last = {"u": 0.0, "m": 0.0}

    def reader():
        for line in mon.stdout:
            try:
                u, m = line.split()
                last["u"], last["m"] = float(u.replace(",", "")), float(m)
            except ValueError:
                pass
    threading.Thread(target=reader, daemon=True).start()

    duty, log = 1.0, open(a.log, "a") if a.log else None
    stats = {"samples": 0, "util_sum": 0.0, "util_max": 0.0, "vram_max": 0.0, "duty_sum": 0.0}
    try:
        while psutil.pid_exists(a.pid) and (child is None or child.poll() is None):
            u = last["u"]
            if u > a.cap:
                duty = max(a.min_duty, duty * a.cap / u * 0.97)
            elif u >= 0:
                duty = min(1.0, duty + 0.05)
            procs = tree(a.pid)
            if duty < 0.999:
                set_state(procs, False)
                time.sleep(1.0 - duty)
                set_state(procs, True)
                time.sleep(duty)
            else:
                time.sleep(1.0)
            stats["samples"] += 1; stats["util_sum"] += max(u, 0); stats["duty_sum"] += duty
            stats["util_max"] = max(stats["util_max"], u); stats["vram_max"] = max(stats["vram_max"], last["m"])
            if log:
                log.write(f"{time.strftime('%H:%M:%S')} util={u:.1f} duty={duty:.2f} vram_mb={last['m']/2**20:.0f}\n"); log.flush()
    finally:
        set_state(tree(a.pid), True)
        mon.kill()
        n = max(stats["samples"], 1)
        summary = {"util_avg": stats["util_sum"] / n, "util_max": stats["util_max"],
                   "duty_avg": stats["duty_sum"] / n, "vram_max_mb": stats["vram_max"] / 2**20, "seconds": n}
        print("GOVERNOR " + json.dumps(summary), flush=True)
        if log:
            log.write("SUMMARY " + json.dumps(summary) + "\n")
    if child is not None:
        sys.exit(child.wait())


if __name__ == "__main__":
    main()
