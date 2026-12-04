"""Seeded benchmark workload generation and scheduler measurement."""

from __future__ import annotations

import csv
import random
from pathlib import Path

from .pcb import Process
from .scheduler import schedule


def generate_benchmarks(root: str = ".", seed: int = 42, rows_per_type: int = 50) -> Path:
    # Benchmark generation creates reproducible workload classes and comparable scheduler samples.
    output = Path(root) / "results" / "bench.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["workload", "seed", "algo", "quantum", "avg_wt", "avg_tat", "avg_rt",
                  "cpu_util", "throughput", "switches"]
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for workload_index, workload in enumerate(("cpu-heavy", "interactive", "mixed")):
            for current_seed in range(seed, seed + 10):
                rng = random.Random(current_seed + workload_index * 10000)
                processes: list[Process] = []
                for pid_number in range(1, 51):
                    arrival = rng.randint(0, 100)
                    if workload == "cpu-heavy":
                        burst = rng.randint(20, 100)
                    elif workload == "interactive":
                        burst = rng.randint(1, 10)
                    elif rng.random() < 0.8:
                        burst = rng.randint(1, 12)
                    else:
                        burst = rng.randint(40, 100)
                    priority = rng.randint(1, 5)
                    processes.append(Process(f"P{pid_number}", f"P{pid_number}", arrival, burst, priority))

                algorithms = (("FCFS", "fcfs", 0), ("SJF", "sjf", 0), ("SRTF", "srtf", 0),
                              ("Priority", "priority", 0))
                for algo_name, algo, quantum in algorithms:
                    result = schedule(processes, algo, 1)
                    writer.writerow({"workload": workload, "seed": current_seed, "algo": algo_name,
                                     "quantum": quantum, "avg_wt": round(result.averages["WT"], 6),
                                     "avg_tat": round(result.averages["TAT"], 6),
                                     "avg_rt": round(result.averages["RT"], 6),
                                     "cpu_util": round(result.cpu_utilization, 6),
                                     "throughput": round(result.throughput, 6),
                                     "switches": result.context_switches})
                for quantum in (1, 2, 4, 8, 16):
                    result = schedule(processes, "rr", quantum)
                    writer.writerow({"workload": workload, "seed": current_seed, "algo": "RR",
                                     "quantum": quantum, "avg_wt": round(result.averages["WT"], 6),
                                     "avg_tat": round(result.averages["TAT"], 6),
                                     "avg_rt": round(result.averages["RT"], 6),
                                     "cpu_util": round(result.cpu_utilization, 6),
                                     "throughput": round(result.throughput, 6),
                                     "switches": result.context_switches})
    return output
