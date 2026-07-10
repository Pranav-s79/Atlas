#!/usr/bin/env python3
"""Atlas doctor -- a human-readable repo readiness report.

Checks a broader, softer set of things than `atlas verify` (which is a strict
pass/fail eval suite). Doctor never blocks anything; it reports PASS/WARN/FAIL
per check and a 0-100 "Atlas Readiness" score, then prints concise next
actions. This hardens nothing by itself -- it's a diagnostic, not a guard.

Usage:  python atlas_doctor.py [ROOT]
"""
import fnmatch
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

SECRET_LIKE_PATTERNS = [
    "*.env", "*.env.*", "*.pem", "*.key", "id_rsa*", "*.p12", "*.keystore",
    "credentials*", ".git-credentials",
]

TEST_DIR_HINTS = ["test", "tests", "spec", "__tests__"]
TEST_FILE_HINTS = ["test_*.py", "*_test.py", "*.test.js", "*.test.ts",
                   "*.spec.js", "*.spec.ts"]

EXPECTED_SKILLS = [
    "atlas-intake-repo", "atlas-plan-feature", "atlas-build-verify",
    "atlas-review-revise", "atlas-evidence-gate",
]
EXPECTED_AGENTS = [
    "atlas-verifier", "atlas-security-reviewer", "atlas-documentation-reviewer",
]
EXPECTED_SCRIPTS = [
    "guard_precommand.py", "summarize_diff.py", "summarize_logs.py",
    "summarize_tests.py", "check_context_bloat.py", "atlas_yaml_lite.py",
    "atlas_doctor.py", "atlas_context.py", "atlas_evidence.py",
    "atlas_common.py", "atlas_handoff.py", "atlas_update.py",
    "atlas_flow.py",
]
GOVERNANCE_FILES = ["rules.yml", "risk-map.yml", "test-map.yml"]
SUPPORTED_SESSION_SCHEMAS = {"0.1"}
HANDOFF_LINE_CAP = 81  # 80 + optional truncation note

# Weight per check name, must sum to 100.
WEIGHTS = {
    "Atlas installed (.atlas/ present)": 15,
    "manifest.lock.json present": 5,
    "AGENTS.md / CLAUDE.md present": 10,
    "expected skills present": 15,
    "expected agents present": 10,
    "governance files present": 15,
    "expected scripts present": 10,
    "context files under size limits": 10,
    "local override files gitignored": 5,
    "no suspicious secret-like files tracked": 5,
    "tests discoverable": 0,   # warning-only, does not affect score
    "README present": 0,       # warning-only
    "docs/atlas present": 0,   # warning-only
    "session records valid": 0,   # warning-only (v0.4)
    "handoff within size cap": 0, # warning-only (v0.4)
}


class Check:
    def __init__(self, name, status, detail=""):
        self.name = name
        self.status = status  # "PASS" | "WARN" | "FAIL"
        self.detail = detail


def _exists(root, rel):
    return os.path.exists(os.path.join(root, rel))


def _read_gitignore(root):
    path = os.path.join(root, ".gitignore")
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding="utf-8") as fh:
            return [l.strip() for l in fh if l.strip() and not l.strip().startswith("#")]
    except OSError:
        return []


def _path_gitignored(rel, patterns):
    rel_norm = rel.replace("\\", "/")
    for pat in patterns:
        pat = pat.strip("/")
        if fnmatch.fnmatch(rel_norm, pat) or fnmatch.fnmatch(rel_norm, pat + "/*") \
           or rel_norm.startswith(pat + "/") or rel_norm == pat:
            return True
    return False


def check_installed(root):
    ok = _exists(root, ".atlas")
    return Check("Atlas installed (.atlas/ present)",
                 "PASS" if ok else "FAIL",
                 "" if ok else "no .atlas/ directory -- run: atlas install --recipe base")


def check_manifest(root):
    ok = _exists(root, ".atlas/manifest.lock.json")
    return Check("manifest.lock.json present",
                 "PASS" if ok else "FAIL",
                 "" if ok else "missing .atlas/manifest.lock.json -- install may be incomplete")


def check_instruction_files(root):
    have_claude = _exists(root, "CLAUDE.md")
    have_agents = _exists(root, "AGENTS.md")
    if have_claude and have_agents:
        return Check("AGENTS.md / CLAUDE.md present", "PASS", "both present")
    if have_claude or have_agents:
        missing = "AGENTS.md" if have_claude else "CLAUDE.md"
        return Check("AGENTS.md / CLAUDE.md present", "WARN", f"missing {missing}")
    return Check("AGENTS.md / CLAUDE.md present", "FAIL", "both missing")


