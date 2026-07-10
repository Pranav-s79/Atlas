#!/usr/bin/env python3
"""Shared helpers for the atlas_* scripts. Stdlib-only.

Extracted from atlas_evidence.py / atlas_context.py in v0.3 with zero
behavior change. guard_precommand.py deliberately does NOT import this
module -- the guard stays self-contained so its behavior never shifts
underneath a hook.
"""
import fnmatch
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def run(cmd, cwd=None, input_text=None):
    return subprocess.run(cmd, capture_output=True, text=True, cwd=cwd,
                          input=input_text, check=False)


def py():
    return sys.executable or "python3"


def git_branch(root):
    p = run(["git", "branch", "--show-current"], cwd=root)
    return p.stdout.strip() or None


def git_head_sha(root):
    p = run(["git", "rev-parse", "HEAD"], cwd=root)
    if p.returncode != 0:
        return None
    return p.stdout.strip() or None


def git_status(root):
    # rstrip only: a leading space on the first line is significant in
    # porcelain format (" M path" vs "M  path") -- strip() would mangle the
    # first entry's XY column and shift its path parse by one character.
    p = run(["git", "status", "--porcelain"], cwd=root)
    if p.returncode != 0:
        return None
    return p.stdout.rstrip()


def git_diff_raw(root):
    p = run(["git", "diff", "HEAD"], cwd=root)
    if p.returncode != 0:
        return ""
    return p.stdout


# Porcelain XY status -> session-record status names (data-contracts.md s1).
_STATUS_NAMES = {"A": "added", "M": "modified", "D": "deleted",
                 "R": "renamed", "C": "copied", "U": "unmerged",
                 "?": "added"}


def changed_files_with_status(root):
    """List ``(status_name, path)`` from NUL-delimited porcelain v1.

    NUL delimiters preserve paths containing spaces, quotes, or newlines.
    For rename/copy entries porcelain v1 emits a second NUL-delimited source
    path; the destination is the changed path downstream classification uses.
    """
    p = run([
        "git", "status", "--porcelain=v1", "-z", "--untracked-files=all"
    ], cwd=root)
    if p.returncode != 0 or not p.stdout:
        return []

    entries = []
    records = p.stdout.split("\0")
    index = 0
    while index < len(records):
        record = records[index]
        index += 1
        if not record or len(record) < 4:
            continue
        xy = record[:2]
        path = record[3:]
        code = next((value for value in xy if value != " "), "M")
        if code == "!":
            continue
        if code in ("R", "C") and index < len(records):
            index += 1  # Consume the source path; path is the destination.
        entries.append((_STATUS_NAMES.get(code, "modified"), path))
    return entries


def changed_files(root):
    """Best-effort list of changed file paths from git status --porcelain."""
    return [path for _status, path in changed_files_with_status(root)]


def load_yaml_governance(root, name):
    import atlas_yaml_lite
    path = os.path.join(root, ".atlas", name)
    if not os.path.exists(path):
        return None, f"{name} not found"
    try:
        return atlas_yaml_lite.load_file(path), None
    except atlas_yaml_lite.AtlasYamlError as e:
        return None, f"{name} failed to parse: {e}"


def glob_match(path, pattern):
    """fnmatch a repo-relative path against a '**/'-style pattern, also
    trying the bare filename -- fnmatch treats '**' as literal '*' and a
    top-level file like 'app.py' has no '/' for '**/' to match against."""
    norm = path.replace("\\", "/")
    candidates = [norm, norm.split("/")[-1]]
    stripped_pattern = pattern[3:] if pattern.startswith("**/") else pattern
    for cand in candidates:
        if fnmatch.fnmatch(cand, pattern) or fnmatch.fnmatch(cand, stripped_pattern):
            return True
    return False


def risky_paths_hit(root, files):
    data, err = load_yaml_governance(root, "risk-map.yml")
    if err:
        return [], err
    hits = []
    for f in files:
        for entry in (data.get("paths") or []):
            pattern = entry.get("pattern", "")
            if glob_match(f, pattern):
                hits.append((f, entry.get("risk", "unknown"), entry.get("reason", "")))
    return hits, None


def suggested_tests_hit(root, files):
    data, err = load_yaml_governance(root, "test-map.yml")
    if err:
        return [], err
    suggestions = set()
    for f in files:
        for entry in (data.get("mappings") or []):
            pattern = entry.get("pattern", "")
            if glob_match(f, pattern):
                suggestions.add(entry.get("suggested", ""))
    return sorted(s for s in suggestions if s), None
