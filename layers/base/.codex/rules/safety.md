# Safety rules

Deterministic enforcement lives in the guard hook; this rule restates intent.

- Do not read or write secret files: `.env*`, `*.pem`, `*.key`, `id_rsa*`,
  `.ssh/**`, `.aws/**`, `credentials*`, `.git-credentials`, keystores.
- Do not run destructive commands: `rm -rf /` or `~`, `curl|wget … | sh`,
  `chmod 777`, fork bombs, `dd … of=/dev/…`, `kubectl delete`,
  `terraform destroy`.
- `git push`, deploy, publish, release: **gated**. Run `atlas-evidence-gate`
  and get human approval first.
- Dependency installs/removals, CI/CD edits, and enabling MCP: **approval
  required**. Pause and ask.
- If the guard blocks you, do not try to work around it. Report the block and
  ask the human.