def check_skills(root):
    missing = [s for s in EXPECTED_SKILLS
               if not _exists(root, f".claude/skills/{s}/SKILL.md")]
    if not missing:
        return Check("expected skills present", "PASS",
                     f"{len(EXPECTED_SKILLS)} present")
    return Check("expected skills present", "FAIL", "missing: " + ", ".join(missing))


def check_agents(root):
    missing = [a for a in EXPECTED_AGENTS
               if not _exists(root, f".claude/agents/{a}.md")]
    if not missing:
        return Check("expected agents present", "PASS",
                     f"{len(EXPECTED_AGENTS)} present")
    return Check("expected agents present", "FAIL", "missing: " + ", ".join(missing))


def check_governance(root):
    missing = [f for f in GOVERNANCE_FILES if not _exists(root, f".atlas/{f}")]
    if missing:
        return Check("governance files present", "FAIL", "missing: " + ", ".join(missing))

    try:
        import atlas_yaml_lite
        errors = []
        for f in GOVERNANCE_FILES:
            try:
                atlas_yaml_lite.load_file(os.path.join(root, ".atlas", f))
            except atlas_yaml_lite.AtlasYamlError as e:
                errors.append(f"{f}: {e}")
        if errors:
            return Check("governance files present", "FAIL", "; ".join(errors))
    except ImportError:
        pass
    return Check("governance files present", "PASS", f"{len(GOVERNANCE_FILES)} present and valid")


def check_scripts(root):
    missing = [s for s in EXPECTED_SCRIPTS if not _exists(root, f".atlas/scripts/{s}")]
    if not missing:
        return Check("expected scripts present", "PASS", f"{len(EXPECTED_SCRIPTS)} present")
    return Check("expected scripts present", "FAIL", "missing: " + ", ".join(missing))


def check_bloat(root):
    import subprocess
    script = os.path.join(root, ".atlas", "scripts", "check_context_bloat.py")
    if not os.path.exists(script):
        return Check("context files under size limits", "WARN", "checker script not found")
    py = sys.executable or "python3"
    p = subprocess.run([py, script, root], capture_output=True, text=True, check=False)
    first_line = p.stdout.strip().splitlines()[0] if p.stdout else ""
    return Check("context files under size limits",
                 "PASS" if p.returncode == 0 else "FAIL", first_line)


def check_local_overrides_gitignored(root):
    backups_dir = os.path.join(root, ".atlas", "backups")
    lock_file = ".atlas/manifest.lock.json"
    has_backups = os.path.isdir(backups_dir) and os.listdir(backups_dir)
    if not has_backups and not _exists(root, lock_file):
        return Check("local override files gitignored", "PASS", "nothing to check")

    patterns = _read_gitignore(root)
    problems = []
    if has_backups and not _path_gitignored(".atlas/backups", patterns):
        problems.append(".atlas/backups/ is not gitignored")
    if _exists(root, lock_file) and not _path_gitignored(lock_file, patterns):
        problems.append(f"{lock_file} is not gitignored")

    if problems:
        return Check("local override files gitignored", "WARN", "; ".join(problems))
    return Check("local override files gitignored", "PASS", "properly gitignored")


