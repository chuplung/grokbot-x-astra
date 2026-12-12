#!/usr/bin/env python3
"""listen.py: grokbot-x-astra without GrokBot.

A small webhook server. Sentry, GitHub, Linear, PagerDuty or anything that can send
an HTTP request calls it; it checks the signature, picks a recipe, runs it with
GPT-6.3 Astra through boss.py, one job per repo at a time, and posts the result
to Slack.

    python3 listen.py init                 write listen.json next to this file
    python3 listen.py serve [--port 8787]  start listening (127.0.0.1 by default)
    python3 listen.py route SOURCE FILE    show which recipe an event would run
    python3 listen.py jobs                 show the last jobs

Put it behind your own tunnel or reverse proxy (Cloudflare Tunnel, Tailscale Funnel,
ngrok, nginx). Standard library only.
"""
import argparse
import datetime
import hashlib
import hmac
import json
import os
import queue
import re
import subprocess
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.environ.get("ASTRA_LISTEN_CONFIG", os.path.join(HERE, "listen.json"))
MAX_BODY = 2_000_000

DEFAULT_CONFIG = {
    "repos": {"app": "~/code/app"},
    "default_repo": "app",
    "base_branch": "main",
    "routes": {
        "github.pull_request": "review",
        "github.workflow_run": "ci-fix",
        "github.issues": "linear-build",
        "sentry.issue": "sentry-fix",
        "linear.Issue": "linear-build",
        "pagerduty.incident.triggered": "incident-trace",
    },
    "linear_ready_states": ["Ready", "Todo"],
    "secrets": {
        "github": "GITHUB_WEBHOOK_SECRET",
        "sentry": "SENTRY_CLIENT_SECRET",
        "linear": "LINEAR_WEBHOOK_SECRET",
        "pagerduty": "PAGERDUTY_WEBHOOK_SECRET",
        "hook": "ASTRA_HOOK_TOKEN",
    },
    "slack_webhook_env": "SLACK_WEBHOOK_URL",
    "write_branches": True,
}


class Skip(Exception):
    """The event is valid but nothing should run."""


def load_config(path=None):
    path = path or CONFIG
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if os.path.isfile(path):
        with open(path) as f:
            user = json.load(f)
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    return cfg


def secret(cfg, source):
    name = cfg["secrets"].get(source, "")
    return os.environ.get(name, "") if name else ""


# ---------------------------------------------------------------- signatures

def _hex_hmac(key, body):
    return hmac.new(key.encode(), body, hashlib.sha256).hexdigest()


def verify(source, headers, body, key):
    """True if the request really comes from `source`. No key means refuse."""
    if not key:
        return False
    h = {k.lower(): v for k, v in headers.items()}
    if source == "github":
        got = h.get("x-hub-signature-256", "")
        return hmac.compare_digest(got, "sha256=" + _hex_hmac(key, body))
    if source == "sentry":
        return hmac.compare_digest(h.get("sentry-hook-signature", ""), _hex_hmac(key, body))
    if source == "linear":
        return hmac.compare_digest(h.get("linear-signature", ""), _hex_hmac(key, body))
    if source == "pagerduty":
        want = "v1=" + _hex_hmac(key, body)
        sigs = [s.strip() for s in h.get("x-pagerduty-signature", "").split(",")]
        return any(hmac.compare_digest(s, want) for s in sigs)
    if source == "hook":
        auth = h.get("authorization", "")
        return hmac.compare_digest(auth, "Bearer " + key)
    return False


# ---------------------------------------------------------------- routing

def slug(text, n=40):
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return (s[:n].rstrip("-")) or "task"


