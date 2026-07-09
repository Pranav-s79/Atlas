#!/usr/bin/env python3
"""Atlas context -- a compact context pack for an agent session.

Generates a single markdown file summarizing: project identity, installed
Atlas recipe/layer, an instruction-file summary, available skills/agents,
governance summary (rules/risk-map/test-map), git status, a changed-files
summary (via summarize_diff.py), and an optional task section.

This is NOT a persistent memory system, NOT a dashboard, and NOT a
replacement for reading the actual repo -- it's a bounded, disposable
snapshot meant to be read once at the start of a session. Atlas does not
launch or wrap Claude Code / Codex; this file is meant to be pasted or
attached manually.

Never reads the contents of forbidden/secret-like files. Never includes raw
logs -- diff output goes through summarize_diff.py first.

Usage:
  python atlas_context.py [ROOT] [--task "text"] [--out PATH]
"""
import argparse
import fnmatch
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import atlas_common

MAX_LINES = 150
DEFAULT_OUT = os.path.join(".atlas", "context", "atlas-context.md")

SECRET_LIKE_PATTERNS = [
    "*.env", "*.env.*", "*.pem", "*.key", "id_rsa*", "*.p12", "*.keystore",
    "credentials*", ".git-credentials",
]


run = atlas_common.run


def read_head(path, max_lines=12):
    """Read only the first N non-empty, non-comment-ish lines of an
    instruction file for a short summary -- never the whole thing, and never
    a file matching a secret-like pattern."""
    name = os.path.basename(path)
    if any(fnmatch.fnmatch(name, p) for p in SECRET_LIKE_PATTERNS):
        return None
    if not os.path.exists(path):
        return None
    lines = []
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                stripped = line.rstrip()
                if stripped:
                    lines.append(stripped)
                if len(lines) >= max_lines:
                    break
    except (OSError, UnicodeDecodeError):
        return None
    return lines


def list_skills(root):
    skills_dir = os.path.join(root, ".claude", "skills")
    if not os.path.isdir(skills_dir):
        return []
    return sorted(
        d for d in os.listdir(skills_dir)
        if os.path.isfile(os.path.join(skills_dir, d, "SKILL.md"))
    )


def list_agents(root):
    agents_dir = os.path.join(root, ".claude", "agents")
    if not os.path.isdir(agents_dir):
        return []
    return sorted(
        f[:-3] for f in os.listdir(agents_dir)
        if f.endswith(".md")
    )


def load_governance(root):
    import atlas_yaml_lite
    result = {}
    for name in ("rules.yml", "risk-map.yml", "test-map.yml"):
        path = os.path.join(root, ".atlas", name)
        if not os.path.exists(path):
            result[name] = None
            continue
        try:
            result[name] = atlas_yaml_lite.load_file(path)
        except atlas_yaml_lite.AtlasYamlError as e:
            result[name] = f"PARSE ERROR: {e}"
    return result


def manifest_summary(root):
    import json
    path = os.path.join(root, ".atlas", "manifest.lock.json")
    if not os.path.exists(path):
        return "no .atlas/manifest.lock.json found (Atlas may not be installed here)"
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return "manifest.lock.json present but unreadable"
    layers = data.get("layers", [])
    layer_str = ", ".join(f"{l.get('name')}@{l.get('version')}" for l in layers)
    return f"recipe={data.get('recipe')}  layers=[{layer_str}]  installedAt={data.get('installedAt')}"


def git_status_summary(root):
    if not os.path.isdir(os.path.join(root, ".git")):
        # Might be a subdirectory of a git repo; try anyway.
        p = run(["git", "rev-parse", "--is-inside-work-tree"], cwd=root)
        if p.returncode != 0 or p.stdout.strip() != "true":
            return None
    branch = run(["git", "branch", "--show-current"], cwd=root).stdout.strip() or "(detached)"
    status = run(["git", "status", "--porcelain"], cwd=root).stdout.strip()
    n_changed = len(status.splitlines()) if status else 0
    lines = [f"branch: {branch}", f"changed files: {n_changed}"]
    if status:
        for line in status.splitlines()[:15]:
            lines.append(f"  {line}")
        if n_changed > 15:
            lines.append(f"  ... ({n_changed - 15} more)")
    else:
        lines.append("working tree clean")
    return lines


def diff_summary(root):
    script = os.path.join(root, ".atlas", "scripts", "summarize_diff.py")
    if not os.path.exists(script):
        return None
    py = sys.executable or "python3"
    p = run([py, script, "--git"], cwd=root)
    if p.returncode != 0 or not p.stdout.strip():
        return None
    return p.stdout.strip().splitlines()


def handoff_head(root, max_lines=20):
    """First <=max_lines non-blank lines of the latest handoff, or None.
    Bounded read only -- the full file stays on disk for whoever needs it."""
    path = os.path.join(root, ".atlas", "handoff", "latest.md")
    if not os.path.exists(path):
        return None, False
    lines = []
    truncated = False
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                stripped = line.rstrip()
                if not stripped:
                    continue
                if len(lines) >= max_lines:
                    truncated = True
                    break
                lines.append(stripped)
    except (OSError, UnicodeDecodeError):
        return None, False
    return lines, truncated


