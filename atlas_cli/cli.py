"""Native, cross-platform ATLAS command dispatcher."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Sequence

from atlas_cli import __version__, installer, runtime, sessions, task


def _repo_value(args: argparse.Namespace, positional: str = "path") -> str | None:
    return getattr(args, positional, None) or getattr(args, "repo", None)


def _directory(args: argparse.Namespace, positional: str = "path") -> Path:
    return runtime.absolute_directory(_repo_value(args, positional))


def _git_repo(args: argparse.Namespace, positional: str = "path") -> Path:
    return runtime.git_root(_repo_value(args, positional))


def _run_layer_script(
    name: str,
    arguments: Sequence[str],
    *,
    cwd: Path,
    stdin_text: str | None = None,
) -> int:
    result = runtime.execute_script(name, arguments, cwd=cwd, input_text=stdin_text)
    runtime.print_process(result)
    return result.returncode


def _command_init(args: argparse.Namespace) -> int:
    target = _directory(args, "target")
    try:
        root = runtime.git_root(target)
    except ValueError as error:
        print(f"atlas init: {error}", file=sys.stderr)
        return 2
    if root != target:
        print(
            f"atlas init: target must be the Git repository root: {root}",
            file=sys.stderr,
        )
        return 2
    return installer.install(target)


def _command_install(args: argparse.Namespace) -> int:
    return installer.install(_directory(args, "target"), recipe=args.recipe)


def _command_verify(args: argparse.Namespace) -> int:
    target = _directory(args)
    evaluator = target / ".atlas" / "evals" / "verify.py"
    if not evaluator.is_file():
        print(
            f"atlas verify: no ATLAS install found at {target}; run `atlas init`",
            file=sys.stderr,
        )
        return 2
    result = runtime.run([sys.executable, str(evaluator), str(target)], cwd=target)
    runtime.print_process(result)
    return result.returncode


def _command_list(_args: argparse.Namespace) -> int:
    layer = runtime.layer_root()
    version = "unknown"
    try:
        version = str(json.loads((layer / "manifest.json").read_text(encoding="utf-8"))["version"])
    except (OSError, KeyError, json.JSONDecodeError):
        pass
    print("ATLAS layers:")
    print(f"  - base ({version})")
    print("ATLAS recipes:")
    print("  - base (base only)")
    return 0


def _iter_audit_files(target: Path) -> list[str]:
    files: list[str] = []
    for relative_root in (".atlas", ".claude", ".codex", ".agents"):
        root = target / relative_root
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if path.is_file() and "backups" not in path.relative_to(target).parts:
                files.append(path.relative_to(target).as_posix())
    return sorted(files)


def _command_audit(args: argparse.Namespace) -> int:
    target = _directory(args)
    if not (target / ".atlas").is_dir():
        print(f"atlas audit: no ATLAS install found at {target}", file=sys.stderr)
        return 2
    files = _iter_audit_files(target)
    skills = [item for item in files if "/skills/" in item and item.endswith("/SKILL.md")]
    agents = [item for item in files if item.startswith(".claude/agents/") and item.endswith(".md")]
    scripts = [item for item in files if item.startswith(".atlas/scripts/") and item.endswith(".py")]
    print(f"== ATLAS install at {target} ==")
    lock = target / ".atlas" / "manifest.lock.json"
    print("-- manifest.lock.json --")
    if lock.is_file():
        print(lock.read_text(encoding="utf-8").rstrip())
    else:
        print("WARNING: .atlas/manifest.lock.json missing")
    print("-- summary --")
    print(f"  installed files: {len(files)}")
    print(f"  skills detected: {len(skills)}")
    print(f"  agents detected: {len(agents)}")
    print(f"  scripts detected: {len(scripts)}")
    expected = (
        "CLAUDE.md",
        "AGENTS.md",
        ".claude/settings.json",
        ".codex/config.toml",
        ".atlas/scripts/guard_precommand.py",
        ".atlas/evals/verify.py",
    )
    missing = [item for item in expected if not (target / item).exists()]
    print("-- expected-file check --")
    if missing:
        for item in missing:
            print(f"  WARNING: expected file missing: {item}")
    else:
        print("  all core expected files present")
    return 0


def _command_doctor(args: argparse.Namespace) -> int:
    root = _directory(args)
    return _run_layer_script("atlas_doctor.py", [str(root)], cwd=root)


def _command_context(args: argparse.Namespace) -> int:
    root = _directory(args)
    arguments = [str(root)]
    if args.task:
        arguments.extend(["--task", args.task])
    if args.out:
        arguments.extend(["--out", args.out])
    return _run_layer_script("atlas_context.py", arguments, cwd=root)


def _stdin_text() -> str | None:
    if sys.stdin.isatty():
        return None
    value = sys.stdin.read()
    # PowerShell emits a UTF-8 BOM preamble when a pipeline closes with no
    # objects, so an intentionally empty pipe arrives as the bytes EF BB BF.
    # Depending on the stdin encoding those decode either as U+FEFF (utf-8)
    # or as the mojibake "\xef\xbb\xbf" (cp1252/latin-1). Strip both before
    # deciding whether real test output was piped; str.strip() treats
    # neither form as whitespace.
    for bom in ("\ufeff", "\xef\xbb\xbf"):
        if value.startswith(bom):
            value = value[len(bom):]
            break
    return value if value.strip() else None


def _command_evidence(args: argparse.Namespace) -> int:
    root = _directory(args)
    arguments = [str(root)]
    for flag, value in (
        ("--command", args.command),
        ("--task", args.task),
        ("--agent", args.agent),
        ("--out", args.out),
    ):
        if value:
            arguments.extend([flag, value])
    for claim in args.claim:
        arguments.extend(["--claim", claim])
    return _run_layer_script(
        "atlas_evidence.py", arguments, cwd=root, stdin_text=_stdin_text()
    )


def _command_handoff(args: argparse.Namespace) -> int:
    root = _directory(args)
    arguments = [str(root)]
    for flag, value in (
        ("--note", args.note),
        ("--task", args.task),
        ("--agent", args.agent),
        ("--out", args.out),
    ):
        if value:
            arguments.extend([flag, value])
    if args.checkpoint:
        arguments.append("--checkpoint")
    return _run_layer_script("atlas_handoff.py", arguments, cwd=root)


def _command_update(args: argparse.Namespace) -> int:
    root = _directory(args)
    return _run_layer_script(
        "atlas_update.py",
        ["--source", str(runtime.layer_root()), str(root)],
        cwd=root,
    )


def _command_task_start(args: argparse.Namespace) -> int:
    return task.start(_git_repo(args), args.description, args.agent)


def _command_task_status(args: argparse.Namespace) -> int:
    return task.status(_git_repo(args), as_json=args.json)


def _command_task_finish(args: argparse.Namespace) -> int:
    root = _git_repo(args)
    test_results = task.read_test_results(
        Path(args.test_results).expanduser().resolve() if args.test_results else None
    )
    return task.finish(
        root,
        agent=args.agent,
        note=args.note,
        test_results=test_results,
    )


def _command_task_checkpoint(args: argparse.Namespace) -> int:
    return task.checkpoint(_git_repo(args), note=args.note, agent=args.agent)


def _command_task_resume(args: argparse.Namespace) -> int:
    return task.resume(_git_repo(args))


def _command_sessions_list(args: argparse.Namespace) -> int:
    return sessions.list_sessions(_git_repo(args), limit=args.limit, as_json=args.json)


def _command_sessions_show(args: argparse.Namespace) -> int:
    return sessions.show_session(_git_repo(args), args.session_id, as_json=args.json)


def _command_sessions_timeline(args: argparse.Namespace) -> int:
    return sessions.timeline(
        _git_repo(args),
        agent=args.agent,
        status=args.status,
        risk=args.risk,
        limit=args.limit,
        as_json=args.json,
    )


def _command_legacy(args: argparse.Namespace) -> int:
    root = _git_repo(args)
    trailing = list(args.arguments)
    if getattr(args, "cmd", None):
        trailing = ["--cmd", args.cmd, *trailing]
    arguments = [args.legacy_command, str(root), *trailing]
    return _run_layer_script("atlas_flow.py", arguments, cwd=root)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="atlas",
        description="Local-first repository governance, evidence, and continuity",
    )
    parser.add_argument("--version", action="version", version=f"ATLAS {__version__}")
    parser.add_argument(
        "--repo", help="explicit repository path (defaults to the current repository)"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="initialize ATLAS in a Git repo")
    init_parser.add_argument("target", nargs="?")
    init_parser.set_defaults(handler=_command_init)

    install_parser = subparsers.add_parser(
        "install", help="copy the base layer into a directory (compatibility command)"
    )
    install_parser.add_argument("--recipe", default="base")
    install_parser.add_argument("--target", dest="target")
    install_parser.set_defaults(handler=_command_install)

    for name, help_text, handler in (
        ("verify", "run installed setup evaluation", _command_verify),
        ("audit", "report installed ATLAS files", _command_audit),
        ("doctor", "report repository readiness", _command_doctor),
        ("update", "report source-layer drift without writing", _command_update),
    ):
        command_parser = subparsers.add_parser(name, help=help_text)
        command_parser.add_argument("path", nargs="?")
        command_parser.set_defaults(handler=handler)

    list_parser = subparsers.add_parser("list", help="list available layers")
    list_parser.set_defaults(handler=_command_list)

    context_parser = subparsers.add_parser("context", help="generate the Dossier")
    context_parser.add_argument("path", nargs="?")
    context_parser.add_argument("--task")
    context_parser.add_argument("--out")
    context_parser.set_defaults(handler=_command_context)

    evidence_parser = subparsers.add_parser("evidence", help="generate evidence and a session")
    evidence_parser.add_argument("path", nargs="?")
    evidence_parser.add_argument("--command")
    evidence_parser.add_argument("--task")
    evidence_parser.add_argument("--agent")
    evidence_parser.add_argument("--claim", action="append", default=[])
    evidence_parser.add_argument("--out")
    evidence_parser.set_defaults(handler=_command_evidence)

    handoff_parser = subparsers.add_parser("handoff", help="write the latest handoff")
    handoff_parser.add_argument("path", nargs="?")
    handoff_parser.add_argument("--note")
    handoff_parser.add_argument("--checkpoint", action="store_true")
    handoff_parser.add_argument("--task")
    handoff_parser.add_argument("--agent")
    handoff_parser.add_argument("--out")
    handoff_parser.set_defaults(handler=_command_handoff)

    task_parser = subparsers.add_parser("task", help="manage the autonomous task lifecycle")
    task_subparsers = task_parser.add_subparsers(dest="task_command", required=True)
    task_start = task_subparsers.add_parser("start", help="run readiness and generate a Dossier")
    task_start.add_argument("description")
    task_start.add_argument("path", nargs="?")
    task_start.add_argument("--agent")
    task_start.set_defaults(handler=_command_task_start)
    task_status = task_subparsers.add_parser("status", help="show factual active-task state")
    task_status.add_argument("path", nargs="?")
    task_status.add_argument("--json", action="store_true")
    task_status.set_defaults(handler=_command_task_status)
    task_finish = task_subparsers.add_parser("finish", help="generate evidence, session, and handoff")
    task_finish.add_argument("path", nargs="?")
    task_finish.add_argument("--agent")
    task_finish.add_argument("--note")
    task_finish.add_argument("--test-results")
    task_finish.set_defaults(handler=_command_task_finish)
    task_checkpoint = task_subparsers.add_parser(
        "checkpoint",
        help="write a non-verifying session-limit checkpoint for the active task",
    )
    task_checkpoint.add_argument("path", nargs="?")
    task_checkpoint.add_argument(
        "--note", required=True, help="safe resume point for the next session"
    )
    task_checkpoint.add_argument("--agent")
    task_checkpoint.set_defaults(handler=_command_task_checkpoint)
    task_resume = task_subparsers.add_parser("resume", help="refresh continuation context")
    task_resume.add_argument("path", nargs="?")
    task_resume.set_defaults(handler=_command_task_resume)

    sessions_parser = subparsers.add_parser("sessions", help="inspect schema-validated sessions")
    session_subparsers = sessions_parser.add_subparsers(dest="sessions_command", required=True)
    sessions_list = session_subparsers.add_parser("list", help="list newest sessions")
    sessions_list.add_argument("path", nargs="?")
    sessions_list.add_argument("--limit", type=int, default=sessions.DEFAULT_LIMIT)
    sessions_list.add_argument("--json", action="store_true")
    sessions_list.set_defaults(handler=_command_sessions_list)
    sessions_show = session_subparsers.add_parser("show", help="show one factual session")
    sessions_show.add_argument("session_id")
    sessions_show.add_argument("path", nargs="?")
    sessions_show.add_argument("--json", action="store_true")
    sessions_show.set_defaults(handler=_command_sessions_show)
    sessions_timeline = session_subparsers.add_parser("timeline", help="show a bounded chronology")
    sessions_timeline.add_argument("path", nargs="?")
    sessions_timeline.add_argument("--agent")
    sessions_timeline.add_argument("--status", choices=sorted(sessions.VERIFICATION_STATUSES))
    sessions_timeline.add_argument("--risk", choices=sorted(sessions.RISK_TIERS))
    sessions_timeline.add_argument("--limit", type=int, default=sessions.DEFAULT_LIMIT)
    sessions_timeline.add_argument("--json", action="store_true")
    sessions_timeline.set_defaults(handler=_command_sessions_timeline)

    for name in ("start", "check", "done"):
        legacy = subparsers.add_parser(
            name, help=f"compatibility alias for the pre-native {name} workflow"
        )
        if name == "check":
            legacy.add_argument("--cmd")
        legacy.add_argument("arguments", nargs=argparse.REMAINDER)
        legacy.set_defaults(handler=_command_legacy, legacy_command=name)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        return int(args.handler(args))
    except (RuntimeError, ValueError, sessions.SessionError) as error:
        print(f"atlas: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("atlas: interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
