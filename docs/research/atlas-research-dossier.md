# Atlas Research Dossier

*Research dossier to inform Atlas v0 design. Compiled July 2026. Every factual
claim links to a primary or named source. Sections marked **FACT** are sourced;
sections marked **RECOMMENDATION** are the research lead's judgment and are
debatable. Read the whole thing skeptically — a lot of the ecosystem is hype.*

**Scope note / honesty up front:** Atlas is *not* a novel idea. An opinionated,
one-command agent stack for Claude Code already exists in spirit (AITMPL,
superpowers, dozens of dotfiles repos). Atlas's only defensible edge is being
*safety-first, token-budgeted, and evidence-gated by default* — not "more
components." If Atlas becomes another skill catalog it will lose. This dossier is
written to keep it from doing that.

---

## 1. Executive Summary

Atlas should become a **small, opinionated, dual-target (Claude Code + Codex)
project scaffolder** that installs a *thin* set of local files enforcing a
disciplined loop: intake → plan → build → verify → review → evidence-gated
push/deploy. Its value is *restraint and safety*, not breadth. It should feel
closer to a linter/pre-commit framework for agents than to a marketplace.

The ecosystem it enters is real and moving fast. Claude Code now exposes seven
distinct steering mechanisms (CLAUDE.md, rules, skills, subagents, hooks, output
styles, system-prompt append), each with different context cost and enforcement
authority ([Anthropic, "Steering Claude Code", Jun 18 2026](https://claude.com/blog/steering-claude-code-skills-hooks-rules-subagents-and-more)).
Codex has converged toward the same primitives — AGENTS.md, config.toml,
PreToolUse/AfterToolUse hooks, `[mcp_servers]`, `[agents]` subagents, plugins,
skills, and a `requirements.toml` managed-policy layer
([OpenAI Codex docs](https://developers.openai.com/codex/config-reference)).
The agent-skill supply chain is *already under active attack*: Snyk's ToxicSkills
audit scanned 3,984 skills and found 13.4% with critical issues and 1,467
malicious payloads ([Snyk, Feb 2026](https://snyk.io/blog/toxicskills-malicious-ai-agent-skills-clawhub/)).
That single fact is Atlas's strongest reason to exist and its strongest
constraint.

**Top 10 design decisions (RECOMMENDATION):**

1. **Copied project-local files, never symlinks, never runtime downloads.** The
   installed repo must be fully auditable in a diff. (Aligns with the stated
   Atlas goal and with the "dynamic context runs before the model sees it" attack
   class — [Datadog, May 2026](https://securitylabs.datadoghq.com/articles/malicious-skills-supply-chain-risks-in-coding-agents-with-dynamic-context/).)
2. **Safety is enforced by hooks, not prose.** Anything that "must never happen"
   goes in a `PreToolUse` hook that exits non-zero, not in CLAUDE.md/AGENTS.md.
   Prose instructions are followed ~70% of the time; hooks are deterministic
   ([Anthropic steering post](https://claude.com/blog/steering-claude-code-skills-hooks-rules-subagents-and-more)).
3. **Evidence gate before any push/deploy/publish.** The agent must print diff
   summary, files changed, test results, known risks, and the exact command — and
   stop. This is Atlas's signature feature and is under-served by existing repos.
4. **Token budget is a first-class, enforced constraint,** not advice. Hard line
   limits on CLAUDE.md/AGENTS.md and SKILL.md; deterministic diff/log/test
   summarizers run *before* output reaches the model.
5. **Loops are skills + a slash command, not a giant CLAUDE.md.** Procedures
   belong in skills that load only when invoked
   ([Anthropic steering post](https://claude.com/blog/steering-claude-code-skills-hooks-rules-subagents-and-more)).
6. **Base is tiny.** v0 ships `base` + one real profile only. Everything else is
   roadmap. Resist the marketplace reflex.
7. **No MCP by default, no API keys, no dependency installs without approval.**
   MCP is a documented exfiltration/attack surface; keep it opt-in and named.
8. **Third-party skills are quarantined until audited.** Atlas ships *original*
   skills. It may reference external ideas but copies nothing verbatim, and any
   adapted skill lands in a `quarantine/` state that a human must promote.
9. **A manifest + deterministic merge model** drives profiles/recipes, with
   explicit conflict resolution (last-writer-wins is not acceptable for safety
   rules).
10. **Setup evals ship with v0.** A `atlas verify` command proves the install
    actually enforces what it claims (blocks a forbidden command, summarizes a
    diff, refuses a secret read). This is the demo that earns GitHub stars.

Where Atlas is genuinely differentiated: **safety-first defaults + enforced token
budget + evidence gates + setup evals + honest dual-target support.** Where it is
not: raw component count, generic frontend/backend agents, MCP bundles.

---

## 2. Official Tool Mechanics

**FACT — Claude Code.** Seven instruction mechanisms, each differing in *when it
loads*, *how it survives compaction*, and *how much authority it carries*
([Anthropic steering post](https://claude.com/blog/steering-claude-code-skills-hooks-rules-subagents-and-more)):

- **CLAUDE.md (root):** loads at session start, stays for the session, re-read
  after compaction. High context cost. Anthropic's own guidance: keep it under
  200 lines, give it an owner, review it like code.
- **CLAUDE.md (subdirectory):** loads on demand when Claude touches a file under
  that directory; lost until touched again. Low cost.
- **Rules** (`.claude/rules/`): markdown constraints. Unscoped rules behave like
  CLAUDE.md (always on, re-injected on compaction). Path-scoped rules add a
  `paths:` frontmatter field and only load when matching files are touched.
- **Skills** (`.claude/skills/<name>/SKILL.md`): only name + description load at
  session start; full body loads on invoke (slash command or auto-match).
  Invoked skills re-injected up to a shared token budget; oldest dropped first.
- **Subagents** (`.claude/agents/`): name/description/tool-list load at start;
  body loads only when called via the Agent tool and *never enters the parent
  conversation*. Only the final message + metadata returns. Can nest up to five
  deep.
- **Hooks:** fire on lifecycle events, bypass compaction, low context cost.
  Types: command, HTTP, mcp_tool, prompt, agent. A `PreToolUse` hook can exit
  code 2 to *deny* a tool call. **Managed settings** are admin-deployed, cannot
  be overridden by user config, and are described as the only way to enforce a
  deterministic org-wide guardrail.
- **Output styles** / **append-system-prompt:** highest authority (sit in system
  prompt) but high/moderate cost and easy to misuse; a custom output style
  *replaces* the default software-engineering instructions unless
  `keep-coding-instructions: true`.

Plugins bundle skills/subagents/hooks/commands and are distributed via
marketplaces; plugin components are namespaced (e.g. `security:scan`)
([Claude Code plugins docs](https://code.claude.com/docs/en/plugins);
[Medium overview](https://medium.com/@mishra.shashank35/claude-code-skills-subagents-hooks-and-plugins-a-practical-overview-572de7cedb20)).

**FACT — Codex.** Codex reached near-parity with a different file layout
([OpenAI Codex docs](https://developers.openai.com/codex/config-reference)):

- **AGENTS.md** is the instruction file. Global scope lives in `~/.codex`
  (`AGENTS.override.md` beats `AGENTS.md`); project scope walks from project root
  down to cwd, concatenating one file per directory, closest-wins, capped at
  `project_doc_max_bytes` (32 KiB default). Fallback filenames configurable via
  `project_doc_fallback_filenames`
  ([AGENTS.md guide](https://developers.openai.com/codex/guides/agents-md)).
- **config.toml** is layered: system → user (`~/.codex/config.toml`) → project
  (`.codex/config.toml`, root-down, trusted projects only) → profile
  (`--profile`). **Untrusted projects skip all project `.codex/` layers**
  (config, hooks, rules) — user/system still load
  ([Config basics](https://developers.openai.com/codex/config-basic)).
- **Hooks** configured under `[hooks]` inline or a sibling `hooks.json`;
  `PreToolUse`/`AfterToolUse` with a `matcher` (regex) and command handlers
  ([Sample config](https://developers.openai.com/codex/config-sample)).
- **MCP** under `[mcp_servers.<name>]` (stdio or streamable HTTP); tools are
  namespaced `<server>:<tool>`; per-tool `approval_mode`
  ([Codex MCP docs](https://developers.openai.com/codex/mcp)).
- **Subagents** configured via `[agents]` in config.toml
  ([Advanced config](https://developers.openai.com/codex/config-advanced)).
- **Skills** are supported and Codex can `/import` setup from Claude Code
  ([Codex guide, Jun 2026](https://blakecrosley.com/guides/codex)).
- **requirements.toml** is the managed-policy layer: admins can set
  `allow_managed_hooks_only = true` and forbid `approval_policy = "never"` or
  `sandbox_mode = "danger-full-access"`
  ([config.md](https://github.com/openai/codex/blob/main/docs/config.md)).
- Sandbox: `read-only` | `workspace-write` | `danger-full-access`; approval:
  `untrusted` | `on-request` | `never` | `granular`.

**Comparison table (FACT for feature existence; RECOMMENDATION for implications):**

| Claude feature | Codex equivalent | Atlas design implication |
|---|---|---|
| `CLAUDE.md` (root, always-on) | `AGENTS.md` (project, walked root→cwd) | Ship both; keep each **short** and mostly an index. One source of truth authored once, emitted to both formats. |
| Subdirectory `CLAUDE.md` | Nested `AGENTS.md` per directory | Use for profile-specific conventions so they load only in-context. |
| Rules (`.claude/rules/`, path-scoped) | Codex `rules` (project-scoped, trusted only) | Put cross-cutting constraints here, not in CLAUDE.md. Path-scope aggressively to save tokens. |
| Skills (`.claude/skills/`) | Skills (imported/native) | **Author once as a portable `SKILL.md`**; Atlas's loops are skills. |
| Subagents (`.claude/agents/`) | `[agents]` in config.toml | Define the same narrow roles for both; Codex needs TOML, CC needs markdown — generate from one spec. |
| Hooks (`settings.json`/frontmatter, exit 2 blocks) | `[hooks]`/`hooks.json`, `PreToolUse`/`AfterToolUse` | **Safety lives here.** Author guard logic as a language-agnostic script called by both. |
| Settings (`settings.json`, managed settings) | `config.toml` + `requirements.toml` | Ship conservative defaults; document the managed-policy path for teams. |
| MCP (`.mcp.json`/config) | `[mcp_servers.*]` | Off by default in both. Provide *documented, named* opt-ins only. |
| Plugins / marketplace | Plugins | v0 does **not** publish a marketplace. Ship a repo you clone/curl. |
| Permissions / managed settings | `approval_policy` / `sandbox_mode` / `requirements.toml` | Default to `workspace-write` + `on-request`; never ship `danger-full-access` or `never`. |
| Global vs project config | Global (`~/.codex`) vs project (`.codex/`, trusted-only) | Atlas installs **project-local** by design; document that project files are ignored in untrusted Codex projects (a gotcha). |

**Key asymmetries Atlas must handle (RECOMMENDATION):**
- Codex silently ignores project `.codex/` layers in *untrusted* projects. Atlas
  must detect trust state and warn, or safety hooks won't fire.
- Codex concatenates AGENTS.md up to a byte cap and truncates; Claude Code caches
  root CLAUDE.md. Both punish long instruction files — hard reason for Atlas's
  size limits.
- Hooks are the only true guardrail on both platforms. Everything else is
  probabilistic.

---

## 3. Skill System Findings

**FACT.** A skill is a folder with a `SKILL.md` (YAML frontmatter: `name`,
`description`; markdown body) plus optional `scripts/` and `references/`.
Progressive disclosure is the core mechanic: at session start the agent sees only
name + description (~100 tokens each); the body (target <5k tokens) loads on
match; bundled files load on demand
([anthropics/skills README](https://github.com/anthropics/skills);
[ComposioHQ awesome list](https://github.com/ComposioHQ/awesome-claude-skills)).
The format is now an open standard supported across Claude Code, Codex, Cursor,
Gemini CLI and others ([ComposioHQ](https://github.com/ComposioHQ/awesome-claude-skills)).
Anthropic's own `skill-creator` and `template-skill` are the canonical starting
points ([anthropics/skills](https://github.com/anthropics/skills)).

**What a good skill looks like (FACT + synthesis):**
- A *narrow, verb-y description with explicit triggers*. Vague descriptions fire
  on everything; specific ones (file types, directories, action contexts) fire
  only when relevant ([genaiunplugged](https://genaiunplugged.substack.com/p/claude-code-skills-commands-hooks-agents)).
- A short body that *points to* references/scripts rather than inlining them.
- Deterministic work pushed into scripts, not prose ("run `summarize_tests.py`"
  beats "carefully read the test output").

**What makes skills bad/bloated (FACT + synthesis):**
- Long SKILL.md bodies that always load once matched, burning the shared skill
  budget and evicting other skills.
- Overlapping descriptions that cause mis-triggering.
- Bundled binaries/scripts unrelated to the stated purpose — also the #1 malware
  tell ([Repello audit guide](https://repello.ai/blog/claude-code-skill-security)).

**RECOMMENDATION — Atlas skill conventions:**

- **Recommended SKILL.md max size:** **body ≤ 150 lines / ≤ 500 words / ≤ ~2.5k
  tokens.** Anything longer must be split into `references/`. (Anthropic targets
  <5k for the *loaded* body; Atlas should sit comfortably under that.)
- **Naming:** `atlas-<verb>-<noun>` kebab-case, globally unique, prefixed to avoid
  collisions with third-party skills (`atlas-plan-feature`, `atlas-verify-build`).
- **Trigger-description rules:** description must contain (a) what it does, and
  (b) an explicit "Use when: …" clause listing concrete triggers; must *not*
  claim broad applicability ("for all code tasks"). One skill = one job.
- **References/scripts:** use a `references/` file when content >40 lines or
  rarely needed; use a `scripts/` file whenever the step is deterministic (diff
  summary, test parsing, lint).

**Recommended Atlas skill template:**

```markdown
---
name: atlas-<verb>-<noun>
description: >
  <One sentence: what this does.> Use when: <trigger 1>, <trigger 2>,
  <trigger 3>. Do not use for: <explicit anti-trigger>.
allowed-tools: Read, Grep, Glob            # least privilege; add Bash only if needed
---

# <Human title>

## Goal
<2-3 sentences. The single outcome.>

## Procedure
1. <step> (call `scripts/<x>.py` if deterministic)
2. <step>
3. STOP and report if <safety condition>.

## Output contract
- Produce: <exact artifact/format>.
- Never: <the forbidden action, restated>.

## References
- See `references/<detail>.md` for <thing loaded only when needed>.
```

---

## 4. Agent/Subagent Findings

**FACT.** Subagents run in an isolated context window; only the final summary
returns to the main session; they can nest up to five deep
([Anthropic steering post](https://claude.com/blog/steering-claude-code-skills-hooks-rules-subagents-and-more)).
Use a subagent when a side task (deep search, log analysis, dependency audit)
would clutter the main thread; use a skill when you want the procedure visible
and steerable in-thread. Frontmatter fields include `name`, `description`,
`tools`/`disallowedTools`, `model`, `permissionMode`, `mcpServers`, `hooks`,
`maxTurns`, and more ([Claude Code sub-agents docs](https://code.claude.com/docs/en/sub-agents)).
Cheaper models can be assigned to grunt-work subagents to save cost
([Medium overview](https://medium.com/@mishra.shashank35/claude-code-skills-subagents-hooks-and-plugins-a-practical-overview-572de7cedb20)).

**Agents vs skills (RECOMMENDATION):**
- **Skill** = a procedure you want to watch and steer in the main thread (the
  plan loop, the build loop).
- **Subagent** = an isolated, noisy, or parallelizable job whose intermediate
  output you'll never reference (security scan, dependency audit, log triage).
- Default to a skill. Reach for a subagent only when isolation clearly pays off.

**How narrow should agents be?** Very. One responsibility, least-privilege tools.
The risk of too many agents: routing ambiguity (the model picks the wrong one),
context cost of many descriptions at session start, and maintenance drift. Atlas
should ship **six agents max in the extended profiles and fewer in base.**

**Tool policy (RECOMMENDATION):** reviewers get **read-only** tools
(`Read, Grep, Glob`) and *never* `Bash`/`Write`/`Edit`. The implementer is the
only role allowed to write. This makes "review" trustworthy — a reviewer that can
edit isn't a reviewer.

**Atlas roles (RECOMMENDATION):**

| Role | Job | Tools | Spawn as |
|---|---|---|---|
| `architect` | Turn intake into a plan; no code | Read, Grep, Glob | skill (in-thread, steerable) |
| `implementer` | Write/edit code to the plan | Read, Edit, Write, Bash | main thread |
| `verifier` | Run tests/lint, summarize evidence | Read, Bash (test/lint only) | subagent |
| `security-reviewer` | Secrets, injection, dangerous cmds, deps | Read, Grep, Glob | subagent (read-only) |
| `hardware-reviewer` | Pin maps, timing, memory/register safety (v1) | Read, Grep, Glob | subagent (read-only) |
| `documentation-reviewer` | Docs accuracy vs diff | Read, Grep, Glob | subagent (read-only) |

**Recommended Claude agent template:**

```markdown
---
name: atlas-security-reviewer
description: >
  Reviews a diff for secrets, injection, dangerous commands, and risky deps.
  Read-only. Use immediately before any push/deploy evidence gate.
tools: Read, Grep, Glob
model: sonnet
---
You are a security reviewer. You may not edit files or run commands.
Review only the changes in the current diff. Report findings as:
BLOCKERS / WARNINGS / OK. If you find a hardcoded secret or a network
exfiltration pattern, mark BLOCKER and stop.
```

**Recommended Codex agent template (config.toml):**

```toml
[agents.atlas-security-reviewer]
description = "Read-only security review of the current diff before an evidence gate."
model = "gpt-5.4"
# least-privilege: no shell write; enforce via sandbox + approval policy
approval_mode = "on-request"
```
*(Codex agent configuration lives under `[agents]`; verify exact key names against
the current [Subagents doc](https://developers.openai.com/codex/config-advanced)
at build time — Codex's schema is still moving.)*

**Rules for when to spawn an agent (RECOMMENDATION):** spawn only if (1) output is
noisy and non-reusable, (2) the task is read-only or clearly bounded, or (3) it
parallelizes. Otherwise keep it a skill. Never spawn a writing agent from a
reviewing context.

---

## 5. Hooks and Safety Findings

**FACT.** Hooks are the only deterministic control on both platforms. A Claude
Code `PreToolUse` hook that exits code 2 blocks the tool call before it runs; a
blocking hook's stderr is returned to context so the model learns why
([Anthropic steering post](https://claude.com/blog/steering-claude-code-skills-hooks-rules-subagents-and-more)).
Codex uses `PreToolUse`/`AfterToolUse` with regex matchers
([Sample config](https://developers.openai.com/codex/config-sample)). Managed
settings (CC) / `requirements.toml` (Codex) enforce policies users can't override
([CC settings](https://code.claude.com/docs/en/settings);
[Codex config.md](https://github.com/openai/codex/blob/main/docs/config.md)).
Prose ("never run `rm -rf`") is followed only most of the time; a hook blocks it
every time ([genaiunplugged test](https://genaiunplugged.substack.com/p/claude-code-skills-commands-hooks-agents)).

**Risk of aggressive hooks (FACT/synthesis):** false blocks that stall real work;
hooks that read tool input can themselves be an injection sink; Codex disables
hooks during Guardian review sessions, so a hook-only audit trail has gaps
([Codex guide](https://blakecrosley.com/guides/codex)). Keep hooks fast,
narrow, and fail-open only where safe (fail-*closed* for destructive actions).

**Atlas v0 hook policy (RECOMMENDATION):**

*Hard-block (exit non-zero, no override in-session):*
- Reading secret files (see forbidden patterns).
- Destructive filesystem commands outside the repo working tree.
- Force-push, history rewrite, and any push/deploy/publish that hasn't passed the
  evidence gate.
- Package manager install/add/remove commands (require approval).
- CI/CD config edits (require approval).

*Approval-required (pause and ask, log the request):*
- `git push`, `deploy`, `publish`, `release` (only after evidence gate passes).
- Installing/upgrading/removing dependencies.
- Editing `.github/`, CI files, Dockerfiles, deploy manifests.
- Deleting tracked files.
- Enabling any MCP server.

*Warn-only (log, don't block):*
- Large diffs (> N files / > M lines) without a plan reference.
- Editing generated files.
- Writing outside the directories named in the current plan.

**Forbidden file patterns (read/write guard):**
```
**/.env, **/.env.*, **/*.pem, **/*.key, **/id_rsa*, **/.ssh/**,
**/.aws/**, **/.gcp/**, **/.npmrc, **/.netrc, **/secrets*/**,
**/*.p12, **/*.keystore, **/credentials*, **/.git-credentials
```

**Forbidden command patterns (bash guard, illustrative):**
```
rm -rf /            curl ... | sh          wget ... | bash
git push --force    git reset --hard HEAD~ chmod 777
:(){ :|:& };:       dd if=... of=/dev/...  eval "$(...)" from network
kubectl delete      terraform destroy      npm/pnpm/yarn (install|add|remove)
pip install         docker push            npm publish / cargo publish
```

**Safe defaults:**
- Claude Code `settings.json`: no auto-approve of Bash; permissions
  deny-by-default for the patterns above; hooks registered for PreToolUse(Bash),
  PreToolUse(Edit|Write), Stop (run verifier). MCP disabled.
- Codex `config.toml`: `approval_policy = "on-request"`,
  `sandbox_mode = "workspace-write"`, network access off inside the sandbox
  unless explicitly enabled; `[hooks]` mirroring the above; **document** the
  `requirements.toml` route for teams that want the guards to be truly
  unoverridable.

**Honest caveat:** hooks harden but don't perfect. Codex ignores project hooks in
untrusted projects and during Guardian review; a determined user can weaken local
config. Atlas should say so plainly rather than promise a sandbox it can't
guarantee.

---

## 6. Token Efficiency Findings

**FACT — Headroom.** Headroom is a **local-first context-compression layer**
(library, proxy, or MCP) that compresses tool outputs, logs, files, and RAG
chunks before they hit the model, with reversible retrieval (CCR), content-aware
routing, and a CacheAligner that stabilizes prefixes so provider KV caches still
hit ([headroom README](https://github.com/headroomlabs-ai/headroom);
[docs](https://headroomlabs-ai.github.io/headroom/)). It also has
`headroom learn`, which mines failed sessions and appends learnings to
CLAUDE.md/AGENTS.md ([DEV writeup](https://dev.to/arshtechpro/headroom-cut-your-llm-token-usage-by-up-to-95-without-changing-your-answers-5g06)).

**FACT — the honest numbers.** The headline "60-95% fewer tokens" is for
*JSON/log-heavy* content. For **coding agents the maintainer's own figure is
~15-20%** ([README](https://github.com/headroomlabs-ai/headroom)). Code
compression is intentionally conservative — recent messages and any "analyze/
debug/fix" conversation are never compressed; savings come mostly from dropping
old messages ([headroom-desktop notes](https://github.com/gglucass/headroom-desktop)).
Text compression (LLMLingua) needs a ~2 GB model download and adds latency. A
competing author's public calibration: the big percentages are "very
content-type-dependent" ([DEV comment](https://dev.to/arshtechpro/headroom-cut-your-llm-token-usage-by-up-to-95-without-changing-your-answers-5g06)).

**RECOMMENDATION — what Atlas borrows conceptually vs depends on:**
- **Borrow the ideas, own the implementation.** The winning concepts are:
  summarize noisy tool output *before* it reaches the model; keep the original
  retrievable; don't recompress the cache-hot prefix. Atlas can realize these
  *deterministically* with small local scripts — no proxy, no model download, no
  latency tax, no request-routing trust question.
- **Do NOT depend on Headroom (or any proxy) in v0.** A proxy that intercepts
  every request is exactly the trust surface Atlas exists to avoid; it also
  couples Atlas to a third-party runtime and (in the desktop app) a paid plan.
  Offer *optional* Headroom integration as a documented v1 add-on for teams that
  want it, clearly labeled.

**Keeping instruction files short (RECOMMENDATION):**
- CLAUDE.md / AGENTS.md are an **index**, not a manual. Facts and build commands
  only; procedures live in skills; constraints live in rules/hooks.
- Emit one canonical source and generate both files from it so they never drift.

**Splitting long skills:** body stays ≤150 lines; anything longer moves to
`references/` (loaded on demand) or `scripts/` (deterministic work). This mirrors
progressive disclosure so unused detail never enters context.

**Atlas token policy (RECOMMENDATION):**

| File | Hard limit | Enforced by |
|---|---|---|
| `CLAUDE.md` / `AGENTS.md` (root) | ≤ 150 lines | `check_context_bloat.py` (CI + pre-push warn) |
| `SKILL.md` body | ≤ 150 lines / ~2.5k tokens | same |
| Rule file | ≤ 40 lines | same |
| Agent body | ≤ 60 lines | same |
| Any tool output surfaced to model | summarized if > ~200 lines | the summarizer scripts |

**Scripts Atlas should include (deterministic, stdlib-only, no network):**
- `summarize_diff.py` — files changed, +/- counts, per-file one-line intent,
  risk flags (touches CI, deletes files, edits deps). Feeds the evidence gate.
- `summarize_logs.py` — collapse repeated lines, keep first/last N + all
  ERROR/WARN/FATAL, drop timestamps/UUID noise; print a compact digest.
- `summarize_tests.py` — parse common runners (pytest/jest/go test/cargo),
  output pass/fail counts, failing test names + first failure line only.
- `check_context_bloat.py` — fail/warn when any Atlas file exceeds its line/token
  budget; used in the setup evals and pre-push loop.

*(These are the token strategy. They are boring, auditable, and cost nothing at
runtime — which is the point.)*

---

## 7. Profile and Recipe Findings

**RECOMMENDATION — model.** Treat **profiles/extensions** as composable layers and
**recipes** as named compositions. Each layer is a directory of files plus a
manifest declaring what it contributes and how it merges.

Layers (extensions): `base`, `fullstack-app`, `hardware-embedded`,
`ml-data-backend`. Recipes compose them:

| Recipe | Composition |
|---|---|
| `fullstack-app` | base + fullstack-app |
| `hardware-embedded` | base + hardware-embedded |
| `ml-backend` | base + ml-data-backend |
| `ml-fullstack-app` | base + fullstack-app + ml-data-backend + bridge |
| `hardware-dashboard` | base + hardware-embedded + fullstack-app + bridge |
| `devtool-cli` | base + devtool rules |
| `research-tool` | base + research/eval rules |

**Exact merge model (RECOMMENDATION):**
1. Layers apply in declared order; `base` always first.
2. **Additive by default:** skills, agents, rules, scripts from each layer are
   copied in. Namespacing (`atlas-*`, layer-prefixed where needed) prevents
   collisions.
3. **Instruction files (CLAUDE.md/AGENTS.md)** are assembled from ordered
   fragments (`base.md`, `<layer>.md`, `<bridge>.md`) concatenated under fixed
   section headers — not overwritten.
4. **Bridge rules** are explicit files that only load in multi-layer recipes
   (e.g. how ML data contracts meet the API layer). They resolve *intended*
   cross-layer interactions; they are not automatic.

**Conflict resolution rules (RECOMMENDATION):**
- **Safety hooks and forbidden patterns are union + strictest-wins.** A later
  layer can *add* forbidden patterns; it can never *remove* a base one. This is
  the one place last-writer-wins is forbidden.
- **Non-safety settings:** later layer wins, but the installer prints a diff of
  every overridden key and requires `--yes` or interactive confirmation.
- **Duplicate skill/agent names:** hard error at install; never silently
  shadow.
- **Instruction fragments:** never overwrite; if two layers set the same fixed
  key (e.g. "package manager"), installer flags a conflict for the user to
  resolve.

**Recommended `manifest.json` schema:**

```json
{
  "atlasManifestVersion": "1",
  "name": "hardware-embedded",
  "kind": "extension",
  "version": "0.1.0",
  "extends": ["base"],
  "provides": {
    "skills": ["atlas-plan-firmware", "atlas-verify-build"],
    "agents": ["atlas-hardware-reviewer"],
    "rules": ["memory-safety.md", "register-access.md"],
    "scripts": ["summarize_build.py"],
    "instructionFragments": ["instructions/hardware-embedded.md"]
  },
  "safety": {
    "forbiddenFilePatternsAdd": ["**/*.bit", "**/fuse_map*"],
    "forbiddenCommandPatternsAdd": ["openocd .* program", "\\bflash\\b .* --force"],
    "approvalRequiredAdd": ["flash device", "erase device"]
  },
  "settings": {
    "claudeCode": { "path": ".claude/settings.json", "merge": "deep" },
    "codex": { "path": ".codex/config.toml", "merge": "deep" }
  },
  "bridges": {
    "hardware-dashboard": "instructions/bridge-hardware-fullstack.md"
  },
  "conflictPolicy": {
    "safety": "union-strictest",
    "settings": "later-wins-with-diff",
    "names": "error-on-duplicate",
    "instructionFragments": "append-never-overwrite"
  }
}
```

---

## 8. Online Skill/Template Survey

*Decisions, not a link dump. "Safe to adapt" means the pattern/idea; Atlas copies
no third-party skill verbatim.*

| Source | What it contains | Borrow | Avoid | Safe to adapt? | Audit/quarantine? |
|---|---|---|---|---|---|
| [anthropics/skills](https://github.com/anthropics/skills) | Official skills incl. `skill-creator`, `template-skill`, and source-available docx/pdf/pptx/xlsx | Frontmatter conventions, progressive-disclosure structure, template shape | Treating source-available doc skills as maintained (they're point-in-time snapshots) | Yes (patterns) | Low — primary source, but still read before use |
| [obra/superpowers](https://github.com/obra/superpowers) | 20+ community skills: TDD, debugging, brainstorming, `/write-plan`, `/execute-plan` | The plan→execute loop shape; brainstorming-as-skill idea | Adopting the whole library wholesale; scope creep | Yes (ideas only) | **Yes — audit before any adaptation** |
| [travisvn/awesome-claude-skills](https://github.com/travisvn/awesome-claude-skills), [karanb192](https://github.com/karanb192/awesome-claude-skills), [ComposioHQ](https://github.com/ComposioHQ/awesome-claude-skills) | Curated indexes of community skills | Discovery, category taxonomy, decision tables | These are catalogs — Atlas is not a catalog | Ideas only | N/A (indexes), but linked skills need audit |
| [AITMPL / davila7/claude-code-templates](https://github.com/davila7/claude-code-templates) | 900-1000+ components (agents/commands/settings/hooks/MCPs/templates/skills), npx installer, cart/stack, analytics, chat viewer | Installer ergonomics (`npx … --yes`), category model, one-command UX | The marketplace-scale model, generic agents, bundled MCPs, remote chat tunnels | Ergonomics only | Components need audit; do not vendor |
| openclaw/skills (e.g. `sanitize` PII redaction), [shellward](https://github.com/jnMetaCode/shellward) | Security/DLP skills: secret redaction, dangerous-command blocking, injection review | The *idea* of a security-review + redaction skill (Atlas needs its own) | Trusting arbitrary security skills without reading them | Ideas only | **Yes** |
| Skill security scanners ([Prompt Shield](https://mcpmarket.com/tools/skills/prompt-shield-security-auditor), [Repello guide](https://repello.ai/blog/claude-code-skill-security)) | Static-analysis rulesets for auditing skills | The audit checklist — informs Atlas's own audit doc + `security-reviewer` | Depending on a third-party scanner as the only gate | Checklist ideas | Reference material |

**Decision:** Atlas ships **original** skills and agents. It borrows *conventions*
(Anthropic), *loop shapes* (superpowers), *installer ergonomics* (AITMPL), and
*security checklists* (scanners) — and copies **no third-party skill file**. Any
future adaptation lands in `quarantine/` and requires a human audit + rewrite
before promotion.

---

## 9. Atlas v0 Recommendation

**Scope (RECOMMENDATION):** v0 ships `base` + `fullstack-app` only, both targets,
plus the safety/token machinery and setup evals. Everything else is roadmap.

**Installed project tree (what lands in the user's repo):**
```
<repo>/
├── CLAUDE.md                      # short index, generated
├── AGENTS.md                      # short index, generated
├── .claude/
│   ├── settings.json              # deny-by-default perms, hooks registered, MCP off
│   ├── rules/
│   │   ├── safety.md              # path-unscoped, small
│   │   └── conventions.md
│   ├── skills/
│   │   ├── atlas-intake-repo/SKILL.md
│   │   ├── atlas-plan-feature/SKILL.md
│   │   ├── atlas-build-verify/SKILL.md
│   │   ├── atlas-review-revise/SKILL.md
│   │   └── atlas-evidence-gate/SKILL.md
│   └── agents/
│       ├── atlas-verifier.md
│       ├── atlas-security-reviewer.md
│       └── atlas-documentation-reviewer.md
├── .codex/
│   ├── config.toml                # on-request approvals, workspace-write, hooks, MCP off
│   ├── hooks.json
│   └── rules/…                     # mirror of .claude/rules
├── .atlas/
│   ├── manifest.lock.json         # which layers/recipe + versions were installed
│   ├── scripts/
│   │   ├── guard_precommand.py    # the PreToolUse/PreToolUse guard (both platforms)
│   │   ├── summarize_diff.py
│   │   ├── summarize_logs.py
│   │   ├── summarize_tests.py
│   │   └── check_context_bloat.py
│   └── evals/…                     # copied so the user can re-run `atlas verify`
└── docs/atlas/                     # what got installed + how to audit it
```

**Atlas source repo tree:**
```
atlas/
├── README.md
├── install.sh / install.ps1        # one-line, no deps, copies files
├── bin/atlas                       # thin CLI: install | verify | list | audit
├── layers/
│   ├── base/{manifest.json, instructions/, skills/, agents/, rules/, scripts/}
│   ├── fullstack-app/…
│   ├── hardware-embedded/…          # authored, shipped in v1
│   └── ml-data-backend/…            # authored, shipped in v1
├── recipes/{fullstack-app.json, …}
├── bridges/…
├── evals/                           # setup evals (see below)
├── quarantine/                      # adapted-but-unaudited third-party ideas
└── docs/research/atlas-research-dossier.md   # this file
```

**Base skills (v0):** intake-repo, plan-feature, build-verify, review-revise,
evidence-gate (the five loops).
**Base agents (v0):** verifier, security-reviewer, documentation-reviewer
(read-only reviewers; implementer runs in the main thread).
**Base docs:** an audit guide, a "what Atlas installed and why" page, and the
safety policy.
**Scripts:** the four summarizers + the command guard + bloat checker.
**Evals:** `atlas verify` runs a fixture repo through checks that prove: a
forbidden command is blocked, a secret read is refused, an oversized SKILL.md is
flagged, `summarize_diff/tests` produce expected digests, and the evidence gate
refuses to push without evidence.

**Installer behavior (RECOMMENDATION):** one command; detects target(s); copies
files (no symlinks); writes `manifest.lock.json`; runs `atlas verify` at the end
and prints the result; installs **nothing** globally, adds **no** API keys,
enables **no** MCP, and touches **no** dependencies. Idempotent re-runs show a
diff and require confirmation.

---

## 10. Atlas v1+ Roadmap

- **Hardware/embedded profile** — the most under-served niche (see §11/differentiation).
  `hardware-reviewer`, register/memory-safety rules, `summarize_build.py`.
- **ML/data-backend profile** — data-contract checks, experiment/eval discipline,
  reproducibility rules.
- **Fullstack profile hardening** — once base + fullstack-app are proven.
- **Bridge recipes** — `ml-fullstack-app`, `hardware-dashboard` with explicit
  bridge rules.
- **Optional Headroom integration** — documented, opt-in, clearly labeled; never
  a default dependency.
- **Optional, named MCPs** — a small vetted list with per-MCP risk notes; still
  opt-in.
- **Public installer + CI tests** — matrix-test install on both agents across a
  few repo types; publish eval results as the trust signal.
- **Marketplace / public release** — *last*, and only if base + evals are solid.
  Atlas's brand is safety; shipping a catalog too early would undercut it.

---

## 11. Risk Register

| Risk | Severity | Mitigation | Atlas v0 action |
|---|---|---|---|
| **Third-party/skill supply-chain compromise** — 13.4% of audited skills had critical issues; ClawHub delivered live malware; injection runs *before* the model sees it ([Snyk](https://snyk.io/blog/toxicskills-malicious-ai-agent-skills-clawhub/), [Datadog](https://securitylabs.datadoghq.com/articles/malicious-skills-supply-chain-risks-in-coding-agents-with-dynamic-context/)) | High | Ship only original, auditable, copied-local files; no runtime downloads; quarantine + audit any adaptation | Enforce copied-files rule; author all skills; `docs/atlas/audit.md` |
| **False confidence** — reviewers that can edit, or an evidence gate that summarizes without running tests | High | Read-only reviewers; evidence gate requires real test results, not a claim | `atlas verify` proves the gate blocks push-without-evidence |
| **Token bloat** — instruction/skill files grow unbounded, diluting adherence and cost | Medium | Hard line/token limits + `check_context_bloat.py` in CI and pre-push | Ship the checker and wire it into the pre-push loop |
| **Bad-skill / mis-trigger** — vague descriptions fire everywhere, evict others | Medium | Strict trigger-description rules; one-job skills; lint descriptions | Description linter in evals |
| **Installer risk** — a one-line curl\|bash is itself a supply-chain vector | High | Host on GitHub with pinned releases; installer only copies files, no `sudo`, no global installs; publish checksums; document a clone-and-run path | No privileged operations in `install.sh`; print every action |
| **Codex trust-state gotcha** — project hooks ignored in untrusted projects/Guardian review | Medium | Detect trust state; warn loudly; document the `requirements.toml` managed path | Trust-state check in `atlas verify` |
| **MCP misuse** — MCP is an exfiltration/attack surface | High | Off by default; opt-in + named only; per-MCP risk notes | MCP disabled in both configs |
| **Public-release risk** — becoming another marketplace, or being blamed for a downstream skill | Medium | Stay narrow; never host third-party skills; clear scope + security disclaimer | README scope statement + SECURITY.md |
| **Maintenance risk** — Codex/CC schemas move fast (config keys, hook events) | Medium | Generate configs from one spec; pin doc references; CI that re-runs evals on both agents | Single-source generation; version the manifest |
| **Over-blocking hooks** — safety guards stall legitimate work | Low-Med | Tier guards (block/approve/warn); fail-open for non-destructive, fail-closed for destructive | Three-tier hook policy shipped |

---

## 12. Open Questions

1. **CLI language & runtime.** `install.sh` copying files is trivial, but the
   summarizer scripts assume Python. Do we require Python 3.10+ on the user's
   machine, or ship a zero-dependency alternative? (Python is simplest and
   stdlib-only; decide before v0.)
2. **Single-source config generation.** Author skills/agents once and emit both
   `.claude` and `.codex` forms — build this generator, or hand-maintain both?
   (Recommend generator; it's the maintenance-risk mitigation.)
3. **Codex agent schema.** The exact `[agents]` key names and capabilities are
   still moving; confirm against current docs at build time.
4. **Evidence-gate enforcement depth.** Can a `PreToolUse` hook reliably block a
   push *and* require a machine-checkable evidence artifact, or is part of the
   gate necessarily prompt-level (probabilistic)? Prototype this first — it's the
   signature feature.
5. **Trust-state detection on Codex.** How does Atlas reliably know a project is
   "untrusted" and warn before the user assumes protection they don't have?
6. **How opinionated on package managers / test runners?** Auto-detect vs
   declare-in-manifest. Affects the summarizers and the fullstack profile.
7. **Versioning & updates.** How does `atlas update` reconcile local edits users
   made to copied files? (Copied-files design trades auditability for update
   friction — need a diff/merge story.)
8. **Where do setup evals draw the line** between "install verified" and "your
   repo is safe"? Atlas must not over-promise security it can't guarantee.

---

## Differentiation for GitHub / Public Release

### What already dominates (FACT)
- **AITMPL / claude-code-templates** — the de-facto package manager; 900-1000+
  components, one-command npx install, catalog + analytics
  ([GitHub](https://github.com/davila7/claude-code-templates)). Owns "breadth."
- **awesome-* skill libraries** (travisvn, karanb192, ComposioHQ) and
  **obra/superpowers** — own "discovery" and "battle-tested community skills."
- **Headroom** — owns "token compression" as a category
  ([GitHub](https://github.com/headroomlabs-ai/headroom)).
- **Countless Claude/Codex config example repos and dotfiles** — own "here's my
  setup."

### What's saturated (avoid competing here)
Generic skill packs; generic frontend/backend "expert" agents; MCP bundles;
massive marketplace-style catalogs. These are commoditized and Atlas can't win on
volume.

### What's under-served (compete here)
Safety-first agent workflows; enforced token budgets; **setup evals that prove
the config works**; hardware/embedded/RTL profiles; ML–fullstack bridge
workflows; **pre-push/pre-deploy evidence gates**; beginner-friendly *but strict*
installable stacks. The security research (§11) shows the market is
capability-rich and safety-poor — that's the gap.

### Five GitHub-star-worthy Atlas features (RECOMMENDATION)

1. **Evidence-gated push/deploy.** Agent must show diff summary, files changed,
   test results, known risks, and the exact command — then wait.
   *Why users care:* stops silent, confident-but-wrong pushes.
   *Difficulty:* Medium (hook + summarizers + gate skill).
   *Fits:* **v0.**
   *README demo:* asciinema of the agent refusing to push, printing the evidence
   block, and only pushing after approval.

2. **`atlas verify` setup evals.** One command proves the install blocks a
   forbidden command, refuses a secret read, flags a bloated skill, and enforces
   the gate.
   *Why users care:* trust — you can *see* the guardrails work.
   *Difficulty:* Medium.
   *Fits:* **v0.**
   *README demo:* green ✓/✗ eval table in the terminal.

3. **Enforced token budget.** Hard file-size limits + `check_context_bloat.py` in
   CI and pre-push, plus deterministic diff/log/test summarizers.
   *Why users care:* cheaper, faster sessions without a proxy or paid app.
   *Difficulty:* Low-Medium.
   *Fits:* **v0.**
   *README demo:* before/after token counts on a noisy build log.

4. **Hardware/embedded profile.** A `hardware-reviewer` + register/memory-safety
   rules + build-log summarizer — a niche almost nobody serves.
   *Why users care:* embedded devs currently get zero agent support.
   *Difficulty:* High (domain expertise).
   *Fits:* **v1.**
   *README demo:* the reviewer catching an unsafe register write in a diff.

5. **Dual-target from one source.** Author once, run identically on Claude Code
   *and* Codex, with a documented trust-state check.
   *Why users care:* teams mix agents; nobody wants two setups.
   *Difficulty:* Medium (generator + schema tracking).
   *Fits:* **v0.**
   *README demo:* same repo, same guardrails, both agents side by side.

### README positioning statement (RECOMMENDATION)

**Tagline:** *Atlas — a safe, token-lean agent stack for Claude Code and Codex.
Plan, build, verify, gate.*

**30-second pitch:** Atlas installs one disciplined workflow into any repo with a
single command: repo intake → plan → build+verify → review → an evidence gate
before anything is pushed or deployed. It ships copied, auditable, project-local
files — no symlinks, no API keys, no MCP by default, no dependency installs
without your say-so. Safety is enforced by hooks, not hope; token budgets are
enforced by scripts, not advice; and `atlas verify` proves the guardrails work
before you trust them. Works identically on Claude Code and Codex.

**Install:**
```bash
# Claude Code + Codex, base + fullstack recipe
curl -fsSL https://raw.githubusercontent.com/<org>/atlas/main/install.sh | bash -s -- --recipe fullstack-app
# or clone-and-run if you'd rather read it first (recommended)
git clone https://github.com/<org>/atlas && ./atlas/bin/atlas install --recipe fullstack-app
atlas verify
```

**Feature table:**

| Feature | v0 | Notes |
|---|---|---|
| One-command install (CC + Codex) | ✅ | copied files, no symlinks |
| Loop engineering (intake→plan→build/verify→review→gate) | ✅ | as skills |
| Evidence-gated push/deploy | ✅ | signature feature |
| Safety hooks (block/approve/warn) | ✅ | deterministic |
| Enforced token budget + summarizers | ✅ | no proxy, no paid app |
| Setup evals (`atlas verify`) | ✅ | proves guardrails |
| No API keys / no MCP by default | ✅ | opt-in only |
| Profiles/recipes + manifest merge | ✅ | base + fullstack in v0 |
| Hardware / ML profiles | ⏳ v1 | under-served niches |
| Optional Headroom / MCPs | ⏳ v1 | documented, opt-in |

**Comparison vs generic skill packs:**

| | Generic skill packs / marketplaces | Atlas |
|---|---|---|
| Primary value | Many components | One safe, proven workflow |
| Install artifact | Often symlinks / remote fetch | Copied, auditable local files |
| Safety | Prose in CLAUDE.md (probabilistic) | Hooks (deterministic) + tiered policy |
| Token discipline | None / manual | Enforced limits + summarizers |
| Proof it works | None | `atlas verify` setup evals |
| Third-party trust | Runs untrusted skills | Ships originals; quarantines adaptations |
| Push/deploy safety | Usually none | Evidence gate before any push |
| Targets | Usually Claude Code only | Claude Code **and** Codex |

**Demo section (README):** three short asciinema clips — (1) `install` +
`atlas verify` going green; (2) the agent hitting the evidence gate and refusing
to push until it prints diff/tests/risks; (3) a forbidden `curl … | sh` blocked
by the PreToolUse hook. Keep them under 30 seconds each; the guardrails are the
product.

---

## Implementation Checklist (build order)

1. Write `base/manifest.json` + the manifest schema validator.
2. Author the **command guard** (`guard_precommand.py`) + forbidden file/command
   patterns; wire as `PreToolUse` on both agents; prove it blocks in a fixture.
3. Author the four summarizers + `check_context_bloat.py` (stdlib only).
4. Author the five base loop skills and three read-only reviewer agents (once,
   portable form).
5. Build the single-source **generator** that emits `.claude/*` and `.codex/*`.
6. Build the **evidence-gate** skill + hook; prototype whether the block is
   machine-enforceable (Open Question #4).
7. Write `install.sh`/`install.ps1` (copy-only, no privilege, writes
   `manifest.lock.json`) and the thin `bin/atlas` CLI (`install|verify|list|audit`).
8. Write the **setup evals** and make `atlas verify` the last install step.
9. Author `fullstack-app` layer; test `base + fullstack-app` end to end on both
   agents.
10. Write `docs/atlas/` (audit guide, "what was installed", safety policy) and
    `SECURITY.md`.
11. Add CI: install matrix (CC/Codex × repo types) + run evals; publish results.
12. Only then consider hardware/ML profiles, optional Headroom/MCP, and any
    public marketplace.

*End of dossier.*
