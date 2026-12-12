#!/usr/bin/env python3
"""grokbot-x-astra: GrokBot gives the orders, GPT-6.3 Astra does the work.

GrokBot watches GitHub. When something happens it calls this file, which hands the
job to Codex running GPT-6.3 Astra on your ChatGPT plan, and prints where the result is.

    python3 boss.py doctor [--online]          is Codex installed and signed in?
    python3 boss.py review REPO [--base main]  Astra reviews the changes
    python3 boss.py fix REPO "TASK"            Astra makes the change, tests it
    python3 boss.py ci REPO LOGFILE            Astra fixes a failing check
    python3 boss.py ask REPO "QUESTION"        Astra answers about the code, changes nothing
    python3 boss.py recipes                    list the ready-made recipes
    python3 boss.py run RECIPE REPO [EVENT]    run a recipe; EVENT is a file or - for stdin

Standard library only. Results go to REPO/.astra/ (ignored by git).
"""
import argparse
import datetime
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.environ.get("ASTRA_MODEL", "gpt-6.3-astra")
FALLBACK = "gpt-6.2-astra"  # used when the ChatGPT account can't run 6.3 in Codex yet
TIMEOUT = int(os.environ.get("ASTRA_TIMEOUT", "3600"))
CODEX = os.environ.get("ASTRA_CODEX", "codex")
MAX_LOG = 60_000


class BossError(Exception):
    pass


def codex_path():
    p = shutil.which(CODEX) or (CODEX if os.path.isfile(CODEX) else None)
    if not p:
        for c in (os.path.expanduser("~/.local/bin/codex"), "/usr/local/bin/codex"):
            if os.path.isfile(c):
                return c
        raise BossError("Codex isn't installed. Run: curl -fsSL https://chatgpt.com/codex/install.sh | sh")
    return p


def order(name, **fields):
    with open(os.path.join(HERE, "orders", name + ".md")) as f:
        text = f.read()
    for k, v in fields.items():
        text = text.replace("{{%s}}" % k, v)
    return text


def repo_dir(path):
    path = os.path.abspath(os.path.expanduser(path))
    if not os.path.isdir(os.path.join(path, ".git")):
        raise BossError("Not a git repository: %s" % path)
    return path


def out_file(repo, kind):
    d = os.path.join(repo, ".astra")
    os.makedirs(d, exist_ok=True)
    ign = os.path.join(d, ".gitignore")
    if not os.path.exists(ign):
        with open(ign, "w") as f:
            f.write("*\n")
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    return os.path.join(d, "%s-%s.md" % (kind, stamp))


def run_codex(args, stdin=None, cwd=None):
    try:
        return _run_codex(args, stdin, cwd)
    except BossError as e:
        if ("-m" in args and args[args.index("-m") + 1] == MODEL != FALLBACK
                and "ASTRA_MODEL" not in os.environ and "not supported" in str(e)):
            print("NOTE %s isn't available on this account yet, using %s" % (MODEL, FALLBACK),
                  file=sys.stderr)
            args = list(args)
            args[args.index("-m") + 1] = FALLBACK
            return _run_codex(args, stdin, cwd)
        raise


