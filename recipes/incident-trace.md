---
title: Trace a PagerDuty incident to the change that caused it
trigger: PagerDuty, an incident is triggered
mode: read
deliver: Slack message to whoever is on call
---
An incident fired. The alert is in the <stdin> block.

1. Read `git log --since="3 days ago" --stat` and the alert together.
2. Rank the three commits most likely to cause it. For each: hash, author, one line
   on why, and the file:line that would break.
3. Say what to check first to confirm, and how to roll back the top suspect.
Don't change any file.
