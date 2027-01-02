#!/usr/bin/env bash
# Plug RichPlugin (Antigravity + AI/ML API), ECC, Ponytail, and UI/UX Pro Max into the CURRENT project only.
# By default, plugins are symlinked so `richplugin --sync` updates every opted-in project at once.
#
# Usage (run inside any project directory):
#   richplugin                # symlink rich-plugin + ECC + Ponytail + UI/UX Pro Max, create RICHPLUGIN.md & run worker self-test
#   richplugin --sync         # pull latest RichPlugin, ECC, Ponytail, and UI/UX Pro Max (auto-updates all symlinked projects)
#   richplugin --check        # run worker self-test in current project and update RICHPLUGIN.md
#   richplugin --copy         # copy rich-plugin into .agents/plugins/ instead of symlinking
#   richplugin --no-ecc       # skip ECC
#   richplugin --no-ponytail  # skip Ponytail
#   richplugin --no-ui-ux     # skip UI/UX Pro Max
#   richplugin --skip-test    # skip the live worker self-test during install
#   richplugin --remove       # unplug rich-plugin, ecc, ponytail, and ui-ux-pro-max from this project
#   richplugin --dir PATH     # target a specific project directory instead of $PWD
set -euo pipefail

SCRIPT_PATH="$(readlink -f "${BASH_SOURCE[0]}")"
REPO_DIR="$(cd "$(dirname "$SCRIPT_PATH")" && pwd)"
SRC="$REPO_DIR/plugins/rich-plugin-agy"
CACHE_DIR="$HOME/.local/share/rich-plugin"
ECC_CACHE="$CACHE_DIR/ecc"
PONYTAIL_CACHE="$CACHE_DIR/ponytail"
UIUX_REPO_CACHE="$CACHE_DIR/ui-ux-pro-max-repo"
UIUX_PLUGIN_DIR="$CACHE_DIR/ui-ux-pro-max"
ENV_DIR="$HOME/.config/rich-plugin"
ENV_FILE="$ENV_DIR/env"

WITH_ECC=1
WITH_PONYTAIL=1
WITH_UIUX=1
USE_COPY=0
SKIP_TEST=0
DO_SYNC=0
DO_CHECK=0
REMOVE=0
TARGET_DIR="$PWD"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --ecc|--with-ecc) WITH_ECC=1; shift ;;
    --no-ecc) WITH_ECC=0; shift ;;
    --ponytail|--with-ponytail) WITH_PONYTAIL=1; shift ;;
    --no-ponytail) WITH_PONYTAIL=0; shift ;;
    --ui-ux|--with-ui-ux) WITH_UIUX=1; shift ;;
    --no-ui-ux) WITH_UIUX=0; shift ;;
    --copy) USE_COPY=1; shift ;;
    --skip-test) SKIP_TEST=1; shift ;;
    --sync|--update) DO_SYNC=1; shift ;;
    --check|--status) DO_CHECK=1; shift ;;
    --remove|--uninstall) REMOVE=1; shift ;;
    --dir) TARGET_DIR="${2:?missing path after --dir}"; shift 2 ;;
    -h|--help)
      sed -n '2,16p' "$SCRIPT_PATH" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *) echo "Unknown option: $1 (use --help)" >&2; exit 1 ;;
  esac
done

if [[ "$DO_SYNC" == "1" ]]; then
  echo "syncing RichPlugin ($REPO_DIR)..."
  git -C "$REPO_DIR" pull --ff-only origin main || echo "warn    could not fast-forward $REPO_DIR"
  for pair in "ecc:$ECC_CACHE" "ponytail:$PONYTAIL_CACHE" "ui-ux-pro-max:$UIUX_REPO_CACHE"; do
    name="${pair%%:*}"
    dir="${pair#*:}"
    if [[ -d "$dir/.git" ]]; then
      echo "syncing $name ($dir)..."
      git -C "$dir" pull --ff-only || echo "warn    could not fast-forward $name"
    fi
  done
  echo "sync complete — all symlinked projects now use the latest plugins"
  exit 0
fi

TARGET_DIR="$(cd "$TARGET_DIR" && pwd)"
PLUGINS_DIR="$TARGET_DIR/.agents/plugins"

if [[ "$DO_CHECK" == "1" ]]; then
  WORKER="$PLUGINS_DIR/rich-plugin/scripts/worker.py"
  [[ -f "$WORKER" ]] || WORKER="$SRC/scripts/worker.py"
  (cd "$TARGET_DIR" && python3 "$WORKER" --self-test)
  exit $?
fi

if [[ "$REMOVE" == "1" ]]; then
  rm -rf "$PLUGINS_DIR/rich-plugin" "$PLUGINS_DIR/ecc" "$PLUGINS_DIR/ponytail" "$PLUGINS_DIR/ui-ux-pro-max"
  echo "removed rich-plugin, ecc, ponytail, and ui-ux-pro-max from $PLUGINS_DIR"
  exit 0
fi

