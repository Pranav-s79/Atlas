#!/usr/bin/env python3
"""Summarize a noisy log before it reaches the model.

Collapses runs of repeated lines, keeps the first and last N lines, keeps every
ERROR/WARN/FATAL line, and strips common timestamp/UUID noise so caches stay
stable. Deterministic, stdlib only. (Dossier s6.)

Usage:
  cat build.log | summarize_logs.py
  summarize_logs.py --head 20 --tail 20 < build.log
"""
import argparse
import re
import sys

TS = re.compile(
    r"^\s*(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?Z?)\s*")
UUID = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}"
    r"-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
LEVEL = re.compile(r"\b(ERROR|WARN(?:ING)?|FATAL|CRITICAL)\b")


def normalize(line):
    line = TS.sub("", line)
    line = UUID.sub("<uuid>", line)
    return line.rstrip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--head", type=int, default=15)
    ap.add_argument("--tail", type=int, default=15)
    args = ap.parse_args()

    raw = [normalize(l) for l in sys.stdin.read().splitlines()]
    n = len(raw)
    if n == 0:
        print("LOG SUMMARY: empty log.")
        return 0

    # Collapse consecutive duplicates.
    collapsed = []
    for line in raw:
        if collapsed and collapsed[-1][0] == line:
            collapsed[-1][1] += 1
        else:
            collapsed.append([line, 1])

    head_set = set(range(min(args.head, len(collapsed))))
    tail_set = set(range(max(0, len(collapsed) - args.tail), len(collapsed)))
    keep = head_set | tail_set
    for i, (line, _) in enumerate(collapsed):
        if LEVEL.search(line):
            keep.add(i)

    errors = sum(1 for line, c in collapsed if LEVEL.search(line))
    print("LOG SUMMARY")
    print(f"  raw lines: {n}   unique blocks: {len(collapsed)}   "
          f"error/warn lines: {errors}")
    print("  ---")
    last = -1
    for i in sorted(keep):
        if i != last + 1:
            print("  ... (elided) ...")
        line, count = collapsed[i]
        suffix = f"  (x{count})" if count > 1 else ""
        print(f"  {line}{suffix}")
        last = i
    return 0


if __name__ == "__main__":
    sys.exit(main())
