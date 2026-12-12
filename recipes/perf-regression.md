---
title: Find what made it slow
trigger: PagerDuty or Sentry, a latency or performance alert
mode: read
deliver: Slack message to whoever is on call
---
Something got slower. The alert is in the <stdin> block: endpoint, metric, numbers.

1. Find the code behind that endpoint or job.
2. Read `git log --since="7 days ago"` for changes on that path.
3. Look for the usual causes: N+1 queries, a missing index, work moved into a loop,
   a cache that stopped hitting, a new network call, a larger payload.
4. Name the most likely change (hash, file:line), why it is slow, and the smallest fix.
Don't change any file.
