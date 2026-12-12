---
title: Fix a new Sentry error
trigger: Sentry, an issue is created
mode: write
deliver: draft PR + Slack message
---
A new production error came in from Sentry. The event is in the <stdin> block:
title, stack trace, tags, breadcrumbs, release.

1. Find the frame in this repo where it really starts, not the library frame on top.
2. Explain the cause in one sentence before you change anything.
3. Write a test that reproduces the error. It must fail before your fix.
4. Fix the cause with the smallest change. No try/except that hides the error.
5. Run the tests. Don't commit or push.

End with:
DONE: yes or no
CAUSE: one sentence
FIX: one or two sentences
TESTS: commands run and result
SENTRY: the issue title, so GrokBot can link it
