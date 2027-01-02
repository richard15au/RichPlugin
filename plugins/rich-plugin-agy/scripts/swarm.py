#!/usr/bin/env python3
"""Parallel Worker Swarm runner for RichPlugin (with file-ownership overlap protection).

Runs 2-4 independent subtasks simultaneously in isolated git worktrees, with
Builder (Model A) -> Internal Checker (Model B) inside each builder worker.

Task file format (JSON array):
[
  {
    "name": "api",
    "role": "builder",
    "files": ["src/api/"],
    "task": "Goal: ... Files: src/api/... Acceptance: ..."
  },
  {
    "name": "tests",
    "role": "qa",
    "files": ["tests/api.test.ts"],
    "task": "Goal: ... Files: tests/api.test.ts Acceptance: ..."
  }
]

Usage:
  swarm.py <tasks.json> [--max-parallel 4] [--no-checker] [--max-turns 25] [--dry-run]
"""

import argparse
import concurrent.futures
import json
import subprocess
import sys
import time
from pathlib import Path

WORKER_SCRIPT = Path(__file__).resolve().parent / "worker.py"


def get_git_root() -> Path:
    return Path(
        subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip()
    ).resolve()


def norm_path(p: str) -> str:
    return p.strip().strip("./").rstrip("/")


def paths_overlap(a: str, b: str) -> bool:
    na, nb = norm_path(a), norm_path(b)
    if not na or not nb:
        return False
    return na == nb or na.startswith(nb + "/") or nb.startswith(na + "/")


def validate_tasks(tasks: list[dict]) -> None:
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("tasks.json must be a non-empty JSON array")
    seen_names: set[str] = set()
    owners: list[tuple[str, str]] = []
    for idx, t in enumerate(tasks):
        if not isinstance(t, dict):
            raise ValueError(f"task #{idx} must be a JSON object")
        name = str(t.get("name") or "").strip()
        task = str(t.get("task") or "").strip()
        role = str(t.get("role") or "builder").strip()
        files = t.get("files") or []
        if not name or not task:
            raise ValueError(f"task #{idx} requires non-empty 'name' and 'task'")
        if name in seen_names:
            raise ValueError(f"duplicate worker name: {name}")
        if role not in ("builder", "qa", "docs", "reviewer"):
            raise ValueError(f"invalid role for {name}: {role}")
        seen_names.add(name)
        for f in files:
            for prev_name, prev_f in owners:
                if prev_name != name and paths_overlap(str(f), prev_f):
                    raise ValueError(
                        f"file ownership overlap between '{prev_name}' ({prev_f}) and '{name}' ({f}) — "
                        "split into Wave 1 -> Wave 2 instead of running in parallel"
                    )
            owners.append((name, str(f)))


def run_worker(root: Path, item: dict, with_checker: bool, max_turns: int) -> dict:
    name = item["name"]
    role = item.get("role", "builder")
    wt = f"swarm-{name}"
    t0 = time.monotonic()

    cmd = [
        sys.executable,
        str(WORKER_SCRIPT),
        "--role", role,
        "--worktree", wt,
        "--max-turns", str(max_turns),
    ]
    if with_checker and role == "builder":
        cmd.append("--with-checker")
    if item.get("model"):
        cmd.extend(["--model", str(item["model"])])
    if item.get("skill"):
        cmd.extend(["--skill", str(item["skill"])])
    cmd.append(item["task"])

    proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
    dur = round(time.monotonic() - t0, 1)
    lines = [l for l in proc.stdout.strip().splitlines() if l.strip()]
    summary = next((l for l in lines if l.startswith(("OK ", "FAIL "))), lines[-1] if lines else "(no output)")
    return {
        "name": name,
        "role": role,
        "branch": f"worker/{wt}",
        "ok": proc.returncode == 0,
        "duration_sec": dur,
        "summary": summary,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Run a parallel RichPlugin worker swarm.")
    ap.add_argument("tasks_file", help="Path to JSON task list")
    ap.add_argument("--max-parallel", type=int, default=4, help="Max concurrent workers (default 4)")
    ap.add_argument("--no-checker", action="store_true", help="Skip Internal Checker on builder workers")
    ap.add_argument("--max-turns", type=int, default=25)
    ap.add_argument("--dry-run", action="store_true", help="Validate file ownership & plan without running")
    args = ap.parse_args()

    try:
        tasks = json.loads(Path(args.tasks_file).read_text(encoding="utf-8"))
        validate_tasks(tasks)
    except Exception as e:
        print(f"FAIL swarm validation: {e}")
        sys.exit(1)

    if args.dry_run:
        print(f"OK swarm validated: {len(tasks)} non-overlapping workers (max_parallel={args.max_parallel}, checker={not args.no_checker})")
        for t in tasks:
            print(f"  - {t['name']} ({t.get('role', 'builder')}): files={t.get('files', [])}")
        sys.exit(0)

    root = get_git_root()
    max_w = max(1, min(args.max_parallel, len(tasks)))
    print(f"Launching RichPlugin swarm: {len(tasks)} workers (max {max_w} parallel, internal checker={'on' if not args.no_checker else 'off'})...")

    results: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_w) as ex:
        futs = [ex.submit(run_worker, root, t, not args.no_checker, args.max_turns) for t in tasks]
        for f in concurrent.futures.as_completed(futs):
            results.append(f.result())

    results.sort(key=lambda r: r["name"])
    print(f"\n{'WORKER':16s} {'ROLE':9s} {'STATUS':7s} {'TIME':>7s}  {'BRANCH'}")
    print("-" * 68)
    for r in results:
        st = "PASS" if r["ok"] else "FAIL"
        print(f"{r['name'][:16]:16s} {r['role']:9s} {st:7s} {r['duration_sec']:6.1f}s  {r['branch']}")
        print(f"  -> {r['summary']}")

    passed = sum(1 for r in results if r["ok"])
    print(f"\nSwarm finished: {passed}/{len(results)} workers passed.")
    print("Next (External Second Checker): review each passing branch with `git diff HEAD...worker/swarm-<name>`, then `git merge --squash`.")
    sys.exit(0 if passed == len(results) else 2)


if __name__ == "__main__":
    main()
