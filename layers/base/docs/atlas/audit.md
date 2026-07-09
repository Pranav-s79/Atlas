# How to audit your Atlas install

Everything Atlas installed is plain text you can read in a diff. Spend five
minutes here before trusting it.

## 1. See exactly what landed
```
git status
git diff --stat
cat .atlas/manifest.lock.json
```

## 2. Read the guard (it is short)
```
cat .atlas/scripts/guard_precommand.py
```
Confirm the forbidden file/command patterns match your risk tolerance. Add to
them if you like — Atlas's model is union + strictest-wins; adding is safe.

## 3. Confirm no surprises
```
# no symlinks were installed
find . -type l
# no MCP configured
grep -ri "mcp_servers" .codex/config.toml .claude/settings.json
# no secrets read/written by the scripts (they only pattern-match)
grep -rn "open(" .atlas/scripts
```

## 4. Prove the guards fire
```
atlas verify
```
Expect: forbidden command blocked, secret path blocked, summarizers produce
output, evidence gate refuses a push without evidence.

## 5. Codex trust state
If you use Codex, confirm the project is **trusted**, or the `.codex/` guards
will be ignored. See `safety-policy.md`.

## Honesty
Atlas hardens common failure modes. It does not make your repo secure and does
not sandbox the agent. Audit accordingly.
