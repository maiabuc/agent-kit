---
name: adr
description: Record a costly decision made between alternatives in the project's memory folder, in the "Chose X over Y because" format. Use when a hard-to-reverse choice affecting architecture, specs or the goal was made.
---
`<memory>` = the "Memory repo:" line of the global rules.

0. Only for costly decisions (hard to reverse, affects architecture, specs or goal). Cheap choices go in the answer's "Learnings" section instead.
1. Find the next number in <memory>/projects/<name>/decisions/ (4 digits).
2. Create `NNNN-kebab-title.md`:
   # NNNN: <short title>

   YYYY-MM-DD

   Chose **X** over **Y** because:
   - reason (max 4 bullets, one line each)

   Revisit when: <condition>   (optional; omit if none)
3. Never add a status, "accepted/proposed", author or any personal name.
4. Changing a past decision: new file, add `Replaces NNNN.` under the date; never edit the old one.
5. Commit and push with the memory skill; no approval needed (deleting or replacing an existing decision does need approval).