def route(cfg, source, headers, payload, query=None):
    """Turn one webhook into a job: recipe, repo, event text, git setup."""
    h = {k.lower(): v for k, v in headers.items()}
    query = query or {}
    repo_name = query.get("repo") or cfg["default_repo"]
    job = {"source": source, "repo": repo_name, "checkout": None, "base": cfg["base_branch"]}

    if source == "github":
        kind = h.get("x-github-event", "")
        if kind == "ping":
            raise Skip("ping")
        recipe = cfg["routes"].get("github." + kind)
        if not recipe:
            raise Skip("no route for github.%s" % kind)
        full = (payload.get("repository") or {}).get("name")
        if full and full in cfg["repos"]:
            job["repo"] = full
        if kind == "pull_request":
            pr = payload.get("pull_request") or {}
            if payload.get("action") not in ("opened", "synchronize", "reopened", "ready_for_review"):
                raise Skip("pull_request %s" % payload.get("action"))
            if pr.get("draft"):
                raise Skip("draft PR")
            job.update(recipe=recipe, base=(pr.get("base") or {}).get("ref", job["base"]),
                       checkout=("pr", pr.get("number")),
                       title="PR #%s %s" % (pr.get("number"), pr.get("title", "")),
                       link=pr.get("html_url", ""),
                       event="Pull request #%s: %s\n%s\n%s" % (
                           pr.get("number"), pr.get("title", ""), pr.get("html_url", ""),
                           pr.get("body") or ""))
        elif kind == "workflow_run":
            run = payload.get("workflow_run") or {}
            if payload.get("action") != "completed" or run.get("conclusion") != "failure":
                raise Skip("workflow_run not a failure")
            if run.get("head_branch") != job["base"]:
                raise Skip("failure on %s, not %s" % (run.get("head_branch"), job["base"]))
            job.update(recipe=recipe, title="CI failed: %s" % run.get("name", ""),
                       link=run.get("html_url", ""),
                       event="Workflow %r failed on %s at %s.\n%s\nRun the same checks "
                             "locally to find the error." % (run.get("name"), run.get("head_branch"),
                                                             run.get("head_sha", "")[:12],
                                                             run.get("html_url", "")))
        elif kind == "issues":
            issue = payload.get("issue") or {}
            if payload.get("action") != "assigned":
                raise Skip("issues %s" % payload.get("action"))
            job.update(recipe=recipe, title="Issue #%s %s" % (issue.get("number"), issue.get("title", "")),
                       link=issue.get("html_url", ""),
                       event="Issue #%s: %s\n%s\n\n%s" % (issue.get("number"), issue.get("title", ""),
                                                          issue.get("html_url", ""), issue.get("body") or ""))
        else:
            job.update(recipe=recipe, title="GitHub %s" % kind, link="",
                       event=json.dumps(payload)[:20000])

    elif source == "sentry":
        resource = h.get("sentry-hook-resource", "")
        recipe = cfg["routes"].get("sentry." + resource)
        if not recipe:
            raise Skip("no route for sentry.%s" % resource)
        if resource == "issue" and payload.get("action") != "created":
            raise Skip("sentry issue %s" % payload.get("action"))
        data = payload.get("data") or {}
        issue = data.get("issue") or data.get("event") or {}
        title = issue.get("title", "Sentry error")
        job.update(recipe=recipe, title=title, link=issue.get("web_url") or issue.get("permalink", ""),
                   event="Sentry: %s\nwhere: %s\nlevel: %s\n%s\n\n%s" % (
                       title, issue.get("culprit", ""), issue.get("level", ""),
                       issue.get("web_url") or issue.get("permalink", ""),
                       json.dumps(issue.get("metadata") or {}, indent=1)[:8000]))

    elif source == "linear":
        recipe = cfg["routes"].get("linear." + str(payload.get("type", "")))
        if not recipe:
            raise Skip("no route for linear.%s" % payload.get("type"))
        data = payload.get("data") or {}
        state = (data.get("state") or {}).get("name", "")
        if state not in cfg["linear_ready_states"]:
            raise Skip("linear state %r" % state)
        title = "%s %s" % (data.get("identifier", ""), data.get("title", ""))
        job.update(recipe=recipe, title=title.strip(), link=payload.get("url") or data.get("url", ""),
                   event="Linear %s\n%s\n\n%s" % (title, payload.get("url") or data.get("url", ""),
                                                  data.get("description") or ""))

    elif source == "pagerduty":
        ev = payload.get("event") or {}
        recipe = cfg["routes"].get("pagerduty." + str(ev.get("event_type", "")))
        if not recipe:
            raise Skip("no route for pagerduty.%s" % ev.get("event_type"))
        data = ev.get("data") or {}
        job.update(recipe=recipe, title=data.get("title", "Incident"), link=data.get("html_url", ""),
                   event="PagerDuty incident: %s\nservice: %s\nurgency: %s\n%s" % (
                       data.get("title", ""), (data.get("service") or {}).get("summary", ""),
                       data.get("urgency", ""), data.get("html_url", "")))

    elif source == "hook":
        recipe = query.get("recipe") or payload.get("recipe")
        if not recipe:
            raise Skip("hook needs ?recipe=")
        text = payload.get("text") or payload.get("event") or json.dumps(payload)
        job.update(recipe=recipe, title=payload.get("title") or recipe, link=payload.get("link", ""),
                   event=str(text)[:60000])
    else:
        raise Skip("unknown source %s" % source)

    if job["repo"] not in cfg["repos"]:
        raise Skip("repo %r is not in listen.json" % job["repo"])
    if job["recipe"] != "review" and not os.path.isfile(
            os.path.join(HERE, "recipes", os.path.basename(job["recipe"]) + ".md")):
        raise Skip("no recipe %r" % job["recipe"])
    return job


