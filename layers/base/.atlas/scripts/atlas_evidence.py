#!/usr/bin/env python3
"""Atlas evidence -- generates the evidence artifact required before any
push, deploy, publish, or release.

This command does NOT push, deploy, or publish anything. It only produces
`.atlas/evidence/evidence-latest.md`, which `guard_precommand.py` looks for
and validates (via a content hash) before allowing a gated command through
with --allow-gated.

The artifact includes: timestamp, git branch, git status, a diff summary
(via summarize_diff.py), a test summary (if test output is piped in or a
common test-output file is found), changed risky paths (from risk-map.yml),
suggested tests (from test-map.yml), known warnings, the exact command being
requested (if provided), and an explicit approval checklist.

Usage:
  python atlas_evidence.py [ROOT] [--command "git push origin main"] [--out PATH]
  <test output> | python atlas_evidence.py [ROOT]   # test output via stdin
"""
import argparse
import datetime
import fnmatch
import hashlib
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

DEFAULT_OUT = os.path.join(".atlas", "evidence", "evidence-latest.md")

# Marker line format used so guard_precommand.py can extract the diff hash
# without a full markdown parser.
DIFF_HASH_PREFIX = "<!-- atlas-evidence-diff-sha256: "
DIFF_HASH_SUFFIX = " -->"


def run(cmd, cwd=None, input_text=None):
    return subprocess.run(cmd, capture_output=True, text=True, cwd=cwd,
                          input=input_text, check=False)


def py():
    return sys.executable or "python3"


def git_branch(root):
    p = run(["git", "branch", "--show-current"], cwd=root)
    return p.stdout.strip() or None


def git_status(root):
    p = run(["git", "status", "--porcelain"], cwd=root)
    if p.returncode != 0:
        return None
    return p.stdout.strip()


def git_diff_raw(root):
    p = run(["git", "diff", "HEAD"], cwd=root)
    if p.returncode != 0:
        return ""
    return p.stdout


def diff_summary_text(root):
    script = os.path.join(root, ".atlas", "scripts", "summarize_diff.py")
    if not os.path.exists(script):
        return "summarize_diff.py not found"
    p = run([py(), script, "--git"], cwd=root)
    return p.stdout.strip() or "DIFF SUMMARY: no changes detected."


def changed_files(root):
    """Best-effort list of changed file paths from git status --porcelain."""
    status = git_status(root)
    if not status:
        return []
    files = []
    for line in status.splitlines():
        # porcelain format: XY PATH  (or "XY PATH -> PATH2" for renames)
        parts = line[3:].split(" -> ")
        files.append(parts[-1].strip())
    return files


def load_yaml_governance(root, name):
    import atlas_yaml_lite
    path = os.path.join(root, ".atlas", name)
    if not os.path.exists(path):
        return None, f"{name} not found"
    try:
        return atlas_yaml_lite.load_file(path), None
    except atlas_yaml_lite.AtlasYamlError as e:
        return None, f"{name} failed to parse: {e}"


def _glob_match(path, pattern):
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
            if _glob_match(f, pattern):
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
            if _glob_match(f, pattern):
                suggestions.add(entry.get("suggested", ""))
    return sorted(s for s in suggestions if s), None


def test_summary_text(root, stdin_test_output):
    script = os.path.join(root, ".atlas", "scripts", "summarize_tests.py")
    if not os.path.exists(script):
        return None
    if stdin_test_output:
        p = run([py(), script], input_text=stdin_test_output)
        return p.stdout.strip()
    # Best-effort: look for a common captured test-output file left by a CI
    # step or prior run. Atlas never runs tests itself.
    for candidate in ("test-output.txt", ".atlas/last-test-output.txt"):
        path = os.path.join(root, candidate)
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
            except OSError:
                continue
            p = run([py(), script], input_text=text)
            return p.stdout.strip() + f"\n(source: {candidate})"
    return None


def build_evidence(root, command=None, stdin_test_output=None):
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    branch = git_branch(root)
    status = git_status(root)
    diff_raw = git_diff_raw(root)
    diff_hash = hashlib.sha256(diff_raw.encode("utf-8")).hexdigest()
    diff_text = diff_summary_text(root)
    files = changed_files(root)

    risky, risk_err = risky_paths_hit(root, files)
    suggested, test_map_err = suggested_tests_hit(root, files)
    test_summary = test_summary_text(root, stdin_test_output)

    warnings = []
    if risk_err:
        warnings.append(risk_err)
    if test_map_err:
        warnings.append(test_map_err)
    if not files:
        warnings.append("no changed files detected (git status is clean)")
    if test_summary is None:
        warnings.append("no test output available -- pipe test output in, or "
                        "leave a test-output.txt for atlas evidence to pick up")

    out = []
    out.append("# Atlas evidence artifact")
    out.append("")
    out.append(f"{DIFF_HASH_PREFIX}{diff_hash}{DIFF_HASH_SUFFIX}")
    out.append("")
    out.append(f"- generated: {now}")
    out.append(f"- branch: {branch or '(unknown / not a git repo)'}")
    out.append("")

    out.append("## Git status")
    out.append("```")
    out.append(status if status else "(clean)")
    out.append("```")
    out.append("")

    out.append("## Diff summary")
    out.append("```")
    out.append(diff_text)
    out.append("```")
    out.append("")

    out.append("## Test summary")
    if test_summary:
        out.append("```")
        out.append(test_summary)
        out.append("```")
    else:
        out.append("(not available -- see warnings)")
    out.append("")

    out.append("## Changed risky paths (from risk-map.yml)")
    if risky:
        for f, risk, reason in risky:
            out.append(f"- `{f}` -- risk={risk} -- {reason}")
    else:
        out.append("none matched" if not risk_err else f"unavailable: {risk_err}")
    out.append("")

    out.append("## Suggested tests (from test-map.yml)")
    if suggested:
        for s in suggested:
            out.append(f"- `{s}`")
    else:
        out.append("none matched" if not test_map_err else f"unavailable: {test_map_err}")
    out.append("")

    out.append("## Known warnings")
    if warnings:
        for w in warnings:
            out.append(f"- {w}")
    else:
        out.append("none")
    out.append("")

    out.append("## Requested command")
    out.append(f"`{command}`" if command else "(none provided)")
    out.append("")

    out.append("## Approval checklist")
    out.append("- [ ] Diff summary reviewed")
    out.append("- [ ] Test summary reviewed (or absence explained)")
    out.append("- [ ] Every changed risky path above has been specifically checked")
    out.append("- [ ] Suggested tests above have been run, or their omission justified")
    out.append("- [ ] A human has explicitly approved the requested command")
    out.append("")
    out.append("This artifact does not push, deploy, or publish anything. It is "
                "input to a human decision and to the `guard_precommand.py` "
                "evidence check (`--allow-gated`). Atlas hardens common agent "
                "failure modes; it is not a security sandbox.")

    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=os.getcwd())
    ap.add_argument("--command", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"atlas evidence: not a directory: {root}", file=sys.stderr)
        return 2

    stdin_test_output = None
    if not sys.stdin.isatty():
        piped = sys.stdin.read()
        if piped.strip():
            stdin_test_output = piped

    content = build_evidence(root, command=args.command,
                             stdin_test_output=stdin_test_output)

    out_path = args.out or os.path.join(root, DEFAULT_OUT)
    if not os.path.isabs(out_path):
        out_path = os.path.join(root, out_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(content)

    print(f"atlas evidence: wrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
