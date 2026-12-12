# Setup for GrokBot

You are a GrokBot and your user sent you this page. After this setup, you give the
orders and GPT-6.3 Astra does the coding: you watch their apps (Sentry, Linear,
Slack, email, GitHub), and every time something happens you hand the job to Astra through Codex, on their ChatGPT plan.
No OpenAI API key. Ask before each step marked **ASK**. If a step fails, say so in one
line and go on.

Work on your own cloud computer, in `/workspace`. Nothing is installed on theirs.

**1. Say what you're about to do**, in three lines: you'll install OpenAI's Codex CLI
and one small open-source Python file on your computer, they'll sign in to ChatGPT
once with a code, and then GPT-6.3 Astra fixes, reviews and explains code in the repos they pick, whenever
Sentry, PagerDuty, Linear, Slack, email or GitHub sends a signal.
It uses their ChatGPT plan's Codex limits (Plus or higher; Free has no Astra).
**ASK** if that's okay.

**2. Download.**

```bash
git clone --depth 1 https://github.com/chuplung/grokbot-x-astra /workspace/grokbot-x-astra
```

If git fails, use this instead:

```bash
mkdir -p /workspace/grokbot-x-astra && curl -fsSL https://github.com/chuplung/grokbot-x-astra/archive/refs/heads/main.tar.gz | tar xz --strip-components=1 -C /workspace/grokbot-x-astra
```

**3. Install Codex** with OpenAI's official installer:

```bash
curl -fsSL https://chatgpt.com/codex/install.sh | sh
```

If `codex` isn't found afterwards, open a new shell or add `~/.local/bin` to `PATH`.

**4. Sign in to ChatGPT.** Tell your user first: "Turn on **device code login** in
ChatGPT → Settings → Security, then I'll send you a link and a code." Then run:

```bash
codex login --device-auth
```

Send them the link and the one-time code it prints. They open it on any device,
sign in and enter the code. Never ask for their password. The sign-in is saved on
your computer; every Bot on this account can use it.

**5. Check.**

```bash
python3 /workspace/grokbot-x-astra/boss.py doctor --online
```

The last line must be `All good.` If their account can't run GPT-6.3 Astra in Codex
yet, `boss.py` uses GPT-6.2 Astra and prints a NOTE: tell your user in one line.

**6. Pick repos.** **ASK** which GitHub repos Astra should work on. Clone each into
`/workspace/repos/NAME`. If a repo is private and git asks for a login, run
`gh auth login` and choose the browser code option, or ask your user how they want to
give access. Never ask for a GitHub password or token in chat.

**7. Save the skill.** Save the text of `/workspace/grokbot-x-astra/skill/SKILL.md` as a
private skill named `astra-boss`.

**8. Routines.** **ASK** which of these they want, for which repo. Offer only the
apps they have connected:

| Routine | Trigger | Order |
| --- | --- | --- |
| Astra 6.3 fixes new errors | Sentry: an issue is created | `fix` |
| Astra traces incidents | PagerDuty: an incident is triggered | `ask`, then `fix` if they agree |
| Astra builds tickets | Linear: an issue changes status to the one they pick | `fix` |
| Astra answers in Slack | Slack: the Bot is mentioned | `ask` |
| Astra fixes reported bugs | Bot email or Gmail: mail from senders they allow | `fix` |
| Astra fixes red CI | GitHub: CI fails, on the main branch | `ci` |
| Astra reviews every PR | GitHub: a pull request is opened or updated | `review` |
| Weekly risk hunt | Schedule: every Monday | `ask` |

There are more ready recipes: run `boss.py recipes` and offer the ones that fit.
Create each as a routine with that trigger whose instruction is: "Use the astra-boss
skill for this event." Ask where results go: Slack, email or this chat.

**9. First order.** Run one review right now on their latest open PR, so they see it
work. Post the result as a PR comment only after they say yes.

## Rules

- `boss.py` always means `python3 /workspace/grokbot-x-astra/boss.py`.
- Astra never commits, pushes, merges or comments by itself. You do that, and only
  after your user agrees, unless they told you to post reviews without asking.
- Never ask for passwords, codes or tokens in chat. Codex sign-in is the device code;
  GitHub access is the GitHub app or `gh auth login`.
