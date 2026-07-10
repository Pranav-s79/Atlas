#!/usr/bin/env python3
"""Generate the deterministic, explicitly synthetic ATLAS session corpus."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "tests" / "fixtures" / "synthetic" / "generated"
GENERATOR_VERSION = "1.0.0"
SEED = 7102026
SCHEMA = "0.1"


def session(
    session_id: str,
    scenario: str,
    *,
    task: str,
    agent: str | None,
    status: str,
    changed: list[dict[str, str]],
    required: list[str] | None = None,
    detected: list[str] | None = None,
    missing: list[str] | None = None,
    warnings: list[str] | None = None,
    unsupported: list[str] | None = None,
    handoff_created: bool = False,
    expected: list[str] | None = None,
) -> dict[str, Any]:
    required = required or []
    detected = detected or []
    missing = missing or []
    warnings = warnings or []
    unsupported = unsupported or []
    result = "passed" if status in {"verified", "partially_verified"} else "unknown"
    return {
        "synthetic": True,
        "fixtureId": scenario,
        "generatorVersion": GENERATOR_VERSION,
        "deterministicSeed": SEED,
        "scenario": scenario,
        "expectedFindings": expected or [],
        "schemaVersion": SCHEMA,
        "sessionId": session_id,
        "timestamp": _timestamp(session_id),
        "repoRoot": "/synthetic/atlas-fixture-repo",
        "git": {
            "branch": "feat/synthetic",
            "commitBefore": "0" * 40,
            "commitAfter": None,
            "dirtyBefore": bool(changed),
            "dirtyAfter": None,
        },
        "task": {"title": task, "source": "manual", "promptPath": None},
        "agent": {
            "name": agent,
            "adapter": (
                "claude"
                if agent and "claude" in agent.lower()
                else "codex"
                if agent and "codex" in agent.lower()
                else "none"
                if agent
                else "unknown"
            ),
        },
        "changedFiles": changed,
        "tests": {
            "detectedCommands": detected,
            "required": required,
            "missing": missing,
            "status": status,
            "result": result,
        },
        "evidence": {
            "status": status,
            "reportPath": f"tests/fixtures/synthetic/generated/evidence/{scenario}.md",
            "warnings": warnings,
            "missingEvidence": [
                f"required test not observed in captured output: {item}"
                for item in missing
            ],
            "policyViolations": [],
            "unsupportedClaims": unsupported,
        },
        "handoff": {
            "path": f"tests/fixtures/synthetic/generated/handoffs/{scenario}.md",
            "created": handoff_created,
        },
        "assumptions": [],
        "notes": ["SYNTHETIC FIXTURE; not real usage evidence"],
    }


def _timestamp(session_id: str) -> str:
    base = session_id
    if "Z-" in base:
        base = base.split("Z-", 1)[0] + "Z"
    date, time = base.split("T", 1)
    parts = time.removesuffix("Z").split("-")
    return f"{date}T{':'.join(parts)}Z"


def changed(path: str, *, status: str = "modified", risk: str = "low") -> dict[str, str]:
    return {"path": path, "status": status, "riskTier": risk, "riskReason": ""}


def build_records() -> list[dict[str, Any]]:
    records = [
        session("2026-01-01T00-00-01Z", "docs_only", task="Update docs", agent="Codex", status="verified", changed=[changed("docs/guide.md")], expected=["no required tests"]),
        session("2026-01-01T00-00-02Z", "source_test_passed", task="Change source", agent="Claude Code", status="verified", changed=[changed("src/app.py")], required=["pytest -q"], detected=["pytest -q"], expected=["required test passed"]),
        session("2026-01-01T00-00-03Z", "source_test_missing", task="Missing test", agent="Codex", status="not_verified", changed=[changed("src/missing.py")], required=["pytest -q"], missing=["pytest -q"], expected=["missing test reported"]),
        session("2026-01-01T00-00-04Z", "mixed_risk", task="Mixed risk", agent="Codex", status="partially_verified", changed=[changed("src/app.py"), changed("requirements.txt", risk="medium"), changed(".github/workflows/ci.yml", risk="high")], required=["pytest -q"], detected=["pytest -q"], expected=["mixed risk tiers"]),
        session("2026-01-01T00-00-05Z", "high_risk_config", task="CI config", agent="Claude Code", status="missing_evidence", changed=[changed(".github/workflows/release.yml", risk="high")], expected=["high risk propagated"]),
        session("2026-01-01T00-00-06Z", "deleted_file", task="Delete obsolete file", agent="manual", status="verified", changed=[changed("src/old.py", status="deleted")], expected=["deleted status"]),
        session("2026-01-01T00-00-07Z", "renamed_file", task="Rename module", agent="Codex", status="verified", changed=[changed("src/new_name.py", status="renamed")], expected=["renamed destination"]),
        session("2026-01-01T00-00-08Z", "path_with_spaces", task="Space path", agent="Claude Code", status="verified", changed=[changed("src/path with spaces/app.py")], expected=["spaces preserved"]),
        session("2026-01-01T00-00-09Z", "windows_path_normalized", task="Normalize Windows path", agent="Codex", status="verified", changed=[changed("src/windows/path.py")], expected=["forward slash normalization"]),
        session("2026-01-01T00-00-12Z", "partial_evidence", task="Partial tests", agent="Codex", status="partially_verified", changed=[changed("src/a.py"), changed("web/a.test.ts")], required=["npm test", "pytest -q"], detected=["pytest -q"], missing=["npm test"], expected=["partial verification"]),
        session("2026-01-01T00-00-13Z", "unsupported_claim", task="Unsupported claim", agent="Claude Code", status="not_verified", changed=[changed("src/claim.py")], required=["pytest -q"], missing=["pytest -q"], unsupported=["tests-passed: verification status is not_verified"], expected=["unsupported claim retained"]),
        session("2026-01-01T00-00-14Z", "missing_pattern_1", task="Missing pattern one", agent="Codex", status="not_verified", changed=[changed("src/pattern1.py")], required=["pytest -q"], missing=["pytest -q"], expected=["repeated missing test"]),
        session("2026-01-01T00-00-15Z", "missing_pattern_2", task="Missing pattern two", agent="Codex", status="not_verified", changed=[changed("src/pattern2.py")], required=["pytest -q"], missing=["pytest -q"], expected=["repeated missing test"]),
        session("2026-01-01T00-00-16Z", "high_risk_pattern_1", task="Risk pattern one", agent="Claude Code", status="missing_evidence", changed=[changed(".github/workflows/one.yml", risk="high")], expected=["repeated high risk without evidence"]),
        session("2026-01-01T00-00-17Z", "high_risk_pattern_2", task="Risk pattern two", agent="Claude Code", status="missing_evidence", changed=[changed(".github/workflows/two.yml", risk="high")], expected=["repeated high risk without evidence"]),
        session("2026-01-01T00-00-18Z", "agent_claude", task="Claude task", agent="Claude Code", status="verified", changed=[], expected=["Claude adapter"]),
        session("2026-01-01T00-00-19Z", "agent_codex", task="Codex task", agent="Codex", status="verified", changed=[], expected=["Codex adapter"]),
        session("2026-01-01T00-00-20Z", "agent_manual", task="Manual task", agent="manual", status="verified", changed=[], expected=["manual adapter"]),
        session("2026-01-01T00-00-21Z", "agent_unknown", task="Unknown task", agent=None, status="verified", changed=[], expected=["unknown adapter"]),
        session("2026-01-01T00-00-22Z", "no_handoff", task="No handoff", agent="Codex", status="verified", changed=[], handoff_created=False, expected=["handoff absent"]),
        session("2026-01-01T00-00-23Z", "prior_handoff", task="Prior handoff", agent="Claude Code", status="verified", changed=[], handoff_created=True, expected=["prior handoff present"]),
        session("2026-01-01T00-00-24Z", "timestamp_collision", task="Collision one", agent="Codex", status="verified", changed=[], expected=["collision base"]),
        session("2026-01-01T00-00-24Z-2", "timestamp_collision_2", task="Collision two", agent="Codex", status="verified", changed=[], expected=["collision suffix ordering"]),
    ]
    for index in range(105):
        minute, second = divmod(index, 60)
        session_id = f"2026-02-01T00-{minute:02d}-{second:02d}Z"
        records.append(
            session(
                session_id,
                f"large_archive_{index:03d}",
                task=f"Bounded archive task {index:03d}",
                agent="Codex" if index % 2 else "Claude Code",
                status="verified" if index % 3 else "missing_evidence",
                changed=[changed(f"src/archive_{index:03d}.py")],
                expected=["bounded output"],
            )
        )
    return records


def outputs() -> dict[Path, bytes]:
    result: dict[Path, bytes] = {}
    records = build_records()
    cases = []
    artifact_scenarios = {
        "source_test_passed",
        "source_test_missing",
        "partial_evidence",
        "high_risk_config",
        "no_handoff",
        "prior_handoff",
    }
    for record in records:
        path = Path("sessions") / f"{record['sessionId']}.json"
        result[path] = (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()
        scenario = str(record["scenario"])
        evidence = (
            "# SYNTHETIC ATLAS evidence fixture\n\n"
            "This file is deterministic test data, not real usage evidence.\n\n"
            f"- fixtureId: {scenario}\n"
            f"- status: {record['evidence']['status']}\n"
        )
        handoff = (
            "# SYNTHETIC ATLAS handoff fixture\n\n"
            "This file is deterministic test data, not a real handoff.\n\n"
            f"- fixtureId: {scenario}\n"
            f"- task: {record['task']['title']}\n"
        )
        if scenario in artifact_scenarios:
            result[Path("evidence") / f"{scenario}.md"] = evidence.encode()
            result[Path("handoffs") / f"{scenario}.md"] = handoff.encode()
        cases.append(
            {
                "fixtureId": scenario,
                "session": path.as_posix(),
                "expectedFindings": record["expectedFindings"],
            }
        )

    malformed = (
        '{"synthetic": true, "fixtureId": "malformed_session", '
        '"generatorVersion": "1.0.0", "deterministicSeed": 7102026, '
        '"schemaVersion": "0.1", "scenario": "malformed_session", '
        '"expectedFindings": ["invalid JSON is reported"],'
    ).encode()
    result[Path("sessions") / "malformed_session.json"] = malformed
    future = session(
        "2026-01-01T00-00-11Z",
        "unsupported_future_schema",
        task="Future schema",
        agent="Codex",
        status="verified",
        changed=[],
        expected=["future schema rejected"],
    )
    future["schemaVersion"] = "99.0"
    result[Path("sessions") / f"{future['sessionId']}.json"] = (
        json.dumps(future, indent=2, sort_keys=True) + "\n"
    ).encode()
    cases.extend(
        [
            {
                "fixtureId": "malformed_session",
                "session": "sessions/malformed_session.json",
                "expectedFindings": ["invalid JSON is reported"],
            },
            {
                "fixtureId": "unsupported_future_schema",
                "session": f"sessions/{future['sessionId']}.json",
                "expectedFindings": ["future schema rejected"],
            },
        ]
    )
    result[Path("repositories") / "path with spaces" / "README.md"] = (
        "# SYNTHETIC repository fixture\n\nNo real user or repository data.\n"
    ).encode()
    expected = {
        "synthetic": True,
        "fixtureId": "session-reader-expected",
        "generatorVersion": GENERATOR_VERSION,
        "deterministicSeed": SEED,
        "schemaVersion": "1",
        "scenario": "session_reader_corpus",
        "expectedFindings": {
            "validSessionCount": len(records),
            "invalidSessionCount": 2,
            "defaultListLimit": 20,
            "maximumListLimit": 100,
        },
    }
    result[Path("expected") / "sessions.json"] = (
        json.dumps(expected, indent=2, sort_keys=True) + "\n"
    ).encode()

    manifest = {
        "synthetic": True,
        "fixtureId": "deterministic-session-corpus",
        "generatorVersion": GENERATOR_VERSION,
        "deterministicSeed": SEED,
        "schemaVersion": "1",
        "scenario": "all_requested_session_scenarios",
        "expectedFindings": [
            "mechanical behavior and edge-case handling only",
            "not production history or adoption evidence",
        ],
        "cases": cases,
    }
    result[Path("manifest.json")] = (
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    ).encode()
    readme = """# Deterministic synthetic ATLAS corpus

