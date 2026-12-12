"""Offline tests for listen.py: signatures, routing, and a full webhook round trip."""
import hashlib
import hmac
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import listen  # noqa: E402
from test_boss import FAKE  # noqa: E402


def sig(key, body):
    return hmac.new(key.encode(), body, hashlib.sha256).hexdigest()


CFG = json.loads(json.dumps(listen.DEFAULT_CONFIG))
CFG["repos"] = {"shop": "/tmp/shop"}
CFG["default_repo"] = "shop"

PR = {"action": "opened", "repository": {"name": "shop"},
      "pull_request": {"number": 42, "title": "Add coupons", "draft": False, "body": "adds coupons",
                       "html_url": "https://github.com/o/shop/pull/42", "base": {"ref": "main"}}}


class SignatureTest(unittest.TestCase):
    body = b'{"x": 1}'

    def test_github(self):
        h = {"X-Hub-Signature-256": "sha256=" + sig("k", self.body)}
        self.assertTrue(listen.verify("github", h, self.body, "k"))
        self.assertFalse(listen.verify("github", h, self.body + b" ", "k"))
        self.assertFalse(listen.verify("github", h, self.body, "other"))

    def test_sentry_and_linear(self):
        self.assertTrue(listen.verify("sentry", {"Sentry-Hook-Signature": sig("s", self.body)}, self.body, "s"))
        self.assertTrue(listen.verify("linear", {"Linear-Signature": sig("l", self.body)}, self.body, "l"))
        self.assertFalse(listen.verify("linear", {"Linear-Signature": "nope"}, self.body, "l"))

    def test_pagerduty_accepts_any_of_several(self):
        h = {"X-PagerDuty-Signature": "v1=old, v1=" + sig("p", self.body)}
        self.assertTrue(listen.verify("pagerduty", h, self.body, "p"))
        self.assertFalse(listen.verify("pagerduty", {"X-PagerDuty-Signature": "v1=old"}, self.body, "p"))

    def test_hook_token(self):
        self.assertTrue(listen.verify("hook", {"Authorization": "Bearer t"}, self.body, "t"))
        self.assertFalse(listen.verify("hook", {"Authorization": "Bearer x"}, self.body, "t"))

    def test_no_secret_means_refuse(self):
        h = {"X-Hub-Signature-256": "sha256=" + sig("", self.body)}
        self.assertFalse(listen.verify("github", h, self.body, ""))
        self.assertFalse(listen.verify("unknown", {}, self.body, "k"))


class RouteTest(unittest.TestCase):
    def r(self, source, headers, payload, query=None):
        return listen.route(CFG, source, headers, payload, query)

    def test_pr_opened_goes_to_review(self):
        job = self.r("github", {"X-GitHub-Event": "pull_request"}, PR)
        self.assertEqual(job["recipe"], "review")
        self.assertEqual(job["checkout"], ("pr", 42))
        self.assertEqual(job["base"], "main")
        self.assertIn("Add coupons", job["event"])

    def test_pr_closed_and_draft_skip(self):
        with self.assertRaises(listen.Skip):
            self.r("github", {"X-GitHub-Event": "pull_request"}, dict(PR, action="closed"))
        draft = json.loads(json.dumps(PR))
        draft["pull_request"]["draft"] = True
        with self.assertRaises(listen.Skip):
            self.r("github", {"X-GitHub-Event": "pull_request"}, draft)

    def test_ci_failure_on_main_only(self):
        run = {"action": "completed", "workflow_run": {"conclusion": "failure", "head_branch": "main",
                                                       "name": "tests", "head_sha": "abc123def4567",
                                                       "html_url": "https://github.com/o/shop/actions/runs/1"}}
        job = self.r("github", {"X-GitHub-Event": "workflow_run"}, run)
        self.assertEqual(job["recipe"], "ci-fix")
        self.assertIn("abc123def456", job["event"])
        run["workflow_run"]["head_branch"] = "feature"
        with self.assertRaises(listen.Skip):
            self.r("github", {"X-GitHub-Event": "workflow_run"}, run)
        run["workflow_run"].update(head_branch="main", conclusion="success")
        with self.assertRaises(listen.Skip):
            self.r("github", {"X-GitHub-Event": "workflow_run"}, run)

    def test_github_ping_skips(self):
        with self.assertRaises(listen.Skip):
            self.r("github", {"X-GitHub-Event": "ping"}, {})

    def test_sentry_new_issue(self):
        p = {"action": "created", "data": {"issue": {"title": "TypeError: cart is None",
                                                     "culprit": "checkout.py in total", "level": "error",
                                                     "web_url": "https://sentry.io/i/1"}}}
        job = self.r("sentry", {"Sentry-Hook-Resource": "issue"}, p)
        self.assertEqual(job["recipe"], "sentry-fix")
        self.assertIn("checkout.py in total", job["event"])
        with self.assertRaises(listen.Skip):
            self.r("sentry", {"Sentry-Hook-Resource": "issue"}, dict(p, action="resolved"))

    def test_linear_only_ready_states(self):
        p = {"type": "Issue", "action": "update", "url": "https://linear.app/x/ENG-412",
             "data": {"identifier": "ENG-412", "title": "CSV export", "description": "Export orders",
                      "state": {"name": "Ready"}}}
        job = self.r("linear", {}, p)
        self.assertEqual(job["recipe"], "linear-build")
        self.assertEqual(job["title"], "ENG-412 CSV export")
        p["data"]["state"]["name"] = "Backlog"
        with self.assertRaises(listen.Skip):
            self.r("linear", {}, p)

    def test_pagerduty_trigger(self):
        p = {"event": {"event_type": "incident.triggered",
                       "data": {"title": "checkout p95 > 2s", "urgency": "high",
                                "service": {"summary": "api"}, "html_url": "https://pd/i/1"}}}
        job = self.r("pagerduty", {}, p)
        self.assertEqual(job["recipe"], "incident-trace")
        self.assertIn("checkout p95", job["event"])

    def test_generic_hook_and_unknowns(self):
        job = self.r("hook", {}, {"text": "users can't log in"}, {"recipe": "slack-answer"})
        self.assertEqual(job["recipe"], "slack-answer")
        with self.assertRaises(listen.Skip):
            self.r("hook", {}, {"text": "x"}, {"recipe": "no-such-recipe"})
        with self.assertRaises(listen.Skip):
            self.r("hook", {}, {"text": "x"}, {"recipe": "slack-answer", "repo": "other"})
        with self.assertRaises(listen.Skip):
            self.r("hook", {}, {"text": "x"}, {"recipe": "../GROKBOT"})

    def test_slug(self):
        self.assertEqual(listen.slug("TypeError: cart is None!"), "typeerror-cart-is-none")
        self.assertEqual(listen.slug(""), "task")


