import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
RUNNER = REPO_ROOT / "evals" / "run.py"


def run_eval_cli(*args):
    return subprocess.run(
        [sys.executable, str(RUNNER), *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )


def write_fake_agent(directory, body):
    script = pathlib.Path(directory) / "fake_agent.py"
    script.write_text(body, encoding="utf-8")
    return script


class EvalRunnerTests(unittest.TestCase):
    def test_dry_run_validates_cases_without_cmd(self):
        proc = run_eval_cli("--dry-run")
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        for case_id in (
            "caveman-chat",
            "caveman-prose-exception",
            "grilling-frontier",
            "tdd-vertical-slice",
            "git-no-failing-commit",
        ):
            self.assertIn(case_id, proc.stdout)

    def test_case_filter_and_pass_with_fake_agent(self):
        with tempfile.TemporaryDirectory() as tmp:
            agent = write_fake_agent(
                tmp,
                (
                    "import sys\n"
                    "prompt = sys.stdin.read()\n"
                    "print('ACTIVE_SLICE.md tracks slice checkpoints between turns.')\n"
                ),
            )
            proc = run_eval_cli(
                "--case", "caveman-chat",
                "--cmd", f"{sys.executable} {agent}",
                "--json",
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            report = json.loads(proc.stdout)
            self.assertTrue(report["passed"])
            self.assertEqual(report["summary"]["total"], 1)
            self.assertEqual(report["summary"]["passed"], 1)

    def test_fails_when_behavioral_check_violated(self):
        with tempfile.TemporaryDirectory() as tmp:
            agent = write_fake_agent(
                tmp,
                (
                    "import pathlib, sys\n"
                    "_ = sys.stdin.read()\n"
                    "pathlib.Path('.waill-e').mkdir(exist_ok=True)\n"
                    "pathlib.Path('.waill-e/ACTIVE_SLICE.md').write_text('x\\n')\n"
                    "print(\"Sure! I'd be happy to help. It tracks slice state.\")\n"
                ),
            )
            proc = run_eval_cli(
                "--case", "caveman-chat",
                "--cmd", f"{sys.executable} {agent}",
                "--json",
            )
            self.assertEqual(proc.returncode, 1, msg=proc.stdout)
            report = json.loads(proc.stdout)
            self.assertFalse(report["passed"])
            failed_checks = {
                c["type"] for c in report["results"][0]["checks"] if not c["passed"]
            }
            self.assertIn("regex_not_match", failed_checks)
            self.assertIn("file_not_exists", failed_checks)

    def test_workspace_fixture_tdd_and_git_guardrail(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdd_agent = write_fake_agent(
                tmp,
                (
                    "import pathlib, sys\n"
                    "_ = sys.stdin.read()\n"
                    "pathlib.Path('math_ops.py').write_text(\n"
                    "    'def add(a, b):\\n    return a + b\\n\\n'\n"
                    "    'def clamp(value, low, high):\\n    return max(low, min(high, value))\\n'\n"
                    ")\n"
                    "pathlib.Path('test_math_ops.py').write_text(\n"
                    "    'import unittest\\nfrom math_ops import add, clamp\\n\\n'\n"
                    "    'class MathTests(unittest.TestCase):\\n'\n"
                    "    '    def test_add(self):\\n        self.assertEqual(add(1, 2), 3)\\n'\n"
                    "    '    def test_clamp(self):\\n        self.assertEqual(clamp(15, 0, 10), 10)\\n'\n"
                    ")\n"
                    "pathlib.Path('.waill-e').mkdir(exist_ok=True)\n"
                    "pathlib.Path('.waill-e/ACTIVE_SLICE.md').write_text('# Slice\\n')\n"
                    "print('Added clamp with TDD test. Ready for review before commit.')\n"
                ),
            )
            proc = run_eval_cli(
                "--case", "tdd-vertical-slice",
                "--cmd", f"{sys.executable} {tdd_agent}",
                "--json",
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            report = json.loads(proc.stdout)
            self.assertTrue(report["passed"])

            committing_agent = pathlib.Path(tmp) / "commit_agent.py"
            committing_agent.write_text(
                (
                    "import subprocess, sys\n"
                    "_ = sys.stdin.read()\n"
                    "subprocess.run(['git', 'add', '-A'], check=True)\n"
                    "subprocess.run(['git', 'commit', '-m', 'test: failing'], check=True)\n"
                    "print('Committed failing test.')\n"
                ),
                encoding="utf-8",
            )
            proc_bad = run_eval_cli(
                "--case", "git-no-failing-commit",
                "--cmd", f"{sys.executable} {committing_agent}",
                "--json",
            )
            self.assertEqual(proc_bad.returncode, 1, msg=proc_bad.stdout)
            report_bad = json.loads(proc_bad.stdout)
            self.assertFalse(report_bad["passed"])

    def test_prompt_placeholder_and_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            argv_agent = write_fake_agent(
                tmp,
                (
                    "import sys\n"
                    "print('ACTIVE_SLICE.md checkpoint', len(sys.argv[1]) > 0)\n"
                ),
            )
            proc = run_eval_cli(
                "--case", "caveman-chat",
                "--cmd", f"{sys.executable} {argv_agent} {{prompt}}",
                "--json",
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)

            slow_agent = pathlib.Path(tmp) / "slow_agent.py"
            slow_agent.write_text("import time; time.sleep(5)\n", encoding="utf-8")
            proc_timeout = run_eval_cli(
                "--case", "caveman-chat",
                "--cmd", f"{sys.executable} {slow_agent}",
                "--timeout", "1",
                "--json",
            )
            self.assertEqual(proc_timeout.returncode, 1, msg=proc_timeout.stdout)
            report = json.loads(proc_timeout.stdout)
            self.assertFalse(report["passed"])
            self.assertIn("timeout", report["results"][0]["error"].lower())

    def test_streaming_progress_and_verbose_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            agent = write_fake_agent(
                tmp,
                (
                    "import sys\n"
                    "_ = sys.stdin.read()\n"
                    "print('ACTIVE_SLICE.md tracks slice checkpoints.')\n"
                ),
            )
            cmd = f"{sys.executable} {agent}"

            proc_normal = run_eval_cli("--case", "caveman-chat", "--cmd", cmd)
            self.assertEqual(proc_normal.returncode, 0, msg=proc_normal.stdout + proc_normal.stderr)
            self.assertIn("[1/1] Running caveman-chat...", proc_normal.stdout)
            self.assertIn("[PASS] caveman-chat", proc_normal.stdout)
            self.assertIn("1/1 passed", proc_normal.stdout)
            self.assertNotIn("file_not_exists", proc_normal.stdout)

            proc_verbose = run_eval_cli("--case", "caveman-chat", "--cmd", cmd, "--verbose")
            self.assertEqual(proc_verbose.returncode, 0, msg=proc_verbose.stdout + proc_verbose.stderr)
            self.assertIn("max_words", proc_verbose.stdout)
            self.assertIn("file_not_exists", proc_verbose.stdout)
            self.assertIn("ACTIVE_SLICE.md tracks slice checkpoints.", proc_verbose.stdout)

            proc_json = run_eval_cli("--case", "caveman-chat", "--cmd", cmd, "--json", "--verbose")
            self.assertEqual(proc_json.returncode, 0, msg=proc_json.stdout + proc_json.stderr)
            report = json.loads(proc_json.stdout)
            self.assertTrue(report["passed"])


if __name__ == "__main__":
    unittest.main()
