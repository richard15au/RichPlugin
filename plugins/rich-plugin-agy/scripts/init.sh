#!/usr/bin/env bash
# Scaffold the RichPlugin agent stack in any git project (Antigravity + AI/ML API).
# Only adds what is missing; never overwrites user files. Generates RICHPLUGIN.md and verifies workers.
# Usage: init.sh [project-dir] [--skip-test]
set -euo pipefail

PLUGIN="${PLUGIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
T="$PLUGIN/templates"
DIR="$PWD"
SKIP_TEST=0

for arg in "$@"; do
  case "$arg" in
    --skip-test) SKIP_TEST=1 ;;
    *) DIR="$arg" ;;
  esac
done

cd "$DIR"
git rev-parse --show-toplevel >/dev/null 2>&1 || { echo "FAIL not a git repository: $DIR"; exit 1; }
ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

copy_if_missing() {
  if [[ -e "$2" ]]; then
    echo "skip    $2 (exists)"
  else
    mkdir -p "$(dirname "$2")"
    cp "$1" "$2"
    echo "created $2"
  fi
}

# Create .agents/stack.json with auto-detected commands if missing
if [[ -e ".agents/stack.json" ]]; then
  echo "skip    .agents/stack.json (exists)"
else
  mkdir -p .agents
  python3 -I - "$ROOT" "$T/stack.json" ".agents/stack.json" <<'PY'
import json, os, sys
root, tmpl, dest = sys.argv[1], sys.argv[2], sys.argv[3]
cfg = json.load(open(tmpl))

pkg = os.path.join(root, "package.json")
pyproject = os.path.join(root, "pyproject.toml")
gomod = os.path.join(root, "go.mod")
cargo = os.path.join(root, "Cargo.toml")

if os.path.exists(pkg):
    try:
        scripts = json.load(open(pkg)).get("scripts") or {}
    except ValueError:
        scripts = {}
    cmds = {}
    if "typecheck" in scripts:
        cmds["typecheck"] = "npm run typecheck"
    elif "check" in scripts:
        cmds["typecheck"] = "npm run check"
    if "lint" in scripts:
        cmds["lint"] = "npm run lint"
    if "test" in scripts:
        cmds["test"] = "npm test"
    if cmds:
        cfg["commands"] = cmds
elif os.path.exists(pyproject):
    cfg["commands"] = {"typecheck": "mypy .", "lint": "ruff check .", "test": "pytest"}
elif os.path.exists(gomod):
    cfg["commands"] = {"typecheck": "go vet ./...", "lint": "go vet ./...", "test": "go test ./..."}
elif os.path.exists(cargo):
    cfg["commands"] = {"typecheck": "cargo check", "lint": "cargo clippy", "test": "cargo test"}

with open(dest, "w") as f:
    json.dump(cfg, f, indent=2)
    f.write("\n")
PY
  echo "created .agents/stack.json (auto-detected commands)"
fi

copy_if_missing "$T/spec-template.md" vault/specs/_template.md
copy_if_missing "$T/goal-template.md" vault/goals/_template.md
mkdir -p vault/changelog vault/architecture

touch .gitignore
if grep -q 'rich-plugin ---' .gitignore; then
  echo "skip    .gitignore (block already present)"
else
  { echo; cat "$T/gitignore.add"; } >> .gitignore
  echo "updated .gitignore"
fi

# GEMINI.md: add active guardrail block once between markers, keeping existing rules & /learn entries.
if [[ ! -f GEMINI.md ]]; then
  { echo "# Project Guardrails"; echo; cat "$T/GEMINI.block.md"; } > GEMINI.md
  echo "created GEMINI.md (added RichPlugin active guardrails)"
elif ! grep -q 'rich-plugin:start' GEMINI.md; then
  { echo; cat "$T/GEMINI.block.md"; } >> GEMINI.md
  echo "updated GEMINI.md (appended RichPlugin active guardrails)"
else
  echo "skip    GEMINI.md (guardrail block already present)"
fi

# Create RICHPLUGIN.md if missing (preserves user notes if it already exists; worker.py updates the status block)
if [[ ! -f "RICHPLUGIN.md" ]]; then
  SYNC_MODE="copied"
  [[ -L ".agents/plugins/rich-plugin" ]] && SYNC_MODE="symlinked (auto-syncs on \`richplugin --sync\`)"
  PLUGINS_LIST="rich-plugin"
  [[ -e ".agents/plugins/ecc" ]] && PLUGINS_LIST="$PLUGINS_LIST, ecc"
  [[ -e ".agents/plugins/ponytail" ]] && PLUGINS_LIST="$PLUGINS_LIST, ponytail"
  [[ -e ".agents/plugins/ui-ux-pro-max" ]] && PLUGINS_LIST="$PLUGINS_LIST, ui-ux-pro-max"
  cat > RICHPLUGIN.md <<EOF
# RichPlugin — Project Worker Guide & Status

This project is plugged into **RichPlugin** (Antigravity + AI/ML API sandboxed workers).

- **Active plugins:** \`$PLUGINS_LIST\`
- **Sync mode:** $SYNC_MODE
- **Project checks config:** \`.agents/stack.json\`
- **Shared API config:** \`~/.config/rich-plugin/env\` (optional per-project override in \`.env\`)

## Quick Commands
- Verify workers anytime: \`python3 .agents/plugins/rich-plugin/scripts/worker.py --self-test\`
- Inspect resolved config: \`python3 .agents/plugins/rich-plugin/scripts/worker.py --dry-run-config\`
- Sync all plugins across projects: \`richplugin --sync\`

## Live Worker Status

<!-- richplugin:status:start -->
**Worker Status:** ⏳ Pending self-test — run \`python3 .agents/plugins/rich-plugin/scripts/worker.py --self-test\`
<!-- richplugin:status:end -->
EOF
  echo "created RICHPLUGIN.md"
else
  echo "skip    RICHPLUGIN.md (exists; live status block will be refreshed)"
fi

GLOBAL_ENV="$HOME/.config/rich-plugin/env"
if [[ ! -f "$GLOBAL_ENV" ]]; then
  echo "note    AI/ML API config not found at $GLOBAL_ENV"
  echo "        copy $T/env.example to $GLOBAL_ENV and set AIMLAPI_API_KEY"
else
  echo "ok      AI/ML API config present ($GLOBAL_ENV)"
fi

if [[ "$SKIP_TEST" == "0" && -x "$PLUGIN/scripts/worker.py" ]]; then
  echo "running worker self-test..."
  python3 "$PLUGIN/scripts/worker.py" --self-test || echo "warn    worker self-test failed (check RICHPLUGIN.md and ~/.config/rich-plugin/env)"
fi

echo "done"
