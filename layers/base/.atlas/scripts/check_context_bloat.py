#!/usr/bin/env python3
"""Enforce Atlas token/size budgets on instruction files.

Walks an installed Atlas tree and fails (exit 1) when any file exceeds its
line budget. Token budget is approximated as words * 1.3 (stdlib only, no
tokenizer download). Warnings do not fail the run. (Dossier s6 token policy.)

Budgets (lines):
  CLAUDE.md / AGENTS.md ..... 150
  SKILL.md body ............. 150   (~2.5k tokens)
  rule file ................. 40
  agent body ................ 60

Usage:
  check_context_bloat.py [ROOT]      # ROOT defaults to cwd
  check_context_bloat.py --warn-only [ROOT]
"""
import os
import sys

BUDGETS = [
    # (matcher(relpath, name) -> bool, line_limit, token_limit, label)
    (lambda rel, name: name in ("CLAUDE.md", "AGENTS.md"), 150, 2600, "instruction"),
    (lambda rel, name: name == "SKILL.md", 150, 2600, "skill"),
    (lambda rel, name: "/rules/" in rel.replace("\\", "/") and name.endswith(".md"),
     40, 700, "rule"),
    (lambda rel, name: "/agents/" in rel.replace("\\", "/") and name.endswith(".md"),
     60, 1000, "agent"),
]


def approx_tokens(text):
    return int(len(text.split()) * 1.3)


def classify(rel, name):
    for matcher, lines, tokens, label in BUDGETS:
        if matcher(rel, name):
            return lines, tokens, label
    return None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    warn_only = "--warn-only" in sys.argv[1:]
    root = args[0] if args else os.getcwd()

    failures = []
    checked = 0
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root)
            budget = classify("/" + rel.replace("\\", "/"), name)
            if not budget:
                continue
            line_limit, token_limit, label = budget
            try:
                with open(full, encoding="utf-8") as fh:
                    text = fh.read()
            except (OSError, UnicodeDecodeError):
                continue
            checked += 1
            n_lines = text.count("\n") + 1
            n_tokens = approx_tokens(text)
            if n_lines > line_limit or n_tokens > token_limit:
                failures.append(
                    f"  [{label}] {rel}: {n_lines} lines "
                    f"(limit {line_limit}), ~{n_tokens} tokens "
                    f"(limit {token_limit})")

    print(f"CONTEXT BLOAT CHECK: {checked} file(s) checked, "
          f"{len(failures)} over budget")
    for f in failures:
        print(f)
    if failures and not warn_only:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
