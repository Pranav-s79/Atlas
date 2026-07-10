#!/usr/bin/env python3
"""Atlas short workflow -- the 3-command flow on top of the full CLI.

These are convenience wrappers, not new capabilities: each one composes the
existing atlas_context / atlas_evidence / atlas_handoff scripts and remembers
the current task in a small local state file so you never retype it.

  atlas start "task"   -> doctor + context (the Dossier); saves the task
  atlas check [--cmd C] -> auto-detects the test command, runs it, pipes the
                           output into evidence using the saved task
  atlas done [note]     -> handoff; auto-writes a note from the evidence status
                           unless you pass one

State lives in .atlas/.current-task (one line: the task string). The full
commands (atlas context/evidence/handoff/doctor) keep working unchanged.

Usage:
  python atlas_flow.py start [ROOT] "task"
  python atlas_flow.py check [ROOT] [--cmd "npm test"]
  python atlas_flow.py done  [ROOT] [note...]
"""
import os
import shlex
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import atlas_common  # noqa: E402

STATE_REL = os.path.join(".atlas", ".current-task")
EVIDENCE_REL = os.path.join(".atlas", "evidence", "evidence-latest.md")


def _script(name):
    return os.path.join(HERE, name)


def _run_script(name, args, cwd, input_text=None):
    """Run a sibling atlas_*.py in-process-friendly (inherits stdout unless we
    need to capture it). Returns the CompletedProcess."""
    cmd = [atlas_common.py(), _script(name)] + args
    if input_text is None:
        # Let output flow straight to the user's console.
        return subprocess.run(cmd, cwd=cwd, check=False)
    return subprocess.run(cmd, cwd=cwd, input=input_text, text=True,
                          capture_output=True, check=False)


def _state_path(root):
    return os.path.join(root, STATE_REL)


