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

Since v0.3, every run ALSO writes a derived session record to
`.atlas/sessions/<timestamp>.json` (schema 0.1 -- see docs/atlas/
continuity.md). Records are append-only, derived purely from repo state plus
the optional --task/--agent strings. No hooks, no telemetry.

Usage:
  python atlas_evidence.py [ROOT] [--command "git push origin main"]
                           [--task "text"] [--agent "Claude Code"]
                           [--out PATH]
  <test output> | python atlas_evidence.py [ROOT]   # test output via stdin
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import atlas_common

DEFAULT_OUT = os.path.join(".atlas", "evidence", "evidence-latest.md")
SESSION_SCHEMA_VERSION = "0.1"

# Marker line format used so guard_precommand.py can extract the diff hash
# without a full markdown parser.
DIFF_HASH_PREFIX = "<!-- atlas-evidence-diff-sha256: "
DIFF_HASH_SUFFIX = " -->"
VERIFICATION_STATUSES = {
    "verified", "partially_verified", "not_verified", "missing_evidence"
}
SUPPORTED_CLAIMS = ("tests-passed", "required-tests-ran", "no-risky-files",
                    "no-changes")


def py():
    return atlas_common.py()


def diff_summary_text(root):
    script = os.path.join(root, ".atlas", "scripts", "summarize_diff.py")
    if not os.path.exists(script):
        return "summarize_diff.py not found"
    p = atlas_common.run([py(), script, "--git"], cwd=root)
    return p.stdout.strip() or "DIFF SUMMARY: no changes detected."


def test_evidence(root, stdin_test_output):
    """Return ``(summary, raw_output, source)`` without running tests."""
    script = os.path.join(root, ".atlas", "scripts", "summarize_tests.py")
    if not os.path.exists(script):
        return None, None, None
    if stdin_test_output:
        p = atlas_common.run([py(), script], input_text=stdin_test_output)
        return p.stdout.strip(), stdin_test_output, "stdin"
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
            p = atlas_common.run([py(), script], input_text=text)
            return p.stdout.strip(), text, candidate
    return None, None, None


# ANSI escape sequences (CSI colors/cursor moves and two-character escapes)
# as emitted by colorized runners. Detection patterns are line-anchored, so a
# color code wrapping a banner line would otherwise hide the runner entirely.
ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b[@-Z\\-_]")


def strip_ansi(text):
    """Remove ANSI escape sequences so detection sees the plain text."""
    return ANSI_ESCAPE_RE.sub("", text) if text else text


def detected_test_commands(raw_output):
    """Infer only well-known runner commands from captured output."""
    if not raw_output:
        return []
    raw_output = strip_ansi(raw_output)
    commands = set()
    if (re.search(r"^=+ .* (?:passed|failed|error|errors) .* =+$", raw_output,
                  re.MULTILINE | re.IGNORECASE)
            or re.search(r"^collected \d+ items", raw_output,
                         re.MULTILINE | re.IGNORECASE)
            or re.search(r"::.+\s(?:PASSED|FAILED)\b", raw_output,
                         re.IGNORECASE)):
        commands.add("pytest -q")
    if (re.search(r"^Tests:\s+", raw_output, re.MULTILINE | re.IGNORECASE)
            or re.search(r"^Ran all test suites", raw_output,
                         re.MULTILINE | re.IGNORECASE)
            # mocha: "  14 passing (230ms)" / "  2 failing"
            or re.search(r"^\s*\d+\s+(?:passing|failing)\b", raw_output,
                         re.MULTILINE)
            # vitest: "Tests  18 passed (18)" / "Test Files  3 passed (3)"
            # (two-plus spaces, no colon, unlike jest's "Tests:")
            or re.search(r"^\s*Test(?:s| Files)\s{2,}\d+\s+(?:passed|failed)\b",
                         raw_output, re.MULTILINE)):
        commands.add("npm test")
    if (re.search(r"^ok\s+\S+", raw_output, re.MULTILINE)
            or re.search(r"^--- FAIL:", raw_output, re.MULTILINE)):
        commands.add("go test ./...")
    if re.search(r"^test result:\s", raw_output, re.MULTILINE | re.IGNORECASE):
        commands.add("cargo test")
    # unittest: "Ran 5 tests in 0.003s" followed by "OK" or "FAILED (...)".
    # Informational: it satisfies a requirement only if the repo's test map
    # actually requires `python -m unittest`; unittest output never proves a
    # pytest run.
    if (re.search(r"^Ran \d+ tests? in\b", raw_output, re.MULTILINE)
            and re.search(r"^(?:OK\b|FAILED\s*\()", raw_output, re.MULTILINE)):
        commands.add("python -m unittest")
    return sorted(commands)


