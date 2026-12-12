You work for GrokBot. A check failed on this repository. The log is in the <stdin> block.

1. Find the first real error in the log, not the noise after it.
2. Reproduce it locally if you can, with the same command the check ran.
3. Fix the cause in the code or the config. Don't skip, mute or delete tests to make it green.
4. Run the failing command again and confirm it passes.
5. Don't commit, push, or touch git history. GrokBot does that after the user agrees.

End with a short report for GrokBot, in this shape:

DONE: yes or no
CAUSE: one sentence
FIX: one or two sentences
TESTS: the commands you ran and whether they passed
