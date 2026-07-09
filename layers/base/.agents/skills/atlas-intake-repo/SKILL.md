---
name: atlas-intake-repo
description: >
  Builds a fast, factual map of an unfamiliar repo before any change. Use when:
  starting work in a new/unknown codebase, the user says "understand this repo",
  or before planning a feature. Do not use for: making edits or running builds.
allowed-tools: Read, Grep, Glob
---

# Repo intake

## Goal
Produce a short, factual orientation of the repo so planning is grounded. No
edits, no builds.

## Procedure
1. Identify language(s), package manager, and test runner from manifest files
   (`package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, etc.).
2. Map the top-level structure: entry points, source dirs, test dirs, config.
3. Note build/test/lint commands (from manifests or docs) — do not run them.
4. Note anything safety-relevant: CI config, deploy manifests, secret handling.
5. STOP and report if the repo appears to contain committed secrets — flag it,
   do not read the secret file.

## Output contract
- Produce: a <20-line summary — stack, structure, how to build/test, risks.
- Never: edit files, run commands, or read secret files.

## References
- See `references/checklist.md` for the full intake checklist (loaded on demand).
