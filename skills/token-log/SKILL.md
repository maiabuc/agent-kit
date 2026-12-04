---
name: token-log
description: Record the token usage and cost of the current task in the project's log entry. Use when writing a log.md entry at the end of a task, or when asked how much a task cost.
---
`<kit>` = the "Agent kit:" line of the global rules.

1. From the code repo of the task, run `python3 <kit>/scripts/token_report.py --current`. It prints one line for the latest session in this repo (exact tokens for Claude Code, OpenRouter cost for other harnesses).
2. Add it to the task's log.md entry as `- Tokens: <that line>`, after `- Lesson:`.
3. If it prints "No recent session found", write `- Tokens: unknown`. Don't estimate.
4. For a period overview: `python3 <kit>/scripts/token_report.py --by-task --days 30 [--project <name>]`. Show it; don't store it.
