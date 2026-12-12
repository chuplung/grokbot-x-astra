---
title: Release notes
trigger: GitHub, a PR is merged into main (or: Schedule, Friday afternoon)
mode: read
deliver: Slack post draft
---
Write release notes for the commits listed in the <stdin> block, or the last 7 days if
it is empty. Group them as New, Fixed, Changed. One plain line each, written for users,
not engineers. Skip refactors and chores. Don't change any file.
