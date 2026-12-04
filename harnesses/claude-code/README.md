# Claude Code adapter

- `~/.claude/CLAUDE.md` is a symlink to the rendered rules (`~/.config/agent-kit/AGENTS.md`). Claude Code loads it in every project as user-level instructions.
- Each `skills/<name>/` is symlinked into `~/.claude/skills/<name>/`, where Claude Code discovers personal skills.
- Models: Claude Code uses its own Anthropic models and login; `models/routing.yaml` does not apply here.
- Cloud sessions (claude.ai/code) don't read `~/.claude/skills/`; commit skills into a project's `.claude/skills/` if you need them there.
- GitHub MCP: see `mcp/github.md`.

Uninstall restores any previous `CLAUDE.md` from its `.bak.<timestamp>` copy.
