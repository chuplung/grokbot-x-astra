<p align="center">
  <img alt="Black GrokBot wearing a crown, holding the OpenAI logo on a red leash with a gold 6.3 tag. Astra 6.3 is Grok's b*tch now." src="assets/grokbot-boss.png" width="100%">
</p>

<p align="center">
  <b>👑 GrokBot gives the orders. GPT-6.3 Astra writes the code.</b><br>
  Sentry error at 3am, red CI, a Linear ticket, a customer email: your GrokBot hears it, hands the code work to OpenAI's newest coding model through Codex, checks the result and wakes you up to a tested fix, not an alert. Runs on your ChatGPT plan. No API key.
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-111111?style=flat-square"></a>
  <img alt="Made for GrokBot" src="https://img.shields.io/badge/made%20for-GrokBot-54b9a6?style=flat-square">
  <img alt="Model: GPT-6.3 Astra" src="https://img.shields.io/badge/model-GPT--6.3%20Astra-ff3b30?style=flat-square">
  <a href="https://github.com/chuplung/grokbot-x-astra/actions"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/chuplung/grokbot-x-astra/tests.yml?style=flat-square&label=tests&color=111111"></a>
  <a href="https://x.com/choopyplug1"><img alt="Follow @choopyplug1" src="https://img.shields.io/badge/Follow-%40choopyplug1-111111?style=flat-square&logo=x&logoColor=white"></a>
</p>

<p align="center">
  <img alt="boss.py review on a small coupon change: Astra flags the coupon math and the page offset as P1 and a rounding change as P2" src="assets/demo.gif" width="100%">
</p>

