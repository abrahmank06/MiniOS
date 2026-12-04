"""Command-line entry point for python3 -m minios."""

from __future__ import annotations

import argparse
import sys

from .shell import MiniOSShell, interactive
from .probe import run_probe
from .bench import generate_benchmarks


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python3 -m minios")
    parser.add_argument("--script", metavar="FILE")
    parser.add_argument("--seed", metavar="N", type=int)
    parser.add_argument("command", nargs="?", choices=["probe", "bench"])
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "probe":
        probe_csv, system_txt = run_probe(".")
        print(f"Wrote {probe_csv}")
        print(f"Wrote {system_txt}")
        return 0
    if args.command == "bench":
        bench = generate_benchmarks(".", seed=args.seed if args.seed is not None else 42)
        print(f"Wrote {bench}")
        return 0

    shell = MiniOSShell(seed=args.seed)
    if args.script:
        try:
            with open(args.script, "r", encoding="utf-8") as handle:
                for raw in handle:
                    line = raw.strip()
                    if not line or line.startswith("#"):
                        continue
                    output = shell.execute(line)
                    if output:
                        print(output)
                    if output == "EXIT":
                        break
        except OSError as error:
            print(f"ERR SCRIPT: {error}")
            return 1
        return 0
    return interactive(shell)


if __name__ == "__main__":
    raise SystemExit(main())