def test_result(test_summary):
    if not test_summary:
        return "unknown"
    if re.search(r"\bresult:\s*FAIL\b", test_summary, re.IGNORECASE):
        return "failed"
    if re.search(r"\bresult:\s*PASS\b", test_summary, re.IGNORECASE):
        return "passed"
    return "unknown"


def verification_facts(required, test_summary, raw_test_output):
    """Classify verification without treating suggested tests as run."""
    observed = detected_test_commands(raw_test_output)
    missing = [command for command in required if command not in observed]
    result = test_result(test_summary)

    if not raw_test_output:
        status = "missing_evidence"
    elif result == "failed" or result == "unknown":
        status = "not_verified"
    elif missing and len(missing) < len(required):
        status = "partially_verified"
    elif missing:
        status = "not_verified"
    else:
        status = "verified"

    missing_evidence = []
    if not raw_test_output:
        missing_evidence.append(
            "test output was not supplied or discovered; Atlas did not run tests")
    elif result == "unknown":
        missing_evidence.append(
            "captured test output could not be summarized as a passing or failing result")
    for command in missing:
        missing_evidence.append(f"required test not observed in captured output: {command}")

    return {
        "status": status,
        "result": result,
        "required": required,
        "observed": observed,
        "missing": missing,
        "missing_evidence": missing_evidence,
    }


def unsupported_claims(claims, verification, risky, risk_err, files):
    """Check only fixed, explicit claims; natural-language claims are deferred."""
    unsupported = []
    for claim in claims:
        if claim in ("tests-passed", "required-tests-ran"):
            supported = verification["status"] == "verified"
            detail = f"verification status is {verification['status']}"
        elif claim == "no-risky-files":
            supported = not risk_err and not risky
            detail = "risk-map classification found risky paths or was unavailable"
        else:  # argparse restricts values to SUPPORTED_CLAIMS.
            supported = not files
            detail = "changed files were detected"
        if not supported:
            unsupported.append(f"{claim}: {detail}")
    return unsupported


def build_evidence(root, command=None, stdin_test_output=None, claims=None):
    """Returns (markdown_content, facts). facts feeds the session record."""
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    branch = atlas_common.git_branch(root)
    status = atlas_common.git_status(root)
    diff_raw = atlas_common.git_diff_raw(root)
    diff_hash = hashlib.sha256(diff_raw.encode("utf-8")).hexdigest()
    diff_text = diff_summary_text(root)
    files_with_status = atlas_common.changed_files_with_status(root)
    files = [p for _s, p in files_with_status]

    risky, risk_err = atlas_common.risky_paths_hit(root, files)
    suggested, test_map_err = atlas_common.suggested_tests_hit(root, files)
    test_summary, raw_test_output, test_source = test_evidence(
        root, stdin_test_output)
    verification = verification_facts(list(suggested), test_summary,
                                     raw_test_output)
    unsupported = unsupported_claims(claims or [], verification, risky,
                                     risk_err, files)

    warnings = []
    if risk_err:
        warnings.append(f"risk classification unavailable: {risk_err}")
    if test_map_err:
        warnings.append(f"required-test classification unavailable: {test_map_err}")
    if not files:
        warnings.append("no changed files detected (git status is clean)")
    if verification["status"] != "verified":
        warnings.append("verification is " + verification["status"] + "; "
                        "do not describe the work as verified")
    for claim in unsupported:
        warnings.append("unsupported factual claim: " + claim)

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

    out.append("## Verification status")
    out.append(f"- status: {verification['status']}")
    out.append(f"- test result: {verification['result']}")
    out.append("- required test commands: " +
               (", ".join(f"`{item}`" for item in verification["required"])
                or "none mapped"))
    out.append("- detected test commands: " +
               (", ".join(f"`{item}`" for item in verification["observed"])
                or "none recognized from captured output"))
    if test_source:
        out.append(f"- test output source: {test_source}")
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

    out.append("## Missing evidence")
    if verification["missing_evidence"]:
        for item in verification["missing_evidence"]:
            out.append(f"- {item}")
    else:
        out.append("none")
    out.append("")

    out.append("## Policy warnings")
    if warnings:
        for w in warnings:
            out.append(f"- {w}")
    else:
        out.append("none")
    out.append("")

    out.append("## Declared factual claims")
    if claims:
        for claim in claims:
            matching = [item for item in unsupported if item.startswith(claim + ":")]
            out.append(f"- {claim}: " + ("unsupported" if matching else "supported"))
    else:
        out.append("none declared")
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

    facts = {
        "timestamp": now,
        "branch": branch,
        "head_sha": atlas_common.git_head_sha(root),
        "files_with_status": files_with_status,
        "risky": risky,
        "risk_err": risk_err,
        "suggested": suggested,
        "warnings": warnings,
        "test_summary": test_summary,
        "verification": verification,
        "unsupported_claims": unsupported,
    }
    return "\n".join(out) + "\n", facts


