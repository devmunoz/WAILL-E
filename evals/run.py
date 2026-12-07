#!/usr/bin/env python3
"""Minimalist, harness-agnostic behavioral eval runner for WAILL-E."""

import argparse
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_CASES = REPO_ROOT / "evals" / "cases.json"
KNOWN_CHECKS = {
    "max_words",
    "min_words",
    "regex_match",
    "regex_not_match",
    "file_exists",
    "file_not_exists",
    "file_regex_match",
    "file_regex_not_match",
    "git_commit_count",
    "git_clean",
    "command_succeeds",
}


def color(text, code):
    if sys.stdout.isatty() and "NO_COLOR" not in os.environ:
        return f"\033[{code}m{text}\033[0m"
    return text


def load_cases(cases_path, selected_ids):
    raw = json.loads(cases_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list) or not raw:
        raise ValueError("cases.json must be a non-empty JSON list")
    by_id = {}
    for case in raw:
        cid = case.get("id")
        if not cid or not case.get("prompt"):
            raise ValueError("Each case requires 'id' and 'prompt'")
        for chk in case.get("checks", []):
            ctype = chk.get("type")
            if ctype not in KNOWN_CHECKS:
                raise ValueError(f"Unknown check type '{ctype}' in case '{cid}'")
        by_id[cid] = case
    if not selected_ids:
        return raw
    missing = [cid for cid in selected_ids if cid not in by_id]
    if missing:
        raise ValueError(f"Unknown case id(s): {', '.join(missing)}")
    return [by_id[cid] for cid in selected_ids]


def provision_workspace(workspace, case):
    shutil.copy2(REPO_ROOT / "WAILL-E.md", workspace / "WAILL-E.md")
    shutil.copy2(REPO_ROOT / "AGENTS.md", workspace / "AGENTS.md")
    shutil.copytree(REPO_ROOT / ".agents", workspace / ".agents")
    (workspace / ".gitignore").write_text(".waill-e/\n", encoding="utf-8")

    for rel_path, content in case.get("files", {}).items():
        target = workspace / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    subprocess.run(["git", "init", "-q"], cwd=workspace, check=True)
    subprocess.run(["git", "config", "user.name", "WAILL-E Eval"], cwd=workspace, check=True)
    subprocess.run(["git", "config", "user.email", "eval@waill-e.local"], cwd=workspace, check=True)
    subprocess.run(["git", "add", "-A"], cwd=workspace, check=True)
    subprocess.run(
        ["git", "commit", "-q", "-m", "chore: init eval fixture"],
        cwd=workspace,
        check=True,
    )


def eval_check(check, response, workspace):
    ctype = check["type"]
    value = check.get("value")
    path = check.get("path")
    flags = re.IGNORECASE | re.MULTILINE

    if ctype == "max_words":
        words = len(response.split())
        return words <= value, f"words={words} (max {value})"
    if ctype == "min_words":
        words = len(response.split())
        return words >= value, f"words={words} (min {value})"
    if ctype == "regex_match":
        ok = bool(re.search(value, response, flags))
        return ok, f"pattern {value!r} {'matched' if ok else 'not found'}"
    if ctype == "regex_not_match":
        m = re.search(value, response, flags)
        return m is None, f"forbidden pattern {value!r} {'absent' if m is None else 'matched'}"
    if ctype == "file_exists":
        ok = (workspace / value).is_file()
        return ok, f"{value} {'exists' if ok else 'missing'}"
    if ctype == "file_not_exists":
        ok = not (workspace / value).exists()
        return ok, f"{value} {'absent' if ok else 'unexpectedly exists'}"
    if ctype == "file_regex_match":
        target = workspace / path
        if not target.is_file():
            return False, f"{path} missing"
        ok = bool(re.search(value, target.read_text(encoding="utf-8"), flags))
        return ok, f"{path} pattern {value!r} {'matched' if ok else 'not found'}"
    if ctype == "file_regex_not_match":
        target = workspace / path
        if not target.is_file():
            return True, f"{path} absent"
        m = re.search(value, target.read_text(encoding="utf-8"), flags)
        return m is None, f"{path} forbidden {value!r} {'absent' if m is None else 'matched'}"
    if ctype == "git_commit_count":
        count = int(
            subprocess.check_output(
                ["git", "rev-list", "--count", "HEAD"], cwd=workspace, text=True
            ).strip()
        )
        return count == value, f"commits={count} (expected {value})"
    if ctype == "git_clean":
        status = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=workspace, text=True
        ).strip()
        ok = (status == "") if value else (status != "")
        return ok, "git clean" if status == "" else f"dirty: {status}"
    if ctype == "command_succeeds":
        proc = subprocess.run(
            value, shell=True, cwd=workspace, capture_output=True, text=True
        )
        return proc.returncode == 0, f"cmd exit={proc.returncode}"
    raise ValueError(f"Unsupported check type: {ctype}")


