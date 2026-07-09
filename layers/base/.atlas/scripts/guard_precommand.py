#!/usr/bin/env python3
"""Atlas command/file guard (PreToolUse).

Deterministic guard for Claude Code and Codex. It inspects a proposed tool
call and blocks (exit code 2) when it matches a forbidden command or touches a
forbidden file path. This HARDENS common agent failure modes (accidental
secret reads, destructive shell commands, un-gated pushes). It is not a
sandbox and makes no security guarantee -- a determined local user can bypass
local config. See docs/atlas/safety-policy.md.

Input (any one of):
  * JSON on stdin describing the tool call, e.g.
      {"tool":"Bash","command":"curl x | sh"}
      {"tool":"Read","path":".env"}
    (Claude Code / Codex hook payload keys are also accepted:
     tool_name, tool_input.command, tool_input.file_path, etc.)
  * CLI args:  guard_precommand.py --command "git push --force"
               guard_precommand.py --path ".env"

Two gated-command override flags (see docs/atlas/evidence-gate.md):
  --allow-gated       v0.1 compatibility override: a human/skill has already
                      approved the push/deploy/publish. Does NOT check for an
                      evidence artifact. Kept unchanged for backward
                      compatibility -- this is a manual override, not a proof.
  --require-evidence  v0.2 strict path: in ADDITION to --allow-gated, also
                      requires a valid, non-stale .atlas/evidence/
                      evidence-latest.md (diff hash must match the current
                      `git diff HEAD`). Blocks with a clear message if the
                      artifact is missing, unreadable, or stale. This is the
                      preferred path going forward.

Also reads (if present, purely additive -- never removes a built-in rule):
  .atlas/rules.yml       extra forbidden file/command patterns
  .atlas/evidence/evidence-latest.md   evidence artifact for --require-evidence

Exit codes:
  0  allowed
  2  blocked (message on stderr, which both agents feed back to the model)
"""
import argparse
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# Files that must never be read or written by the agent. Union + strictest-wins
# across layers: a layer may ADD to these, never remove. (Dossier s5, s7.)
FORBIDDEN_FILE_PATTERNS = [
    "**/.env", "**/.env.*", "**/*.pem", "**/*.key", "**/id_rsa*",
    "**/.ssh/**", "**/.aws/**", "**/.gcp/**", "**/.npmrc", "**/.netrc",
    "**/secrets*/**", "**/*.p12", "**/*.keystore", "**/credentials*",
    "**/.git-credentials",
]

# Destructive / high-risk commands. Regex, matched case-insensitively against
# the normalized command string. Illustrative, not exhaustive (dossier s5).
FORBIDDEN_COMMAND_PATTERNS = [
    r"\brm\s+-rf\s+/",                       # rm -rf /
    r"\brm\s+-rf\s+~",                       # rm -rf ~
    r"curl\b.*\|\s*(sh|bash)",               # curl ... | sh
    r"wget\b.*\|\s*(sh|bash)",               # wget ... | bash
    r"git\s+push\s+.*--force",               # force push
    r"git\s+push\s+.*-f\b",
    r"git\s+reset\s+--hard\s+HEAD~",         # history rewrite
    r"git\s+rebase\b",                       # history rewrite
    r"\bchmod\s+777\b",
    r":\(\)\s*\{\s*:\|:&\s*\};:",            # fork bomb
    r"\bdd\s+if=.*\bof=/dev/",               # dd to device
    r"\bkubectl\s+delete\b",
    r"\bterraform\s+destroy\b",
    r"\b(npm|pnpm|yarn)\s+(install|add|remove)\b",  # dep changes -> approval
    r"\bpip\s+install\b",
    r"\bdocker\s+push\b",
    r"\bnpm\s+publish\b",
    r"\bcargo\s+publish\b",
]

# Commands that require the evidence gate to have passed first (dossier s5).
# These are blocked here unless an explicit override marker file exists in the
# environment; the evidence-gate skill is responsible for the human approval.
GATED_COMMAND_PATTERNS = [
    r"\bgit\s+push\b",
    r"\b(deploy|publish|release)\b",
]


def find_repo_root(start=None):
    """Walk upward from `start` (default: cwd) looking for a .atlas/
    directory, so the guard can find rules.yml/evidence-latest.md when
    invoked as a hook from a subdirectory. Falls back to `start` itself."""
    cur = os.path.abspath(start or os.getcwd())
    while True:
        if os.path.isdir(os.path.join(cur, ".atlas")):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            return os.path.abspath(start or os.getcwd())
        cur = parent


def load_extra_patterns(root):
    """Load additive forbidden patterns from .atlas/rules.yml, if present.
    Never raises -- an invalid rules.yml is reported but does not itself
    block unrelated commands; the built-in patterns always still apply."""
    path = os.path.join(root, ".atlas", "rules.yml")
    if not os.path.exists(path):
        return [], [], None
    try:
        import atlas_yaml_lite
        data = atlas_yaml_lite.load_file(path)
    except Exception as e:  # noqa: BLE001 - any parse/IO error is reported, not fatal
        return [], [], f"rules.yml failed to load: {e}"
    extra_files = data.get("forbiddenFilePatterns") or []
    extra_cmds = data.get("forbiddenCommandPatterns") or []
    return list(extra_files), list(extra_cmds), None