def save_task(root, task):
    path = _state_path(root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(task.strip() + "\n")


def load_task(root):
    path = _state_path(root)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        line = fh.readline().strip()
    return line or None


def detect_test_command(root):
    """Return a test command STRING auto-detected from repo files, or None.

    Kept deliberately small and boring: Node first (package.json with a test
    script), then pytest if there is any sign of Python tests. No dependency
    installs, no network, no guessing beyond these.
    """
    pkg = os.path.join(root, "package.json")
    if os.path.exists(pkg):
        # Only claim `npm test` if a test script is actually defined and is not
        # the npm default "no test specified" placeholder.
        try:
            import json
            with open(pkg, encoding="utf-8") as fh:
                data = json.load(fh)
            script = (data.get("scripts") or {}).get("test", "")
        except Exception:
            script = ""
        if script and "no test specified" not in script:
            mgr = "npm"
            if os.path.exists(os.path.join(root, "pnpm-lock.yaml")):
                mgr = "pnpm"
            elif os.path.exists(os.path.join(root, "yarn.lock")):
                mgr = "yarn"
            return f"{mgr} test"

    # Python: pytest if configured or a tests/ dir or test_*.py files exist.
    py_signals = [
        os.path.exists(os.path.join(root, "pytest.ini")),
        os.path.exists(os.path.join(root, "tox.ini")),
        os.path.exists(os.path.join(root, "setup.cfg")),
        os.path.isdir(os.path.join(root, "tests")),
        os.path.isdir(os.path.join(root, "test")),
    ]
    pyproject = os.path.join(root, "pyproject.toml")
    if os.path.exists(pyproject):
        try:
            with open(pyproject, encoding="utf-8") as fh:
                py_signals.append("pytest" in fh.read())
        except Exception:
            pass
    if any(py_signals):
        # Plain pytest (not -q): quiet mode suppresses the "==== N passed ===="
        # banner that the evidence auditor uses to recognize WHICH runner ran,
        # so -q output can never reach `verified`.
        return "pytest"
    return None


def cmd_start(root, task):
    if not task:
        print('atlas start: a task is required, e.g. atlas start "Add rate limiting"',
              file=sys.stderr)
        return 2
    save_task(root, task)
    print(f'atlas start: task saved -> "{task}"')
    print("== doctor ==")
    _run_script("atlas_doctor.py", [root], cwd=root)
    print("== context (Dossier) ==")
    rc = _run_script("atlas_context.py", [root, "--task", task], cwd=root)
    print()
    print("Next: make the change (or hand the Dossier to your agent), then run:")
    print("  atlas check      # runs your tests + records evidence")
    print("  atlas done       # writes the handoff")
    return rc.returncode


def cmd_check(root, cmd_override):
    task = load_task(root)
    if not task:
        print('atlas check: no saved task. Run: atlas start "your task" first.',
              file=sys.stderr)
        return 2

    test_cmd = cmd_override if cmd_override else detect_test_command(root)

    if not test_cmd:
        print("atlas check: could not auto-detect a test command "
              "(no package.json test script or pytest signs).", file=sys.stderr)
        print('  Pass one explicitly:  atlas check --cmd "your test command"',
              file=sys.stderr)
        return 2

    print(f'atlas check: task "{task}"')
    print(f"atlas check: running tests -> {test_cmd}")
    try:
        parts = shlex.split(test_cmd, posix=os.name != "nt")
        if not parts:
            raise OSError("empty command")
        executable = shutil.which(parts[0])
        if not executable:
            raise OSError(f"executable not found: {parts[0]}")
        command = [executable, *parts[1:]]
        if os.name == "nt" and executable.lower().endswith((".cmd", ".bat")):
            command = [
                os.environ.get("COMSPEC", "cmd.exe"),
                "/d",
                "/s",
                "/c",
                subprocess.list2cmdline(command),
            ]
        proc = subprocess.run(command, cwd=root, shell=False,
                              capture_output=True, text=True, check=False)
    except OSError as e:
        print(f"atlas check: could not run test command: {test_cmd} ({e})",
              file=sys.stderr)
        print('  Pass one explicitly:  atlas check --cmd "your test command"',
              file=sys.stderr)
        return 2

    output = (proc.stdout or "") + (proc.stderr or "")
    # Echo the test output so the user sees it, then feed it into evidence.
    sys.stdout.write(output)
    if not output.endswith("\n"):
        sys.stdout.write("\n")

    ev = _run_script("atlas_evidence.py",
                     [root, "--task", task, "--agent", "atlas check"],
                     cwd=root, input_text=output)
    # atlas_evidence prints where it wrote; surface it plus the resulting status.
    if ev.stdout:
        sys.stdout.write(ev.stdout)
    if ev.stderr:
        sys.stderr.write(ev.stderr)
    status = read_evidence_status(root)
    if status:
        print(f"atlas check: evidence status = {status}")
    print("Next: atlas done   # writes the handoff")
    return ev.returncode


def read_evidence_status(root):
    path = os.path.join(root, EVIDENCE_REL)
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                s = line.strip()
                if s.startswith("- status:"):
                    return s.split(":", 1)[1].strip()
    except Exception:
        return None
    return None


def cmd_done(root, note):
    task = load_task(root)
    if not note:
        status = read_evidence_status(root)
        if task and status:
            note = f'Task "{task}": evidence {status}.'
        elif task:
            note = f'Task "{task}": no evidence recorded yet (run atlas check).'
        else:
            note = "Session handoff (no saved task)."
    args = [root, "--note", note]
    print(f"atlas done: writing handoff -- {note}")
    rc = _run_script("atlas_handoff.py", args, cwd=root)
    return rc.returncode


def _split_root_and_rest(argv, default_flag_names):
    """Pull an optional leading ROOT (a bareword that is not a flag) out of argv,
    defaulting to cwd. Everything else is returned untouched."""
    root = os.getcwd()
    rest = list(argv)
    if rest and not rest[0].startswith("-"):
        # Treat the first bareword as ROOT only if it looks like a path that
        # exists; otherwise it is the task/note text.
        candidate = rest[0]
        if os.path.isdir(candidate):
            root = os.path.abspath(candidate)
            rest = rest[1:]
    return root, rest


def main(argv):
    if not argv:
        print("usage: atlas {start \"task\"|check [--cmd C]|done [note]}",
              file=sys.stderr)
        return 2
    sub = argv[0]
    rest = argv[1:]
    root, rest = _split_root_and_rest(rest, [])

    if sub == "start":
        task = " ".join(rest).strip()
        return cmd_start(root, task)
    if sub == "check":
        cmd_override = None
        if "--cmd" in rest:
            i = rest.index("--cmd")
            cmd_override = rest[i + 1] if i + 1 < len(rest) else None
        return cmd_check(root, cmd_override)
    if sub == "done":
        note = " ".join(rest).strip()
        return cmd_done(root, note)

    print(f"atlas flow: unknown subcommand: {sub}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
