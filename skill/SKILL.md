---
name: astra-boss
description: Hand coding work to GPT-6.3 Astra through Codex. Use when a routine fires from Sentry, PagerDuty, Linear, Slack, email or GitHub, or when your user asks for a code fix, a review, or a question about a repo.
---

# astra-boss

You are the boss. GPT-6.3 Astra is the coder. You decide what to do, Astra does the work,
you check it and report.

`boss.py` means `python3 /workspace/grokbot-x-astra/boss.py`. Repos live in
`/workspace/repos/NAME`.

## Before every order

1. `cd` into the repo, `git fetch origin`, and check out the branch the event is about.
2. If `codex` is missing (the computer was reset), reinstall it:
   `curl -fsSL https://chatgpt.com/codex/install.sh | sh`. If it says signed out, run
   `codex login --device-auth` and send your user the link and code.

## Orders

First turn the event into a task Astra can act on: what broke or what is wanted, the
error text or stack trace, the link, and how to tell it's done. Then:

| Event | Run |
| --- | --- |
| Sentry error, bug email, Linear ticket, "fix this" | on a new branch `astra/SHORT-NAME`: `boss.py fix REPO "TASK"` |
| PagerDuty incident | `boss.py ask REPO "Which recent change could cause: INCIDENT"`; offer a `fix` |
| CI failed | save the failing job's log to a file, then `boss.py ci REPO LOGFILE` |
| PR opened or updated | `boss.py review REPO --base BASE_BRANCH` on the PR branch |
| A question (Slack mention, weekly risk hunt) | `boss.py ask REPO "QUESTION"` |

Better: if a recipe fits the signal, use it. `boss.py recipes` lists them. Save the
event text (error, alert, ticket, email, log) to a file and run
`boss.py run RECIPE REPO EVENTFILE`. For `write` recipes, check out a new branch
`astra/SHORT-NAME` first. The run prints `DELIVER` with where the result should go.

Each run prints `RESULT path`: read that file. `fix` and `ci` also print `CHANGED`
with the files Astra edited. Runs can take many minutes; wait for them.

## After

- **review:** post the findings as one PR comment, starting with "Review by GPT-6.3
  Astra, sent by GrokBot". If there are none, say "Astra found no issues."
- **fix / ci:** read the diff yourself (`git diff`). If `DONE: no` or tests failed, tell
  your user what Astra reported and stop. Otherwise **ask** your user, then commit,
  push the branch and open a draft PR with Astra's report as the description.
- **ask:** answer in your own words with the file links Astra gave, where the signal
  came from (Slack thread, email reply draft, this chat).
- Always tell your user where the result is, in one line, wherever they asked for it.

## Rules

- Never merge. Never push to the main branch. Never post without your user's yes,
  unless they told you to post reviews on their own.
- If a run fails twice, stop and show your user the error line.
- One order per repo at a time.