Everything below this directory is synthetic, generated with a fixed seed,
and contains no personal data or secrets. This is not real ATLAS usage and
must never be presented as such. It proves mechanical behavior only. It
does not satisfy real-world adoption or production-history preconditions.

Regenerate with `python tools/generate_synthetic_fixtures.py`. Verify without
writing with `python tools/generate_synthetic_fixtures.py --check`.
"""
    result[Path("README.md")] = readme.encode()
    return result


def check(expected: dict[Path, bytes]) -> int:
    failures = []
    expected_paths = {OUTPUT / relative for relative in expected}
    actual_paths = {path for path in OUTPUT.rglob("*") if path.is_file()} if OUTPUT.exists() else set()
    for relative, content in expected.items():
        path = OUTPUT / relative
        if not path.is_file() or path.read_bytes() != content:
            failures.append(relative.as_posix())
    for extra in sorted(actual_paths - expected_paths):
        failures.append("extra:" + extra.relative_to(OUTPUT).as_posix())
    if failures:
        print("synthetic fixtures differ: " + ", ".join(failures), file=sys.stderr)
        return 1
    digest = hashlib.sha256(b"".join(expected[path] for path in sorted(expected))).hexdigest()
    print(f"synthetic fixtures are deterministic ({len(expected)} files, sha256={digest})")
    return 0


def write(expected: dict[Path, bytes]) -> int:
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    for relative, content in expected.items():
        path = OUTPUT / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    print(f"generated {len(expected)} synthetic fixture files under {OUTPUT}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = outputs()
    return check(expected) if args.check else write(expected)


if __name__ == "__main__":
    raise SystemExit(main())
