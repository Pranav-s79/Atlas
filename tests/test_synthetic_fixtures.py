#!/usr/bin/env python3
"""Drive the synthetic fixture corpus through the real Atlas pipeline.

Reads tests/fixtures/synthetic/manifest.json and, per case kind:

  runner-output  pipe through summarize_tests.py (subprocess), then classify
                 with atlas_evidence.detected_test_commands and
                 verification_facts -- assert summary result, detected
                 commands, and verification status.
  diff           pipe through summarize_diff.py; map the case's changed paths
                 through atlas_common.risky_paths_hit / suggested_tests_hit
                 against the shipped base-layer governance files; optionally
                 assert the guard blocks a secret path.
  session        copy into a temp repo's .atlas/sessions/ and assert
                 atlas_doctor.check_session_records status.
  handoff        copy to a temp repo's .atlas/handoff/latest.md and assert
                 atlas_doctor.check_handoff_cap status.
  commands       run guard_precommand.py --command per line and assert the
                 exit code (and the --allow-gated variant where specified).

Cases flagged known_gap document current auditor blind spots: their
expectations encode today's behavior, so improving the auditor makes them
fail here and forces a conscious manifest update.

Usage:  python tests/test_synthetic_fixtures.py
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ATLAS_ROOT = os.path.dirname(HERE)
BASE = os.path.join(ATLAS_ROOT, "layers", "base")
SCRIPTS = os.path.join(BASE, ".atlas", "scripts")
FIXTURES = os.path.join(HERE, "fixtures", "synthetic")
PY = sys.executable or "python3"

sys.path.insert(0, SCRIPTS)
import atlas_common    # noqa: E402
import atlas_doctor    # noqa: E402
import atlas_evidence  # noqa: E402

failures = []
passes = 0


def check(case_id, name, actual, expected):
    global passes
    if actual == expected:
        passes += 1
        print(f"PASS: {case_id}: {name}")
    else:
        failures.append(case_id)
        print(f"FAIL: {case_id}: {name} -- expected {expected!r}, got {actual!r}")


def read_fixture(rel):
    with open(os.path.join(FIXTURES, rel), encoding="utf-8",
              errors="replace") as fh:
        return fh.read()


def run_script(name, stdin_text=None, args=None):
    cmd = [PY, os.path.join(SCRIPTS, name)] + (args or [])
    # Force UTF-8 on both ends of the pipe: Windows defaults to cp1252, which
    # cannot encode runner glyphs like jest's check/cross marks.
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run(cmd, input=stdin_text, capture_output=True,
                          text=True, encoding="utf-8", errors="replace",
                          env=env, check=False)


def summary_result(summary_text):
    m = re.search(r"result:\s+(PASS|FAIL)", summary_text)
    return m.group(1) if m else None


def case_runner_output(case):
    text = read_fixture(case["file"])
    expect = case["expect"]

    p = run_script("summarize_tests.py", stdin_text=text)
    check(case["id"], "summarizer exits 0", p.returncode, 0)
    check(case["id"], "summary result", summary_result(p.stdout),
          expect["summary_result"])

    detected = atlas_evidence.detected_test_commands(text)
    check(case["id"], "detected commands", detected, expect["detected"])

    facts = atlas_evidence.verification_facts(case["required"], p.stdout, text)
    check(case["id"], "verification status", facts["status"], expect["status"])


def case_diff(case):
    text = read_fixture(case["file"])
    expect = case["expect"]

    p = run_script("summarize_diff.py", stdin_text=text)
    check(case["id"], "diff summarizer exits 0", p.returncode, 0)
    check(case["id"], "diff summary produced",
          "DIFF SUMMARY" in p.stdout, True)

    hits, err = atlas_common.risky_paths_hit(BASE, case["paths"])
    check(case["id"], "risk-map load", err, None)
    check(case["id"], "risky hits", len(hits), expect["risky_hits"])
    if expect.get("risk_tiers"):
        check(case["id"], "risk tiers", sorted({h[1] for h in hits}),
              sorted(expect["risk_tiers"]))

    suggested, err = atlas_common.suggested_tests_hit(BASE, case["paths"])
    check(case["id"], "test-map load", err, None)
    check(case["id"], "suggested tests", sorted(suggested),
          sorted(expect["suggested"]))

    if "guard_path_exit" in expect:
        g = run_script("guard_precommand.py",
                       args=["--path", case["guard_path"]])
        check(case["id"], f"guard blocks path {case['guard_path']}",
              g.returncode, expect["guard_path_exit"])


def case_session(case):
    expect = case["expect"]
    with tempfile.TemporaryDirectory() as tmp:
        sessions = os.path.join(tmp, ".atlas", "sessions")
        os.makedirs(sessions)
        src = os.path.join(FIXTURES, case["file"])
        with open(src, "rb") as fin, \
                open(os.path.join(sessions, os.path.basename(src)), "wb") as fout:
            fout.write(fin.read())
        result = atlas_doctor.check_session_records(tmp)
        check(case["id"], "doctor session-record status", result.status,
              expect["doctor_status"])


def case_handoff(case):
    expect = case["expect"]
    with tempfile.TemporaryDirectory() as tmp:
        handoff_dir = os.path.join(tmp, ".atlas", "handoff")
        os.makedirs(handoff_dir)
        src = os.path.join(FIXTURES, case["file"])
        with open(src, "rb") as fin, \
                open(os.path.join(handoff_dir, "latest.md"), "wb") as fout:
            fout.write(fin.read())
        result = atlas_doctor.check_handoff_cap(tmp)
        check(case["id"], "doctor handoff-cap status", result.status,
              expect["doctor_status"])


def case_commands(case):
    expect = case["expect"]
    lines = [l.strip() for l in read_fixture(case["file"]).splitlines()
             if l.strip() and not l.strip().startswith("#")]
    for cmd in lines:
        g = run_script("guard_precommand.py", args=["--command", cmd])
        check(case["id"], f"guard exit for: {cmd}", g.returncode,
              expect["guard_exit"])
        if "guard_exit_allow_gated" in expect:
            g2 = run_script("guard_precommand.py",
                            args=["--command", cmd, "--allow-gated"])
            check(case["id"], f"guard --allow-gated exit for: {cmd}",
                  g2.returncode, expect["guard_exit_allow_gated"])


def manifest_covers_all_files(cases):
    listed = {c["file"].replace("\\", "/") for c in cases}
    on_disk = set()
    for root, dirs, files in os.walk(FIXTURES):
        dirs[:] = [directory for directory in dirs if directory != "generated"]
        for name in files:
            rel = os.path.relpath(os.path.join(root, name), FIXTURES)
            rel = rel.replace("\\", "/")
            if rel in ("README.md", "manifest.json"):
                continue
            on_disk.add(rel)
    check("corpus", "manifest lists every fixture file (no orphans)",
          sorted(on_disk - listed), [])
    check("corpus", "every manifest file exists on disk",
          sorted(listed - on_disk), [])


HANDLERS = {
    "runner-output": case_runner_output,
    "diff": case_diff,
    "session": case_session,
    "handoff": case_handoff,
    "commands": case_commands,
}


def main():
    with open(os.path.join(FIXTURES, "manifest.json"), encoding="utf-8") as fh:
        manifest = json.load(fh)
    cases = manifest["cases"]
    manifest_covers_all_files(cases)

    gaps = []
    for case in cases:
        HANDLERS[case["kind"]](case)
        if case.get("known_gap"):
            gaps.append(case["id"])

    print()
    print(f"synthetic fixtures: {len(cases)} cases, {passes} assertions passed, "
          f"{len(failures)} failed")
    if gaps:
        print("known-gap cases (documenting current auditor blind spots): "
              + ", ".join(gaps))
    if failures:
        print("test_synthetic_fixtures: FAILURES PRESENT: "
              + ", ".join(sorted(set(failures))))
        return 1
    print("test_synthetic_fixtures: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
