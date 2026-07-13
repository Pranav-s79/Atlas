# ATLAS command validation matrix

This matrix audits the command surface that existed at the start of the
native-workflow work on 2026-07-10. The source of truth was `bin/atlas`,
`bin/atlas.ps1`, the Python scripts under `layers/base/.atlas/scripts/`, and
the executable help output. `start`, `check`, and `done` were present as an
uncommitted prototype and are included because they were real commands in the
authoritative worktree.

## Source audit and conflicts

- `install`, `audit`, and dispatch were duplicated between POSIX shell and
  PowerShell. Ordinary use therefore depended on a platform-specific wrapper.
- `start/check/done` stored an unversioned single-line task and `check` used
  `shell=True`. This conflicts with the required bounded, versioned lifecycle
  and platform-neutral process execution.
- `tests/test_cli_surface.sh` rejected `sessions`, while the current approved
  scope requires `sessions list/show/timeline` after the existing lifecycle is
  green. The current task supersedes that older roadmap assertion.
- The session contract is locked at schema `0.1`; readers must validate it and
  may not reinterpret malformed or future-schema records.
- The evidence diff-hash marker, guard hard blocks, `--allow-gated`
  compatibility, copy/install policy, and existing session schema remain
  unchanged.
- At audit time, the evaluator and bloat checker passed and the Windows
  PowerShell 5.1 tests passed. The POSIX suite could not execute from the
  Windows checkout because tracked shell files had CRLF endings. Rows below
  remain unverified until the final native and regression suites actually run.

## Existing command inventory

| Command | Entry point / arguments | Reads | Writes | Exit behavior | Existing coverage |
|---|---|---|---|---|---|
| `install` | shell/PowerShell dispatcher; `--recipe base --target DIR` | `layers/base/**`, target files | copied layer, backups, `.atlas/manifest.lock.json` | 0 success; 1 invalid source/target/eval failure | backup, fresh install, PowerShell |
| `verify` | dispatcher -> installed `.atlas/evals/verify.py [DIR]` | installed files/governance | none | 0 all checks; 1 failed check | evaluator, fresh install |
| `list` | dispatcher; no arguments | source `layers/` | none | 0 | CLI surface, PowerShell |
| `audit` | shell/PowerShell implementation; optional DIR | installed manifest and file names | none | 0; 1 missing install | PowerShell smoke |
| `doctor` | `atlas_doctor.py [ROOT]` | installed/config/governance/session/handoff names and metadata | none | 0 no FAIL; 1 FAIL; 2 invalid directory | CI happy/failure, PowerShell |
| `context` | `atlas_context.py [ROOT] --task T --out PATH` | repo metadata, governance, instruction heads, handoff head, Git diff summary | Dossier | 0; 2 invalid directory/arguments | context/evidence, cold start |
| `evidence` | `atlas_evidence.py [ROOT] --command/--task/--agent/--claim/--out`; optional stdin | Git state, maps, bounded test output | evidence latest + append-only session | 0 artifact written; 2 invalid directory/arguments | evidence auditor, sessions, gate |
| `handoff` | `atlas_handoff.py [ROOT] --note/--out` or `--checkpoint --task/--agent` | latest valid session, rules, evidence presence | handoff latest; checkpoint session when requested | 0; 2 invalid directory/arguments | handoff, checkpoints, continuity |
| `update` | `atlas_update.py --source LAYER [TARGET]` | source layer, installed files/lock | none | 0 identical; 1 drift; 2 invalid input | update regression |
| `start` | prototype `atlas_flow.py start [ROOT] TASK` | doctor/context inputs | `.atlas/.current-task`, Dossier | context result; 2 missing task | PowerShell prototype test only |
| `check` | prototype `atlas_flow.py check [ROOT] --cmd C` | task state/project test command | evidence + session | evidence result; 2 no task/command | PowerShell prototype test only |
| `done` | prototype `atlas_flow.py done [ROOT] NOTE` | task state/evidence/latest session | handoff latest | handoff result | PowerShell prototype test only |

## Release matrix

Results below are from the final local matrix on 2026-07-10. "POSIX" means the
13 preserved tests executed under the local Linux/Bash environment against an
LF-normalized mirror of the exact worktree. GitHub-hosted Ubuntu and Windows CI
remain pending until the branch is pushed.

| Command | Happy path | Failure path | Artifacts | Windows | Linux | Automated test |
|---|---|---|---|---|---|---|
| `init` / `install` | Fresh + repeated + non-editable package pass | Non-Git `init`, invalid recipe, existing-file backup pass | install lock + backups | Pass | POSIX install pass | `test_commands`, package smoke, backup shell test |
| `verify` | Installed evaluator pass | Missing install fails | none | Pass | Pass | native commands + evaluator + shell smoke |
| `list` | Base/version listed | Extra argument rejected | none | Pass | CLI surface pass | `test_commands`, CLI surface |
| `audit` | Installed inventory pass | Missing install rejected | none | Pass | Pass | `test_commands`, PowerShell/POSIX smokes |
| `doctor` | Fresh install pass with warnings | Uninstalled/incomplete target fails | none | Pass | Pass | `test_commands`, CI-compatible shell cases |
| `context` | Task + spaces + handoff embed pass | Missing directory rejected | Dossier | Pass | Pass | native commands, continuity shell test |
| `evidence` | Passing/missing/stale/risk cases pass | Missing directory and stale gate fail | evidence + session | Pass | Pass | native commands/git edges + auditor/gate shell tests |
| `handoff` | Cold, evidence, checkpoint pass | Missing directory / invalid flags fail | handoff | Pass | Pass | native commands + handoff/checkpoint shell tests |
| `update` | Identical install returns 0 | Drift returns 1; non-install returns 2; no writes | none | Pass | Pass | native commands + update shell test |
| `task start/status/finish/resume` | Three end-to-end scenarios pass | Missing install/state/handoff, duplicate task, unbounded inputs rejected | active task + Dossier + evidence + session + handoff | Pass | CI pending | 7 native lifecycle tests |
| `task checkpoint` | Active-task checkpoint writes checkpoint session + handoff; task stays active; resume continues | No active task, missing/oversized note, no recorded agent rejected | checkpoint session + handoff latest | Pass | CI pending | native checkpoint test + session-checkpoint shell suite |
| `sessions list/show/timeline` | Empty/one/many, filters, stable JSON, collision order pass | Malformed/future/missing fields and invalid limits reported | none | Pass | CI pending | 6 native reader tests + generated corpus |
| compatibility `start/check/done` | All three execute through shared primitives | Missing task/repo rejected | evidence + session + handoff | Pass | CI pending | native compatibility test |

Final local totals: 25 native unit/integration tests passed; 124 legacy
synthetic assertions passed; 146 generated files matched the deterministic
digest; 13 POSIX shell regressions passed; 2 Windows PowerShell 5.1 suites
passed; evaluator, bloat, compile, help/version, and offline package
install/init/uninstall smoke passed. PowerShell 7 was not installed locally.
