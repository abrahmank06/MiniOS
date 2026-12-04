"""Banker's deadlock avoidance implementation."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class BankerState:
    available: list[int]
    allocation: list[list[int]]
    maximum: list[list[int]]
    process_ids: list[str]

    @property
    def need(self) -> list[list[int]]:
        return [[self.maximum[i][j] - self.allocation[i][j]
                 for j in range(len(self.available))]
                for i in range(len(self.process_ids))]


def parse_bankers(path: str) -> BankerState:
    # Parsing separates input data from the Banker's safety simulation.
    lines = []
    for raw in open(path, "r", encoding="utf-8"):
        line = raw.strip()
        if line and not line.startswith("#"):
            lines.append(line)

    values: dict[str, list[list[int]]] = {}
    available: list[int] | None = None
    section: str | None = None
    allocation: list[list[int]] = []
    maximum: list[list[int]] = []
    pid_names: list[str] = []

    for line in lines:
        lower = line.lower()
        if lower.startswith("available"):
            available = [int(x) for x in line.split()[1:]]
        elif lower == "allocation":
            section = "allocation"
        elif lower == "max":
            section = "max"
        elif lower.startswith("processes"):
            pid_names = line.split()[1:]
        elif section:
            values.setdefault(section, []).append([int(x) for x in line.split()])
            if section == "allocation":
                allocation.append([int(x) for x in line.split()])
            else:
                maximum.append([int(x) for x in line.split()])

    if available is None:
        raise ValueError("missing available resources")
    if not allocation or not maximum:
        raise ValueError("missing allocation or max table")
    if len(allocation) != len(maximum):
        raise ValueError("allocation and max row counts differ")
    if pid_names and len(pid_names) != len(allocation):
        raise ValueError("process count differs from table row count")
    if not pid_names:
        pid_names = [f"P{i + 1}" for i in range(len(allocation))]
    if any(len(row) != len(available) for row in allocation + maximum):
        raise ValueError("resource column count differs")
    if any(allocation[i][j] > maximum[i][j] for i in range(len(allocation)) for j in range(len(available))):
        raise ValueError("allocation exceeds maximum")
    return BankerState(available, allocation, maximum, pid_names)


def safety_check(state: BankerState) -> tuple[bool, list[str]]:
    # Banker's algorithm maintains a work vector and searches for a safe process sequence.
    work = list(state.available)
    need = state.need
    finish = [False] * len(state.process_ids)
    sequence: list[str] = []

    while len(sequence) < len(state.process_ids):
        found = None
        for i, pid in enumerate(state.process_ids):
            if not finish[i] and all(need[i][j] <= work[j] for j in range(len(work))):
                found = i
                break
        if found is None:
            return False, sequence
        finish[found] = True
        sequence.append(state.process_ids[found])
        for j in range(len(work)):
            work[j] += state.allocation[found][j]
    return True, sequence


def request_resources(state: BankerState, pid: str, request: list[int]) -> tuple[bool, str, list[list[int]]]:
    # Resource-request rule: validate, tentatively allocate, then retain it only in a safe state.
    if pid not in state.process_ids:
        return False, "process not found", state.need
    i = state.process_ids.index(pid)
    if len(request) != len(state.available):
        return False, "request length differs from resource count", state.need
    need = state.need
    if any(request[j] > need[i][j] for j in range(len(request))):
        return False, "request exceeds need", need
    if any(request[j] > state.available[j] for j in range(len(request))):
        return False, "resources unavailable", need

    trial_available = list(state.available)
    trial_allocation = [row[:] for row in state.allocation]
    for j in range(len(request)):
        trial_available[j] -= request[j]
        trial_allocation[i][j] += request[j]
    trial = BankerState(trial_available, trial_allocation, state.maximum, state.process_ids)
    safe, sequence = safety_check(trial)
    if not safe:
        return False, "request leaves system unsafe", need
    state.available = trial_available
    state.allocation = trial_allocation
    return True, "request granted; safe sequence: " + " ".join(sequence), state.need