def _adapter_for(agent_name):
    if not agent_name:
        return "unknown"
    low = agent_name.lower()
    if "claude" in low:
        return "claude"
    if "codex" in low:
        return "codex"
    return "none"


def write_session_record(root, facts, task, agent, evidence_out_path):
    """Write the derived session record (schema 0.1). Append-only:
    collisions get a -2/-3 suffix, existing records are never touched."""
    sessions_dir = os.path.join(root, ".atlas", "sessions")
    os.makedirs(sessions_dir, exist_ok=True)
    stamp = facts["timestamp"].replace(":", "-")
    session_id = stamp
    path = os.path.join(sessions_dir, session_id + ".json")
    n = 2
    while os.path.exists(path):
        session_id = f"{stamp}-{n}"
        path = os.path.join(sessions_dir, session_id + ".json")
        n += 1

    risky_by_path = {}
    for f, risk, reason in facts["risky"]:
        risky_by_path.setdefault(f, (risk, reason))

    changed = []
    for status_name, fpath in facts["files_with_status"]:
        if facts["risk_err"]:
            tier, reason = "unknown", ""
        else:
            tier, reason = risky_by_path.get(fpath, ("low", ""))
        changed.append({"path": fpath, "status": status_name,
                        "riskTier": tier, "riskReason": reason})

    verification = facts["verification"]

    try:
        rel_evidence = os.path.relpath(evidence_out_path, root).replace("\\", "/")
    except ValueError:
        rel_evidence = str(evidence_out_path).replace("\\", "/")

    handoff_exists = os.path.exists(
        os.path.join(root, ".atlas", "handoff", "latest.md"))

    record = {
        "schemaVersion": SESSION_SCHEMA_VERSION,
        "sessionId": session_id,
        "timestamp": facts["timestamp"],
        "repoRoot": os.path.abspath(root).replace("\\", "/"),
        "git": {
            "branch": facts["branch"],
            "commitBefore": facts["head_sha"],
            "commitAfter": None,
            "dirtyBefore": bool(facts["files_with_status"]),
            "dirtyAfter": None,
        },
        "task": {
            "title": task,
            "source": "manual" if task else "unknown",
            "promptPath": None,
        },
        "agent": {"name": agent, "adapter": _adapter_for(agent)},
        "changedFiles": changed,
        "tests": {
            "detectedCommands": verification["observed"],
            "required": verification["required"],
            "missing": verification["missing"],
            "status": verification["status"],
            "result": verification["result"],
        },
        "evidence": {
            "status": verification["status"],
            "reportPath": rel_evidence,
            "warnings": list(facts["warnings"]),
            "missingEvidence": verification["missing_evidence"],
            "policyViolations": list(facts["warnings"]),
            "unsupportedClaims": list(facts["unsupported_claims"]),
        },
        "handoff": {"path": ".atlas/handoff/latest.md",
                    "created": handoff_exists},
        "assumptions": [],
        "notes": [],
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(record, fh, indent=2, sort_keys=True)
        fh.write("\n")
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=os.getcwd())
    ap.add_argument("--command", default=None)
    ap.add_argument("--task", default=None)
    ap.add_argument("--agent", default=None)
    ap.add_argument("--claim", action="append", choices=SUPPORTED_CLAIMS,
                    default=[], help="explicit deterministic factual claim")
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

    content, facts = build_evidence(root, command=args.command,
                                    stdin_test_output=stdin_test_output,
                                    claims=args.claim)

    out_path = args.out or os.path.join(root, DEFAULT_OUT)
    if not os.path.isabs(out_path):
        out_path = os.path.join(root, out_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(content)

    print(f"atlas evidence: wrote {out_path}")

    # The evidence artifact is the primary output; a session-record failure
    # warns but never fails the run.
    try:
        session_path = write_session_record(root, facts, args.task,
                                            args.agent, out_path)
        print(f"atlas evidence: wrote {session_path}")
    except OSError as e:
        print(f"atlas evidence: WARNING: session record not written: {e}",
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
