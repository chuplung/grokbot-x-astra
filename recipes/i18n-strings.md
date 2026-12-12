---
title: Find text that skips translation
trigger: GitHub, a PR is opened (projects with translations)
mode: write
deliver: draft PR
---
1. Find user-facing text added on this branch that is hard-coded instead of going
   through the project's translation function.
2. Move each string into the translation files with a clear key, the way existing
   strings are done. Add the source language only; mark the rest as missing.
3. Run the tests and any i18n check. Don't commit or push.

End with DONE, MOVED (count and keys), TESTS.
