---
title: Security sweep
trigger: Schedule, every Friday (or: GitHub, a PR touches auth or payments)
mode: read
deliver: private message to you only
---
Check this repo for: secrets or keys in code or config, injection (SQL, shell,
template), missing auth checks on routes, unsafe deserialization, SSRF, and outdated
dependencies with known issues. Report only real findings with path:line, why it is
exploitable, and the fix. Say "nothing found" if so. Don't change any file.
