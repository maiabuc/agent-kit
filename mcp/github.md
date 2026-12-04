# GitHub MCP server

Needed for V2 (agent working on GitHub issues/PRs). Uses the official remote server `https://api.githubcopilot.com/mcp/` (github/github-mcp-server), so nothing runs locally.

## Token
Create a token at https://github.com/settings/personal-access-tokens/new and put it in `~/.config/agent-kit/.env` as `GITHUB_TOKEN=`. Grant the minimum:
- Fine-grained (preferred): only the repos the agent works on; Contents, Issues, Pull requests: read and write; Metadata: read.
- Classic: `repo` (add `read:org` only if org team data is needed).
For read-only use, grant read access only.

Export it in your shell (the same line also exports `OPENROUTER_API_KEY`):
```bash
set -a; . ~/.config/agent-kit/.env; set +a
```

## Claude Code
User scope, so every project gets it. The header is written to `~/.claude.json`; pass it from the env, never paste it into a shared file:
```bash
claude mcp add --transport http --scope user github https://api.githubcopilot.com/mcp/ --header "Authorization: Bearer $GITHUB_TOKEN"
```
Check with `claude mcp list`.

## OpenCode
Merge into `~/.config/opencode/opencode.json` (unverified against current OpenCode docs; check opencode.ai/docs/mcp-servers):
```json
{
  "mcp": {
    "github": {
      "type": "remote",
      "url": "https://api.githubcopilot.com/mcp/",
      "headers": { "Authorization": "Bearer {env:GITHUB_TOKEN}" },
      "enabled": true
    }
  }
}
```
