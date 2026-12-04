# Harness adapters

An adapter is the thinnest possible glue between one harness and the shared kit: the rendered rules file (`~/.config/agent-kit/AGENTS.md`) and the skills folders. `scripts/install.sh` creates every link; `scripts/uninstall.sh` removes them.

| Harness | Global rules | Global skills | Model config |
|---|---|---|---|
| OpenCode | `~/.config/opencode/AGENTS.md` → rendered rules | `~/.agents/skills/` (also reads `~/.claude/skills/`) | `~/.config/opencode/opencode.json` from `opencode/opencode.json.tmpl` |
| Claude Code | `~/.claude/CLAUDE.md` → rendered rules | `~/.claude/skills/` | Its own (Anthropic models); see `claude-code/README.md` |
| OpenClaw | later | later | see `openclaw/README.md` |

## Adding a harness
1. Find where it reads global rules and skills (check its current docs).
2. If it reads `AGENTS.md` and Agent Skills (`SKILL.md`), add two symlink lines to `scripts/install.sh` (`link` helper) and the same targets to `scripts/uninstall.sh`.
3. If it needs a config file, add `harnesses/<name>/<file>.tmpl` and render it only when the target doesn't exist.
4. Add a row to the table above and a short `harnesses/<name>/README.md`.