# ---------------------------------------------------------------- running

def recipe_mode(name):
    if name == "review":  # built in: Codex's own reviewer, read-only
        return "read"
    with open(os.path.join(HERE, "recipes", name + ".md")) as f:
        m = re.search(r"^mode:\s*(\w+)", f.read(), re.M)
    return m.group(1) if m else "read"


def git(repo, *args):
    p = subprocess.run(["git", "-C", repo] + list(args), text=True, capture_output=True,
                       stdin=subprocess.DEVNULL)
    if p.returncode != 0:
        raise RuntimeError("git %s: %s" % (" ".join(args), (p.stderr or p.stdout).strip()[-300:]))
    return p.stdout.strip()


def prepare(cfg, job, repo):
    """Put the repo on the right branch. Returns the branch Astra works on."""
    if git(repo, "status", "--porcelain", "--untracked-files=no"):
        raise RuntimeError("repo has uncommitted changes")
    try:
        git(repo, "fetch", "--quiet", "origin")
    except RuntimeError:
        pass  # offline or no remote: work on what is here
    if job.get("checkout") and job["checkout"][0] == "pr":
        n = job["checkout"][1]
        branch = "astra/pr-%s" % n
        git(repo, "fetch", "--quiet", "origin", "+pull/%s/head:%s" % (n, branch))
        git(repo, "checkout", "--quiet", branch)
        return branch
    base = job["base"]
    try:
        git(repo, "checkout", "--quiet", base)
        git(repo, "merge", "--quiet", "--ff-only", "origin/" + base)
    except RuntimeError:
        pass
    if recipe_mode(job["recipe"]) == "write" and cfg.get("write_branches", True):
        branch = "astra/%s-%s-%s" % (job["recipe"], slug(job.get("title")),
                                     datetime.datetime.now().strftime("%m%d%H%M%S"))
        git(repo, "checkout", "--quiet", "-b", branch)
        return branch
    return base


