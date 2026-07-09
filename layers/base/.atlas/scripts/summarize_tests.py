#!/usr/bin/env python3
"""Summarize test-runner output for the evidence gate.

Parses common runners (pytest, jest, go test, cargo test) and prints pass/fail
counts, the failing test names, and the first failure line. Deterministic,
stdlib only. Falls back to a generic pass/fail scan for unknown runners.
(Dossier s6.)

Usage:
  pytest | summarize_tests.py
  summarize_tests.py < test_output.txt
"""
import re
import sys

FAIL_NAME_PATTERNS = [
    re.compile(r"^FAILED\s+(\S+)"),                     # pytest
    re.compile(r"^\s*✕\s+(.+)$"),                       # jest
    re.compile(r"^\s*✗\s+(.+)$"),
    re.compile(r"^--- FAIL:\s+(\S+)"),                  # go test
    re.compile(r"^test\s+(\S+)\s+\.\.\.\s+FAILED"),     # cargo test
]

# Aggregate count patterns, tried in order; first that matches wins.
COUNT_PATTERNS = [
    # pytest: "3 failed, 10 passed in 1.2s"
    (re.compile(r"(\d+)\s+failed.*?(\d+)\s+passed", re.I), ("fail", "pass")),
    (re.compile(r"(\d+)\s+passed", re.I), ("pass",)),
    # jest: "Tests: 2 failed, 8 passed, 10 total"
    (re.compile(r"Tests:\s+(?:(\d+)\s+failed,\s+)?(\d+)\s+passed", re.I),
     ("fail", "pass")),
    # cargo: "test result: FAILED. 8 passed; 2 failed"
    (re.compile(r"(\d+)\s+passed;\s+(\d+)\s+failed", re.I), ("pass", "fail")),
    # go: "ok" / "FAIL" lines counted separately below
]


def main():
    text = sys.stdin.read()
    lines = text.splitlines()

    failing = []
    for line in lines:
        for rx in FAIL_NAME_PATTERNS:
            m = rx.search(line)
            if m:
                name = m.group(1).strip()
                if name not in failing:
                    failing.append(name)

    passed = failed = None
    for rx, keys in COUNT_PATTERNS:
        m = rx.search(text)
        if m:
            vals = {}
            for i, key in enumerate(keys):
                g = m.group(i + 1)
                vals[key] = int(g) if g else 0
            passed = vals.get("pass", passed)
            failed = vals.get("fail", failed)
            break

    if failed is None:
        failed = len(failing) if failing else 0
    if passed is None:
        # go test fallback: count "ok" package lines
        passed = sum(1 for l in lines if re.match(r"^ok\s+", l))

    status = "PASS" if failed == 0 else "FAIL"
    print("TEST SUMMARY")
    print(f"  result: {status}   passed: {passed}   failed: {failed}")
    if failing:
        print("  failing tests:")
        for name in failing[:25]:
            print(f"    - {name}")
        # First failure detail line, if present.
        for line in lines:
            if re.search(r"\b(assert|Error|Expected|panic|thread .* panicked)",
                         line, re.I):
                print(f"  first failure: {line.strip()[:200]}")
                break
    return 0


if __name__ == "__main__":
    sys.exit(main())