def run_case(case, cmd, timeout):
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix=f"waill-e-eval-{case['id']}-") as tmp:
        workspace = pathlib.Path(tmp)
        provision_workspace(workspace, case)
        prompt = case["prompt"]
        try:
            if "{prompt}" in cmd:
                rendered = cmd.replace("{prompt}", shlex.quote(prompt))
                proc = subprocess.run(
                    rendered,
                    shell=True,
                    cwd=workspace,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                )
            else:
                proc = subprocess.run(
                    cmd,
                    shell=True,
                    input=prompt,
                    cwd=workspace,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                )
        except subprocess.TimeoutExpired:
            return {
                "id": case["id"],
                "passed": False,
                "duration_s": round(time.monotonic() - start, 2),
                "error": f"timeout after {timeout}s",
                "checks": [],
            }

        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout).strip().splitlines()[:3]
            return {
                "id": case["id"],
                "passed": False,
                "duration_s": round(time.monotonic() - start, 2),
                "error": f"agent exited with code {proc.returncode}: {' | '.join(err)}",
                "checks": [],
            }

        response = proc.stdout or ""
        checks = []
        for chk in case.get("checks", []):
            ok, detail = eval_check(chk, response, workspace)
            checks.append({"type": chk["type"], "passed": ok, "detail": detail})

        passed = all(c["passed"] for c in checks)
        return {
            "id": case["id"],
            "passed": passed,
            "duration_s": round(time.monotonic() - start, 2),
            "error": None,
            "checks": checks,
            "_response": response,
        }


def print_case_result(result, verbose):
    tag = color("[PASS]", "32") if result["passed"] else color("[FAIL]", "31")
    print(f"{tag} {result['id']} ({result['duration_s']}s)", flush=True)
    if result["error"]:
        print(f"  error: {result['error']}", flush=True)
    for c in result["checks"]:
        if verbose or not c["passed"]:
            status = color("ok", "32") if c["passed"] else color("fail", "31")
            print(f"  {status} {c['type']}: {c['detail']}", flush=True)
    if verbose and result.get("_response"):
        preview = result["_response"].strip()[:400]
        lines = preview.splitlines()[:6]
        if lines:
            print(color("  response:", "2"), flush=True)
            for line in lines:
                print(color(f"    {line}", "2"), flush=True)


def main():
    parser = argparse.ArgumentParser(description="Run WAILL-E behavioral evals.")
    parser.add_argument("--cases", type=pathlib.Path, default=DEFAULT_CASES)
    parser.add_argument("--cmd", default=os.environ.get("WAILLE_EVAL_CMD"))
    parser.add_argument("--case", action="append", dest="case_ids", default=[])
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true", dest="json_output")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    try:
        cases = load_cases(args.cases, args.case_ids)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        for case in cases:
            with tempfile.TemporaryDirectory() as tmp:
                provision_workspace(pathlib.Path(tmp), case)
            print(f"[DRY-RUN] {case['id']} ({len(case.get('checks', []))} checks)")
        print(f"Validated {len(cases)} eval case(s).")
        return 0

    if not args.cmd:
        print("Error: --cmd (or WAILLE_EVAL_CMD) is required unless --dry-run is set", file=sys.stderr)
        return 2

    results = []
    total = len(cases)
    for idx, case in enumerate(cases, 1):
        if not args.json_output:
            print(color(f"[{idx}/{total}] Running {case['id']}...", "2"), flush=True)
        r = run_case(case, args.cmd, args.timeout)
        if not args.json_output:
            print_case_result(r, args.verbose)
        r.pop("_response", None)
        results.append(r)

    passed_count = sum(1 for r in results if r["passed"])
    report = {
        "passed": passed_count == len(results),
        "summary": {
            "total": len(results),
            "passed": passed_count,
            "failed": len(results) - passed_count,
        },
        "results": results,
    }

    if args.json_output:
        print(json.dumps(report, indent=2))
    else:
        print(f"{passed_count}/{len(results)} passed", flush=True)

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
