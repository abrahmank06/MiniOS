import csv
import tempfile
from pathlib import Path

import pytest

from minios.pcb import Process, ProcessTable
from minios.scheduler import schedule
from minios.shell import MiniOSShell
from minios.banker import parse_bankers, safety_check, request_resources
from minios.memory import ContiguousMemory, Paging, page_replace
from minios.sync_lab import bounded_buffer, race, dining_philosophers, readers_writers


def sample():
    return [Process("P1", "P1", 0, 5, 2), Process("P2", "P2", 1, 3, 1)]


def test_spawn_and_kill():
    table = ProcessTable(); p = table.spawn("P1", "A", 0, 4, 2)
    assert p.state == "READY"; assert table.kill("P1").state == "TERMINATED"


def test_load_csv():
    table = ProcessTable(); assert table.load("workloads/sample.csv") == 4


def test_duplicate_spawn():
    table = ProcessTable(); table.spawn("P1", "A", 0, 2)
    with pytest.raises(ValueError): table.spawn("P1", "B", 0, 2)


def test_fcfs_metrics():
    r = schedule(sample(), "fcfs")
    assert r.metrics["P1"] == {"CT": 5, "TAT": 5, "WT": 0, "RT": 0}
    assert r.metrics["P2"] == {"CT": 8, "TAT": 7, "WT": 4, "RT": 4}


def test_sjf():
    r = schedule(sample(), "sjf")
    assert r.metrics["P2"]["CT"] == 8


def test_srtf_preemption():
    ps = [Process("P1", "A", 0, 8), Process("P2", "B", 1, 2)]
    r = schedule(ps, "srtf")
    assert r.metrics["P2"]["RT"] == 0


def test_round_robin():
    r = schedule(sample(), "rr", 2)
    assert r.metrics["P1"]["TAT"] == 8


def test_priority_lower_value():
    ps = [Process("P1", "A", 0, 3, 5), Process("P2", "B", 0, 2, 1)]
    r = schedule(ps, "priority")
    assert r.gantt[0][2] == "P2"


def test_idle_gap():
    ps = [Process("P1", "A", 2, 1)]
    r = schedule(ps, "fcfs")
    assert r.gantt[0][2] == "IDLE"


def test_shell_help_error_format():
    shell = MiniOSShell()
    assert shell.execute("help").startswith("Commands:")
    assert shell.execute("spawn bad").startswith("ERR USAGE:")


def test_shell_spawn_ps_reset():
    shell = MiniOSShell(); assert shell.execute("spawn A 0 3 1").startswith("OK")
    assert "P1" in shell.execute("ps"); assert shell.execute("reset") == "OK reset"


def test_bounded_buffer_real_thread():
    events = bounded_buffer(2, 0.02)
    assert any("produced" in e for e in events)


def test_race_real_thread():
    text = " ".join(race(2, 1.0)); assert "final=" in text


def test_philosophers_real_thread():
    text = " ".join(dining_philosophers(5, 0.02, False)); assert "eating_events=" in text


def test_readers_writers_real_thread():
    text = " ".join(readers_writers(2, 0.02)); assert "readers-writers" in text


def test_bankers_file_and_safety():
    state = parse_bankers("workloads/bankers.txt")
    safe, sequence = safety_check(state)
    assert safe and len(sequence) == 5


def test_bankers_request():
    state = parse_bankers("workloads/bankers.txt")
    granted, message, _ = request_resources(state, "P1", [1, 0, 2])
    assert not granted


def test_contiguous_alloc_free_coalesce():
    mem = ContiguousMemory(100); assert mem.malloc("P1", 20, "first")
    assert mem.free("P1"); assert mem.holes == [[0, 100]]


def test_paging_translation():
    paging = Paging(4096); paging.set_table("P1", [5, 2, 7])
    assert paging.translate("P1", 9000) == 7 * 4096 + (9000 - 2 * 4096)


def test_page_replacement_faults():
    events, faults = page_replace("fifo", 2, [1, 2, 1, 3])
    assert faults == 3
