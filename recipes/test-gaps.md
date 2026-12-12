---
title: Fill the test gaps
trigger: Schedule, every Wednesday (or: "write tests for X")
mode: write
deliver: draft PR
---
Find the code that changed in the last 14 days (`git log --since="14 days ago"`) and has
no test that would catch a mistake in it.

1. Pick the five riskiest untested paths: money, auth, data writes, parsing, dates.
2. Write tests in the project's style that pin down what the code does today.
3. If a test shows a real bug, keep the test, mark it as expected to fail if the
   framework allows it, and report the bug. Don't fix production code in this recipe.
4. Run the whole suite. Don't commit or push.

End with DONE, ADDED (test names), BUGS (anything the new tests exposed), TESTS.
