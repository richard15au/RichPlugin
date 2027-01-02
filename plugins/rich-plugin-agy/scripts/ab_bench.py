#!/usr/bin/env python3
"""A/B Model Benchmark runner for RichPlugin.

Runs the EXACT same coding task against two models in parallel using isolated throwaway
git worktrees, runs project verification checks on each, prints a side-by-side winner
comparison, logs both runs into ~/.config/rich-plugin/stats.jsonl (via worker.py),
and cleans up both worktrees automatically.

Usage:
  ab_bench.py "task prompt" <model_a> <model_b> [--role builder] [--max-turns 20] [--skip-checks]
"""

import argparse
import concurrent.futures
import json
import shlex
import subprocess
import sys
import time
from pathlib import Path

WORKER_SCRIPT = Path(__file__).resolve().parent / "worker.py"


def get_git_root() -> Path:
    return Path(
        subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip()
    ).resolve()


def load_commands(root: Path) -> list[str]:
    for rel in (".agents/stack.json", ".claude/stack.json"):
        p = root / rel
        if p.is_file():
            try:
                cmds = (json.loads(p.read_text(encoding="utf-8")).get("commands") or {}).values()
                return [c for c in cmds if isinstance(c, str) and c.strip()]
            except ValueError:
                return []
    return []


def run_one(root: Path, wt_name: str, model: str, task: str, role: str, max_turns: int, cmds: list[str]) -> dict:
    t0 = time.monotonic()
    cmd = [
        sys.executable,
        str(WORKER_SCRIPT),
        "--role", role,
        "--worktree", wt_name,
        "--model", model,
        "--fallback-models", "",
        "--max-turns", str(max_turns),
        task,
    ]
    proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
    dur = round(time.monotonic() - t0, 2)
    out_line = (proc.stdout.strip().splitlines() or ["(no output)"])[0]
    worker_ok = proc.returncode == 0

    checks_ok = True
    failed_check = ""
    wt_dir = root / ".worktrees" / wt_name
    if worker_ok and cmds and wt_dir.is_dir():
        for c in cmds:
            cp = subprocess.run(shlex.split(c), cwd=wt_dir, capture_output=True, text=True, timeout=180)
            if cp.returncode != 0:
                checks_ok = False
                failed_check = c
                break

    return {
        "model": model,
        "wt": wt_name,
        "worker_ok": worker_ok,
        "checks_ok": checks_ok,
        "failed_check": failed_check,
        "passed": worker_ok and checks_ok,
        "duration_sec": dur,
        "output": out_line,
    }


def cleanup_worktree(root: Path, wt_name: str) -> None:
    wt_dir = root / ".worktrees" / wt_name
    subprocess.run(["git", "-C", str(root), "worktree", "remove", "--force", str(wt_dir)], capture_output=True)
    subprocess.run(["git", "-C", str(root), "branch", "-D", f"worker/{wt_name}"], capture_output=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="A/B benchmark two AI models on the same task.")
    ap.add_argument("task", help="Task prompt (or @path/to/task.md)")
    ap.add_argument("model_a", help="First model ID")
    ap.add_argument("model_b", help="Second model ID")
    ap.add_argument("--role", default="builder", choices=("builder", "qa", "docs"))
    ap.add_argument("--max-turns", type=int, default=20)
    ap.add_argument("--skip-checks", action="store_true", help="Skip stack.json verification commands")
    args = ap.parse_args()

    root = get_git_root()
    cmds = [] if args.skip_checks else load_commands(root)
    stamp = str(int(time.time()))[-6:]
    wt_a, wt_b = f"ab-{stamp}-a", f"ab-{stamp}-b"

    print(f"Running A/B benchmark in parallel worktrees ({wt_a} vs {wt_b})...")
    print(f"  Model A: {args.model_a}")
    print(f"  Model B: {args.model_b}\n")

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            fa = ex.submit(run_one, root, wt_a, args.model_a, args.task, args.role, args.max_turns, cmds)
            fb = ex.submit(run_one, root, wt_b, args.model_b, args.task, args.role, args.max_turns, cmds)
            ra, rb = fa.result(), fb.result()
    finally:
        cleanup_worktree(root, wt_a)
        cleanup_worktree(root, wt_b)

    print(f"{'MODEL':38s} {'WORKER':>7s} {'CHECKS':>7s} {'TIME':>7s}")
    print("-" * 64)
    for r in (ra, rb):
        w_s = "PASS" if r["worker_ok"] else "FAIL"
        c_s = "SKIP" if args.skip_checks else ("PASS" if r["checks_ok"] else "FAIL")
        print(f"{r['model'][:38]:38s} {w_s:>7s} {c_s:>7s} {r['duration_sec']:6.1f}s")
        print(f"  -> {r['output']}")
        if r["failed_check"]:
            print(f"  -> failed check: {r['failed_check']}")

    print()
    if ra["passed"] and not rb["passed"]:
        print(f"WINNER: {ra['model']} (passed where {rb['model']} failed)")
    elif rb["passed"] and not ra["passed"]:
        print(f"WINNER: {rb['model']} (passed where {ra['model']} failed)")
    elif ra["passed"] and rb["passed"]:
        winner = ra if ra["duration_sec"] <= rb["duration_sec"] else rb
        print(f"WINNER: {winner['model']} (both passed; faster at {winner['duration_sec']}s)")
    else:
        print("RESULT: Both models failed this benchmark.")
    print("Logged both runs to ~/.config/rich-plugin/stats.jsonl (view with `richplugin --stats` or `--dashboard`).")


if __name__ == "__main__":
    main()