def truncate(lines, max_lines):
    if len(lines) <= max_lines:
        return lines, False
    return lines[:max_lines], True


def build_context(root, task=None):
    out = []
    project_name = os.path.basename(os.path.normpath(root))
    out.append("# Atlas context pack")
    out.append("")
    out.append(f"- project: {project_name}")
    out.append(f"- path: {root}")
    out.append(f"- generated by: atlas context (v0.2)")
    out.append("")
    out.append("> Atlas hardens common agent failure modes. It is not a security")
    out.append("> sandbox and does not run Claude Code or Codex itself -- this file")
    out.append("> is a disposable summary, not persistent memory.")
    out.append("")

    out.append("## Installed Atlas layer")
    out.append(manifest_summary(root))
    out.append("")

    out.append("## Instruction files")
    for fname in ("AGENTS.md", "CLAUDE.md"):
        head = read_head(os.path.join(root, fname))
        if head is None:
            out.append(f"- {fname}: not found")
            continue
        out.append(f"- {fname} (first {len(head)} non-blank lines):")
        for line in head:
            out.append(f"    {line}")
    out.append("")

    skills = list_skills(root)
    out.append(f"## Available skills ({len(skills)})")
    for s in skills:
        out.append(f"- {s}")
    out.append("")

    agents = list_agents(root)
    out.append(f"## Available agents ({len(agents)})")
    for a in agents:
        out.append(f"- {a}")
    out.append("")

    out.append("## Governance summary")
    gov = load_governance(root)
    rules = gov.get("rules.yml")
    if rules is None:
        out.append("- rules.yml: not found")
    elif isinstance(rules, str):
        out.append(f"- rules.yml: {rules}")
    else:
        n_extra = len(rules.get("approvalRequired") or [])
        out.append(f"- rules.yml: {n_extra} repo-specific approval-required rule(s)")

    risk_map = gov.get("risk-map.yml")
    if risk_map is None:
        out.append("- risk-map.yml: not found")
    elif isinstance(risk_map, str):
        out.append(f"- risk-map.yml: {risk_map}")
    else:
        paths = risk_map.get("paths") or []
        out.append(f"- risk-map.yml: {len(paths)} risky path pattern(s) tracked")

    test_map = gov.get("test-map.yml")
    if test_map is None:
        out.append("- test-map.yml: not found")
    elif isinstance(test_map, str):
        out.append(f"- test-map.yml: {test_map}")
    else:
        mappings = test_map.get("mappings") or []
        out.append(f"- test-map.yml: {len(mappings)} path->test mapping(s) tracked")
    out.append("")

    out.append("## Definition of done (from rules.yml)")
    done_items = (rules.get("doneDefinition")
                  if isinstance(rules, dict) else None) or []
    if done_items:
        for item in done_items:
            out.append(f"- {item}")
    else:
        out.append("rules.yml has no doneDefinition -- add one to tell "
                   "agents the acceptance bar")
    out.append("")

    git_lines = git_status_summary(root)
    out.append("## Git status")
    if git_lines is None:
        out.append("not a git repository (or git not available)")
    else:
        out.extend(git_lines)
    out.append("")

    diff_lines = diff_summary(root)
    if diff_lines:
        out.append("## Changed files (diff summary)")
        out.extend(diff_lines)
        out.append("")

    ho_lines, ho_truncated = handoff_head(root)
    out.append("## Latest handoff (from .atlas/handoff/latest.md)")
    if ho_lines is None:
        out.append("no handoff found -- this may be the first session in "
                   "this repo")
    else:
        for line in ho_lines:
            out.append(f"    {line}")
        if ho_truncated:
            out.append("(handoff truncated -- read .atlas/handoff/latest.md)")
    out.append("")

    if task:
        out.append("## Task")
        out.append(task.strip())
        out.append("")

    out.append("## Deliberately excluded from this pack")
    out.append("- raw diffs and logs (run .atlas/scripts/summarize_*.py on demand)")
    out.append("- session archive .atlas/sessions/ (machine memory -- not "
               "for agent context)")
    out.append("- secret-like files (never read; see .claude/rules/safety.md)")
    out.append("- full instruction/skill bodies (indexes above; open only "
               "what the task needs)")
    out.append("")

    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=os.getcwd())
    ap.add_argument("--task", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"atlas context: not a directory: {root}", file=sys.stderr)
        return 2

    lines = build_context(root, task=args.task)
    lines, truncated = truncate(lines, MAX_LINES)
    if truncated:
        lines.append("")
        lines.append(f"(truncated to {MAX_LINES} lines -- see the repo directly for more)")

    content = "\n".join(lines) + "\n"

    out_path = args.out or os.path.join(root, DEFAULT_OUT)
    if not os.path.isabs(out_path):
        out_path = os.path.join(root, out_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(content)

    print(f"atlas context: wrote {out_path} ({len(lines)} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
