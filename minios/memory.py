"""Contiguous allocation and paging memory demonstrations."""

from __future__ import annotations


class ContiguousMemory:
    def __init__(self, size_kb: int = 0) -> None:
        if size_kb < 0:
            raise ValueError("memory size must be non-negative")
        self.size = size_kb
        self.holes: list[list[int]] = [[0, size_kb]] if size_kb else []
        self.allocations: dict[str, list[int]] = {}

    def reset(self, size_kb: int) -> None:
        if size_kb < 0:
            raise ValueError("memory size must be non-negative")
        self.size = size_kb
        self.holes = [[0, size_kb]] if size_kb else []
        self.allocations.clear()

    def malloc(self, pid: str, kb: int, strategy: str = "first") -> bool:
        # Contiguous allocation chooses a hole using first/best/worst-fit policy.
        if kb <= 0:
            raise ValueError("allocation size must be positive")
        if pid in self.allocations:
            raise ValueError("pid already allocated")
        if strategy not in {"first", "best", "worst"}:
            raise ValueError("unknown allocation strategy")
        candidates = [(hole[1] - hole[0], index, hole) for index, hole in enumerate(self.holes)
                      if hole[1] - hole[0] >= kb]
        if not candidates:
            return False
        if strategy == "first":
            chosen = candidates[0]
        elif strategy == "best":
            chosen = min(candidates, key=lambda x: (x[0], x[1]))
        else:
            chosen = max(candidates, key=lambda x: (x[0], -x[1]))
        _, index, hole = chosen
        start = hole[0]
        end = start + kb
        self.allocations[pid] = [start, end]
        if end == hole[1]:
            if start == hole[0]:
                self.holes.pop(index)
            else:
                hole[1] = start
        else:
            if start == hole[0]:
                hole[0] = end
            else:
                self.holes[index:index + 1] = [[hole[0], start], [end, hole[1]]]
        return True

    def free(self, pid: str) -> bool:
        # Free uses coalescing to merge adjacent holes and reduce external fragmentation.
        if pid not in self.allocations:
            return False
        start, end = self.allocations.pop(pid)
        self.holes.append([start, end])
        self.holes.sort(key=lambda h: h[0])
        merged: list[list[int]] = []
        for hole in self.holes:
            if merged and hole[0] <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], hole[1])
            else:
                merged.append(hole[:])
        self.holes = merged
        return True

    def map_text(self) -> str:
        # Memory maps expose allocated ranges, holes, and external fragmentation.
        lines = [f"MEM {self.size} KB"]
        for pid, (start, end) in sorted(self.allocations.items(), key=lambda x: x[1]):
            lines.append(f"ALLOC {pid} {start}-{end} {end - start} KB")
        external = 0
        largest = 0
        for start, end in self.holes:
            hole_size = end - start
            external += hole_size
            largest = max(largest, hole_size)
            lines.append(f"HOLE {start}-{end} {hole_size} KB")
        lines.append(f"EXTERNAL_FRAGMENTATION={external} KB")
        lines.append(f"LARGEST_HOLE={largest} KB")
        return "\n".join(lines)


class Paging:
    def __init__(self, page_size: int = 4096) -> None:
        if page_size <= 0:
            raise ValueError("page size must be positive")
        self.page_size = page_size
        self.tables: dict[str, list[int]] = {}

    def set_table(self, pid: str, frames: list[int]) -> None:
        if any(frame < 0 for frame in frames):
            raise ValueError("frame numbers must be non-negative")
        self.tables[pid] = frames[:]

    def translate(self, pid: str, logical: int) -> int:
        # Paging translates page number and offset through the process page table.
        if pid not in self.tables:
            raise KeyError("page table not found")
        if logical < 0:
            raise ValueError("logical address must be non-negative")
        page, offset = divmod(logical, self.page_size)
        if page >= len(self.tables[pid]):
            raise ValueError("logical address outside page table")
        return self.tables[pid][page] * self.page_size + offset


def page_replace(algorithm: str, frame_count: int, references: list[int]) -> tuple[list[str], int]:
    # Page replacement uses FIFO/LRU/optimal victim selection under finite frames.
    if algorithm not in {"fifo", "lru", "opt"}:
        raise ValueError("unknown replacement algorithm")
    if frame_count <= 0:
        raise ValueError("frame count must be positive")
    frames: list[int] = []
    history: dict[int, list[int]] = {}
    events: list[str] = []
    faults = 0

    for tick, page in enumerate(references):
        if page in frames:
            events.append(f"{tick}:{page}:HIT:{','.join(map(str, frames))}")
            if algorithm == "lru":
                history[page] = history.get(page, []) + [tick]
            continue
        faults += 1
        if len(frames) < frame_count:
            frames.append(page)
        else:
            if algorithm == "fifo":
                victim = frames[0]
            elif algorithm == "lru":
                victim = min(frames, key=lambda p: history.get(p, [-1])[-1])
            else:
                future = {p: (references[tick + 1:].index(p) if p in references[tick + 1:] else 10**9)
                          for p in frames}
                victim = max(frames, key=lambda p: future[p])
            frames[frames.index(victim)] = page
        history.setdefault(page, []).append(tick)
        events.append(f"{tick}:{page}:FAULT:{','.join(map(str, frames))}")
    return events, faults
