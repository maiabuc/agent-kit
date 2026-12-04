---
name: commit-message
description: Write a Conventional Commits message from the staged diff. Use when asked to commit or to write a commit message.
---
1. Read `git diff --staged` (stat first; full diff only if needed).
2. Format: `type(scope): imperative summary` (≤ 72 chars). Types: feat, fix, tune (value change, no behaviour change), refactor, docs, test, chore, ci, perf. Append `(SPEC-NNN)` for spec work.
3. Body only if the why isn't obvious: max 3 bullet lines.
4. English. No AI attribution lines unless the user's config requires them.
