---
title: Catch a breaking API change before it ships
trigger: GitHub, a PR is opened that touches routes, schemas or a public package
mode: read
deliver: review comment on the PR
---
Compare this branch with the base branch for anything a client depends on: HTTP routes,
request and response fields, status codes, GraphQL or protobuf schemas, exported
functions and their signatures, CLI flags, environment variables.

List each breaking change with path:line, who it breaks, and a way to keep it
compatible (a default, an alias, a version). Say "no breaking changes" if so.
Don't change any file.
