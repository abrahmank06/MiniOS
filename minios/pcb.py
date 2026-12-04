"""Process control blocks and process-table operations."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from typing import Iterable


@dataclass
class Process:
    pid: str
    name: str
    arrival: int
    burst: int
    priority: int = 0
    state: str = "READY"
    parent: str | None = None


class ProcessTable:
    def __init__(self) -> None:
        self.processes: dict[str, Process] = {}
        self.log: list[str] = []

    def reset(self) -> None:
        self.processes.clear()
        self.log.clear()

    def load(self, path: str) -> int:
        # Workload loading models a process table populated by the loader.
        count = 0
        with open(path, "r", newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            required = {"pid", "name", "arrival", "burst", "priority"}
            if not reader.fieldnames or not required.issubset(reader.fieldnames):
                raise ValueError("missing required CSV columns")
            for row in reader:
                pid = str(row["pid"]).strip()
                pid = f"P{pid}" if pid.isdigit() else pid
                arrival = int(row["arrival"])
                burst = int(row["burst"])
                priority = int(row["priority"])
                if burst < 0 or arrival < 0:
                    raise ValueError("arrival and burst must be non-negative")
                self.spawn(pid, row["name"].strip(), arrival, burst, priority)
                count += 1
        return count

    def spawn(self, pid: str, name: str, arrival: int, burst: int, priority: int = 0,
              parent: str | None = None) -> Process:
        if pid in self.processes:
            raise ValueError("process already exists")
        if burst < 0 or arrival < 0:
            raise ValueError("arrival and burst must be non-negative")
        process = Process(pid, name, arrival, burst, priority, "READY", parent)
        self.processes[pid] = process
        self.log.append(f"{pid}: NEW -> READY")
        return process

    def fork(self, pid: str) -> Process:
        if pid not in self.processes:
            raise KeyError("process not found")
        parent = self.processes[pid]
        existing = [int(p[1:]) for p in self.processes if p.startswith("P") and p[1:].isdigit()]
        child_pid = f"P{max(existing, default=0) + 1}"
        return self.spawn(child_pid, parent.name + "-child", parent.arrival,
                          parent.burst, parent.priority, parent.pid)

    def kill(self, pid: str) -> Process:
        if pid not in self.processes:
            raise KeyError("process not found")
        process = self.processes[pid]
        process.state = "TERMINATED"
        self.log.append(f"{pid}: {process.state} -> TERMINATED")
        return process

    def as_list(self) -> list[Process]:
        return list(self.processes.values())


def pid_key(pid: str) -> tuple[int, str]:
    text = str(pid)
    suffix = text[1:] if text.startswith("P") else ""
    return (int(suffix) if suffix.isdigit() else 10**9, text)
