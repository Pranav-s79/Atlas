#!/usr/bin/env python3
"""Atlas handoff -- writes the compact, agent-neutral continuation summary.

Reads the newest session record (.atlas/sessions/*.json, written by
atlas_evidence.py or a manual checkpoint) plus rules.yml, and writes
.atlas/handoff/latest.md:
the one file a fresh Claude Code / Codex session (or a human) loads to
continue the work without chat history. Deterministic: every line is
traceable to a session-record field, the evidence artifact, or governance
files. --note is the only free-text input.

latest.md is always fully overwritten -- it is the "latest" pointer;
history lives in .atlas/sessions/. Hard cap: 80 lines.

Usage:
  python atlas_handoff.py [ROOT] [--note "what I did"] [--out PATH]
  python atlas_handoff.py [ROOT] --checkpoint --task "in-progress task"
                         [--agent "Codex"] [--note "safe resume point"]
"""
import argparse
import datetime
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import atlas_common

MAX_LINES = 80
DEFAULT_OUT = os.path.join(".atlas", "handoff", "latest.md")


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


def adapter_for(agent_name):
    if not agent_name:
        return "unknown"
    low = agent_name.lower()
    if "claude" in low:
        return "claude"
    if "codex" in low:
        return "codex"
    return "none"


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


def write_checkpoint_session(root, task, agent, note):
    """Append a progress snapshot without creating evidence or claiming tests.

    This is deliberately manual: Atlas has no daemon or live hook that can
    reliably observe an agent after its context window or process has ended.
    """
    timestamp = utc_now()
    files_with_status = atlas_common.changed_files_with_status(root)
    files = [path for _status, path in files_with_status]
    risky, risk_err = atlas_common.risky_paths_hit(root, files)
    suggested, test_map_err = atlas_common.suggested_tests_hit(root, files)

    risky_by_path = {path: (risk, reason)
                     for path, risk, reason in risky}
    changed = []
    for status, path in files_with_status:
        tier, reason = ("unknown", "") if risk_err else risky_by_path.get(
            path, ("low", ""))
        changed.append({"path": path, "status": status,
                        "riskTier": tier, "riskReason": reason})

    warnings = ["manual checkpoint: work may be incomplete; no evidence "
                "artifact was generated"]
    if risk_err:
        warnings.append(f"risk classification unavailable: {risk_err}")
    if test_map_err:
        warnings.append(f"required-test classification unavailable: {test_map_err}")
    if not files:
        warnings.append("no changed files detected at checkpoint time")

    missing_evidence = [
        "checkpoint created before evidence; run atlas evidence after resuming"
    ]
    for command in suggested:
        missing_evidence.append(
            f"required test not observed in checkpoint: {command}")

    sessions_dir = os.path.join(root, ".atlas", "sessions")
    os.makedirs(sessions_dir, exist_ok=True)
    stamp = timestamp.replace(":", "-")
    suffix = 1
    while True:
        session_id = stamp if suffix == 1 else f"{stamp}-{suffix}"
        path = os.path.join(sessions_dir, session_id + ".json")
        record = {
            "schemaVersion": "0.1",
            "recordType": "checkpoint",
            "sessionId": session_id,
            "timestamp": timestamp,
            "repoRoot": os.path.abspath(root).replace("\\", "/"),
            "git": {
                "branch": atlas_common.git_branch(root),
                "commitBefore": atlas_common.git_head_sha(root),
                "commitAfter": None,
                "dirtyBefore": bool(files_with_status),
                "dirtyAfter": None,
            },
            "task": {
                "title": task,
                "source": "manual" if task else "unknown",
                "promptPath": None,
            },
            "agent": {"name": agent, "adapter": adapter_for(agent)},
            "changedFiles": changed,
            "tests": {
                "detectedCommands": [],
                "required": list(suggested),
                "missing": list(suggested),
                "status": "missing_evidence",
                "result": "unknown",
            },
            "evidence": {
                "status": "missing_evidence",
                "reportPath": None,
                "warnings": warnings,
                "missingEvidence": missing_evidence,
                "policyViolations": [],
                "unsupportedClaims": [],
            },
            "handoff": {"path": ".atlas/handoff/latest.md",
                        "created": os.path.exists(os.path.join(
                            root, ".atlas", "handoff", "latest.md"))},
            "assumptions": [],
            "notes": [note] if note else [],
        }
        try:
            with open(path, "x", encoding="utf-8") as handle:
                json.dump(record, handle, indent=2, sort_keys=True)
                handle.write("\n")
            return path
        except FileExistsError:
            suffix += 1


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


