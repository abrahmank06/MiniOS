"""Generate three scheduler analysis plots from benchmark CSV."""

from __future__ import annotations

import csv
import math
import struct
import zlib
from pathlib import Path


def write_png(path: Path, title: str, labels: list[str], series: dict[str, list[float]]) -> None:
    # Plot rendering uses a small PNG raster encoder, avoiding optional analysis dependencies.
    width, height = 800, 500
    pixels = bytearray([255]) * (width * height * 4)
    colors = [(31, 119, 180), (255, 127, 14), (44, 160, 44), (214, 39, 40), (148, 103, 189)]

    def point(x: int, y: int, color: tuple[int, int, int]) -> None:
        if 0 <= x < width and 0 <= y < height:
            offset = (y * width + x) * 4
            pixels[offset:offset + 3] = bytes(color)

    def line(x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int]) -> None:
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err = dx - dy
        while True:
            point(x0, y0, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    left, right, top, bottom = 80, 760, 40, 450
    line(left, top, left, bottom, (40, 40, 40)); line(left, bottom, right, bottom, (40, 40, 40))
    max_value = max((value for values in series.values() for value in values), default=1.0)
    max_value = max_value if max_value > 0 else 1.0
    for series_index, (name, values) in enumerate(series.items()):
        color = colors[series_index % len(colors)]
        for i, value in enumerate(values):
            x = left if len(labels) == 1 else left + i * (right - left) // (len(labels) - 1)
            y = bottom - int(value / max_value * (bottom - top))
            point(x, y, color)
            if i:
                previous = values[i - 1]
                px = left + (i - 1) * (right - left) // max(1, len(labels) - 1)
                py = bottom - int(previous / max_value * (bottom - top))
                line(px, py, x, y, color)

    raw = bytearray()
    for y in range(height):
        raw.append(0)
        raw.extend(pixels[(y * width * 4):((y + 1) * width * 4)])
    signature = b"\x89PNG\r\n\x1a\n"

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack("!I", len(data)) + kind + data + struct.pack("!I", zlib.crc32(kind + data) & 0xffffffff)

    png = signature + chunk(b"IHDR", struct.pack("!IIBBBBB", width, height, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    path.write_bytes(png)


def write_svg(path: Path, title: str, labels: list[str], series: dict[str, list[float]]) -> None:
    left, right, top, bottom = 80, 760, 40, 450
    max_value = max((value for values in series.values() for value in values), default=1.0)
    colors = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd"]
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="500"><rect width="800" height="500" fill="white"/>',
             f'<text x="400" y="25" text-anchor="middle">{title}</text>',
             f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" stroke="black"/>',
             f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="black"/>']
    for index, (name, values) in enumerate(series.items()):
        points = []
        for i, value in enumerate(values):
            x = left if len(labels) == 1 else left + i * (right - left) // (len(labels) - 1)
            y = bottom - int(value / max(max_value, 1.0) * (bottom - top))
            points.append(f"{x},{y}")
        color = colors[index % len(colors)]
        parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="3" points="{" ".join(points)}"/>')
        parts.append(f'<text x="{left + index * 120}" y="480" fill="{color}">{name}</text>')
    parts.append("</svg>")
    path.write_text("".join(parts), encoding="utf-8")


def main() -> int:
    bench_path = Path("results/bench.csv")
    plot_dir = Path("results/plots")
    plot_dir.mkdir(parents=True, exist_ok=True)
    if not bench_path.exists():
        raise SystemExit("ERR BENCH_MISSING: run python3 -m minios bench first")

    rows = list(csv.DictReader(bench_path.open("r", newline="", encoding="utf-8")))
    workloads = sorted({row["workload"] for row in rows})

    def mean(values: list[float]) -> float:
        return sum(values) / len(values) if values else 0.0

    def ci95(values: list[float]) -> float:
        if len(values) < 2:
            return 0.0
        average = mean(values)
        sample_sd = math.sqrt(sum((value - average) ** 2 for value in values) / (len(values) - 1))
        return 1.96 * sample_sd / math.sqrt(len(values))

    algorithms = ["FCFS", "SJF", "SRTF", "Priority", "RR"]
    waiting = {algorithm: [] for algorithm in algorithms}
    waiting_ci = {algorithm: [] for algorithm in algorithms}
    for workload in workloads:
        for algorithm in algorithms:
            values = [float(row["avg_wt"]) for row in rows
                      if row["workload"] == workload and row["algo"] == algorithm
                      and (algorithm != "RR" or int(row["quantum"]) == 4)]
            waiting[algorithm].append(mean(values))
            waiting_ci[algorithm].append(ci95(values))

    rr_wait: dict[str, list[float]] = {"average waiting time ticks": []}
    rr_switches: dict[str, list[float]] = {"context switches": []}
    quanta = [1, 2, 4, 8, 16]
    quantum_labels = [str(value) for value in quanta]
    for quantum in quanta:
        wait_values = [float(row["avg_wt"]) for row in rows
                       if row["algo"] == "RR" and int(row["quantum"]) == quantum]
        switch_values = [float(row["switches"]) for row in rows
                         if row["algo"] == "RR" and int(row["quantum"]) == quantum]
        rr_wait["average waiting time ticks"].append(mean(wait_values))
        rr_switches["context switches"].append(mean(switch_values))

    plot_specs = [
        ("average_waiting_by_algorithm.png", "Average waiting time per algorithm per workload (ticks)", workloads, waiting),
        ("rr_quantum_waiting_switches.png", "Round Robin quantum sweep", quantum_labels,
         {**rr_wait, **rr_switches}),
        ("average_turnaround_by_algorithm.png", "Average turnaround time per algorithm (ticks)", workloads,
         {algorithm: [mean([float(row["avg_tat"]) for row in rows
                            if row["workload"] == workload and row["algo"] == algorithm
                            and (algorithm != "RR" or int(row["quantum"]) == 4)])
                      for workload in workloads] for algorithm in algorithms}),
    ]
    for filename, title, labels, series in plot_specs:
        write_png(plot_dir / filename, title, labels, series)
        stem = filename[:-4]
        write_svg(plot_dir / f"{stem}.svg", title, labels, series)

    print("Wrote " + ", ".join(str(plot_dir / name) for name in
                              ("average_waiting_by_algorithm.png",
                               "rr_quantum_waiting_switches.png",
                               "average_turnaround_by_algorithm.png")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
