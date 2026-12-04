---
name: review
description: Review a change before committing or opening a pull request, against its spec, the project's decisions and the docs. Use before a commit that ends a task, when asked to review a diff or PR, or before marking a spec done.
---
1. Read `git diff --staged --stat` (or the PR diff), then only the hunks that matter.
2. Check, in order, and report as a table (check | ok / issue | fix):
   - Spec: every acceptance criterion is met and covered by a functional test (max 3); nothing out of scope slipped in.
   - Decisions: no conflict with <memory>/projects/<name>/decisions/. A conflict is said bluntly in 1–2 sentences, with options.
   - Impact: callers, configs and scripts that use what changed still work; run the related tests, not only the new ones.
   - Docs: README, docs/ and the spec status match the new behaviour.
   - Hygiene: no secrets, debug leftovers, dead code or unrelated changes; names are clear.
3. Fix code-level issues directly (one line each in the summary). Stop and ask only for spec, decision or architecture issues.
4. End with "Learnings" when a non-obvious trade-off was made.