def run_job(cfg, job, python=sys.executable):
    repo = os.path.abspath(os.path.expanduser(cfg["repos"][job["repo"]]))
    branch = prepare(cfg, job, repo)
    if job["recipe"] == "review":
        cmd = [python, os.path.join(HERE, "boss.py"), "review", repo, "--base", job["base"]]
        stdin = None
    else:
        cmd = [python, os.path.join(HERE, "boss.py"), "run", job["recipe"], repo, "-"]
        stdin = job.get("event", "")
    p = subprocess.run(cmd, input=stdin, stdin=None if stdin is not None else subprocess.DEVNULL,
                       text=True, capture_output=True)
    result_path = ""
    for line in p.stdout.splitlines():
        if line.startswith("RESULT "):
            result_path = line[7:].strip()
    text = ""
    if result_path and os.path.isfile(result_path):
        with open(result_path) as f:
            text = f.read().strip()
    changed = ""
    if "CHANGED" in p.stdout:
        changed = p.stdout.split("CHANGED", 1)[1].strip()
    return {
        "ok": p.returncode == 0,
        "branch": branch,
        "result": result_path,
        "text": text or (p.stderr.strip()[-800:] if p.returncode else ""),
        "changed": changed,
    }


def slack_message(job, res):
    head = "%s *%s* on `%s`: %s" % ("✅" if res["ok"] else "⚠️", job["recipe"], job["repo"],
                                     job.get("title", ""))
    parts = [head]
    if job.get("link"):
        parts.append(job["link"])
    if res["ok"] and recipe_mode(job["recipe"]) == "write":
        parts.append("Branch `%s` is ready for your review. Nothing was committed or pushed." % res["branch"])
    body = res["text"]
    if len(body) > 2800:
        body = body[:2800] + "\n[...] full report: " + res["result"]
    parts.append("```\n%s\n```" % body if body else "(no report)")
    if res.get("changed"):
        parts.append("Changed:\n```\n%s\n```" % res["changed"][:800])
    return "\n".join(parts)


