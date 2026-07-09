#!/usr/bin/env python3
"""Summarize a unified diff for the evidence gate.

Reads a diff on stdin (or from `git diff` when --git is passed) and prints a
compact, deterministic digest: files changed, +/- line counts, a one-line
intent per file, and risk flags (touches CI, deletes files, edits deps). No
network, stdlib only. (Dossier s6.)

Usage:
  git diff | summarize_diff.py
  summarize_diff.py --git            # runs `git diff HEAD` itself
  summarize_diff.py < some.diff
"""
import re
import subprocess
import sys

RISK_RULES = [
    (re.compile(r"(^|/)\.github/|(^|/)\.gitlab-ci|Jenkinsfile|(^|/)\.circleci"),
     "touches CI/CD"),
    (re.compile(r"Dockerfile|docker-compose|\.dockerignore"), "touches Docker"),
    (re.compile(r"package\.json|requirements\.txt|Cargo\.toml|go\.mod|"
                r"pyproject\.toml|Gemfile|pnpm-lock|package-lock|yarn\.lock"),
     "touches dependencies"),
    (re.compile(r"\.env|secrets?|credentials|\.pem$|\.key$"),
     "touches sensitive path"),
]


def read_diff():
    if "--git" in sys.argv[1:]:
        try:
            return subprocess.run(
                ["git", "diff", "HEAD"], capture_output=True, text=True,
                check=False).stdout
        except FileNotFoundError:
            sys.stderr.write("git not found\n")
            return ""
    return sys.stdin.read()


def parse(diff):
    files = {}
    current = None
    for line in diff.splitlines():
        m = re.match(r"^diff --git a/(.+?) b/(.+)$", line)
        if m:
            current = m.group(2)
            files.setdefault(current, {"add": 0, "del": 0, "status": "modified"})
            continue
        if current is None:
            continue
        if line.startswith("new file"):
            files[current]["status"] = "added"
        elif line.startswith("deleted file"):
            files[current]["status"] = "deleted"
        elif line.startswith("rename"):
            files[current]["status"] = "renamed"
        elif line.startswith("+") and not line.startswith("+++"):
            files[current]["add"] += 1
        elif line.startswith("-") and not line.startswith("---"):
            files[current]["del"] += 1
    return files


def risk_flags(files):
    flags = set()
    for path, info in files.items():
        for rx, label in RISK_RULES:
            if rx.search(path):
                flags.add(label)
        if info["status"] == "deleted":
            flags.add("deletes files")
    return sorted(flags)


def main():
    diff = read_diff()
    files = parse(diff)
    if not files:
        print("DIFF SUMMARY: no changes detected.")
        return 0
    total_add = sum(f["add"] for f in files.values())
    total_del = sum(f["del"] for f in files.values())
    print("DIFF SUMMARY")
    print(f"  files changed: {len(files)}   +{total_add} / -{total_del}")
    for path, info in sorted(files.items()):
        print(f"  [{info['status']:8}] +{info['add']:<4} -{info['del']:<4} {path}")
    flags = risk_flags(files)
    if flags:
        print("RISK FLAGS: " + ", ".join(flags))
    else:
        print("RISK FLAGS: none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
