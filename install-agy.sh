#!/usr/bin/env bash
# Plug RichPlugin (Antigravity + OmniRoute) and optionally ECC into the CURRENT project only.
#
# Usage (run inside any project directory):
#   richplugin                # install rich-plugin + ECC + scaffold .agents/stack.json & vault/
#   richplugin --no-ecc       # install rich-plugin only (skip ECC)
#   richplugin --remove       # unplug rich-plugin and ecc from this project
#   richplugin --dir PATH     # target a specific project directory instead of $PWD
set -euo pipefail

SCRIPT_PATH="$(readlink -f "${BASH_SOURCE[0]}")"
REPO_DIR="$(cd "$(dirname "$SCRIPT_PATH")" && pwd)"
SRC="$REPO_DIR/plugins/rich-plugin-agy"
ECC_CACHE="$HOME/.local/share/rich-plugin/ecc"
ENV_DIR="$HOME/.config/rich-plugin"
ENV_FILE="$ENV_DIR/env"

WITH_ECC=1
REMOVE=0
TARGET_DIR="$PWD"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --ecc|--with-ecc) WITH_ECC=1; shift ;;
    --no-ecc) WITH_ECC=0; shift ;;
    --remove|--uninstall) REMOVE=1; shift ;;
    --dir) TARGET_DIR="${2:?missing path after --dir}"; shift 2 ;;
    -h|--help)
      sed -n '2,9p' "$SCRIPT_PATH" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *) echo "Unknown option: $1 (use --help)" >&2; exit 1 ;;
  esac
done

TARGET_DIR="$(cd "$TARGET_DIR" && pwd)"
PLUGINS_DIR="$TARGET_DIR/.agents/plugins"

if [[ "$REMOVE" == "1" ]]; then
  rm -rf "$PLUGINS_DIR/rich-plugin" "$PLUGINS_DIR/ecc"
  echo "removed rich-plugin and ecc from $PLUGINS_DIR"
  exit 0
fi

# 1. Install rich-plugin into <project>/.agents/plugins/rich-plugin
mkdir -p "$PLUGINS_DIR"
rm -rf "$PLUGINS_DIR/rich-plugin"
cp -R "$SRC" "$PLUGINS_DIR/rich-plugin"
chmod +x "$PLUGINS_DIR/rich-plugin/scripts/init.sh" \
         "$PLUGINS_DIR/rich-plugin/scripts/notify.sh" \
         "$PLUGINS_DIR/rich-plugin/scripts/omniroute_worker.py"
echo "plugged in $PLUGINS_DIR/rich-plugin"

# 2. Optionally plug in ECC for this project only (symlinked from local cache so it's instant)
if [[ "$WITH_ECC" == "1" ]]; then
  if [[ ! -d "$ECC_CACHE" ]]; then
    echo "downloading ECC cache to $ECC_CACHE ..."
    mkdir -p "$(dirname "$ECC_CACHE")"
    git clone --depth 1 https://github.com/affaan-m/ECC.git "$ECC_CACHE"
  fi
  rm -rf "$PLUGINS_DIR/ecc"
  ln -s "$ECC_CACHE" "$PLUGINS_DIR/ecc"
  echo "plugged in $PLUGINS_DIR/ecc -> $ECC_CACHE"
  # Keep symlinked ECC out of git commits in the target project
  if [[ -d "$TARGET_DIR/.git" ]]; then
    touch "$TARGET_DIR/.gitignore"
    if ! grep -qxF ".agents/plugins/ecc" "$TARGET_DIR/.gitignore"; then
      echo ".agents/plugins/ecc" >> "$TARGET_DIR/.gitignore"
      echo "updated .gitignore (ignored .agents/plugins/ecc)"
    fi
  fi
fi

# 3. Ensure shared OmniRoute env template exists (still overridable by project .env)
mkdir -p "$ENV_DIR"
chmod 700 "$ENV_DIR"
if [[ ! -f "$ENV_FILE" ]]; then
  cp "$SRC/templates/env.example" "$ENV_FILE"
  chmod 600 "$ENV_FILE"
  echo "created $ENV_FILE (edit once with your OmniRoute URL, key, and model)"
fi

# 4. Run project init if inside a git repo
if git -C "$TARGET_DIR" rev-parse --show-toplevel >/dev/null 2>&1; then
  bash "$PLUGINS_DIR/rich-plugin/scripts/init.sh" "$TARGET_DIR"
else
  echo "note    not a git repo yet; run 'git init' then 'bash .agents/plugins/rich-plugin/scripts/init.sh'"
fi
