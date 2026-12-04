# agent-kit

A portable kit that makes any AI coding harness behave the same way: one set of operating rules, shared skills, thin per-harness adapters and model routing through OpenRouter.
Nothing personal lives here: preferences and project memory live in a separate private `memory` repo (plain Markdown in git) that the rules point to.
Works with OpenCode and Claude Code today; OpenClaw later.

## Quick start
1. Clone both repos:
   ```bash
   git clone https://github.com/<user>/agent-kit ~/code/agent-kit
   git clone https://github.com/<user>/memory ~/memory
   ```
2. Install (try `--dry-run` first; it's idempotent and backs up anything it replaces):
   ```bash
   ~/code/agent-kit/scripts/install.sh --memory-dir ~/memory
   ```
3. Put your key in `~/.config/agent-kit/.env` (`OPENROUTER_API_KEY=...`, file is `chmod 600`) and export it from your shell rc so harnesses see it:
   ```bash
   set -a; . ~/.config/agent-kit/.env; set +a
   ```
4. Run `opencode` (or `claude`) in any repo.

Undo with `scripts/uninstall.sh` (removes only our symlinks, restores backups).

## What install does
| Target | Becomes |
|---|---|
| `~/.config/agent-kit/AGENTS.md` | `templates/AGENTS.global.md.tmpl` rendered with your memory path |
| `~/.config/opencode/AGENTS.md`, `~/.claude/CLAUDE.md` | symlinks to the rendered rules |
| `~/.agents/skills/<name>`, `~/.claude/skills/<name>` | symlinks to `skills/<name>` |
| `~/.config/opencode/opencode.json` | rendered from `harnesses/opencode/opencode.json.tmpl` only if missing and models are set |
| `~/.config/opencode/plugins/agent-kit.js` | symlink to the rendered OpenCode plugin (enforcement, token snapshots) |
| `~/.claude/settings.json` | `SessionStart` + `Stop` hooks added (other settings kept, backup written) |
| `~/.config/agent-kit/.env` | copy of `.env.example`, only if missing |

## How preferences load
Precedence: **current message > project `preferences.md` > root `preferences.md` > global rules**.
At session start the hot memory is loaded: `<memory>/preferences.md`, then the project's `preferences.md` and `README.md`. The project is the one whose folder name, or `INDEX.md` Repos column, matches the current git repo. Everything else is opened only when the task needs it.

## How the rules are enforced
Rules alone depend on the model. Hooks (`scripts/memory_hook.py`) make the key parts deterministic: hot memory is injected at session start, pending memory changes are checked, committed and pushed at the end of every turn, and after each new code commit the agent is stopped once and asked to update memory. Details: `harnesses/README.md`.

## Switching model or provider
Edit a model string in `models/routing.yaml` (IDs from openrouter.ai/models), then re-run `scripts/install.sh`. An existing `opencode.json` is never overwritten; install prints the keys to change.

## Adding a harness
See `harnesses/README.md`: link the rendered rules and the skills folders where the harness looks for them; add a config template only if it needs one.

## Adding a skill
Create `skills/<kebab-name>/SKILL.md` with `name` (= folder name) and `description` frontmatter, re-run install, then `python3 scripts/check.py`. Skills read the memory path from the `Memory repo:` line of the global rules; never hardcode it.

## Skills
| Skill | Use |
|---|---|
| memory | what, where, when and how to store knowledge in the code repo and the memory repo |
| spec | write and run specs (EARS criteria, test-first) |
| adr | record a costly decision as `Chose X over Y because…` |
| feedback | log a rating or correction to `feedback.md` |
| commit-message | Conventional Commits from the staged diff |
| review | check a change against spec, decisions, impact and docs before committing |
| token-log | add the task's token usage / cost to its log entry |
| research | criteria-first comparisons with sources and a pick |
| assistant | calendar, scheduling and message drafts, confirming before any write |
| iot | boards, wiring, power and firmware with explicit assumptions |
| school | coursework deliverables within the course's constraints |

## Scripts
| Script | Does |
|---|---|
| `install.sh` / `uninstall.sh` | link / unlink everything (`--dry-run` supported) |
| `compact.py` | monthly memory review: proposes promotions, removals and log roll-ups; you approve each |
| `token_report.py` | OpenRouter usage and limit; `--by-task` one row per session (tokens, cost, project); `--current` one line for the log |
| `memory_hook.py` | session-start / end-of-turn hooks that enforce the memory rules |
| `run_evals.py` | send `evals/prompts/*` to chosen models, save answers next to grading criteria |
| `check.py` | CI checks: skill frontmatter, rules < 2,000 tokens, no secrets, no forbidden words (`AGENT_KIT_FORBIDDEN_WORDS`) |

Python scripts use the standard library only.

## Evals
`python3 scripts/run_evals.py --models free --prompts "01*"`. See `evals/README.md`.

## Roadmap
- ChangeGuard (change-impact analysis) as an MCP tool/skill.
- V2: agent triggered by GitHub issues/PRs via GitHub Actions (GitHub MCP setup: `mcp/github.md`).
- OpenClaw adapter once an always-on host exists.
- LiteLLM once an own cloud exists.

## License
MIT
