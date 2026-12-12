---
title: Make a flaky test stable
trigger: GitHub, CI fails then passes on rerun (or: "this test is flaky")
mode: write
deliver: draft PR
---
A test passes and fails on the same code. Details are in the <stdin> block.

1. Run it at least 20 times in a loop and count failures.
2. Find the real source: time, order, randomness, shared state, network, races.
3. Fix the test or the code so it is deterministic. Never add retries or sleeps.
4. Run it 20 times again and report both counts.

End with DONE, CAUSE, FIX, RUNS (failures before and after).
