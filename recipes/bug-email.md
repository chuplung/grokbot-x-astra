---
title: Fix a bug a customer emailed about
trigger: Bot email or Gmail, mail from senders you allow
mode: write
deliver: draft PR + a reply draft to the customer
---
A customer wrote in. The email is in the <stdin> block.

1. Work out the exact steps they took and what they expected.
2. Find the code path. Reproduce it with a test if you can.
3. Fix it, run the tests. Don't commit or push.
4. Draft a short, kind reply for the customer: what happened, that it's fixed in
   the next release. No internal details, no blame.

End with DONE, CAUSE, FIX, TESTS, and REPLY (the draft).
