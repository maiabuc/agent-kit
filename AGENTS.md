# agent-kit: contributor rules
- Keep templates/AGENTS.global.md.tmpl under 2,000 tokens (`python3 scripts/check.py`).
- Python: stdlib only. Bash: shellcheck-clean, idempotent, supports --dry-run.
- Nothing personal in this repo: no names, preferences or project data (those live in the private memory repo).
- New skill: skills/<kebab-name>/SKILL.md with `name` (= folder name) and `description` frontmatter.
- Conventional Commits.
