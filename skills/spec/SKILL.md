---
name: spec
description: Write or implement a spec, a change request for new or changed behaviour. Use when a feature or behaviour change is requested, or when asked to run a spec.
---
## Write
- Location: code project → <code repo>/docs/specs/; non-code → <memory>/projects/<name>/specs/ (`<memory>` = the "Memory repo:" line of the global rules). Create the folder on first use.
- File `NNN-kebab-title.md`:
  # SPEC-NNN: <title>
  Status: draft | ready | done
  ## Why (1–3 lines)
  ## Acceptance criteria (EARS, max 5)
  - When <trigger>, the system shall <response>.
  - If <condition>, then the system shall <response>.
  ## Out of scope
  ## Open questions
- draft = open questions remain; ready = none left; done = implemented, tests green, docs updated.

## Run (ready → done)
1. Write failing acceptance tests first: functional, max 3, mapped to the criteria.
2. Implement until green.
3. Decisions the spec doesn't cover, by cost of being wrong:
   - cheap → mention in the "Learnings" section
   - costly, with a sensible default → write a decision (skill: adr) and continue
   - depends on product intent → set the spec back to draft with the question, stop
4. Update code-repo docs and memory (skill: memory). Set Status: done.
5. Commit as `feat: <summary> (SPEC-NNN)` so one spec can be reverted with `git revert`.

Credit: workflow adapted from github.com/basile-de-sousa/ai-starter-workflow.
