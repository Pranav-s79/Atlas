"""Bounded, repo-local ATLAS task lifecycle."""

from __future__ import annotations

import datetime as dt
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from atlas_cli import runtime

TASK_SCHEMA_VERSION = "1"
ACTIVE_TASK = Path(".atlas/task/active.json")
DOSSIER = ".atlas/context/atlas-context.md"
MAX_TEST_RESULTS_BYTES = 1_048_576
MAX_TASK_CHARACTERS = 2_000
MAX_NOTE_CHARACTERS = 2_000
MAX_AGENT_CHARACTERS = 200


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _task_id(timestamp: str) -> str:
    return "task-" + timestamp.replace(":", "-")


def _git_value(root: Path, *arguments: str) -> str | None:
    result = runtime.run(["git", *arguments], cwd=root)
    value = result.stdout.strip()
    return value if result.returncode == 0 and value else None


def _state_path(root: Path) -> Path:
    return root / ACTIVE_TASK


def read_state(root: Path) -> dict[str, Any] | None:
    path = _state_path(root)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"active task state is unreadable: {path}: {error}") from error
    if not isinstance(data, dict) or data.get("schemaVersion") != TASK_SCHEMA_VERSION:
        raise ValueError(
            f"unsupported active task schema: {data.get('schemaVersion')!r}"
        )
    return data


def write_state(root: Path, state: dict[str, Any]) -> None:
    path = _state_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".active-", suffix=".json", dir=path.parent, text=True
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(state, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temporary, path)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise


def _changed_count(root: Path) -> int:
    result = runtime.run(
        ["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
        cwd=root,
    )
    if result.returncode != 0 or not result.stdout:
        return 0
    records = result.stdout.split("\0")
    count = 0
    index = 0
    while index < len(records):
        record = records[index]
        index += 1
        if not record:
            continue
        count += 1
        if len(record) >= 2 and ("R" in record[:2] or "C" in record[:2]):
            index += 1
    return count


def _artifact_exists(root: Path, relative: str) -> bool:
    return (root / relative).is_file()


def start(root: Path, title: str, agent: str | None) -> int:
    title = title.strip()
    if not title:
        print("atlas task start: task description must not be empty")
        return 2
    if len(title) > MAX_TASK_CHARACTERS:
        print(
            f"atlas task start: task description exceeds {MAX_TASK_CHARACTERS} characters"
        )
        return 2
    if agent and len(agent) > MAX_AGENT_CHARACTERS:
        print(f"atlas task start: agent exceeds {MAX_AGENT_CHARACTERS} characters")
        return 2
    if not (root / ".atlas" / "manifest.lock.json").is_file():
        print("atlas task start: ATLAS is not initialized; run `atlas init` first")
        return 2
    existing = read_state(root)
    if existing and existing.get("status") == "active":
        print(
            "atlas task start: an active task already exists: "
            f"{existing.get('taskTitle')!r}; finish it before starting another"
        )
        return 1

    print("== readiness ==")
    doctor = runtime.execute_script("atlas_doctor.py", [str(root)], cwd=root)
    runtime.print_process(doctor)
    if doctor.returncode != 0:
        print("atlas task start: readiness has blocking failures; task was not started")
        return 1

    context = runtime.execute_script(
        "atlas_context.py", [str(root), "--task", title], cwd=root
    )
    runtime.print_process(context)
    if context.returncode != 0:
        return context.returncode

    started = _now()
    state: dict[str, Any] = {
        "schemaVersion": TASK_SCHEMA_VERSION,
        "taskId": _task_id(started),
        "taskTitle": title,
        "startedAt": started,
        "repoRoot": root.as_posix(),
        "branch": _git_value(root, "branch", "--show-current"),
        "startingCommit": _git_value(root, "rev-parse", "HEAD"),
        "requestedAgent": agent,
        "dossierPath": DOSSIER,
        "status": "active",
    }
    write_state(root, state)
    print(f"atlas task start: active task {state['taskId']}")
    print(f"atlas task start: read {DOSSIER} before editing")
    return 0


def status(root: Path, *, as_json: bool = False) -> int:
    state = read_state(root)
    changed = _changed_count(root)
    payload = {
        "active": bool(state and state.get("status") == "active"),
        "task": state.get("taskTitle") if state else None,
        "branch": _git_value(root, "branch", "--show-current"),
        "startingCommit": state.get("startingCommit") if state else None,
        "changedFileCount": changed,
        "dossierPath": state.get("dossierPath") if state else None,
        "evidenceExists": _artifact_exists(
            root, ".atlas/evidence/evidence-latest.md"
        ),
        "handoffExists": _artifact_exists(root, ".atlas/handoff/latest.md"),
        "nextAction": (
            "atlas task finish"
            if state and state.get("status") == "active"
            else "atlas task start \"<task>\""
        ),
    }
    if as_json:
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0
    print("ATLAS TASK STATUS")
    print(f"  active: {str(payload['active']).lower()}")
    print(f"  task: {payload['task'] or '(none)'}")
    print(f"  branch: {payload['branch'] or '(detached/unknown)'}")
    print(f"  starting commit: {payload['startingCommit'] or '(none)'}")
    print(f"  changed files: {changed}")
    print(f"  Dossier: {payload['dossierPath'] or '(none)'}")
    print(f"  evidence exists: {str(payload['evidenceExists']).lower()}")
    print(f"  handoff exists: {str(payload['handoffExists']).lower()}")
    print(f"  next: {payload['nextAction']}")
    return 0


def read_test_results(path: Path | None) -> str | None:
    if path is None:
        return None
    if not path.is_file():
        raise ValueError(f"test-results file not found: {path}")
    size = path.stat().st_size
    if size > MAX_TEST_RESULTS_BYTES:
        raise ValueError(
            f"test-results file exceeds {MAX_TEST_RESULTS_BYTES} bytes: {path}"
        )
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"test-results file is not UTF-8 text: {path}") from error