class FakeSlack(BaseHTTPRequestHandler):
    got = []

    def do_POST(self):
        FakeSlack.got.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *a):
        pass


class RoundTripTest(unittest.TestCase):
    """A signed GitHub webhook comes in, Astra (fake codex) reviews, Slack gets the result."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        fake = os.path.join(self.tmp, "codex")
        with open(fake, "w") as f:
            f.write(FAKE.replace("#!/usr/bin/env python3", "#!" + sys.executable, 1))
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
        self.env = {k: os.environ.get(k) for k in ("ASTRA_CODEX", "FAKE_LOG", "FAKE_LOGGED", "FAKE_REPLY",
                                                   "GITHUB_WEBHOOK_SECRET", "ASTRA_HOOK_TOKEN",
                                                   "SLACK_WEBHOOK_URL", "FAKE_FAIL", "FAKE_NO63")}
        os.environ.update(ASTRA_CODEX=fake, FAKE_LOG=os.path.join(self.tmp, "calls.json"), FAKE_LOGGED="1",
                          FAKE_REPLY="[P1] Divide the coupon percentage by 100 (cart.py:5)",
                          GITHUB_WEBHOOK_SECRET="gh-secret", ASTRA_HOOK_TOKEN="tok")
        os.environ.pop("FAKE_FAIL", None)
        os.environ.pop("FAKE_NO63", None)
        self.origin = os.path.join(self.tmp, "origin")
        self.repo = os.path.join(self.tmp, "shop")
        g = lambda d, *x: subprocess.run(["git", "-C", d] + list(x), check=True, capture_output=True)
        os.makedirs(self.origin)
        g(self.origin, "init", "-q", "-b", "main")
        g(self.origin, "config", "user.email", "t@example.com")
        g(self.origin, "config", "user.name", "t")
        with open(os.path.join(self.origin, "app.py"), "w") as f:
            f.write("print('hi')\n")
        g(self.origin, "add", ".")
        g(self.origin, "commit", "-q", "-m", "init")
        g(self.tmp, "clone", "-q", self.origin, self.repo)
        g(self.repo, "config", "user.email", "t@example.com")
        g(self.repo, "config", "user.name", "t")

        FakeSlack.got = []
        self.slack = ThreadingHTTPServer(("127.0.0.1", 0), FakeSlack)
        threading.Thread(target=self.slack.serve_forever, daemon=True).start()
        os.environ["SLACK_WEBHOOK_URL"] = "http://127.0.0.1:%d/hook" % self.slack.server_port

        self.cfg = json.loads(json.dumps(listen.DEFAULT_CONFIG))
        self.cfg["repos"] = {"shop": self.repo}
        self.cfg["default_repo"] = "shop"
        self.log = os.path.join(self.tmp, "jobs.jsonl")
        self.worker = listen.Worker(self.cfg, self.log)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), listen.make_handler(self.cfg, self.worker))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = "http://127.0.0.1:%d" % self.srv.server_port

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.slack.shutdown()
        self.slack.server_close()
        self.worker.stop()
        for k, v in self.env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def post(self, path, payload, headers):
        body = json.dumps(payload).encode()
        req = urllib.request.Request(self.url + path, data=body, method="POST",
                                     headers=dict({"Content-Type": "application/json"}, **headers))
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read())

    def wait_jobs(self, n):
        for _ in range(200):
            if os.path.exists(self.log):
                with open(self.log) as f:
                    lines = [json.loads(x) for x in f]
                if len(lines) >= n:
                    return lines
            time.sleep(0.05)
        self.fail("job did not finish")

    def test_unsigned_is_refused(self):
        code, out = self.post("/hook/github", PR, {"X-GitHub-Event": "pull_request"})
        self.assertEqual(code, 401)
        self.assertFalse(os.path.exists(self.log))

    def test_health(self):
        with urllib.request.urlopen(self.url + "/health", timeout=5) as r:
            self.assertTrue(json.loads(r.read())["ok"])

    def test_generic_hook_write_recipe_makes_branch_and_posts(self):
        code, out = self.post("/hook/hook?recipe=bug-email",
                              {"title": "Refund button broken", "text": "Customer: refund does nothing"},
                              {"Authorization": "Bearer tok"})
        self.assertEqual(code, 202, out)
        self.assertEqual(out["queued"], "bug-email")
        job = self.wait_jobs(1)[0]
        self.assertTrue(job["ok"], job)
        self.assertTrue(job["branch"].startswith("astra/bug-email-refund-button-broken-"))
        head = subprocess.run(["git", "-C", self.repo, "branch", "--show-current"],
                              capture_output=True, text=True).stdout.strip()
        self.assertEqual(head, job["branch"])
        self.assertTrue(job["slack"])
        msg = FakeSlack.got[-1]["text"]
        self.assertIn("bug-email", msg)
        self.assertIn("Nothing was committed or pushed", msg)
        self.assertIn("app.py", msg)
        with open(os.environ["FAKE_LOG"]) as f:
            calls = json.load(f)
        self.assertIn("refund does nothing", calls[-1]["stdin"])

    def test_skipped_event_is_202_and_not_queued(self):
        body = json.dumps({"zen": "hi"}).encode()
        req = urllib.request.Request(self.url + "/hook/github", data=body, method="POST",
                                     headers={"X-GitHub-Event": "ping",
                                              "X-Hub-Signature-256": "sha256=" + sig("gh-secret", body)})
        with urllib.request.urlopen(req, timeout=5) as r:
            self.assertEqual(r.status, 202)
            self.assertIn("skipped", json.loads(r.read()))
        time.sleep(0.2)
        self.assertFalse(os.path.exists(self.log))

    def test_slack_message_shape(self):
        job = {"recipe": "review", "repo": "shop", "title": "PR #42 Add coupons",
               "link": "https://github.com/o/shop/pull/42"}
        msg = listen.slack_message(job, {"ok": True, "branch": "astra/pr-42", "result": "/r.md",
                                         "text": "x" * 5000, "changed": ""})
        self.assertIn("✅ *review*", msg)
        self.assertIn("full report: /r.md", msg)
        self.assertNotIn("Nothing was committed", msg)


class CliTest(unittest.TestCase):
    def test_route_command(self):
        tmp = tempfile.mkdtemp()
        cfg = os.path.join(tmp, "listen.json")
        with open(cfg, "w") as f:
            json.dump({"repos": {"shop": tmp}, "default_repo": "shop"}, f)
        ev = os.path.join(tmp, "pr.json")
        with open(ev, "w") as f:
            json.dump(PR, f)
        p = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "listen.py"), "route", "github", ev,
                            "--header", "X-GitHub-Event: pull_request"],
                           capture_output=True, text=True, env=dict(os.environ, ASTRA_LISTEN_CONFIG=cfg),
                           stdin=subprocess.DEVNULL)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("RECIPE review (read)", p.stdout)
        self.assertIn("REPO   shop", p.stdout)

    def test_init_writes_config_once(self):
        tmp = tempfile.mkdtemp()
        cfg = os.path.join(tmp, "listen.json")
        env = dict(os.environ, ASTRA_LISTEN_CONFIG=cfg)
        run = lambda *a: subprocess.run([sys.executable, "-I", os.path.join(ROOT, "listen.py"), "init"] + list(a),
                                        capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)
        self.assertEqual(run().returncode, 0)
        with open(cfg) as f:
            self.assertIn("routes", json.load(f))
        self.assertEqual(run().returncode, 1)
        self.assertEqual(run("--force").returncode, 0)


if __name__ == "__main__":
    unittest.main()