def next_recommended(missing_tests, risky_lines, record_type="evidence"):
    if record_type == "checkpoint":
        return ("Resume the incomplete task, review git diff and this checkpoint, "
                "then run atlas evidence with real test output before any gate.")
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
    now = utc_now()
    s = session or {}
    record_type = s.get("recordType", "evidence")
    git = s.get("git") or {}
    task = (s.get("task") or {}).get("title")
    agent = (s.get("agent") or {}).get("name")
    changed = s.get("changedFiles") or []
    tests = s.get("tests") or {}
    evidence = s.get("evidence") or {}
    missing_tests = tests.get("missing") or []
    missing_evidence = evidence.get("missingEvidence") or []
    warnings = evidence.get("warnings") or []
    report_path = evidence.get("reportPath")
    no_session = "(no session record found -- run atlas evidence first)"

    out = []
    out.append("# Atlas handoff")
    out.append("")
    out.append(f"- generated: {now}")
    out.append(f"- session: {session_name or '(none)'}")
    out.append(f"- record type: {record_type}")
    out.append("")
    out.append("## Task")
    out.append(task or ("(not recorded)" if session else no_session))
    out.append("")
    out.append("## Agent")
    out.append(agent or "(not recorded)")
    out.append("")
    out.append("## Completed")
    if record_type == "checkpoint":
        out.append(note or "(checkpoint only -- work may be incomplete)")
        out.append("This is a progress snapshot, not a completion or verification claim.")
    else:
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
    if report_path:
        present = os.path.exists(os.path.join(root, report_path))
        out.append(f"- artifact: {report_path} "
                   f"({'present' if present else 'missing'})")
    else:
        out.append("- artifact: not generated for this checkpoint")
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
    out.append(next_recommended(missing_tests, risky_lines, record_type))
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
    if report_path:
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
    if report_path:
        out.append(f"and {report_path}.")
    else:
        out.append("This is a checkpoint: inspect git diff before relying on any prior evidence.")
    out.append(f"Previous task: {task or '(not recorded)'}.")
    out.append(f"Next: {next_recommended(missing_tests, risky_lines, record_type)}")
    out.append("Do not push/deploy/publish without a fresh evidence artifact.")
    out.append("```")
    return out


def truncate(lines, max_lines):
    if len(lines) <= max_lines:
        return lines, False
    return lines[:max_lines], True


def write_handoff(path, content):
    """Atomically replace the latest pointer so interruption cannot truncate it."""
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".latest-", suffix=".tmp", dir=directory,
                                     text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.replace(temporary, path)
    except OSError:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=os.getcwd())
    ap.add_argument("--note", default=None)
    ap.add_argument("--checkpoint", action="store_true",
                    help="snapshot incomplete work without generating evidence")
    ap.add_argument("--task", default=None,
                    help="in-progress task title (only with --checkpoint)")
    ap.add_argument("--agent", default=None,
                    help="current agent name (only with --checkpoint)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"atlas handoff: not a directory: {root}", file=sys.stderr)
        return 2
    if not args.checkpoint and (args.task or args.agent):
        ap.error("--task and --agent require --checkpoint")

    if args.checkpoint:
        checkpoint_path = write_checkpoint_session(root, args.task, args.agent,
                                                   args.note)
        print(f"atlas handoff: wrote checkpoint session {checkpoint_path}")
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
    write_handoff(out_path, content)

    print(f"atlas handoff: wrote {out_path} ({len(lines)} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
