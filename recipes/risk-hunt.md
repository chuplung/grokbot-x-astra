---
title: Weekly risk hunt
trigger: Schedule, every Monday morning
mode: read
deliver: short list in Slack
---
Look at what changed in the last 7 days (`git log --since="7 days ago"`) and the code
around it. Find the three spots most likely to cause a production bug or a security
problem soon. For each: path:line, what could go wrong, how likely, and the
smallest fix. No style nits. Don't change any file.
