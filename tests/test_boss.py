"""Offline tests: a fake `codex` records every call boss.py makes."""
import contextlib
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import boss  # noqa: E402

FAKE = r'''#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
log = os.environ["FAKE_LOG"]
calls = json.load(open(log)) if os.path.exists(log) else []
stdin = sys.stdin.read()
calls.append({"argv": a, "cwd": os.getcwd(), "stdin": stdin})
json.dump(calls, open(log, "w"))
if a == ["--version"]:
    print("codex-cli 9.9.9"); sys.exit(0)
if a[:2] == ["login", "status"]:
    if os.environ.get("FAKE_LOGGED") == "1":
        print("Logged in using ChatGPT"); sys.exit(0)
    print("Not logged in"); sys.exit(1)
if os.environ.get("FAKE_NO63") and "gpt-6.3-astra" in a:
    sys.stderr.write("ERROR: The 'gpt-6.3-astra' model is not supported when using Codex with a ChatGPT account.\n"); sys.exit(1)
if os.environ.get("FAKE_FAIL"):
    sys.stderr.write(os.environ["FAKE_FAIL"] + "\n"); sys.exit(1)
if "-o" in a:
    out = a[a.index("-o") + 1]
    reply = os.environ.get("FAKE_REPLY", "DONE: yes\nWHAT: fixed it")
    open(out, "w").write(reply)
if "workspace-write" in a:
    with open("app.py", "a") as f:
        f.write("# fixed by astra\n")
'''


class BossTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.fake = os.path.join(self.tmp, "codex")
        with open(self.fake, "w") as f:
            f.write(FAKE.replace("#!/usr/bin/env python3", "#!" + sys.executable, 1))
        os.chmod(self.fake, os.stat(self.fake).st_mode | stat.S_IEXEC)
        boss.CODEX = self.fake
        self.log = os.path.join(self.tmp, "calls.json")
        os.environ["FAKE_LOG"] = self.log
        os.environ["FAKE_LOGGED"] = "1"
        os.environ.pop("ASTRA_MODEL", None)
        for k in ("FAKE_FAIL", "FAKE_REPLY", "FAKE_NO63"):
            os.environ.pop(k, None)
        self.repo = os.path.join(self.tmp, "repo")
        os.makedirs(self.repo)
        g = lambda *x: subprocess.run(["git", "-C", self.repo] + list(x), check=True,
                                      capture_output=True)
        g("init", "-q", "-b", "main")
        g("config", "user.email", "t@example.com")
        g("config", "user.name", "t")
        with open(os.path.join(self.repo, "app.py"), "w") as f:
            f.write("print('hi')\n")
        g("add", ".")
        g("commit", "-q", "-m", "init")

    def calls(self):
        with open(self.log) as f:
            return json.load(f)

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = boss.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def opt(self, argv, flag):
        return argv[argv.index(flag) + 1]

    def test_review_uses_codex_reviewer_on_astra(self):
        os.environ["FAKE_REPLY"] = "[P1] Off-by-one in pagination at api.py:42"
        code, out, _ = self.run_cli("review", self.repo, "--base", "develop")
        self.assertEqual(code, 0)
        c = self.calls()[-1]
        self.assertEqual(c["argv"][:2], ["exec", "review"])
        self.assertEqual(self.opt(c["argv"], "-m"), "gpt-6.3-astra")
        self.assertEqual(self.opt(c["argv"], "--base"), "develop")
        self.assertIn("--ephemeral", c["argv"])
        self.assertNotIn("-C", c["argv"])  # exec review has no --cd; we run inside the repo
        self.assertEqual(os.path.realpath(c["cwd"]), os.path.realpath(self.repo))
        res = out.split("RESULT ")[1].split()[0]
        with open(res) as f:
            self.assertIn("Off-by-one", f.read())
        self.assertTrue(res.startswith(os.path.join(self.repo, ".astra")))
        self.assertEqual(subprocess.run(["git", "-C", self.repo, "status", "--porcelain"],
                                        capture_output=True, text=True).stdout, "")

    def test_review_commit_and_uncommitted(self):
        self.run_cli("review", self.repo, "--commit", "abc123")
        self.assertEqual(self.opt(self.calls()[-1]["argv"], "--commit"), "abc123")
        self.run_cli("review", self.repo, "--uncommitted")
        self.assertIn("--uncommitted", self.calls()[-1]["argv"])
        self.assertNotIn("--base", self.calls()[-1]["argv"])

    def test_fix_writes_in_sandbox_and_reports_diff(self):
        code, out, _ = self.run_cli("fix", self.repo, "Issue #12: login button does nothing")
        self.assertEqual(code, 0)
        a = self.calls()[-1]["argv"]
        self.assertEqual(a[0], "exec")
        self.assertEqual(self.opt(a, "--sandbox"), "workspace-write")
        self.assertEqual(os.path.realpath(self.opt(a, "-C")), os.path.realpath(self.repo))
        self.assertIn("Issue #12: login button does nothing", a[-1])
        self.assertIn("Don't commit, push", a[-1])
        self.assertIn("app.py", out.split("CHANGED")[1])

    def test_fix_refuses_dirty_repo(self):
        with open(os.path.join(self.repo, "app.py"), "a") as f:
            f.write("# mine\n")
        code, _, err = self.run_cli("fix", self.repo, "anything")
        self.assertEqual(code, 2)
        self.assertIn("uncommitted changes", err)
        self.assertFalse(os.path.exists(self.log))

    def test_ci_sends_log_on_stdin_and_cuts_huge_logs(self):
        log = os.path.join(self.tmp, "ci.log")
        with open(log, "w") as f:
            f.write("noise\n" * 20000 + "FAILED test_login - AssertionError\n")
        code, _, _ = self.run_cli("ci", self.repo, log)
        self.assertEqual(code, 0)
        c = self.calls()[-1]
        self.assertIn("FAILED test_login", c["stdin"])
        self.assertLessEqual(len(c["stdin"]), boss.MAX_LOG + 40)
        self.assertIn("Don't skip, mute or delete tests", c["argv"][-1])

    def test_ask_is_read_only(self):
        os.environ["FAKE_REPLY"] = "Retries live in client.py:88"
        code, out, _ = self.run_cli("ask", self.repo, "Where are retries handled?")
        self.assertEqual(code, 0)
        a = self.calls()[-1]["argv"]
        self.assertEqual(self.opt(a, "--sandbox"), "read-only")
        self.assertIn("Where are retries handled?", a[-1])
        self.assertNotIn("CHANGED", out)

    def test_codex_failure_gives_a_hint(self):
        os.environ["FAKE_FAIL"] = "error: 401 Unauthorized, please login"
        code, _, err = self.run_cli("review", self.repo)
        self.assertEqual(code, 2)
        self.assertIn("codex login --device-auth", err)
        os.environ["FAKE_FAIL"] = "error: model gpt-6.3-astra not found for this account"
        code, _, err = self.run_cli("ask", self.repo, "q")
        self.assertIn("ASTRA_MODEL=gpt-6.2-astra", err)

    def test_falls_back_to_62_when_63_not_on_account(self):
        os.environ["FAKE_NO63"] = "1"
        code, out, err = self.run_cli("review", self.repo)
        self.assertEqual(code, 0, err)
        models = [self.opt(c["argv"], "-m") for c in self.calls()]
        self.assertEqual(models, ["gpt-6.3-astra", "gpt-6.2-astra"])
        self.assertIn("using gpt-6.2-astra", err)
        self.assertIn("RESULT", out)

    def test_no_fallback_when_model_is_pinned(self):
        os.environ["FAKE_NO63"] = "1"
        os.environ["ASTRA_MODEL"] = "gpt-6.3-astra"
        try:
            code, _, err = self.run_cli("review", self.repo)
        finally:
            os.environ.pop("ASTRA_MODEL")
        self.assertEqual(code, 2)
        self.assertEqual(len(self.calls()), 1)

    def test_empty_answer_is_an_error(self):
        os.environ["FAKE_REPLY"] = "   "
        code, _, err = self.run_cli("ask", self.repo, "q")
        self.assertEqual(code, 2)
        self.assertIn("without a final message", err)

    def test_not_a_repo(self):
        code, _, err = self.run_cli("review", self.tmp)
        self.assertEqual(code, 2)
        self.assertIn("Not a git repository", err)

    def test_model_override(self):
        old = boss.MODEL
        boss.MODEL = "gpt-6.2-astra"
        try:
            self.run_cli("ask", self.repo, "q")
        finally:
            boss.MODEL = old
        self.assertEqual(self.opt(self.calls()[-1]["argv"], "-m"), "gpt-6.2-astra")

    def test_doctor(self):
        code, out, _ = self.run_cli("doctor", "--online")
        self.assertEqual(code, 0, out)
        self.assertIn("codex-cli 9.9.9", out)
        self.assertIn("Signed in yes", out)
        self.assertTrue(out.strip().endswith("All good."))
        ping = self.calls()[-1]["argv"]
        self.assertEqual(self.opt(ping, "--sandbox"), "read-only")
        os.environ["FAKE_LOGGED"] = "0"
        code, out, _ = self.run_cli("doctor")
        self.assertEqual(code, 1)
        self.assertIn("codex login --device-auth", out)

    def test_missing_codex(self):
        boss.CODEX = os.path.join(self.tmp, "nope")
        old = os.environ.get("PATH", "")
        os.environ["PATH"] = self.tmp
        try:
            code, out, _ = self.run_cli("doctor")
        finally:
            os.environ["PATH"] = old
        if os.path.isfile(os.path.expanduser("~/.local/bin/codex")) or os.path.isfile("/usr/local/bin/codex"):
            self.skipTest("a real codex is installed in a fallback path")
        self.assertEqual(code, 1)
        self.assertIn("chatgpt.com/codex/install.sh", out)


