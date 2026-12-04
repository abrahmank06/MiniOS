"""Tick-driven CPU scheduling algorithms and metrics."""

from __future__ import annotations

from dataclasses import dataclass
from .pcb import pid_key


@dataclass
class ScheduleResult:
    gantt: list[tuple[int, int, str]]
    metrics: dict[str, dict[str, int]]
    averages: dict[str, float]
    cpu_utilization: float
    throughput: float
    context_switches: int


def _tidy_gantt(gantt: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    result: list[tuple[int, int, str]] = []
    for start, end, pid in gantt:
        if result and result[-1][1] == start and result[-1][2] == pid:
            result[-1] = (result[-1][0], end, pid)
        else:
            result.append((start, end, pid))
    return result


def _rr_schedule(processes, quantum: int) -> ScheduleResult:
    ids = [str(p.pid) for p in processes]
    burst = {str(p.pid): int(p.burst) for p in processes}
    arrival = {str(p.pid): int(p.arrival) for p in processes}
    remaining = burst.copy()
    ready: list[str] = []
    completed: set[str] = set()
    completion: dict[str, int] = {}
    first_run: dict[str, int] = {}
    gantt: list[tuple[int, int, str]] = []
    time = 0

    while len(completed) < len(ids):
        for pid in sorted(ids, key=lambda p: (arrival[p], pid_key(p)[0], pid_key(p)[1])):
            if arrival[pid] == time and pid not in ready and pid not in completed:
                ready.append(pid)
        if not ready:
            gantt.append((time, time + 1, "IDLE"))
            time += 1
            continue
        pid = ready.pop(0)
        run = min(quantum, remaining[pid])
        if pid not in first_run:
            first_run[pid] = time
        gantt.append((time, time + run, pid))
        remaining[pid] -= run
        time += run
        for newcomer in sorted(ids, key=lambda p: (arrival[p], pid_key(p)[0], pid_key(p)[1])):
            if arrival[newcomer] <= time and arrival[newcomer] > time - run:
                if newcomer not in ready and newcomer not in completed and newcomer != pid:
                    ready.append(newcomer)
        if remaining[pid] == 0:
            completed.add(pid)
            completion[pid] = time
        else:
            ready.append(pid)

    gantt = _tidy_gantt(gantt)
    makespan = max((end for _, end, _ in gantt), default=0)
    busy = sum(end - start for start, end, pid in gantt if pid != "IDLE")
    metrics: dict[str, dict[str, int]] = {}
    for pid in ids:
        ct = completion[pid]; tat = ct - arrival[pid]; wt = tat - burst[pid]; rt = first_run[pid] - arrival[pid]
        metrics[pid] = {"CT": ct, "TAT": tat, "WT": wt, "RT": rt}
    avg = lambda key: sum(v[key] for v in metrics.values()) / len(ids) if ids else 0.0
    switches = sum(gantt[i][2] != gantt[i - 1][2] for i in range(1, len(gantt)))
    return ScheduleResult(gantt, metrics, {"TAT": avg("TAT"), "WT": avg("WT"), "RT": avg("RT"), "CT": avg("CT")},
                          busy / makespan * 100 if makespan else 0.0,
                          len(ids) / makespan if makespan else 0.0, switches)


def schedule(processes, algorithm: str, quantum: int = 1) -> ScheduleResult:
    """Simulate non-preemptive or preemptive ready queues one tick at a time."""
    # CPU scheduling lecture concepts: ready queue selection, preemption, and aging-independent tie-breaking.
    algo = algorithm.lower()
    if algo not in {"fcfs", "sjf", "srtf", "rr", "priority"}:
        raise ValueError("unknown algorithm")
    if algo == "rr" and quantum <= 0:
        raise ValueError("quantum must be positive")
    if algo == "rr":
        return _rr_schedule(processes, quantum)

    remaining = {str(p.pid): int(p.burst) for p in processes}
    arrival = {str(p.pid): int(p.arrival) for p in processes}
    original = {str(p.pid): int(p.burst) for p in processes}
    priority = {str(p.pid): int(p.priority) for p in processes}
    ids = list(remaining)
    completed = set()
    completion: dict[str, int] = {}
    first_run: dict[str, int] = {}
    gantt: list[tuple[int, int, str]] = []
    ready: list[str] = []
    rr_queue: list[str] = []
    rr_used = 0
    current: str | None = None
    time = 0
    context_switches = 0

    while len(completed) < len(ids):
        for pid in ids:
            if arrival[pid] == time and pid not in completed:
                if algo == "rr":
                    rr_queue.append(pid)
                else:
                    ready.append(pid)

        if algo == "rr":
            if not rr_queue:
                gantt.append((time, time + 1, "IDLE"))
                time += 1
                continue
            if current is None:
                current = rr_queue.pop(0)
                rr_used = 0
            if current not in first_run:
                first_run[current] = time
            gantt.append((time, time + 1, current))
            remaining[current] -= 1
            rr_used += 1
            if remaining[current] == 0:
                completed.add(current)
                completion[current] = time + 1
                current = None
                rr_used = 0
            elif rr_used == quantum:
                rr_queue.append(current)
                current = None
                rr_used = 0
            time += 1
            continue

        if algo == "srtf":
            candidates = [p for p in ready if p not in completed]
            chosen = min(candidates, key=lambda p: (remaining[p], arrival[p], pid_key(p)[0], pid_key(p)[1])) if candidates else None
            if chosen is not None:
                current = chosen
                ready.remove(chosen)
        elif current is None:
            candidates = [p for p in ready if p not in completed]
            if candidates:
                if algo == "fcfs":
                    key = lambda p: (arrival[p], pid_key(p)[0], pid_key(p)[1])
                elif algo == "sjf":
                    key = lambda p: (original[p], arrival[p], pid_key(p)[0], pid_key(p)[1])
                else:
                    key = lambda p: (priority[p], arrival[p], pid_key(p)[0], pid_key(p)[1])
                current = min(candidates, key=key)
                ready.remove(current)

        if current is None:
            gantt.append((time, time + 1, "IDLE"))
            time += 1
            continue

        if current not in first_run:
            first_run[current] = time
        gantt.append((time, time + 1, current))
        remaining[current] -= 1

        if algo == "srtf":
            ready.append(current)

        if remaining[current] == 0:
            completed.add(current)
            completion[current] = time + 1
            if algo == "srtf":
                ready.remove(current)
            current = None
        else:
            if algo not in {"srtf"}:
                pass
        time += 1

    gantt = _tidy_gantt(gantt)
    makespan = max((end for _, end, _ in gantt), default=0)
    busy = sum(end - start for start, end, pid in gantt if pid != "IDLE")

    metrics: dict[str, dict[str, int]] = {}
    for pid in ids:
        ct = completion[pid]
        tat = ct - arrival[pid]
        wt = tat - original[pid]
        rt = first_run[pid] - arrival[pid]
        metrics[pid] = {"CT": ct, "TAT": tat, "WT": wt, "RT": rt}

    switches = 0
    for index in range(1, len(gantt)):
        if gantt[index][2] != gantt[index - 1][2]:
            switches += 1

    averages = {
        "TAT": sum(v["TAT"] for v in metrics.values()) / len(ids) if ids else 0.0,
        "WT": sum(v["WT"] for v in metrics.values()) / len(ids) if ids else 0.0,
        "RT": sum(v["RT"] for v in metrics.values()) / len(ids) if ids else 0.0,
        "CT": sum(v["CT"] for v in metrics.values()) / len(ids) if ids else 0.0,
    }
    return ScheduleResult(
        gantt=gantt,
        metrics=metrics,
        averages=averages,
        cpu_utilization=(busy / makespan * 100.0) if makespan else 0.0,
        throughput=(len(ids) / makespan if makespan else 0.0),
        context_switches=switches,
    )