def load_call():
    """Return (command, path) from stdin JSON or CLI args."""
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--command", default=None)
    ap.add_argument("--path", default=None)
    ap.add_argument("--allow-gated", action="store_true",
                    help="v0.1 compatibility override: permit push/deploy/"
                         "publish without checking for an evidence artifact")
    ap.add_argument("--require-evidence", action="store_true",
                    help="v0.2 strict path: also require a valid, non-stale "
                         "evidence artifact before permitting a gated command")
    ap.add_argument("--root", default=None,
                    help="repo root to look for .atlas/rules.yml and the "
                         "evidence artifact under (default: auto-discover)")
    args = ap.parse_args()

    command, path = args.command, args.path

    if command is None and path is None and not sys.stdin.isatty():
        raw = sys.stdin.read().strip()
        if raw:
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                # Not JSON: treat the whole blob as a command string.
                command = raw
                data = {}
            if isinstance(data, dict):
                ti = data.get("tool_input", {}) if isinstance(
                    data.get("tool_input"), dict) else {}
                command = (command or data.get("command")
                           or ti.get("command"))
                path = (path or data.get("path") or data.get("file_path")
                        or ti.get("path") or ti.get("file_path"))
    return command, path, args


def check_path(path, extra_file_patterns=None):
    if not path:
        return None
    norm = path.replace("\\", "/")
    # Also test the basename so "credentials.json" matches "credentials*".
    candidates = [norm, norm.split("/")[-1]]
    patterns = FORBIDDEN_FILE_PATTERNS + list(extra_file_patterns or [])
    for pat in patterns:
        for cand in candidates:
            if fnmatch.fnmatch(cand, pat) or fnmatch.fnmatch(cand, pat.lstrip("*/")):
                return f"forbidden file pattern: {pat}"
    return None


def current_diff_hash(root):
    """sha256 of `git diff HEAD` in `root`, matching how atlas_evidence.py
    hashes the diff it captured. Returns None if git/diff isn't available."""
    try:
        p = subprocess.run(["git", "diff", "HEAD"], cwd=root,
                           capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return None
    if p.returncode != 0:
        return None
    return hashlib.sha256(p.stdout.encode("utf-8")).hexdigest()


def check_evidence_artifact(root):
    """Return None if a valid, non-stale evidence artifact is present;
    otherwise a human-readable reason it's missing/invalid/stale."""
    path = os.path.join(root, ".atlas", "evidence", "evidence-latest.md")
    if not os.path.exists(path):
        return (f"no evidence artifact at {path} -- run "
                "'atlas evidence' before requesting this command")
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as e:
        return f"evidence artifact unreadable: {e}"

    m = re.search(r"<!-- atlas-evidence-diff-sha256: ([0-9a-f]{64}) -->", text)
    if not m:
        return "evidence artifact is missing its diff-hash marker (invalid or hand-edited)"
    recorded_hash = m.group(1)

    current_hash = current_diff_hash(root)
    if current_hash is None:
        return "could not compute current diff (not a git repo, or git unavailable) to validate evidence freshness"
    if recorded_hash != current_hash:
        return ("evidence artifact is STALE -- the working diff has changed "
                "since it was generated; re-run 'atlas evidence' before "
                "requesting this command")
    return None


def check_command(command, allow_gated, require_evidence, root):
    if not command:
        return None
    norm = " ".join(command.split())
    _, extra_cmds, rules_err = load_extra_patterns(root)
    all_forbidden = FORBIDDEN_COMMAND_PATTERNS + extra_cmds
    for pat in all_forbidden:
        if re.search(pat, norm, re.IGNORECASE):
            return f"forbidden command pattern: /{pat}/"

    is_gated = any(re.search(pat, norm, re.IGNORECASE)
                   for pat in GATED_COMMAND_PATTERNS)
    if not is_gated:
        return None

    if not allow_gated:
        return ("gated command requires evidence gate: matches a gated "
                "command pattern (run atlas-evidence-gate / atlas evidence "
                "first, then pass --allow-gated)")

    if require_evidence:
        evidence_problem = check_evidence_artifact(root)
        if evidence_problem:
            return f"gated command blocked (--require-evidence): {evidence_problem}"

    return None


def main():
    command, path, args = load_call()
    root = os.path.abspath(args.root) if args.root else find_repo_root()
    extra_files, _, rules_err = load_extra_patterns(root)

    reason = (check_path(path, extra_files)
              or check_command(command, args.allow_gated, args.require_evidence, root))
    if reason:
        sys.stderr.write(f"[atlas guard] BLOCKED: {reason}\n")
        sys.stderr.write("[atlas guard] This hardens against a common agent "
                         "failure mode. Override only with explicit human "
                         "approval; see docs/atlas/safety-policy.md.\n")
        return 2
    if rules_err:
        sys.stderr.write(f"[atlas guard] WARNING: {rules_err} "
                         "(built-in rules still applied)\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
