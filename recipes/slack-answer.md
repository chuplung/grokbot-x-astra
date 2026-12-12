---
title: Answer a code question in Slack
trigger: Slack, the Bot is mentioned
mode: read
deliver: reply in the Slack thread
---
Someone asked about this codebase in Slack. The message is in the <stdin> block.

Answer in at most eight lines, for the person who asked. Point to path:line for
every claim. If the answer depends on data or config you can't see, say what to check.
Don't change any file.