ensure_gitignored() {
  local entry="$1"
  if [[ -d "$TARGET_DIR/.git" ]]; then
    touch "$TARGET_DIR/.gitignore"
    if ! grep -qxF "$entry" "$TARGET_DIR/.gitignore"; then
      echo "$entry" >> "$TARGET_DIR/.gitignore"
      echo "updated .gitignore (ignored $entry)"
    fi
  fi
}

link_cached_plugin() {
  local name="$1"
  local cache="$2"
  local repo_url="$3"
  if [[ ! -d "$cache" ]]; then
    echo "downloading $name cache to $cache ..."
    mkdir -p "$(dirname "$cache")"
    git clone --depth 1 "$repo_url" "$cache"
  fi
  rm -rf "$PLUGINS_DIR/$name"
  ln -s "$cache" "$PLUGINS_DIR/$name"
  echo "plugged in $PLUGINS_DIR/$name -> $cache"
  ensure_gitignored ".agents/plugins/$name"
}

# 1. Plug in rich-plugin (symlinked by default for auto-sync; --copy for standalone)
mkdir -p "$PLUGINS_DIR"
rm -rf "$PLUGINS_DIR/rich-plugin"
chmod +x "$SRC/scripts/init.sh" "$SRC/scripts/notify.sh" "$SRC/scripts/worker.py" "$SRC/scripts/enforce_delegation.py"
if [[ "$USE_COPY" == "1" ]]; then
  cp -R "$SRC" "$PLUGINS_DIR/rich-plugin"
  echo "plugged in $PLUGINS_DIR/rich-plugin (copied)"
else
  ln -s "$SRC" "$PLUGINS_DIR/rich-plugin"
  echo "plugged in $PLUGINS_DIR/rich-plugin -> $SRC (auto-sync)"
  ensure_gitignored ".agents/plugins/rich-plugin"
fi

# 2. Plug in ECC (symlinked from local cache)
if [[ "$WITH_ECC" == "1" ]]; then
  link_cached_plugin "ecc" "$ECC_CACHE" "https://github.com/affaan-m/ECC.git"
fi

# 3. Plug in Ponytail (symlinked from local cache)
if [[ "$WITH_PONYTAIL" == "1" ]]; then
  link_cached_plugin "ponytail" "$PONYTAIL_CACHE" "https://github.com/DietrichGebert/ponytail.git"
fi

# 4. Plug in UI/UX Pro Max (Antigravity plugin wrapper over nextlevelbuilder/ui-ux-pro-max-skill)
if [[ "$WITH_UIUX" == "1" ]]; then
  if [[ ! -d "$UIUX_REPO_CACHE" ]]; then
    echo "downloading ui-ux-pro-max cache to $UIUX_REPO_CACHE ..."
    mkdir -p "$(dirname "$UIUX_REPO_CACHE")"
    git clone --depth 1 https://github.com/nextlevelbuilder/ui-ux-pro-max-skill.git "$UIUX_REPO_CACHE"
  fi
  mkdir -p "$UIUX_PLUGIN_DIR"
  cat > "$UIUX_PLUGIN_DIR/plugin.json" <<'JSON'
{
  "name": "ui-ux-pro-max",
  "repository": {
    "type": "git",
    "url": "https://github.com/nextlevelbuilder/ui-ux-pro-max-skill"
  }
}
JSON
  ln -sfn "$UIUX_REPO_CACHE/.claude/skills" "$UIUX_PLUGIN_DIR/skills"
  [[ -d "$UIUX_REPO_CACHE/src" ]] && ln -sfn "$UIUX_REPO_CACHE/src" "$UIUX_PLUGIN_DIR/src"
  rm -rf "$PLUGINS_DIR/ui-ux-pro-max"
  ln -s "$UIUX_PLUGIN_DIR" "$PLUGINS_DIR/ui-ux-pro-max"
  echo "plugged in $PLUGINS_DIR/ui-ux-pro-max -> $UIUX_PLUGIN_DIR"
  ensure_gitignored ".agents/plugins/ui-ux-pro-max"
fi

# 4. Ensure shared AI/ML API env template exists (still overridable by project .env)
mkdir -p "$ENV_DIR"
chmod 700 "$ENV_DIR"
if [[ ! -f "$ENV_FILE" ]]; then
  cp "$SRC/templates/env.example" "$ENV_FILE"
  chmod 600 "$ENV_FILE"
  echo "created $ENV_FILE (edit once with your AIMLAPI_API_KEY)"
fi

# 5. Run project init (scaffolds .agents/stack.json, vault/, RICHPLUGIN.md & verifies worker)
if git -C "$TARGET_DIR" rev-parse --show-toplevel >/dev/null 2>&1; then
  INIT_ARGS=("$TARGET_DIR")
  [[ "$SKIP_TEST" == "1" ]] && INIT_ARGS+=("--skip-test")
  bash "$PLUGINS_DIR/rich-plugin/scripts/init.sh" "${INIT_ARGS[@]}"
else
  echo "note    not a git repo yet; run 'git init' then 'bash .agents/plugins/rich-plugin/scripts/init.sh'"
fi
