# Harness adapters

An adapter is the thinnest possible glue between one harness and the shared kit: the rendered rules file (`~/.config/agent-kit/AGENTS.md`) and the skills folders. `scripts/install.sh` creates every link; `scripts/uninstall.sh` removes them.

| Harness | Global rules | Global skills | Model config |
|---|---|---|---|
| OpenCode | `~/.config/opencode/AGENTS.md` → rendered rules; `preferences.md` via `instructions` | `~/.agents/skills/` (also reads `~/.claude/skills/`) | `~/.config/opencode/opencode.json` from `opencode/opencode.json.tmpl` |
| Claude Code | `~/.claude/CLAUDE.md` → rendered rules | `~/.claude/skills/` | Its own (Anthropic models); see `claude-code/README.md` |
| OpenClaw | later | later | see `openclaw/README.md` |

## Enforcement (hooks)
Rules alone depend on the model obeying. `scripts/memory_hook.py` makes the important parts deterministic:

| Moment | What runs | Claude Code | OpenCode |
|---|---|---|---|
| Session start | load hot memory (preferences, project preferences, README) | `SessionStart` hook in `~/.claude/settings.json` | `instructions` loads preferences.md; plugin records the start |
| End of each turn | commit + push pending memory changes (after `check.sh`) | `Stop` hook | plugin on `session.idle` |
| After a new code commit | block once and ask for the memory update (log, README, decisions) | `Stop` hook, exit 2 | plugin sends the reminder as a prompt (unverified API, falls back to a log line) |
| Token usage | per task | transcripts, exact tokens | OpenRouter usage snapshots → cost per session |

`install.sh` registers all of it; `uninstall.sh` removes it. The hook never breaks a session: errors exit 0.

## Adding a harness
1. Find where it reads global rules and skills (check its current docs).
2. If it reads `AGENTS.md` and Agent Skills (`SKILL.md`), add two symlink lines to `scripts/install.sh` (`link` helper) and the same targets to `scripts/uninstall.sh`.
3. If it has hooks or plugins, call `memory_hook.py start` at session start and `memory_hook.py stop --plain` at turn end (send its output back to the agent).
4. If it needs a config file, add `harnesses/<name>/<file>.tmpl` and render it only when the target doesn't exist.
5. Add a row to the tables above and a short `harnesses/<name>/README.md`.