def _run_codex(args, stdin=None, cwd=None):
    cmd = [codex_path()] + args
    try:
        # Codex appends piped stdin to the prompt, so never let it inherit ours.
        p = subprocess.run(cmd, input=stdin, stdin=None if stdin is not None else subprocess.DEVNULL,
                           text=True, capture_output=True, timeout=TIMEOUT, cwd=cwd)
    except subprocess.TimeoutExpired:
        raise BossError("Astra ran longer than %d minutes and was stopped." % (TIMEOUT // 60)) from None
    if p.returncode != 0:
        tail = (p.stderr or p.stdout or "").strip().splitlines()[-6:]
        hint = ""
        joined = " ".join(tail).lower()
        if "login" in joined or "auth" in joined or "401" in joined:
            hint = " Sign in again: codex login --device-auth"
        elif "model" in joined and ("not" in joined or "unknown" in joined):
            hint = " This account can't use that model in Codex. Try ASTRA_MODEL=%s." % FALLBACK
        raise BossError("Codex stopped (exit %d): %s%s" % (p.returncode, " | ".join(tail)[-500:], hint))
    return p


def git(repo, *args):
    p = subprocess.run(["git", "-C", repo] + list(args), text=True, capture_output=True)
    return p.stdout.strip()


def base_args(out):
    return ["-m", MODEL, "--ephemeral", "-o", out]


def finish(kind, out, repo):
    text = ""
    if os.path.isfile(out):
        with open(out) as f:
            text = f.read().strip()
    if not text:
        raise BossError("Astra finished without a final message.")
    print("RESULT %s" % out)
    if kind in ("fix", "ci"):
        stat = git(repo, "diff", "--stat")
        new = git(repo, "ls-files", "--others", "--exclude-standard")
        print("CHANGED\n" + (stat or "(no tracked file changed)"))
        if new:
            print("NEW FILES\n" + new)
    return 0


def cmd_review(a):
    repo = repo_dir(a.repo)
    out = out_file(repo, "review")
    # Codex's own reviewer, on Astra. No custom prompt: it already knows how to review.
    args = ["exec", "review"] + base_args(out)
    if a.commit:
        args += ["--commit", a.commit]
    elif a.uncommitted:
        args += ["--uncommitted"]
    else:
        args += ["--base", a.base]
    run_codex(args, cwd=repo)
    return finish("review", out, repo)


def cmd_fix(a):
    repo = repo_dir(a.repo)
    if git(repo, "status", "--porcelain", "--untracked-files=no"):
        raise BossError("The repo has uncommitted changes. Commit or stash them first, "
                        "so Astra's work stays separate.")
    out = out_file(repo, "fix")
    run_codex(["exec"] + base_args(out) + ["-C", repo, "--sandbox", "workspace-write",
                                           order("fix", task=a.task)], cwd=repo)
    return finish("fix", out, repo)


def cmd_ci(a):
    repo = repo_dir(a.repo)
    with open(a.log, errors="replace") as f:
        log = f.read()
    if len(log) > MAX_LOG:
        log = "[...first part cut...]\n" + log[-MAX_LOG:]
    out = out_file(repo, "ci")
    run_codex(["exec"] + base_args(out) + ["-C", repo, "--sandbox", "workspace-write",
                                           order("ci")], stdin=log, cwd=repo)
    return finish("ci", out, repo)


def cmd_ask(a):
    repo = repo_dir(a.repo)
    out = out_file(repo, "ask")
    run_codex(["exec"] + base_args(out) + ["-C", repo, "--sandbox", "read-only",
                                           order("ask", question=a.question)], cwd=repo)
    return finish("ask", out, repo)


def load_recipe(name):
    path = os.path.join(HERE, "recipes", os.path.basename(name) + ".md")
    if not os.path.isfile(path):
        raise BossError("No recipe %r. See: boss.py recipes" % name)
    with open(path) as f:
        text = f.read()
    meta, body = {}, text
    if text.startswith("---"):
        head, body = text[3:].split("\n---", 1)
        for line in head.strip().splitlines():
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip()
    if meta.get("mode") not in ("read", "write"):
        raise BossError("Recipe %r needs mode: read or write" % name)
    return meta, body.strip() + "\n"


def cmd_recipes(a):
    for f in sorted(os.listdir(os.path.join(HERE, "recipes"))):
        if f.endswith(".md"):
            meta, _ = load_recipe(f[:-3])
            print("%-16s %-5s %s\n%16s       when: %s" % (f[:-3], meta["mode"], meta.get("title", ""),
                                                        "", meta.get("trigger", "")))
    return 0


def cmd_run(a):
    meta, body = load_recipe(a.recipe)
    repo = repo_dir(a.repo)
    event = ""
    if a.event == "-":
        event = sys.stdin.read()
    elif a.event:
        with open(a.event, errors="replace") as f:
            event = f.read()
    if len(event) > MAX_LOG:
        event = "[...first part cut...]\n" + event[-MAX_LOG:]
    write = meta["mode"] == "write"
    if write and git(repo, "status", "--porcelain", "--untracked-files=no"):
        raise BossError("The repo has uncommitted changes. Commit or stash them first, "
                        "so Astra's work stays separate.")
    prompt = "You work for GrokBot. Recipe: %s.\n\n%s" % (meta.get("title", a.recipe), body)
    if write:
        prompt += "\nNever commit, push, or touch git history. GrokBot does that after the user agrees.\n"
    else:
        prompt += "\nRead only. Don't change any file.\n"
    out = out_file(repo, a.recipe)
    run_codex(["exec"] + base_args(out) + ["-C", repo, "--sandbox",
                                           "workspace-write" if write else "read-only", prompt],
              stdin=event or "(no event)", cwd=repo)
    print("DELIVER %s" % meta.get("deliver", "this chat"))
    return finish("fix" if write else "ask", out, repo)


def cmd_doctor(a):
    ok = True
    print("Python %d.%d %s" % (sys.version_info[0], sys.version_info[1],
                               "ok" if sys.version_info >= (3, 9) else "too old, need 3.9+"))
    ok &= sys.version_info >= (3, 9)
    try:
        path = codex_path()
        v = subprocess.run([path, "--version"], text=True, capture_output=True,
                           stdin=subprocess.DEVNULL).stdout.strip()
        print("Codex %s" % (v or path))
        s = subprocess.run([path, "login", "status"], text=True, capture_output=True,
                           stdin=subprocess.DEVNULL)
        signed = s.returncode == 0 and "not logged in" not in (s.stdout + s.stderr).lower()
        print("Signed in %s" % ("yes" if signed else "no: run codex login --device-auth"))
        ok &= signed
        if signed and a.online:
            tmp = os.path.join(HERE, ".doctor-reply.txt")
            run_codex(["exec", "-m", MODEL, "--ephemeral", "--skip-git-repo-check",
                       "--sandbox", "read-only", "-o", tmp, "Reply with the single word OK."])
            reply = ""
            if os.path.exists(tmp):
                with open(tmp) as f:
                    reply = f.read().strip()
                os.remove(tmp)
            print("Astra %s answered: %s" % (MODEL, reply[:40] or "(nothing)"))
            ok &= bool(reply)
    except BossError as e:
        print(str(e))
        ok = False
    print("All good." if ok else "Fix the lines above.")
    return 0 if ok else 1


def main(argv=None):
    p = argparse.ArgumentParser(prog="boss.py", description="GrokBot gives orders, Astra 6.3 works")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("doctor")
    d.add_argument("--online", action="store_true", help="also send Astra one tiny message")
    r = sub.add_parser("review")
    r.add_argument("repo")
    g = r.add_mutually_exclusive_group()
    g.add_argument("--base", default="main")
    g.add_argument("--commit")
    g.add_argument("--uncommitted", action="store_true")
    f = sub.add_parser("fix")
    f.add_argument("repo")
    f.add_argument("task")
    c = sub.add_parser("ci")
    c.add_argument("repo")
    c.add_argument("log")
    k = sub.add_parser("ask")
    k.add_argument("repo")
    k.add_argument("question")
    sub.add_parser("recipes")
    n = sub.add_parser("run")
    n.add_argument("recipe")
    n.add_argument("repo")
    n.add_argument("event", nargs="?", help="file with the event text, or - for stdin")
    a = p.parse_args(argv)
    try:
        return {"doctor": cmd_doctor, "review": cmd_review, "fix": cmd_fix, "ci": cmd_ci,
                "ask": cmd_ask, "recipes": cmd_recipes, "run": cmd_run}[a.cmd](a)
    except (BossError, OSError) as err:
        print("ERROR %s" % err, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