def check_secret_like_files(root):
    """Warn only -- never opens/reads matched files, just lists names."""
    found = []
    skip_dirs = {".git", "node_modules", ".atlas"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for name in filenames:
            for pat in SECRET_LIKE_PATTERNS:
                if fnmatch.fnmatch(name, pat):
                    rel = os.path.relpath(os.path.join(dirpath, name), root)
                    found.append(rel.replace("\\", "/"))
                    break
    if not found:
        return Check("no suspicious secret-like files tracked", "PASS", "none found")
    shown = ", ".join(found[:5]) + (", ..." if len(found) > 5 else "")
    return Check("no suspicious secret-like files tracked", "WARN",
                 f"{len(found)} found (names only, not read): {shown}")


def check_tests_discoverable(root):
    skip_dirs = {".git", "node_modules", ".atlas"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        base = os.path.basename(dirpath).lower()
        if base in TEST_DIR_HINTS:
            return Check("tests discoverable", "PASS", f"found test directory: {dirpath}")
        for name in filenames:
            for pat in TEST_FILE_HINTS:
                if fnmatch.fnmatch(name, pat):
                    return Check("tests discoverable", "PASS", f"found test file: {name}")
    return Check("tests discoverable", "WARN", "no test directory or test file naming convention found")


def check_readme(root):
    for name in ("README.md", "README.rst", "README.txt", "README"):
        if _exists(root, name):
            return Check("README present", "PASS", name)
    return Check("README present", "WARN", "no README found at repo root")


def check_docs_atlas(root):
    ok = os.path.isdir(os.path.join(root, "docs", "atlas"))
    return Check("docs/atlas present", "PASS" if ok else "WARN",
                 "" if ok else "no docs/atlas/ directory (audit guide, safety policy, etc.)")


def check_session_records(root):
    """Warning-only: every .atlas/sessions/*.json must parse and carry a
    supported schemaVersion. An empty/absent archive is fine (fresh repo)."""
    import json
    sessions_dir = os.path.join(root, ".atlas", "sessions")
    if not os.path.isdir(sessions_dir):
        return Check("session records valid", "PASS",
                     "none yet (run atlas evidence)")
    bad = []
    count = 0
    for name in sorted(os.listdir(sessions_dir)):
        if not name.endswith(".json"):
            continue
        count += 1
        path = os.path.join(sessions_dir, name)
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            bad.append(f"{name}: unreadable/invalid JSON")
            continue
        version = data.get("schemaVersion") if isinstance(data, dict) else None
        if version not in SUPPORTED_SESSION_SCHEMAS:
            bad.append(f"{name}: unsupported schemaVersion {version!r}")
    if not count:
        return Check("session records valid", "PASS",
                     "none yet (run atlas evidence)")
    if bad:
        shown = "; ".join(bad[:3]) + (" ..." if len(bad) > 3 else "")
        return Check("session records valid", "WARN",
                     f"{len(bad)}/{count} records problematic: {shown}")
    return Check("session records valid", "PASS", f"{count} record(s), all parse")


def check_handoff_cap(root):
    """Warning-only: .atlas/handoff/latest.md must respect its line cap."""
    path = os.path.join(root, ".atlas", "handoff", "latest.md")
    if not os.path.exists(path):
        return Check("handoff within size cap", "PASS",
                     "none yet (run atlas handoff)")
    try:
        with open(path, encoding="utf-8") as fh:
            n_lines = sum(1 for _ in fh)
    except (OSError, UnicodeDecodeError):
        return Check("handoff within size cap", "WARN", "latest.md unreadable")
    if n_lines > HANDOFF_LINE_CAP:
        return Check("handoff within size cap", "WARN",
                     f"latest.md is {n_lines} lines (cap {HANDOFF_LINE_CAP}) "
                     "-- was it hand-edited?")
    return Check("handoff within size cap", "PASS", f"{n_lines} lines")


def run_all(root):
    checks = [
        check_installed(root),
        check_manifest(root),
        check_instruction_files(root),
        check_skills(root),
        check_agents(root),
        check_governance(root),
        check_scripts(root),
        check_bloat(root),
        check_local_overrides_gitignored(root),
        check_secret_like_files(root),
        check_tests_discoverable(root),
        check_readme(root),
        check_docs_atlas(root),
        check_session_records(root),
        check_handoff_cap(root),
    ]
    return checks


def score(checks):
    total = 0
    for c in checks:
        weight = WEIGHTS.get(c.name, 0)
        if c.status == "PASS":
            total += weight
        elif c.status == "WARN":
            total += weight * 0.5
        # FAIL contributes 0
    return round(total)


def next_actions(checks):
    actions = []
    for c in checks:
        if c.status == "FAIL":
            actions.append(f"FIX: {c.name} -- {c.detail}")
    for c in checks:
        if c.status == "WARN":
            actions.append(f"CONSIDER: {c.name} -- {c.detail}")
    return actions[:6]


def render(root, checks):
    print(f"\nATLAS DOCTOR -- {root}")
    print("=" * 68)
    for c in checks:
        print(f"  [{c.status:4}] {c.name}" + (f"  -- {c.detail}" if c.detail else ""))
    print("=" * 68)
    s = score(checks)
    print(f"Atlas Readiness: {s}/100")
    actions = next_actions(checks)
    if actions:
        print("\nNext actions:")
        for a in actions:
            print(f"  - {a}")
    else:
        print("\nNo issues found.")
    print("\n(Doctor is a diagnostic, not a security check. See SECURITY.md.)")


def main():
    root = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.getcwd()
    if not os.path.isdir(root):
        print(f"atlas doctor: not a directory: {root}", file=sys.stderr)
        return 2
    checks = run_all(root)
    render(root, checks)
    return 1 if any(c.status == "FAIL" for c in checks) else 0


if __name__ == "__main__":
    sys.exit(main())