def _new_session(root: Path, before: set[Path]) -> Path | None:
    directory = root / ".atlas" / "sessions"
    after = set(directory.glob("*.json")) if directory.is_dir() else set()
    created = sorted(after - before, key=lambda path: path.name)
    return created[-1] if created else None


def finish(
    root: Path,
    *,
    agent: str | None,
    note: str | None,
    test_results: str | None,
) -> int:
    if agent and len(agent) > MAX_AGENT_CHARACTERS:
        print(f"atlas task finish: agent exceeds {MAX_AGENT_CHARACTERS} characters")
        return 2
    if note and len(note) > MAX_NOTE_CHARACTERS:
        print(f"atlas task finish: note exceeds {MAX_NOTE_CHARACTERS} characters")
        return 2
    state = read_state(root)
    if not state or state.get("status") != "active":
        print("atlas task finish: no active task; run `atlas task start` first")
        return 2
    sessions_dir = root / ".atlas" / "sessions"
    before = set(sessions_dir.glob("*.json")) if sessions_dir.is_dir() else set()
    effective_agent = agent or state.get("requestedAgent")
    arguments = [str(root), "--task", str(state["taskTitle"])]
    if effective_agent:
        arguments.extend(["--agent", str(effective_agent)])
    evidence = runtime.execute_script(
        "atlas_evidence.py", arguments, cwd=root, input_text=test_results
    )
    runtime.print_process(evidence)
    if evidence.returncode != 0:
        return evidence.returncode

    session_path = _new_session(root, before)
    if session_path is None:
        print("atlas task finish: evidence did not create a session record")
        return 1
    try:
        session = json.loads(session_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"atlas task finish: session record is unreadable: {error}")
        return 1

    handoff_arguments = [str(root)]
    if note:
        handoff_arguments.extend(["--note", note])
    handoff = runtime.execute_script(
        "atlas_handoff.py", handoff_arguments, cwd=root
    )
    runtime.print_process(handoff)
    if handoff.returncode != 0:
        return handoff.returncode

    state["status"] = "completed"
    write_state(root, state)
    tests = session.get("tests") or {}
    evidence_facts = session.get("evidence") or {}
    changed = session.get("changedFiles") or []
    print("ATLAS TASK FINISH")
    print(f"  changed files: {len(changed)}")
    print(
        "  required tests: "
        + (", ".join(tests.get("required") or []) or "none mapped")
    )
    print(
        "  observed tests: "
        + (", ".join(tests.get("detectedCommands") or []) or "none")
    )
    print(
        "  missing evidence: "
        + ("; ".join(evidence_facts.get("missingEvidence") or []) or "none")
    )
    print(f"  verification status: {evidence_facts.get('status', 'unknown')}")
    print("  handoff: .atlas/handoff/latest.md")
    print("  ATLAS did not commit or push any changes")
    return 0


