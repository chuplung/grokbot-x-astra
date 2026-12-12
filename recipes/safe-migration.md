---
title: Make a database migration safe
trigger: GitHub, a PR is opened that adds a migration
mode: read
deliver: review comment on the PR
---
Review every new migration on this branch for production safety:

- locks on big tables (adding a column with a default, new indexes without
  CONCURRENTLY or the engine's equivalent, type changes)
- dropping or renaming columns the running code still reads
- data backfills inside the migration instead of in batches
- a missing or broken down migration

For each risk: path:line, what happens in production, and the safe version
(expand and contract, batched backfill, concurrent index). Don't change any file.
