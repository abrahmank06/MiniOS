"""Interactive command shell for MiniOS."""

from __future__ import annotations

import shlex
import sys
from pathlib import Path

from .pcb import ProcessTable
from .scheduler import schedule
from .banker import parse_bankers, safety_check, request_resources
from .memory import ContiguousMemory, Paging, page_replace
from .sync_lab import bounded_buffer, race, dining_philosophers, readers_writers


class ShellError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class MiniOSShell:
    def __init__(self, seed: int | None = None) -> None:
        self.seed = seed
        self.table = ProcessTable()
        self.banker = None
        self.memory = ContiguousMemory()
        self.paging = Paging()

    def execute(self, line: str) -> str:
        try:
            parts = shlex.split(line.strip())
            if not parts:
                return ""
            command = parts[0].lower()
            args = parts[1:]
            return getattr(self, "cmd_" + command.replace("-", "_"))(args)
        except ShellError as error:
            return f"ERR {error.code}: {error.message}"
        except (KeyError, ValueError, OSError) as error:
            return f"ERR INVALID: {error.args[0] if error.args else str(error)}"
        except Exception as error:
            return f"ERR INTERNAL: {str(error)}"

    run = execute

    def cmd_help(self, args: list[str]) -> str:
        return """Commands:
help
load <file>
ps [--tree]
spawn <name> <arrival> <burst> <priority>
kill <pid>
reset
exit
fork <pid>
log
sched <fcfs|sjf|srtf|rr|priority> [quantum]
sync <bounded-buffer|race|philosophers|readers-writers> [threads] [seconds] [--deadlock]
bankers <file>
request <pid> <r1> <r2> ...
detect
mem init <KB>
malloc <pid> <KB> <first|best|worst>
free <pid>
mem
pagesize <bytes>
pagetable <pid> <frame0> <frame1> ...
translate <pid> <logical-address>
pagerep <fifo|lru|opt> <frames> <reference-string>"""

    def cmd_exit(self, args: list[str]) -> str:
        return "EXIT"

    def cmd_reset(self, args: list[str]) -> str:
        self.table.reset()
        self.banker = None
        self.memory.reset(0)
        self.paging = Paging()
        return "OK reset"

    def cmd_load(self, args: list[str]) -> str:
        if len(args) != 1:
            raise ShellError("USAGE", "load <file>")
        count = self.table.load(args[0])
        return f"OK loaded {count} processes"

    def cmd_ps(self, args: list[str]) -> str:
        if args and args != ["--tree"]:
            raise ShellError("USAGE", "ps [--tree]")
        lines = ["PID NAME ARRIVAL BURST PRIORITY STATE"]
        for process in sorted(self.table.processes.values(), key=lambda p: int(p.pid[1:]) if p.pid[1:].isdigit() else 10**9):
            if args == ["--tree"]:
                parent = process.parent or "-"
                lines.append(f"{process.pid} {process.name} {process.arrival} {process.burst} {process.priority} {process.state} parent={parent}")
            else:
                lines.append(f"{process.pid} {process.name} {process.arrival} {process.burst} {process.priority} {process.state}")
        return "\n".join(lines)

    def cmd_spawn(self, args: list[str]) -> str:
        if len(args) != 4:
            raise ShellError("USAGE", "spawn <name> <arrival> <burst> <priority>")
        name, arrival, burst, priority = args
        existing = [int(p[1:]) for p in self.table.processes if p.startswith("P") and p[1:].isdigit()]
        pid = f"P{max(existing, default=0) + 1}"
        process = self.table.spawn(pid, name, int(arrival), int(burst), int(priority))
        return f"OK spawned {process.pid}"

    def cmd_fork(self, args: list[str]) -> str:
        if len(args) != 1:
            raise ShellError("USAGE", "fork <pid>")
        child = self.table.fork(args[0])
        return f"OK forked {child.pid}"

    def cmd_kill(self, args: list[str]) -> str:
        if len(args) != 1:
            raise ShellError("USAGE", "kill <pid>")
        process = self.table.kill(args[0])
        return f"OK killed {process.pid}"

    def cmd_log(self, args: list[str]) -> str:
        return "\n".join(self.table.log) if self.table.log else "OK no transitions"

    def cmd_sched(self, args: list[str]) -> str:
        if not args:
            raise ShellError("USAGE", "sched <algo> [quantum]")
        algorithm = args[0].lower()
        quantum = int(args[1]) if len(args) >= 2 else 1
        if not self.table.processes:
            raise ShellError("NO_PROCESSES", "load or spawn processes first")
        result = schedule(self.table.as_list(), algorithm, quantum)
        gantt = " ".join(f"[{start}-{pid}-{end}]" for start, end, pid in result.gantt)
        lines = [f"GANTT: {gantt}"]
        lines.append("PID CT TAT WT RT")
        for pid in sorted(result.metrics, key=lambda p: int(p[1:]) if p[1:].isdigit() else 10**9):
            m = result.metrics[pid]
            lines.append(f"{pid} {m['CT']} {m['TAT']} {m['WT']} {m['RT']}")
        a = result.averages
        lines.append(f"AVG_WT={a['WT']:.2f} AVG_TAT={a['TAT']:.2f} AVG_RT={a['RT']:.2f} CPU_UTIL={result.cpu_utilization:.2f}% THROUGHPUT={result.throughput:.2f} SWITCHES={result.context_switches}")
        return "\n".join(lines)

    def cmd_sync(self, args: list[str]) -> str:
        if not args:
            raise ShellError("USAGE", "sync <problem> [threads] [seconds]")
        problem = args[0].lower()
        deadlock = "--deadlock" in args
        numeric = [int(value) for value in args[1:] if not value.startswith("--")]
        threads = numeric[0] if len(numeric) >= 1 else (5 if problem == "philosophers" else 4)
        seconds = float(numeric[1]) if len(numeric) >= 2 else 0.5
        if problem == "bounded-buffer":
            events = bounded_buffer(threads, seconds)
        elif problem == "race":
            events = race(threads, seconds)
        elif problem == "philosophers":
            events = dining_philosophers(threads, seconds, deadlock)
        elif problem in {"readers-writers", "readers", "writers"}:
            events = readers_writers(threads, seconds)
        else:
            raise ShellError("UNKNOWN_SYNC", "unknown synchronization problem")
        return "\n".join(events)

    def cmd_bankers(self, args: list[str]) -> str:
        if len(args) != 1:
            raise ShellError("USAGE", "bankers <file>")
        self.banker = parse_bankers(args[0])
        safe, sequence = safety_check(self.banker)
        lines = ["NEED"]
        lines.extend(" ".join(map(str, row)) for row in self.banker.need)
        lines.append("SAFE: <" + ",".join(sequence) + ">" if safe else "UNSAFE")
        return "\n".join(lines)

    def cmd_request(self, args: list[str]) -> str:
        if len(args) < 2:
            raise ShellError("USAGE", "request <pid> <r1> <r2> ...")
        if self.banker is None:
            raise ShellError("NO_BANKER", "load a Banker's file first")
        granted, message, need = request_resources(self.banker, args[0], [int(x) for x in args[1:]])
        if granted:
            return "GRANTED"
        if message == "request exceeds need":
            return "DENIED (exceeds need)"
        if message == "resources unavailable":
            return "DENIED (insufficient available)"
        if message == "request leaves system unsafe":
            return "DENIED (unsafe state)"
        return "DENIED (" + message + ")"

    def cmd_detect(self, args: list[str]) -> str:
        if self.banker is None:
            raise ShellError("NO_BANKER", "load a Banker's file first")
        safe, sequence = safety_check(self.banker)
        return ("NO DEADLOCK SAFE " if safe else "DEADLOCK POSSIBLE") + " ".join(sequence)

    def cmd_mem(self, args: list[str]) -> str:
        if len(args) == 2 and args[0].lower() == "init":
            self.memory.reset(int(args[1]))
            return f"OK memory initialized {args[1]} KB"
        if args:
            raise ShellError("USAGE", "mem [init <KB>]")
        return self.memory.map_text()

    def cmd_malloc(self, args: list[str]) -> str:
        if len(args) != 3:
            raise ShellError("USAGE", "malloc <pid> <KB> <first|best|worst>")
        if self.memory.malloc(args[0], int(args[1]), args[2].lower()):
            return f"OK allocated {args[0]} {args[1]} KB"
        return "ERR NO_FIT: insufficient contiguous memory"

    def cmd_free(self, args: list[str]) -> str:
        if len(args) != 1:
            raise ShellError("USAGE", "free <pid>")
        return f"OK freed {args[0]}" if self.memory.free(args[0]) else f"ERR NOT_ALLOCATED: {args[0]}"

    def cmd_pagesize(self, args: list[str]) -> str:
        if len(args) != 1:
            raise ShellError("USAGE", "pagesize <bytes>")
        self.paging = Paging(int(args[0]))
        return f"OK page size {args[0]} bytes"

    def cmd_pagetable(self, args: list[str]) -> str:
        if len(args) < 2:
            raise ShellError("USAGE", "pagetable <pid> <frame0> ...")
        self.paging.set_table(args[0], [int(x) for x in args[1:]])
        return f"OK page table {args[0]}"

    def cmd_translate(self, args: list[str]) -> str:
        if len(args) != 2:
            raise ShellError("USAGE", "translate <pid> <logical-address>")
        logical = int(args[1])
        page, offset = divmod(logical, self.paging.page_size)
        if args[0] not in self.paging.tables:
            raise ShellError("NO_PAGETABLE", f"no page table for {args[0]}")
        if page >= len(self.paging.tables[args[0]]):
            return "INVALID: page beyond page table"
        frame = self.paging.tables[args[0]][page]
        physical = frame * self.paging.page_size + offset
        return f"PAGE={page} OFFSET={offset} FRAME={frame} PHYSICAL={physical}"

    def cmd_pagerep(self, args: list[str]) -> str:
        if len(args) != 3:
            raise ShellError("USAGE", "pagerep <fifo|lru|opt> <frames> <reference-string>")
        refs = [int(x) for x in args[2].split(",") if x]
        events, faults = page_replace(args[0].lower(), int(args[1]), refs)
        return "\n".join(events + [f"Page Faults={faults}"])


def interactive(shell: MiniOSShell) -> int:
    while True:
        try:
            line = input("minios> ")
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        output = shell.execute(line)
        if output:
            print(output)
        if output == "EXIT":
            return 0