def checkpoint(root: Path, *, note: str, agent: str | None) -> int:
    """Write a non-verifying session-limit checkpoint for the active task.

    Composes the existing `atlas handoff --checkpoint` primitive, filling the
    task title (and agent, when recorded) from the active-task state so a
    near-limit agent never retypes them. The task stays active: a checkpoint
    is a pause with a safe resume point, not a completion, and it never
    claims verification.
    """
    note = (note or "").strip()
    if not note:
        print("atlas task checkpoint: --note with a safe resume point is required")
        return 2
    if len(note) > MAX_NOTE_CHARACTERS:
        print(
            f"atlas task checkpoint: note exceeds {MAX_NOTE_CHARACTERS} characters"
        )
        return 2
    if agent and len(agent) > MAX_AGENT_CHARACTERS:
        print(f"atlas task checkpoint: agent exceeds {MAX_AGENT_CHARACTERS} characters")
        return 2
    state = read_state(root)
    if not state or state.get("status") != "active":
        print("atlas task checkpoint: no active task; run `atlas task start` first")
        return 2
    effective_agent = agent or state.get("requestedAgent")
    if not effective_agent:
        print(
            "atlas task checkpoint: no agent recorded on the active task; "
            "pass --agent (e.g. --agent \"Claude Code\")"
        )
        return 2

    handoff = runtime.execute_script(
        "atlas_handoff.py",
        [
            str(root),
            "--checkpoint",
            "--task", str(state["taskTitle"]),
            "--agent", str(effective_agent),
            "--note", note,
        ],
        cwd=root,
    )
    runtime.print_process(handoff)
    if handoff.returncode != 0:
        return handoff.returncode
    print("ATLAS TASK CHECKPOINT")
    print(f"  task: {state['taskTitle']} (still active)")
    print(f"  agent: {effective_agent}")
    print("  handoff: .atlas/handoff/latest.md (checkpoint, NOT verified)")
    print("  resume with: atlas task resume")
    return 0


def resume(root: Path) -> int:
    handoff = root / ".atlas" / "handoff" / "latest.md"
    if not handoff.is_file():
        print("atlas task resume: no handoff found at .atlas/handoff/latest.md")
        return 2
    state = read_state(root)
    title = str(state.get("taskTitle")) if state else "Continue from latest handoff"
    context = runtime.execute_script(
        "atlas_context.py", [str(root), "--task", f"Continue: {title}"], cwd=root
    )
    runtime.print_process(context)
    if context.returncode != 0:
        return context.returncode
    if state:
        state["status"] = "active"
        write_state(root, state)

    text = handoff.read_text(encoding="utf-8")
    lines = text.splitlines()

    def section(header: str) -> list[str]:
        values: list[str] = []
        active = False
        for line in lines:
            if line == header:
                active = True
                continue
            if active and line.startswith("## "):
                break
            if active and line.strip():
                values.append(line)
        return values

    changed = section("## Files changed")[:8]
    missing = section("## Missing evidence")[:8]
    read_first = section("## Read first")[:8]
    recommended = section("## Next recommended task")[:2]
    print("ATLAS TASK RESUME")
    print(f"  last task: {title}")
    print("  what changed:")
    for line in changed or ["- none recorded"]:
        print(f"    {line}")
    print("  remains unverified:")
    for line in missing[:8] or ["- none recorded"]:
        print(f"    {line}")
    print("  files to read:")
    for line in read_first or ["- AGENTS.md or CLAUDE.md", "- .atlas/handoff/latest.md"]:
        print(f"    {line}")
    print("  next recommended task:")
    for line in recommended or ["Continue the task and produce fresh evidence."]:
        print(f"    {line}")
    print("\nContinuation prompt:")
    print(
        f"Read the Dossier and latest handoff, continue {title!r}, run the "
        "relevant project tests, then run `atlas task finish`. Do not claim "
        "verification when evidence is missing, and do not commit or push "
        "without separate human approval."
    )
    return 0
