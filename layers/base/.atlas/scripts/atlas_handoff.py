#!/usr/bin/env python3
"""Atlas handoff -- writes the compact, agent-neutral continuation summary.

Reads the newest session record (.atlas/sessions/*.json, written by
atlas_evidence.py) plus rules.yml, and writes .atlas/handoff/latest.md:
the one file a fresh Claude Code / Codex session (or a human) loads to
continue the work without chat history. Deterministic: every line is
traceable to a session-record field, the evidence artifact, or governance
files. --note is the only free-text input.

latest.md is always fully overwritten -- it is the "latest" pointer;
history lives in .atlas/sessions/. Hard cap: 80 lines.

Usage:
  python atlas_handoff.py [ROOT] [--note "what I did"] [--out PATH]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import atlas_common
import datetime

MAX_LINES = 80
DEFAULT_OUT = os.path.join(".atlas", "handoff", "latest.md")


def session_sort_key(name):
    """Sort a timestamp record after its lower-numbered collision suffixes."""
    stem = name[:-5] if name.endswith(".json") else name
    base, separator, suffix = stem.rpartition("-")
    if separator and suffix.isdigit():
        return base, int(suffix)
    return stem, 1


def find_latest_session(root):
    """Return the newest timestamp record, including same-second collisions."""
    sessions_dir = os.path.join(root, ".atlas", "sessions")
    if not os.path.isdir(sessions_dir):
        return None, None
    names = sorted((n for n in os.listdir(sessions_dir) if n.endswith(".json")),
                   key=session_sort_key)
    for name in reversed(names):
        path = os.path.join(sessions_dir, name)
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as e:
            print(f"atlas handoff: WARNING: skipping unreadable record "
                  f"{name}: {e}", file=sys.stderr)
            continue
        if not isinstance(data, dict) or "schemaVersion" not in data:
            print(f"atlas handoff: WARNING: skipping schema-less record "
                  f"{name}", file=sys.stderr)
            continue
        return data, name
    return None, None


def approval_required_lines(root, cap=4):
    data, err = atlas_common.load_yaml_governance(root, "rules.yml")
    if err or not isinstance(data, dict):
        return []
    lines = []
    for entry in (data.get("approvalRequired") or [])[:cap]:
        if isinstance(entry, dict):
            action = entry.get("action", "")
            reason = entry.get("reason", "")
            if action:
                lines.append(f"- Requires approval: {action}"
                             + (f" ({reason})" if reason else ""))
    return lines


def _capped(items, cap):
    shown = list(items[:cap])
    extra = len(items) - len(shown)
    return shown, extra


def next_recommended(missing_tests, risky_lines):
    if missing_tests:
        return (f"Run: {missing_tests[0]}, pipe the output into "
                "`atlas evidence` to refresh the artifact, then proceed to "
                "the evidence gate.")
    if risky_lines:
        return ("Review the risky paths above, then proceed to the evidence "
                "gate (atlas-evidence-gate skill).")
    return ("Proceed to the evidence gate (atlas-evidence-gate skill), or "
            "start the next task with a fresh `atlas context`.")


def build_handoff(root, session, session_name, note):
    now = datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    s = session or {}
    git = s.get("git") or {}
    task = (s.get("task") or {}).get("title")
    agent = (s.get("agent") or {}).get("name")
    changed = s.get("changedFiles") or []
    tests = s.get("tests") or {}
    evidence = s.get("evidence") or {}
    missing_tests = tests.get("missing") or []
    missing_evidence = evidence.get("missingEvidence") or []
    warnings = evidence.get("warnings") or []
    report_path = evidence.get("reportPath") or ".atlas/evidence/evidence-latest.md"
    no_session = "(no session record found -- run atlas evidence first)"

    out = []
    out.append("# Atlas handoff")
    out.append("")
    out.append(f"- generated: {now}")
    out.append(f"- session: {session_name or '(none)'}")
    out.append("")
    out.append("## Task")
    out.append(task or ("(not recorded)" if session else no_session))
    out.append("")
    out.append("## Agent")
    out.append(agent or "(not recorded)")
    out.append("")
    out.append("## Completed")
    out.append(note or "(no note provided)")
    out.append("")

    out.append("## Files changed")
    if changed:
        shown, extra = _capped(changed, 8)
        for c in shown:
            risk = c.get("riskTier", "unknown")
            reason = c.get("riskReason", "")
            line = f"- `{c.get('path', '?')}` -- {c.get('status', '?')} -- risk={risk}"
            if reason:
                line += f": {reason}"
            out.append(line)
        if extra > 0:
            out.append(f"- ... (+{extra} more -- see git status)")
    else:
        out.append("(none recorded)")
    out.append("")

    out.append("## Evidence")
    present = os.path.exists(os.path.join(root, report_path))
    out.append(f"- artifact: {report_path} "
               f"({'present' if present else 'missing'})")
    out.append(f"- evidence status: {evidence.get('status', 'unknown')}")
    out.append(f"- tests: {tests.get('status', 'unknown')}")
    out.append("")

    out.append("## Missing evidence")
    if missing_tests or missing_evidence:
        for t in missing_tests[:4]:
            out.append(f"- suggested test not observed: `{t}`")
        for item in missing_evidence[:4]:
            out.append(f"- {item}")
    else:
        out.append("none recorded")
    out.append("")

    risky_lines = [c for c in changed
                   if c.get("riskTier") in ("medium", "high")]
    out.append("## Known risks")
    if risky_lines or warnings:
        shown, extra = _capped(risky_lines, 6)
        for c in shown:
            out.append(f"- `{c.get('path', '?')}` -- {c.get('riskTier')} -- "
                       f"{c.get('riskReason', '')}")
        if extra > 0:
            out.append(f"- ... (+{extra} more risky files)")
        for w in warnings[:4]:
            out.append(f"- warning: {w}")
    else:
        out.append("none recorded")
    out.append("")

    out.append("## Next recommended task")
    out.append(next_recommended(missing_tests, risky_lines))
    out.append("")

    out.append("## Do not do next")
    out.append("- Do not push/deploy/publish without a fresh evidence "
               "artifact (atlas evidence).")
    out.append("- Do not weaken or bypass the guard; report blocks instead.")
    out.extend(approval_required_lines(root))
    out.append("")

    out.append("## Read first")
    out.append("- AGENTS.md (Codex) or CLAUDE.md (Claude Code)")
    out.append("- .atlas/context/atlas-context.md (regenerate: atlas context)")
    out.append(f"- {report_path}")
    for c in changed[:3]:
        out.append(f"- `{c.get('path', '?')}`")
    out.append("")

    out.append("## Useful commands")
    out.append("- atlas context . --task \"<next task>\"")
    out.append("- atlas evidence . --command \"<gated command>\" "
               "--task \"<task>\" --agent \"<agent>\"")
    out.append("- atlas verify .")
    for t in (tests.get("required") or [])[:3]:
        out.append(f"- {t}")
    out.append("")

    out.append("## Continuation prompt")
    out.append("```")
    out.append("Read AGENTS.md (or CLAUDE.md), then .atlas/handoff/latest.md")
    out.append(f"and {report_path}.")
    out.append(f"Previous task: {task or '(not recorded)'}.")
    out.append(f"Next: {next_recommended(missing_tests, risky_lines)}")
    out.append("Do not push/deploy/publish without a fresh evidence artifact.")
    out.append("```")
    return out


def truncate(lines, max_lines):
    if len(lines) <= max_lines:
        return lines, False
    return lines[:max_lines], True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=os.getcwd())
    ap.add_argument("--note", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"atlas handoff: not a directory: {root}", file=sys.stderr)
        return 2

    session, session_name = find_latest_session(root)
    lines = build_handoff(root, session, session_name, args.note)
    lines, truncated = truncate(lines, MAX_LINES)
    if truncated:
        lines.append("(truncated -- see .atlas/evidence/evidence-latest.md "
                     "and .atlas/sessions/)")

    content = "\n".join(lines) + "\n"

    out_path = args.out or os.path.join(root, DEFAULT_OUT)
    if not os.path.isabs(out_path):
        out_path = os.path.join(root, out_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(content)

    print(f"atlas handoff: wrote {out_path} ({len(lines)} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