GrokBot already lives on a cloud computer that never sleeps and gets every signal from your stack. Astra is the strongest coder OpenAI has shipped: it beats the other frontier models on Terminal-Bench 4.1 at a fraction of the cost ([OpenAI](https://community.openai.com/t/introducing-gpt-6-3-astra-with-stronger-coding-native-audio-and-video-understanding-and-persistent-mode/1429732)). This repo makes one the boss of the other:

- 🛰️ **GrokBot listens.** Built-in routine triggers for Sentry, PagerDuty, Linear, Slack, GitHub, email and schedules.
- 🧠 **Astra 6.3 works.** `boss.py` runs Codex with `gpt-6.3-astra` on the repo, in a sandbox, with one of 20 ready recipes.
- ✅ **You approve.** Astra 6.3 never commits, pushes, merges or posts. GrokBot shows you the diff and the test results, then opens a draft PR when you say yes.

| | grokbot-x-astra | GrokBot alone | Codex alone | Codex GitHub review |
|---|---|---|---|---|
| Starts on its own when something breaks | ✅ Sentry, PagerDuty, Linear, Slack, email, CI, schedule | ✅ same triggers | GitHub events, via the Codex Action | On pull requests |
| Codes with GPT-6.3 Astra | ✅ | ❌ | ✅ | ✅ |
| What you get | A tested fix as a draft PR | Whatever you set up | A fix in your terminal or CI | Review comments |
| Result lands in Slack, email or chat | ✅ | ✅ | Set it up yourself | On the PR |
| Ready recipes for on-call work | ✅ 20 | ❌ | ❌ | ❌ |

## 🚀 Start

Send this to your GrokBot:

```text
Set yourself up from github.com/chuplung/grokbot-x-astra
Read GROKBOT.md there and follow it. Ask me before each step marked ASK.
```

It installs Codex on its own cloud computer, sends you a link and a one-time code to sign in to ChatGPT, asks which repos and apps to watch, and runs a first review so you see it work. Nothing is installed on your computer.

**Or run it yourself.** It works anywhere Codex does: your laptop, a dev box, a cron job.

```bash
git clone https://github.com/chuplung/grokbot-x-astra && cd grokbot-x-astra
python3 boss.py doctor --online
python3 boss.py review ~/code/my-app --base main
```

Python 3.9 or newer and the [Codex CLI](https://learn.chatgpt.com/docs/codex/cli). Nothing else.

## 🚨 What happens when something breaks

| Signal GrokBot gets | Astra 6.3 | You get |
| --- | --- | --- |
| 🐛 Sentry: a new error | finds the cause, fixes it, adds a test | a draft PR and a Slack message |
| 📟 PagerDuty: an incident fires | ranks the 3 commits most likely to blame | the suspect and how to roll back |
| 📋 Linear: a ticket moves to Ready | builds it and runs the tests | a draft PR linked to the ticket |
| 💬 Slack: "@bot why is checkout slow?" | reads the code, changes nothing | an answer with file:line links |
| ✉️ Email: a customer reports a bug | reproduces and fixes it | a draft PR and a reply draft |
| ❌ GitHub: CI fails on main | reads the log, fixes the cause | a draft PR with the fix |
| 🔍 GitHub: a PR is opened | reviews it with Codex's own reviewer | a review comment on the PR |
| 📅 Every Monday | hunts for the riskiest code paths | a short list in Slack |

## 🧪 A real run

We gave it a small coupon change with two planted bugs. Astra found both in 25 seconds, plus one we didn't plant. Unedited output in [examples/review.md](examples/review.md):

<p align="center">
  <img alt="The coupon diff with Astra's three findings placed on the lines they point to: two P1 bugs and one P2" src="assets/review.png" width="100%">
</p>

```text
[P1] Divide the coupon percentage by 100 (cart.py:5)
     On a $100 cart, {"percent": 10} produces a $0 total instead of $90.
[P1] Restore the 1-based page offset (cart.py:11)
     page(items, 1) now skips the first ten items.
[P2] Preserve the unrounded total when no coupon is supplied (cart.py:6)
```

## 📦 20 recipes

One Markdown file each in [`recipes/`](recipes): the trigger, what Astra 6.3 is told, where the result goes. Copy one to make your own.

| Recipe | Mode | When |
| --- | --- | --- |
| 🐛 `sentry-fix` | write | Sentry: a new error |
| 📟 `incident-trace` | read | PagerDuty: an incident fires |
| 📋 `linear-build` | write | Linear: a ticket moves to Ready |
| 💬 `slack-answer` | read | Slack: the Bot is mentioned |
| ✉️ `bug-email` | write | a customer emails about a bug |
| ❌ `ci-fix` | write | CI fails on main |
| 🎲 `flaky-test` | write | a test fails, then passes on rerun |
| 📦 `dependency-bump` | write | a Dependabot or Renovate PR fails |
| 🔍 `risk-hunt` | read | every Monday |
| 🔐 `security-sweep` | read | every Friday, or a PR touches auth or payments |
| 📝 `release-notes` | read | a PR is merged into main |
| 👋 `onboard` | read | someone new joins #engineering |
| 🧪 `test-gaps` | write | every Wednesday: tests for risky untested code |
| 🐢 `perf-regression` | read | a latency or performance alert |
| 📚 `docs-sync` | write | a PR is merged and the docs are now wrong |
| 💥 `api-break` | read | a PR touches routes, schemas or a public package |
| 🔇 `log-cleanup` | write | monthly: noisy logs and leaked secrets |
| ♿ `a11y-check` | read | a PR touches UI files |
| 🌍 `i18n-strings` | write | a PR adds hard-coded user-facing text |
| 🗄️ `safe-migration` | read | a PR adds a database migration |

`write` recipes run in Codex's workspace sandbox and refuse a repo with uncommitted changes. `read` recipes run read-only.

## ⚙️ How it works

<p align="center">
  <img alt="Sentry, PagerDuty, Linear, Slack, email, GitHub and schedules feed GrokBot (or listen.py). It runs a recipe with GPT-6.3 Astra in the Codex sandbox, checks the diff and tests, and opens a draft PR only after you say yes. It never merges or pushes to main." src="assets/flow.png" width="100%">
</p>

1. A signal arrives: a GrokBot routine trigger, or a webhook to `listen.py`.
2. The event becomes a task: error text, ticket, log or email, plus the link.
3. `boss.py run RECIPE` hands it to GPT-6.3 Astra through `codex exec`, signed in with your ChatGPT account, inside Codex's sandbox.
4. Astra ends every run with the same report: `DONE`, `CAUSE`, `FIX`, `TESTS`.
5. GrokBot reads the diff and the report, tells you where it is, and opens a draft PR only when you say yes.

## 🛠️ Commands

| Command | What it does |
|---|---|
| `boss.py doctor [--online]` | Checks Python, Codex and the ChatGPT sign-in. `--online` sends Astra 6.3 one tiny message. |
| `boss.py review REPO [--base main \| --commit SHA \| --uncommitted]` | Codex's own reviewer on GPT-6.3 Astra, read-only. |
| `boss.py fix REPO "TASK"` | Astra 6.3 makes the change in the sandbox and runs the tests. Prints the changed files. |
| `boss.py ci REPO LOGFILE` | Finds the first real error in a CI log and fixes the cause. |
| `boss.py ask REPO "QUESTION"` | Read-only answer with file:line links. |
| `boss.py recipes` | Lists the 20 recipes and their triggers. |
| `boss.py run RECIPE REPO [EVENT]` | Runs a recipe. EVENT is a file with the alert, ticket, email or log, or `-` for stdin. |

| `listen.py init` | Writes `listen.json`: your repos, routes and secret names. |
| `listen.py serve [--port 8787]` | Starts the webhook server on 127.0.0.1. |
| `listen.py route SOURCE FILE` | Shows which recipe an event would run, without running it. |
| `listen.py jobs` | The last jobs, with result and branch. |

Results land in `REPO/.astra/`, which git ignores. Set `ASTRA_MODEL` to pin a model, `ASTRA_TIMEOUT` to change the one-hour limit.

## 🔌 No GrokBot? Use listen.py

`listen.py` is the same idea as a small webhook server you run yourself: a laptop, a dev box, a $5 VPS. Point Sentry, GitHub, Linear and PagerDuty webhooks at it, and every signal runs a recipe with GPT-6.3 Astra and lands in Slack.

```bash
python3 listen.py init            # edit listen.json: your repos
export GITHUB_WEBHOOK_SECRET=...  # and SENTRY_CLIENT_SECRET, LINEAR_WEBHOOK_SECRET,
export SLACK_WEBHOOK_URL=...      # PAGERDUTY_WEBHOOK_SECRET, ASTRA_HOOK_TOKEN as needed
python3 listen.py serve
```

| Webhook URL | Checked with | Runs |
|---|---|---|
| `/hook/github` | `X-Hub-Signature-256` | PR opened → `review`, CI failed on main → `ci-fix`, issue assigned → `linear-build` |
| `/hook/sentry` | `Sentry-Hook-Signature` | new issue → `sentry-fix` |
| `/hook/linear` | `Linear-Signature` | ticket moves to Ready or Todo → `linear-build` |
| `/hook/pagerduty` | `X-PagerDuty-Signature` | incident triggered → `incident-trace` |
| `/hook/hook?recipe=NAME` | `Authorization: Bearer` | any recipe, from anything that can send JSON |

- Every request must be signed. A source without a secret is refused, not trusted.
- Jobs run one at a time, so two never touch a repo at once.
- `write` recipes get their own branch, `astra/RECIPE-TITLE-TIME`. Nothing is committed or pushed.
- It listens on 127.0.0.1. Put it behind your own tunnel or proxy (Cloudflare Tunnel, Tailscale Funnel, nginx).
- Change which event runs which recipe in `listen.json` → `routes`.

## ✍️ Write your own recipe

A recipe is one Markdown file in `recipes/`. Four lines of front matter, then plain instructions:

```markdown
---
title: Upgrade a deprecated API call
trigger: Schedule, every Tuesday
mode: write
deliver: draft PR
---
Find calls to `client.v1` in this repo and move them to `client.v2`, following
the migration guide in docs/v2.md. Run the tests. Don't commit or push.

End with DONE, CHANGED, TESTS.
```

- `mode: write` runs in the workspace sandbox on a clean repo. `mode: read` can't change files.
- The event (alert, ticket, email, log) arrives in a `<stdin>` block, so you can say "the error is in the <stdin> block".
- End with a fixed report shape. GrokBot and `listen.py` both forward it as is.
- Try it: `python3 boss.py run my-recipe ~/code/app event.txt`, then `python3 boss.py recipes` to see it listed.

## 🔒 Safety

- Astra 6.3 runs inside Codex's sandbox: `workspace-write` for fixes, `read-only` for reviews and questions.
- `boss.py` never commits, pushes, merges or posts. GrokBot does, only after you say yes.
- Fixes refuse to start on a repo with uncommitted changes, so your work and Astra 6.3's never mix.
- The CI recipe forbids skipping, muting or deleting tests to go green. The flaky-test recipe forbids retries and sleeps.
- No passwords or tokens in chat: ChatGPT sign-in is a device code, GitHub access is the GitHub app or `gh auth login`.

## 🕶️ Privacy

Your code goes only where Codex already sends it: to OpenAI, under your ChatGPT account. `boss.py` has no server, no analytics and no tracking. Runs use `--ephemeral`, so Codex keeps no session files.

## ❓ FAQ

**Do I need an OpenAI API key?**
No. Codex signs in with your ChatGPT account. Runs count against your plan's Codex limits.

**Which plan?**
Plus or higher. Free has no Astra 6.3. If your account can't run GPT-6.3 Astra in Codex yet, `boss.py` uses GPT-6.2 Astra and says so.

**Do I need GrokBot?**
For the signals, yes. Without it, `boss.py` still runs every recipe from your terminal, a cron job or CI.

**Will it push to main?**
Never. Fixes go to a new `astra/...` branch and a draft PR, after you say yes.

**What does a run cost?**
Nothing extra. Each run is one Codex task on your plan. Big repos and `write` recipes use more of your limit than a quick review.

**Can it see my secrets?**
Astra sees what Codex sees: the repo you point it at. Keep secrets out of the repo, as always. `listen.py` reads its own secrets from environment variables and never logs them.

**What if Astra gets it wrong?**
You see the diff, the tests it ran and its own `DONE: no` before anything is committed. Nothing reaches main without you.

**Can I run several repos?**
Yes. Add them to `listen.json` → `repos`, or clone each into `/workspace/repos` for GrokBot. Jobs queue one at a time.

**Does it work with private repos?**
Yes. The code stays on the machine that runs `boss.py` and goes only to OpenAI through Codex.

**How do I remove it?**
Delete `/workspace/grokbot-x-astra` on the Bot's computer and its routines. `codex logout` signs Codex out.

## 📄 License

MIT. See [LICENSE](LICENSE).

---

<p align="center">
  Independent project. Not affiliated with xAI, OpenAI or any model maker.<br>
  <a href="https://github.com/chuplung/grokbot-x-astra">github.com/chuplung/grokbot-x-astra</a>
</p>

<p align="center">
  <a href="https://x.com/choopyplug1"><img src="assets/choopyplug1.jpg" alt="@choopyplug1" width="64" height="64"></a><br>
  Made by <a href="https://x.com/choopyplug1">@choopyplug1</a><br>
  <sub>Follow on X for new recipes.</sub>
</p>
