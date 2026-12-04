# Claude Code adapter

- `~/.claude/CLAUDE.md` is a symlink to the rendered rules (`~/.config/agent-kit/AGENTS.md`). Claude Code loads it in every project as user-level instructions.
- Each `skills/<name>/` is symlinked into `~/.claude/skills/<name>/`, where Claude Code discovers personal skills.
- Models: Claude Code uses its own Anthropic models and login; `models/routing.yaml` does not apply here.
- Cloud sessions (claude.ai/code) don't read `~/.claude/skills/`; commit skills into a project's `.claude/skills/` if you need them there.
- Hooks: `install.sh` adds a `SessionStart` hook (hot memory into context) and a `Stop` hook (auto-push memory, ask for the update after code commits) to `~/.claude/settings.json`, keeping your other settings; a `.bak.<timestamp>` copy is written first.
- Token usage per task: `scripts/token_report.py --by-task` reads the transcripts.
- GitHub MCP: see `mcp/github.md`.

Uninstall restores any previous `CLAUDE.md` from its `.bak.<timestamp>` copy.
