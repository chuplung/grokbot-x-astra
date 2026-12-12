# AGENTS.md

`boss.py` is a small, standard-library Python wrapper around `codex exec` and
`codex exec review`. It always runs Codex with `-m gpt-6.3-astra` (override with
`ASTRA_MODEL`) and `--ephemeral`, and writes Astra's final message to `REPO/.astra/`.

- `review` uses Codex's own reviewer, read-only.
- `fix` and `ci` use the `workspace-write` sandbox and refuse a dirty repo.
- `ask` uses the `read-only` sandbox.
- Order prompts live in `orders/*.md`.

Tests: `python3 -m unittest discover -s tests -v`. They use a fake `codex` and never
call OpenAI.

`listen.py` is a standard-library webhook server. It verifies GitHub, Sentry, Linear and
PagerDuty signatures (or a bearer token on `/hook/hook`), maps the event to a recipe
with `listen.json` → `routes`, runs `boss.py` one job at a time and posts to a Slack
incoming webhook. It never commits or pushes.