def post_slack(cfg, text):
    url = os.environ.get(cfg.get("slack_webhook_env", ""), "")
    if not url:
        return False
    req = urllib.request.Request(url, data=json.dumps({"text": text}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return 200 <= r.status < 300


class Worker:
    """One queue. Jobs run one after another, so two never touch a repo at once."""

    def __init__(self, cfg, log_path):
        self.cfg = cfg
        self.q = queue.Queue()
        self.log_path = log_path
        self.lock = threading.Lock()
        self.t = threading.Thread(target=self.loop, daemon=True)
        self.t.start()

    def add(self, job):
        job["queued"] = datetime.datetime.now().isoformat(timespec="seconds")
        self.q.put(job)
        return self.q.qsize()

    def loop(self):
        while True:
            job = self.q.get()
            if job is None:
                return
            try:
                res = run_job(self.cfg, job)
            except Exception as e:  # keep serving
                res = {"ok": False, "branch": "", "result": "", "text": str(e), "changed": ""}
            try:
                posted = post_slack(self.cfg, slack_message(job, res))
            except Exception as e:
                posted = False
                res["text"] += "\n(slack: %s)" % e
            self.record(job, res, posted)
            self.q.task_done()

    def record(self, job, res, posted):
        line = {k: job.get(k) for k in ("queued", "source", "recipe", "repo", "title", "link")}
        line.update(ok=res["ok"], branch=res["branch"], result=res["result"], slack=posted,
                    done=datetime.datetime.now().isoformat(timespec="seconds"))
        with self.lock, open(self.log_path, "a") as f:
            f.write(json.dumps(line) + "\n")

    def stop(self):
        self.q.put(None)
        self.t.join(timeout=5)


def make_handler(cfg, worker):
    class H(BaseHTTPRequestHandler):
        server_version = "grokbot-x-astra"

        def log_message(self, fmt, *args):
            sys.stderr.write("%s %s\n" % (datetime.datetime.now().strftime("%H:%M:%S"), fmt % args))

        def reply(self, code, obj):
            data = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/health":
                return self.reply(200, {"ok": True, "queued": worker.q.qsize()})
            self.reply(404, {"error": "not found"})

        def do_POST(self):
            path, _, qs = self.path.partition("?")
            parts = path.strip("/").split("/")
            if len(parts) != 2 or parts[0] != "hook":
                return self.reply(404, {"error": "POST /hook/github|sentry|linear|pagerduty|hook"})
            source = parts[1]
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                return self.reply(413, {"error": "too large"})
            body = self.rfile.read(n)
            if not verify(source, dict(self.headers), body, secret(cfg, source)):
                return self.reply(401, {"error": "bad or missing signature"})
            try:
                payload = json.loads(body or b"{}")
            except ValueError:
                return self.reply(400, {"error": "body is not JSON"})
            query = dict(p.split("=", 1) for p in qs.split("&") if "=" in p)
            try:
                job = route(cfg, source, dict(self.headers), payload, query)
            except Skip as s:
                return self.reply(202, {"skipped": str(s)})
            pos = worker.add(job)
            self.reply(202, {"queued": job["recipe"], "repo": job["repo"], "position": pos})
    return H


# ---------------------------------------------------------------- CLI

def cmd_init(a):
    if os.path.exists(CONFIG) and not a.force:
        print("%s already exists (use --force to overwrite)" % CONFIG)
        return 1
    with open(CONFIG, "w") as f:
        json.dump(DEFAULT_CONFIG, f, indent=2)
        f.write("\n")
    print("Wrote %s. Set your repos, then the secrets as environment variables:" % CONFIG)
    for src, env in DEFAULT_CONFIG["secrets"].items():
        print("  %-10s %s" % (src, env))
    print("  slack      %s (optional)" % DEFAULT_CONFIG["slack_webhook_env"])
    return 0


def cmd_route(a):
    cfg = load_config()
    with open(a.file) as f:
        payload = json.load(f)
    headers = dict(h.split(":", 1) for h in a.header)
    headers = {k.strip(): v.strip() for k, v in headers.items()}
    query = dict(q.split("=", 1) for q in a.query)
    try:
        job = route(cfg, a.source, headers, payload, query)
    except Skip as s:
        print("SKIP %s" % s)
        return 0
    print("RECIPE %s (%s)\nREPO   %s\nTITLE  %s" % (job["recipe"], recipe_mode(job["recipe"]),
                                                    job["repo"], job.get("title", "")))
    print("EVENT\n" + job.get("event", "")[:1200])
    return 0


def cmd_jobs(a):
    path = os.path.join(HERE, ".astra-jobs.jsonl")
    if not os.path.isfile(path):
        print("No jobs yet.")
        return 0
    with open(path) as f:
        lines = f.readlines()[-a.n:]
    for line in lines:
        j = json.loads(line)
        print("%s %s %-16s %-10s %s" % (j["done"], "ok " if j["ok"] else "ERR", j["recipe"],
                                         j["repo"], j.get("title", "")[:60]))
    return 0


def cmd_serve(a):
    cfg = load_config()
    missing = [s for s in cfg["secrets"] if not secret(cfg, s)]
    worker = Worker(cfg, os.path.join(HERE, ".astra-jobs.jsonl"))
    srv = ThreadingHTTPServer((a.host, a.port), make_handler(cfg, worker))
    print("Listening on http://%s:%d/hook/<source>" % (a.host, a.port))
    print("Repos: %s" % ", ".join("%s=%s" % kv for kv in cfg["repos"].items()))
    if missing:
        print("No secret set for: %s (those sources are refused)" % ", ".join(missing))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        worker.stop()
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="listen.py", description="Webhooks in, GPT-6.3 Astra fixes out")
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("--force", action="store_true")
    s = sub.add_parser("serve")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8787)
    r = sub.add_parser("route")
    r.add_argument("source", choices=["github", "sentry", "linear", "pagerduty", "hook"])
    r.add_argument("file")
    r.add_argument("--header", action="append", default=[], help="Name: value")
    r.add_argument("--query", action="append", default=[], help="key=value")
    j = sub.add_parser("jobs")
    j.add_argument("-n", type=int, default=20)
    a = p.parse_args(argv)
    return {"init": cmd_init, "serve": cmd_serve, "route": cmd_route, "jobs": cmd_jobs}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
