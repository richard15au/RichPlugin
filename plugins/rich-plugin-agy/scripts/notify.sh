#!/usr/bin/env bash
# Optional Slack and/or Telegram alert for Antigravity Stop hook.
# Reads config from:
#   1) environment
#   2) project .env (using cwd from hook stdin)
#   3) ~/.config/rich-plugin/env
# Silent no-op when unconfigured. Never prints secrets.
# Always outputs valid JSON ({}) to stdout as required by Antigravity hooks.
set -uo pipefail

INPUT="$(cat || true)"

# Never run inside worker subprocesses
if [[ "${RICH_WORKER:-}" == "1" ]]; then
  echo "{}"
  exit 0
fi

python3 -I - "$INPUT" <<'PY' || true
import json, os, sys, urllib.request

def read_env_file(path, key):
    if not path or not os.path.isfile(path):
        return ""
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                k, v = s.split("=", 1)
                if k.strip() == key:
                    return v.strip().strip('"').strip("'")
    except OSError:
        return ""
    return ""

try:
    data = json.loads(sys.argv[1] or "{}")
except ValueError:
    data = {}

cwd = data.get("cwd") or (data.get("workspacePaths") or [""])[0] or os.getcwd()
proj_env = os.path.join(cwd, ".env") if cwd else ""
global_env = os.path.expanduser("~/.config/rich-plugin/env")

def get_cfg(key):
    return os.environ.get(key) or read_env_file(proj_env, key) or read_env_file(global_env, key)

project = os.path.basename(cwd.rstrip("/")) or "antigravity"
reason = data.get("terminationReason") or "done"

# 1. Slack alert (requires SLACK_WEBHOOK_URL and SLACK_NOTIFY_ON_STOP=1)
slack_url = get_cfg("SLACK_WEBHOOK_URL")
if slack_url and get_cfg("SLACK_NOTIFY_ON_STOP") == "1":
    text = f":white_check_mark: *{project}*: Antigravity finished a turn ({reason})"
    req = urllib.request.Request(
        slack_url,
        data=json.dumps({"text": text}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(req, timeout=8).read()
    except Exception:
        pass

# 2. Telegram alert (requires TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID; set TELEGRAM_NOTIFY_ON_STOP=0 to mute)
tg_token = get_cfg("TELEGRAM_BOT_TOKEN")
tg_chat = get_cfg("TELEGRAM_CHAT_ID")
if tg_token and tg_chat and get_cfg("TELEGRAM_NOTIFY_ON_STOP") != "0":
    tg_text = f"✅ {project}: Antigravity finished a turn ({reason})"
    tg_url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
    req = urllib.request.Request(
        tg_url,
        data=json.dumps({"chat_id": tg_chat, "text": tg_text}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(req, timeout=8).read()
    except Exception:
        pass
PY

echo "{}"
exit 0
