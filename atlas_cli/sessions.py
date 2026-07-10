"""Strict, bounded readers for ATLAS session schema 0.1."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

SUPPORTED_SCHEMA = "0.1"
DEFAULT_LIMIT = 20
MAX_LIMIT = 100
VERIFICATION_STATUSES = {
    "verified",
    "partially_verified",
    "not_verified",
    "missing_evidence",
}
RISK_TIERS = {"low", "medium", "high", "unknown"}


class SessionError(ValueError):
    pass


@dataclass(frozen=True)
class SessionRecord:
    path: Path
    data: dict[str, Any]


def _mapping(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SessionError(f"{field} must be an object")
    return value


def _list(value: Any, field: str) -> list[Any]:
    if not isinstance(value, list):
        raise SessionError(f"{field} must be an array")
    return value


def validate(data: Any, filename: str) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise SessionError("record must be a JSON object")
    version = data.get("schemaVersion")
    if version != SUPPORTED_SCHEMA:
        raise SessionError(f"unsupported schemaVersion {version!r}")
    for field in ("sessionId", "timestamp", "repoRoot"):
        if not isinstance(data.get(field), str) or not data[field]:
            raise SessionError(f"{field} must be a non-empty string")
    if data["sessionId"] != filename.removesuffix(".json"):
        raise SessionError("sessionId does not match the filename")

    git = _mapping(data.get("git"), "git")
    task = _mapping(data.get("task"), "task")
    agent = _mapping(data.get("agent"), "agent")
    tests = _mapping(data.get("tests"), "tests")
    evidence = _mapping(data.get("evidence"), "evidence")
    handoff = _mapping(data.get("handoff"), "handoff")
    changed = _list(data.get("changedFiles"), "changedFiles")
    _list(data.get("assumptions"), "assumptions")
    _list(data.get("notes"), "notes")

    for field in ("branch", "commitBefore", "commitAfter"):
        if field not in git:
            raise SessionError(f"git.{field} is required")
    if "title" not in task:
        raise SessionError("task.title is required")
    if "name" not in agent:
        raise SessionError("agent.name is required")
    for field in ("required", "missing", "detectedCommands"):
        _list(tests.get(field), f"tests.{field}")
    status = evidence.get("status")
    if status not in VERIFICATION_STATUSES:
        raise SessionError(f"evidence.status is invalid: {status!r}")
    if tests.get("status") not in VERIFICATION_STATUSES:
        raise SessionError(f"tests.status is invalid: {tests.get('status')!r}")
    for field in ("warnings", "missingEvidence", "unsupportedClaims"):
        _list(evidence.get(field), f"evidence.{field}")
    if "path" not in handoff or "created" not in handoff:
        raise SessionError("handoff.path and handoff.created are required")
    for index, item in enumerate(changed):
        item = _mapping(item, f"changedFiles[{index}]")
        if not isinstance(item.get("path"), str) or not item["path"]:
            raise SessionError(f"changedFiles[{index}].path must be non-empty")
        if item.get("riskTier") not in RISK_TIERS:
            raise SessionError(
                f"changedFiles[{index}].riskTier is invalid: "
                f"{item.get('riskTier')!r}"
            )
    return data


def load(root: Path) -> tuple[list[SessionRecord], list[dict[str, str]]]:
    directory = root / ".atlas" / "sessions"
    if not directory.is_dir():
        return [], []
    records: list[SessionRecord] = []
    warnings: list[dict[str, str]] = []
    for path in sorted(directory.glob("*.json"), key=lambda item: item.name):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            data = validate(raw, path.name)
        except (OSError, json.JSONDecodeError, SessionError) as error:
            warnings.append({"file": path.name, "error": str(error)})
            continue
        records.append(SessionRecord(path=path, data=data))
    records.sort(
        key=lambda record: (
            str(record.data["timestamp"]), str(record.data["sessionId"])
        ),
        reverse=True,
    )
    return records, warnings


def _bounded_limit(limit: int) -> int:
    if limit < 1 or limit > MAX_LIMIT:
        raise SessionError(f"--limit must be between 1 and {MAX_LIMIT}")
    return limit


def _summary(record: SessionRecord) -> dict[str, Any]:
    data = record.data
    changed = data["changedFiles"]
    return {
        "sessionId": data["sessionId"],
        "timestamp": data["timestamp"],
        "task": data["task"].get("title"),
        "agent": data["agent"].get("name"),
        "verificationStatus": data["evidence"].get("status"),
        "changedFileCount": len(changed),
        "riskyFileCount": sum(
            1 for item in changed if item.get("riskTier") in {"medium", "high"}
        ),
        "missingTestCount": len(data["tests"].get("missing") or []),
    }


def _emit_warnings(warnings: Iterable[dict[str, str]]) -> None:
    for warning in warnings:
        print(
            f"atlas sessions: WARNING: skipped {warning['file']}: "
            f"{warning['error']}",
            file=sys.stderr,
        )


def list_sessions(root: Path, *, limit: int, as_json: bool) -> int:
    limit = _bounded_limit(limit)
    records, warnings = load(root)
    rows = [_summary(record) for record in records[:limit]]
    if as_json:
        print(json.dumps({"sessions": rows, "warnings": warnings}, indent=2, sort_keys=True))
        return 0
    _emit_warnings(warnings)
    if not rows:
        print("No valid ATLAS sessions found.")
        return 0
    print(
        "SESSION ID | TIMESTAMP | TASK | AGENT | STATUS | CHANGED | RISKY | MISSING"
    )
    for row in rows:
        print(
            f"{row['sessionId']} | {row['timestamp']} | "
            f"{row['task'] or '-'} | {row['agent'] or '-'} | "
            f"{row['verificationStatus']} | {row['changedFileCount']} | "
            f"{row['riskyFileCount']} | {row['missingTestCount']}"
        )
    return 0

def show_session(root: Path, session_id: str, *, as_json: bool) -> int:
    records, warnings = load(root)
    record = next(
        (item for item in records if item.data["sessionId"] == session_id), None
    )
    if record is None:
        direct_warning = next(
            (item for item in warnings if item["file"] == session_id + ".json"),
            None,
        )
        if direct_warning:
            print(
                f"atlas sessions show: invalid record {session_id}: "
                f"{direct_warning['error']}",
                file=sys.stderr,
            )
        else:
            print(f"atlas sessions show: session not found: {session_id}", file=sys.stderr)
        return 2
    data = record.data
    if as_json:
        print(json.dumps(data, indent=2, sort_keys=True))
        return 0
    _emit_warnings(warnings)
    print(f"Session: {data['sessionId']}")
    print(f"Timestamp: {data['timestamp']}")
    print(f"Task: {data['task'].get('title') or '(not recorded)'}")
    print(f"Agent: {data['agent'].get('name') or '(not recorded)'}")
    print(f"Branch: {data['git'].get('branch') or '(unknown)'}")
    print(f"Commit: {data['git'].get('commitBefore') or '(none)'}")
    print(f"Verification: {data['evidence'].get('status')}")
    print("Changed files:")
    for item in data["changedFiles"] or []:
        print(
            f"  - {item['path']} -- {item.get('status')} -- "
            f"risk={item.get('riskTier')}"
        )
    if not data["changedFiles"]:
        print("  - none")
    print(
        "Tests required: "
        + (", ".join(data["tests"].get("required") or []) or "none")
    )
    print(
        "Tests observed: "
        + (", ".join(data["tests"].get("detectedCommands") or []) or "none")
    )
    print(
        "Missing tests: "
        + (", ".join(data["tests"].get("missing") or []) or "none")
    )
    print(
        "Warnings: "
        + ("; ".join(data["evidence"].get("warnings") or []) or "none")
    )
    print(f"Handoff: {data['handoff'].get('path') or '(none)'}")
    print(
        "Assumptions: " + ("; ".join(data.get("assumptions") or []) or "none")
    )
    return 0


def timeline(
    root: Path,
    *,
    agent: str | None,
    status: str | None,
    risk: str | None,
    limit: int,
    as_json: bool,
) -> int:
    limit = _bounded_limit(limit)
    records, warnings = load(root)
    filtered = []
    for record in records:
        data = record.data
        if agent and str(data["agent"].get("name") or "").casefold() != agent.casefold():
            continue
        if status and data["evidence"].get("status") != status:
            continue
        if risk and not any(
            item.get("riskTier") == risk for item in data["changedFiles"]
        ):
            continue
        filtered.append(record)
    selected = list(reversed(filtered[:limit]))
    rows = [_summary(record) for record in selected]
    if as_json:
        print(json.dumps({"timeline": rows, "warnings": warnings}, indent=2, sort_keys=True))
        return 0
    _emit_warnings(warnings)
    if not rows:
        print("No valid ATLAS sessions match the requested timeline.")
        return 0
    for row in rows:
        print(
            f"{row['timestamp']}  {row['sessionId']}  "
            f"{row['agent'] or '-'}  {row['verificationStatus']}  "
            f"{row['task'] or '-'}"
        )
    return 0
