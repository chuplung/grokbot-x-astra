---
title: Fix red CI on main
trigger: GitHub, CI fails on the main branch
mode: write
deliver: draft PR
---
A check failed. The log is in the <stdin> block.

1. Find the first real error, not the noise after it.
2. Reproduce it locally with the same command.
3. Fix the cause. Don't skip, mute or delete tests to make it green.
4. Run the failing command again. Don't commit or push.

End with DONE, CAUSE, FIX, TESTS.
