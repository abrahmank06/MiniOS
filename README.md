# MiniOS Lab

MiniOS is an interactive operating-system simulator for the CS 225 Operating Systems course. It combines process management, CPU scheduling, real-thread synchronization, deadlock handling, memory management, Linux kernel validation, and workload analysis in a single Python command-line application.

## Requirements

- Ubuntu 22.04 or 24.04
- Python 3.10 or newer
- Git
- `pytest`
- `taskset`
- `pstree` (`psmisc` package)
- Optional for analysis: `pandas` and `matplotlib`

Ubuntu packages:

```bash
sudo apt update
sudo apt install -y python3 python3-pip psmisc
python3 -m pip install pytest pandas matplotlib
```

Check the environment:

```bash
python3 --version
pytest --version
python3 -c "import pandas, matplotlib; print('analysis dependencies available')"
```

## Setup

```bash
git clone <repository-url>
cd MiniOS
python3 -m minios
```

The shell entry point must be run from the repository root. Core implementation uses only the Python standard library; `pandas` and `matplotlib` are used only by the analysis module.

## Running MiniOS

### Interactive shell

```bash
python3 -m minios
```

The prompt is:

```text
minios>
```

### Script mode

```bash
python3 -m minios --script file.txt
```

The script should contain one MiniOS command per line.

### Reproducible seed mode

```bash
python3 -m minios --seed 42
```

The seed can also be combined with script mode:

```bash
python3 -m minios --script workload.txt --seed 42
```

## Command List

### M0: Shell and process table

| Command | Description |
|---|---|
| `help` | Print available commands and usage. |
| `load <file>` | Load a CSV process workload. |
| `ps` | Print all process control blocks. |
| `spawn <name> <arrival> <burst> <priority>` | Create a process. |
| `kill <pid>` | Terminate a process. |
| `reset` | Reset the current MiniOS state. |
| `exit` | Exit MiniOS. |

Stretch commands:

| Command | Description |
|---|---|
| `ps --tree` | Print process parent/child relationships. |
| `fork <pid>` | Create a child process. |
| `log` | Print process-state transitions. |

### M1: CPU scheduling

```text
sched <algo> [quantum]
```

Algorithms:

- `fcfs`
- `sjf`
- `srtf`
- `rr <quantum>`
- `priority`

Example:

```text
sched fcfs
sched sjf
sched srtf
sched rr 4
sched priority
```

Scheduler output includes a Gantt chart, CT, TAT, WT, RT, average metrics, CPU utilization, throughput, and context switches.

### M2: Synchronization

```text
sync <problem> [threads] [seconds]
```

Examples:

```text
sync bounded-buffer
sync race
sync philosophers 5
sync readers-writers
sync philosophers 5 --deadlock
```

The bounded-buffer, race, and philosopher demonstrations use real Python threads and synchronization primitives.

### M3: Deadlock and Banker's algorithm

```text
bankers <file>
request <pid> <r1> <r2> ...
detect
```

Example:

```text
bankers workloads/bankers.txt
request P1 1 0 2
```

### M4: Memory management

```text
mem init <KB>
malloc <pid> <KB> <first|best|worst>
free <pid>
mem
pagesize <bytes>
pagetable <pid> <frame0> <frame1> <frame2> ...
translate <pid> <logical-address>
pagerep <fifo|lru|opt> <frames> <reference-string>
```

Examples:

```text
mem init 1024
malloc P1 128 first
mem
pagesize 4096
pagetable P1 5 2 7 1
translate P1 9000
```

## Workload Format

Process workloads must be CSV files with a header:

```csv
pid,name,arrival,burst,priority
1,P1,0,5,2
2,P2,1,3,1
3,P3,2,8,4
4,P4,3,6,3
```

Lower priority values indicate higher priority.

Example workload:

```text
load workloads/sample.csv
ps
sched fcfs
```

## Banker's Input Format

```text
available 3 3 2
allocation
0 1 0
2 0 0
3 0 2
2 1 1
0 0 2
max
7 5 3
3 2 2
9 0 2
2 2 2
4 3 3
```

## Linux Validation and Benchmarks

### Run the kernel probe

```bash
python3 -m minios probe
```

This probe is intended for Ubuntu and creates:

- `results/probe.csv` — one row of process measurements per child
- `results/system.txt` — kernel and process-scheduler environment information

### Generate benchmarks

```bash
python3 -m minios bench
```

This writes `results/bench.csv` with seeded CPU-heavy, interactive, and mixed workloads.

### Run analysis

```bash
python3 analysis.py
```

The analysis script reads `results/bench.csv` and writes plots to `results/plots/`.

## Project Structure

```text
minios/
  __main__.py
  shell.py
  pcb.py
  scheduler.py
  sync_lab.py
  banker.py
  memory.py
  probe.py
  bench.py
analysis.py
tests/
workloads/
  sample.csv
  bankers.txt
  secret.csv
results/
  bench.csv
  probe.csv
  system.txt
  plots/
README.md
REPORT.pdf
```

## Implementation Usage Notes

- Scheduling is deterministic and tick-based. `TAT = CT - arrival`, `WT = TAT - burst`, and `RT = first-run - arrival`; tie-breaking is arrival then numeric PID.
- `sched rr` requires a positive quantum. Idle ticks are shown as `IDLE` in Gantt output.
- `load`/`bankers` paths are resolved from the repository root. Seeded benchmark generation does not change scheduler execution timing.
- Synchronization demos use real Python threads and real locks/semaphores. Event counts and timing are scheduling-dependent.
- The Linux probe reports only actual host data; it does not synthesize values. On unsupported hosts, kernel-specific fields may be blank.

## Testing

Run the automated test suite from the repository root:

```bash
pytest -q
```

Run one test file:

```bash
pytest tests/test_scheduler.py -v
```

The project should contain at least 15 automated tests covering shell parsing, process state, scheduling, synchronization, Banker's algorithm, memory management, workload loading, and output formats.

## Team Task Split

| Member | Main responsibilities |
|---|---|
| AbdurRahman Khan 242855 | M0 shell and process table; M1 CPU schedulers |
| Abdul Rafey Arfan 242851| M2 synchronization; M3 deadlock handling; M4 memory management |
| Ahmed Junaid 242843 | M5 Linux probe; M6 benchmarking and analysis; report and plots |

Every team member must understand and be able to explain the full project during the viva. Commit authorship and module ownership are recorded in the contribution statement in `REPORT.pdf`.

## Git and Delivery Requirements

- Commit at least 30 times across at least 8 different days.
- Every member should contribute at least 35% of the commits.
- Avoid single commits containing more than 15% of the final code.
- Commit change requests and tag them `crA` and `crB` when released.
- Tag the final commit:

```bash
git tag final
git push origin --tags
```

The repository is frozen at the final deadline. Any pushes after that deadline are ignored.

## Implementation Rules

- Core logic uses the Python standard library.
- CPU scheduling is tick-driven; the simulator does not use `time.sleep()` as fake execution.
- Synchronization demonstrations use real OS threads and locks/semaphores.
- There is one entry point: `python3 -m minios`.
- Every command-line error returns a structured shell error instead of crashing:

```text
ERR <code>: <message>
```

- Output formats should follow the project specification exactly.
- Tie-breaking is consistent everywhere: earlier arrival, then lower PID.
- Functions longer than 15 lines require a comment identifying the lecture concept implemented.

## Known Limitations

- The synchronization demonstrations may show scheduling-dependent timing in live event logs.
- Linux probe behavior can vary depending on virtualization, CPU availability, permissions, and container restrictions.
- CPU pinning and `os.sched_setscheduler` depend on host policy and may require permitted privileges.
- Stretch features are optional unless assigned by the instructor or implemented as bonuses.

## Deliverables Checklist

- [ ] Interactive shell and script mode
- [ ] Process PCB and workload loading
- [ ] CPU scheduling algorithms and exact metrics
- [ ] Real-thread synchronization demos
- [ ] Banker's algorithm and resource requests
- [ ] Contiguous memory and paging
- [ ] Ubuntu probe results
- [ ] Seeded benchmark CSV
- [ ] Three or more analysis plots
- [ ] Six-page maximum report
- [ ] Secret-workload results and interpretation
- [ ] Change-request notes
- [ ] Contribution statement
- [ ] Automated tests
- [ ] `crA`, `crB`, and `final` tags
