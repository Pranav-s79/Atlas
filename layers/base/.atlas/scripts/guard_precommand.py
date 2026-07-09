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

Exit codes:
  0  allowed
  2  blocked (message on stderr, which both agents feed back to the model)
"""
import argparse
import fnmatch
import json
import re
import sys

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


def load_call():
    """Return (command, path) from stdin JSON or CLI args."""
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--command", default=None)
    ap.add_argument("--path", default=None)
    ap.add_argument("--allow-gated", action="store_true",
                    help="evidence gate passed; permit push/deploy/publish")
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
    return command, path, args.allow_gated


def check_path(path):
    if not path:
        return None
    norm = path.replace("\\", "/")
    # Also test the basename so "credentials.json" matches "credentials*".
    candidates = [norm, norm.split("/")[-1]]
    for pat in FORBIDDEN_FILE_PATTERNS:
        for cand in candidates:
            if fnmatch.fnmatch(cand, pat) or fnmatch.fnmatch(cand, pat.lstrip("*/")):
                return f"forbidden file pattern: {pat}"
    return None


def check_command(command, allow_gated):
    if not command:
        return None
    norm = " ".join(command.split())
    for pat in FORBIDDEN_COMMAND_PATTERNS:
        if re.search(pat, norm, re.IGNORECASE):
            return f"forbidden command pattern: /{pat}/"
    if not allow_gated:
        for pat in GATED_COMMAND_PATTERNS:
            if re.search(pat, norm, re.IGNORECASE):
                return ("gated command requires evidence gate: "
                        f"/{pat}/ (run atlas-evidence-gate first)")
    return None


def main():
    command, path, allow_gated = load_call()
    reason = check_path(path) or check_command(command, allow_gated)
    if reason:
        sys.stderr.write(f"[atlas guard] BLOCKED: {reason}\n")
        sys.stderr.write("[atlas guard] This hardens against a common agent "
                         "failure mode. Override only with explicit human "
                         "approval; see docs/atlas/safety-policy.md.\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
