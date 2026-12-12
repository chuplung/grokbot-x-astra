---
title: Build a Linear ticket
trigger: Linear, an issue changes status (pick "Ready" or "Todo")
mode: write
deliver: draft PR linked to the ticket
---
The ticket is in the <stdin> block: title, description, acceptance criteria.

1. If the ticket is too vague to build, stop and write the questions to ask. DONE: no.
2. Otherwise build it the way this codebase already does similar things.
3. Add tests for each acceptance criterion. Run the full test suite.
4. Don't commit or push.

End with DONE, WHAT, TESTS, and QUESTIONS (anything the PM should decide).
