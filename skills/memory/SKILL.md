---
name: memory
description: Rules for what, where, when and how to store project knowledge across the code repo and the memory repo. Use at the end of a task or session, when a subject closes, when a decision is made, or when told "log".
---
The memory repo path is the "Memory repo:" line of the global rules. `<memory>` below means that path.
Projects are matched to code repos via <memory>/INDEX.md (folder name or Repos column); add a repo there when it belongs to a project with another name.
Hooks (agent-kit scripts/memory_hook.py) load hot memory at session start, auto-commit/push pending memory changes, and ask for an update after code commits.

## Tiers (adapted from github.com/kju4q/q-agent-harness)
| Tier | Holds | Loaded | Files |
|---|---|---|---|
| Hot | Rules applied unprompted | Every session; global rules < 2,000 tokens, root preferences < 1,500, project README < 400 words | global rules, preferences.md files, project README |
| Episodic | What happened | On demand | log.md |
| Semantic | How the system works and why | When relevant | code-repo docs, architecture/, glossary.md, context.md, decisions/ |
| Procedural | How to do a task | When the task matches | agent-kit skills (generic), projects/<name>/procedures/ (project-specific) |

Semantic test: "could a new engineer work this out from the code in ten minutes?" If yes, don't write it. If no, write it down.

## Where (one fact, one place)
| What | Where |
|---|---|
| How the code works, usage, setup | code repo README / docs/ (current truth: rewrite in place) |
| Specs, architecture of a code project | code repo docs/specs/, docs/architecture/ |
| Specs, architecture of a non-code project | memory projects/<name>/specs/, architecture/ |
| Goal, status, next step, open questions | memory projects/<name>/README.md (rewrite in place) |
| Costly decisions | memory projects/<name>/decisions/ (skill: adr) |
| What happened this session | memory projects/<name>/log.md (prepend) |
| Learnings reusable beyond this task | memory projects/<name>/lessons.md |
| Project-specific repeatable workflow | memory projects/<name>/procedures/ (promoted from lessons) |
| Project vocabulary | memory projects/<name>/glossary.md |
| Feedback on answers | memory feedback.md (skill: feedback) |
| Answer preferences | memory preferences.md files: only via compaction or when explicitly asked |

## What not to store
Secrets; personal names; chat transcripts; raw search results (store the conclusion + link); temporary debugging state; anything the code, tests or git history already show.

## When
| Trigger | Write |
|---|---|
| Costly decision made | decision file, immediately |
| Spec or behaviour changed | spec + code-repo docs, in the same commit as the code |
| Open question appears or is resolved | README "Open questions" |
| Task or subject closes | log.md entry, README status/next step, lessons if any |
| Same lesson seen again | increment its counter instead of adding a duplicate line |
| Monthly review, ~30 min (or when log.md > ~20 entries) | run scripts/compact.py: promotions, stale-rule removal, log roll-up |

## How
- English, short lines, ISO dates, no placeholders, create a file only when it has content.
- Current-truth files (READMEs, docs) are rewritten in place; stale lines are deleted (git keeps history; no archive folders).
- Log entries, newest first, one per finished task:
  `## YYYY-MM-DD: <task>` then `- Approach:` `- Result:` `- Lesson:` (lesson may be empty) `- Tokens:` (skill: token-log). The next step goes in the README, not the log.
- Lessons: `- <lesson> (seen: N, last: YYYY-MM-DD)`. At seen: 3, the lesson is a promotion candidate: a rule in preferences.md (hot) or a procedure/skill (procedural). Promotions need approval.
- Procedures: `procedures/<kebab-name>.md` with `Version`, `Validated: YYYY-MM-DD`, `Use when`, numbered `Steps`, `Done when`.
- Run scripts/check.sh in the memory repo, commit `memory(<name>): <summary>`, push. Same for the code repo with its normal commit.
- No approval needed. End the answer with `Stored:` and 1–3 lines listing what changed where.
- Ask first only to change a preferences.md or to delete/replace a decision.
