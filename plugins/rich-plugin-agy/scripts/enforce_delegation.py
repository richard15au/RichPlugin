#!/usr/bin/env python3
"""Antigravity PreToolUse hook: enforces RichPlugin's size-rule delegation guardrail.

Prevents the orchestrator from burning main-model tokens by writing large code files
(>60 lines) or editing >2 distinct code files directly instead of delegating to worker.py.

Always allows:
- Docs, specs, configs, templates (.md, .json, .yml, .yaml, .toml, .gitignore, vault/, .agents/)
- Security, auth, permission, and database migration files (orchestrator-owned per size-rule)
- Small direct edits (<= 2 code files in the conversation and <= 60 lines per edit)
- Explicit override via RICHPLUGIN_ALLOW_DIRECT=1
"""

import json
import os
import re
import sys
import tempfile
from pathlib import Path

CODE_EXTENSIONS = {
    ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs",
    ".py", ".go", ".rs", ".java", ".kt", ".cs", ".cpp", ".c", ".h", ".hpp",
    ".rb", ".php", ".swift", ".dart", ".vue", ".svelte", ".css", ".scss", ".html",
}

ALWAYS_ALLOW_PATH_RE = re.compile(
    r"(^|/)(\.agents/|\.claude/|vault/|docs/|prisma/migrations/|migrations?/"
    r"|[^/]*(auth|security|permission|rbac|oauth|jwt|middleware|migration)[^/]*$)",
    re.I,
)

MAX_DIRECT_LINES = 60
MAX_DIRECT_FILES = 2


def emit(decision: str, reason: str = "") -> None:
    out = {"decision": decision}
    if reason:
        out["reason"] = reason
    print(json.dumps(out))
    sys.exit(0)


def extract_path(args: dict) -> str:
    for key in ("Path", "TargetFile", "path", "file_path", "target_file"):
        v = args.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def count_changed_lines(tool_name: str, args: dict) -> int:
    if tool_name in ("write_file", "write_to_file"):
        content = args.get("Content") or args.get("CodeContent") or args.get("content") or ""
        return len(content.splitlines()) if isinstance(content, str) else 0
    if tool_name in ("edit_file", "replace_file_content", "multi_replace_file_content"):
        total = 0
        rep = args.get("Replacement") or args.get("ReplacementContent") or ""
        if isinstance(rep, str) and rep:
            total += len(rep.splitlines())
        for key in ("Edits", "ReplacementChunks"):
            chunks = args.get(key)
            if isinstance(chunks, list):
                for ch in chunks:
                    if isinstance(ch, dict):
                        r = ch.get("Replacement") or ch.get("ReplacementContent") or ""
                        if isinstance(r, str):
                            total += len(r.splitlines())
        return total
    return 0


def load_state(conv_id: str) -> list[str]:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", conv_id or "default")[:64]
    p = Path(tempfile.gettempdir()) / f"richplugin-direct-files-{safe_id}.json"
    if not p.is_file():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_state(conv_id: str, files: list[str]) -> None:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", conv_id or "default")[:64]
    p = Path(tempfile.gettempdir()) / f"richplugin-direct-files-{safe_id}.json"
    try:
        p.write_text(json.dumps(files), encoding="utf-8")
    except OSError:
        pass


def main() -> None:
    if os.environ.get("RICHPLUGIN_ALLOW_DIRECT") == "1" or os.environ.get("RICH_WORKER") == "1":
        emit("allow")

    raw = sys.stdin.read()
    try:
        payload = json.loads(raw or "{}")
    except ValueError:
        emit("allow")

    tool_call = payload.get("toolCall") or {}
    tool_name = tool_call.get("name") or ""
    args = tool_call.get("args") or {}
    cwd = payload.get("cwd") or ""
    conv_id = payload.get("conversationId") or ""

    path_str = extract_path(args)
    if not path_str:
        emit("allow")

    # Only guard projects that actually have rich-plugin worker installed
    if cwd and not (Path(cwd) / ".agents/plugins/rich-plugin/scripts/worker.py").exists():
        emit("allow")

    rel = path_str
    if cwd and path_str.startswith(cwd.rstrip("/") + "/"):
        rel = path_str[len(cwd.rstrip("/") + "/"):]

    ext = Path(rel).suffix.lower()
    if ext not in CODE_EXTENSIONS:
        emit("allow")

    if ALWAYS_ALLOW_PATH_RE.search(rel):
        emit("allow")

    lines = count_changed_lines(tool_name, args)
    if lines > MAX_DIRECT_LINES:
        emit(
            "deny",
            f"RichPlugin delegation guardrail: {rel} is {lines} lines (>{MAX_DIRECT_LINES}). "
            "Do NOT write large code directly in the main session — delegate to DeepSeek via: "
            'python3 .agents/plugins/rich-plugin/scripts/worker.py --role builder "<goal, files, acceptance check>" '
            "(use --worktree a / --worktree b in parallel for independent files).",
        )

    touched = load_state(conv_id)
    if rel not in touched and len(touched) >= MAX_DIRECT_FILES:
        emit(
            "deny",
            f"RichPlugin delegation guardrail: already edited {len(touched)} code files directly ({', '.join(touched[:3])}). "
            f"Delegate {rel} (and remaining coding subtasks) to DeepSeek via: "
            'python3 .agents/plugins/rich-plugin/scripts/worker.py --role builder "<goal, files, acceptance check>".',
        )

    if rel not in touched:
        touched.append(rel)
        save_state(conv_id, touched)

    emit("allow")


if __name__ == "__main__":
    main()
