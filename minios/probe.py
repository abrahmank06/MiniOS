"""Linux kernel and process-scheduler probe with real measurements."""

from __future__ import annotations

import csv
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


def run_probe(root: str = ".") -> tuple[Path, Path]:
    # The Linux probe launches pinned children and reads actual /proc and wall-clock observations.
    root_path = Path(root)
    results = root_path / "results"
    results.mkdir(parents=True, exist_ok=True)
    probe_csv = results / "probe.csv"
    system_txt = results / "system.txt"

    system_lines = []
    uname = shutil.which("uname")
    if uname:
        try:
            system_lines.append(subprocess.run([uname, "-r"], check=False, text=True,
                                               capture_output=True).stdout.strip())
        except OSError:
            pass
    for command in (["ps", "-eo", "pid,ni,pri,stat,comm"], ["pstree", "-p"]):
        if shutil.which(command[0]):
            try:
                result = subprocess.run(command, check=False, text=True,
                                        capture_output=True, timeout=5)
                system_lines.append(result.stdout.strip())
            except (OSError, subprocess.TimeoutExpired):
                pass
    system_txt.write_text("\n".join(system_lines) + "\n", encoding="utf-8")

    fieldnames = ["kind", "nice", "child_pid", "wall_ns", "exit_code",
                  "voluntary_ctxt_switches", "nonvoluntary_ctxt_switches",
                  "utime_ticks", "stime_ticks"]
    worker_code = (
        "import os,time,sys; kind=sys.argv[1]; end=time.perf_counter()+0.30; "
        "end=time.perf_counter()+0.30; "
        "exec('while time.perf_counter()<end:\n' + ('pass' if False else ('x=0\nwhile time.perf_counter()<end:\n x=(x*x+1)%1000003' if False else ('time.sleep(0.001)' if kind=='io' else 'x=sum(range(1000))'))))"
    )
    cpu_code = "import time; end=time.perf_counter()+0.30\nwhile time.perf_counter()<end:\n x=sum(range(1000))"
    io_code = "import time; end=time.perf_counter()+0.30\nwhile time.perf_counter()<end:\n time.sleep(0.001)"

    with probe_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for kind, code in (("cpu", cpu_code), ("io", io_code)):
            for nice in (0, 5, 10):
                command = [sys.executable, "-c", code]
                if shutil.which("taskset"):
                    command = ["taskset", "-c", "0"] + command
                if shutil.which("nice"):
                    command = ["nice", "-n", str(nice)] + command
                started = time.perf_counter_ns()
                proc = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                status = Path(f"/proc/{proc.pid}/status")
                stat = Path(f"/proc/{proc.pid}/stat")
                voluntary = ""
                nonvoluntary = ""
                utime = ""
                stime = ""
                while proc.poll() is None:
                    if status.exists():
                        values = {}
                        for line in status.read_text(encoding="utf-8", errors="ignore").splitlines():
                            if ":" in line:
                                key, value = line.split(":", 1)
                                values[key] = value.strip()
                        voluntary = values.get("voluntary_ctxt_switches", voluntary)
                        nonvoluntary = values.get("nonvoluntary_ctxt_switches", nonvoluntary)
                    if stat.exists():
                        tail = stat.read_text(encoding="utf-8", errors="ignore").rsplit(")", 1)[-1].split()
                        if len(tail) >= 15:
                            utime = tail[11]
                            stime = tail[12]
                    time.sleep(0.005)
                exit_code = proc.wait()
                wall_ns = time.perf_counter_ns() - started
                writer.writerow({"kind": kind, "nice": nice, "child_pid": proc.pid,
                                 "wall_ns": wall_ns, "exit_code": exit_code,
                                 "voluntary_ctxt_switches": voluntary,
                                 "nonvoluntary_ctxt_switches": nonvoluntary,
                                 "utime_ticks": utime, "stime_ticks": stime})
    return probe_csv, system_txt
