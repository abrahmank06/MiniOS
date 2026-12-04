"""Real-thread synchronization demonstrations."""

from __future__ import annotations

import threading
import time


def bounded_buffer(threads: int = 4, seconds: float = 1.0) -> list[str]:
    # Producer-consumer uses real mutex and empty/full semaphores for bounded capacity.
    buffer: list[int] = []
    mutex = threading.Lock()
    empty = threading.Semaphore(5)
    full = threading.Semaphore(0)
    events: list[str] = []
    stop = threading.Event()

    def producer(index: int) -> None:
        item = 0
        while not stop.is_set():
            item += 1
            empty.acquire()
            with mutex:
                value = (index * 1000) + item
                buffer.append(value)
                events.append(f"P{index} produced {value}")
            full.release()
            time.sleep(0.002)

    def consumer(index: int) -> None:
        while not stop.is_set():
            if not full.acquire(timeout=0.01):
                continue
            with mutex:
                value = buffer.pop(0)
                events.append(f"C{index} consumed {value}")
            empty.release()

    workers = []
    for i in range(max(1, threads)):
        workers.append(threading.Thread(target=producer, args=(i,), daemon=True))
        workers.append(threading.Thread(target=consumer, args=(i,), daemon=True))
    for worker in workers:
        worker.start()
    time.sleep(max(0.0, seconds))
    stop.set()
    for worker in workers:
        worker.join(timeout=0.05)
    return events[:100] + [f"bounded-buffer: produced/consumed events={len(events)}"]


def race(threads: int = 2, seconds: float = 1.0) -> list[str]:
    # The race first omits a mutex, then repeats with a real lock for comparison.
    count = max(1, threads)
    iterations = 1_000_000
    unlocked = [0]

    def unlocked_worker() -> None:
        for _ in range(iterations):
            value = unlocked[0]
            unlocked[0] = value + 1

    workers = [threading.Thread(target=unlocked_worker, daemon=True) for _ in range(count)]
    for thread in workers:
        thread.start()
    for thread in workers:
        thread.join(timeout=max(0.0, seconds) if seconds > 0 else 1.0)
    expected = count * iterations
    wrong = unlocked[0]

    locked = [0]
    lock = threading.Lock()

    def locked_worker() -> None:
        for _ in range(iterations):
            with lock:
                locked[0] += 1

    workers = [threading.Thread(target=locked_worker, daemon=True) for _ in range(count)]
    for thread in workers:
        thread.start()
    for thread in workers:
        thread.join(timeout=max(1.0, seconds))
    return [f"race without lock: final={wrong} expected={expected} lost={expected - wrong}",
            f"race with lock: final={locked[0]} expected={expected}"]


def dining_philosophers(threads: int = 5, seconds: float = 1.0, deadlock: bool = False) -> list[str]:
    # Dining philosophers demonstrates fork locks and optional all-left-first deadlock behavior.
    count = max(1, min(threads, 20))
    forks = [threading.Lock() for _ in range(count)]
    events: list[str] = []
    stop = threading.Event()

    def philosopher(index: int) -> None:
        left = index
        right = (index + 1) % count
        while not stop.is_set():
            if deadlock:
                left_lock = forks[left]
                right_lock = forks[right]
            else:
                left_lock, right_lock = (forks[left], forks[right]) if index % 2 == 0 else (forks[right], forks[left])
            if left_lock.acquire(timeout=0.05):
                if right_lock.acquire(timeout=0.05):
                    events.append(f"P{index} eating")
                    time.sleep(0.001)
                    right_lock.release()
                left_lock.release()
            time.sleep(0.001)

    workers = [threading.Thread(target=philosopher, args=(i,), daemon=True) for i in range(count)]
    for worker in workers:
        worker.start()
    time.sleep(max(0.0, seconds))
    stop.set()
    for worker in workers:
        worker.join(timeout=0.1)
    return events[:100] + [f"philosophers: threads={count} eating_events={len(events)} deadlock={deadlock}"]


def readers_writers(threads: int = 4, seconds: float = 0.5) -> list[str]:
    read_lock = threading.Lock()
    data = [0]
    events: list[str] = []

    def reader(index: int) -> None:
        deadline = time.monotonic() + max(0.0, seconds)
        while time.monotonic() < deadline:
            with read_lock:
                events.append(f"R{index} read {data[0]}")
            time.sleep(0.001)

    def writer(index: int) -> None:
        deadline = time.monotonic() + max(0.0, seconds)
        while time.monotonic() < deadline:
            with read_lock:
                data[0] += 1
                events.append(f"W{index} wrote {data[0]}")
            time.sleep(0.002)

    workers = []
    for i in range(max(1, threads)):
        workers.append(threading.Thread(target=reader, args=(i,), daemon=True))
    for i in range(max(1, threads // 2)):
        workers.append(threading.Thread(target=writer, args=(i,), daemon=True))
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=seconds + 1)
    return events[:100] + [f"readers-writers: events={len(events)}"]
