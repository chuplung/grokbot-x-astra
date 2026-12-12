---
title: Clean up noisy logs
trigger: Schedule, first Monday of the month (or: "our logs are a mess")
mode: write
deliver: draft PR
---
A sample of recent logs may be in the <stdin> block.

1. Find log lines that fire on every request with no value, errors logged as info,
   info logged as errors, and secrets or personal data in log messages.
2. Fix the level or the message, remove pure noise, mask anything sensitive.
3. Never remove a log that is the only trace of an error. Run the tests.
   Don't commit or push.

End with DONE, CHANGED (count by kind), SENSITIVE (any leak you found), TESTS.