class RecipeTest(BossTest):
    def test_every_recipe_loads(self):
        names = [f[:-3] for f in os.listdir(os.path.join(ROOT, "recipes")) if f.endswith(".md")]
        self.assertGreaterEqual(len(names), 20)
        for n in names:
            meta, body = boss.load_recipe(n)
            self.assertIn(meta["mode"], ("read", "write"), n)
            for k in ("title", "trigger", "deliver"):
                self.assertTrue(meta.get(k), "%s needs %s" % (n, k))
            self.assertGreater(len(body), 150, n)

    def test_recipes_lists_them(self):
        code, out, _ = self.run_cli("recipes")
        self.assertEqual(code, 0)
        self.assertIn("sentry-fix", out)
        self.assertIn("when: Sentry", out)

    def test_write_recipe_gets_event_and_sandbox(self):
        ev = os.path.join(self.tmp, "sentry.json")
        with open(ev, "w") as f:
            f.write('{"title": "TypeError: cart is None", "culprit": "checkout.py"}')
        code, out, _ = self.run_cli("run", "sentry-fix", self.repo, ev)
        self.assertEqual(code, 0)
        c = self.calls()[-1]
        self.assertEqual(self.opt(c["argv"], "--sandbox"), "workspace-write")
        self.assertIn("TypeError: cart is None", c["stdin"])
        self.assertIn("Fix a new Sentry error", c["argv"][-1])
        self.assertIn("Never commit, push", c["argv"][-1])
        self.assertIn("DELIVER draft PR + Slack message", out)
        self.assertIn("app.py", out.split("CHANGED")[1])

    def test_read_recipe_is_read_only(self):
        code, out, _ = self.run_cli("run", "risk-hunt", self.repo)
        self.assertEqual(code, 0)
        c = self.calls()[-1]
        self.assertEqual(self.opt(c["argv"], "--sandbox"), "read-only")
        self.assertEqual(c["stdin"], "(no event)")
        self.assertNotIn("CHANGED", out)

    def test_write_recipe_refuses_dirty_repo(self):
        with open(os.path.join(self.repo, "app.py"), "a") as f:
            f.write("# mine\n")
        code, _, err = self.run_cli("run", "linear-build", self.repo)
        self.assertEqual(code, 2)
        self.assertIn("uncommitted", err)

    def test_unknown_and_path_tricks(self):
        for bad in ("nope", "../GROKBOT"):
            code, _, err = self.run_cli("run", bad, self.repo)
            self.assertEqual(code, 2)
            self.assertIn("No recipe", err)


if __name__ == "__main__":
    unittest.main()
