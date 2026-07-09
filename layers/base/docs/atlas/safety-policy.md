# Atlas safety policy

**What this is.** Atlas installs deterministic guards that HARDEN common agent
failure modes. **What this is not.** A sandbox or a security guarantee. A
determined local user, or an untrusted Codex project, can bypass local config.
Treat these guards as seatbelts, not armor.

## Three tiers

**Hard-block** (guard exits non-zero, no in-session override):
- Reading/writing secret files (see forbidden patterns below).
- Destructive shell commands (`rm -rf /`/`~`, `curl|wget … | sh`, `chmod 777`,
  fork bombs, `dd … of=/dev/…`, `kubectl delete`, `terraform destroy`).
- Force-push and history rewrite (`git push --force`, `git rebase`,
  `git reset --hard HEAD~`).
- Package publish (`npm publish`, `cargo publish`, `docker push`).

**Gated** (blocked until the evidence gate passes + human approval):
- `git push`, `deploy`, `publish`, `release`.

**Approval-required** (pause and ask):
- Dependency install/upgrade/remove.
- Editing `.github/`, CI files, Dockerfiles, deploy manifests.
- Deleting tracked files.
- Enabling any MCP server.

## Forbidden file patterns
```
**/.env, **/.env.*, **/*.pem, **/*.key, **/id_rsa*, **/.ssh/**,
**/.aws/**, **/.gcp/**, **/.npmrc, **/.netrc, **/secrets*/**,
**/*.p12, **/*.keystore, **/credentials*, **/.git-credentials
```

## Enforcement
- Claude Code: `.claude/settings.json` deny/ask + `PreToolUse` guard hook.
- Codex: `.codex/config.toml` (`on-request` + `workspace-write`, network off) +
  `.codex/hooks.json` guard.
- The guard is `.atlas/scripts/guard_precommand.py`. Read it — it is short.

## Known gaps (stated honestly)
- Codex ignores project `.codex/` layers in **untrusted** projects and during
  Guardian review. If untrusted, hooks do not fire. Use `requirements.toml`
  (managed policy) for unoverridable guards on a team.
- A hook that reads tool input can itself be an injection sink; the guard only
  pattern-matches and never executes input.
- Local config can be edited by the user. Atlas does not prevent that.

Run `python .atlas/evals/verify.py` to confirm the guards fire in your repo.
