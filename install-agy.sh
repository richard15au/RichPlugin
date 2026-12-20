#!/usr/bin/env bash
# Plug RichPlugin (Antigravity + OmniRoute), ECC, and Ponytail into the CURRENT project only.
#
# Usage (run inside any project directory):
#   richplugin                # install rich-plugin + ECC + Ponytail + scaffold .agents/stack.json & vault/
#   richplugin --no-ecc       # skip ECC
#   richplugin --no-ponytail  # skip Ponytail
#   richplugin --remove       # unplug rich-plugin, ecc, and ponytail from this project
#   richplugin --dir PATH     # target a specific project directory instead of $PWD
set -euo pipefail

SCRIPT_PATH="$(readlink -f "${BASH_SOURCE[0]}")"
REPO_DIR="$(cd "$(dirname "$SCRIPT_PATH")" && pwd)"
SRC="$REPO_DIR/plugins/rich-plugin-agy"
CACHE_DIR="$HOME/.local/share/rich-plugin"
ECC_CACHE="$CACHE_DIR/ecc"
PONYTAIL_CACHE="$CACHE_DIR/ponytail"
ENV_DIR="$HOME/.config/rich-plugin"
ENV_FILE="$ENV_DIR/env"

WITH_ECC=1
WITH_PONYTAIL=1
REMOVE=0
TARGET_DIR="$PWD"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --ecc|--with-ecc) WITH_ECC=1; shift ;;
    --no-ecc) WITH_ECC=0; shift ;;
    --ponytail|--with-ponytail) WITH_PONYTAIL=1; shift ;;
    --no-ponytail) WITH_PONYTAIL=0; shift ;;
    --remove|--uninstall) REMOVE=1; shift ;;
    --dir) TARGET_DIR="${2:?missing path after --dir}"; shift 2 ;;
    -h|--help)
      sed -n '2,10p' "$SCRIPT_PATH" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *) echo "Unknown option: $1 (use --help)" >&2; exit 1 ;;
  esac
done

TARGET_DIR="$(cd "$TARGET_DIR" && pwd)"
PLUGINS_DIR="$TARGET_DIR/.agents/plugins"

if [[ "$REMOVE" == "1" ]]; then
  rm -rf "$PLUGINS_DIR/rich-plugin" "$PLUGINS_DIR/ecc" "$PLUGINS_DIR/ponytail"
  echo "removed rich-plugin, ecc, and ponytail from $PLUGINS_DIR"
  exit 0
fi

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
  if [[ -d "$TARGET_DIR/.git" ]]; then
    touch "$TARGET_DIR/.gitignore"
    if ! grep -qxF ".agents/plugins/$name" "$TARGET_DIR/.gitignore"; then
      echo ".agents/plugins/$name" >> "$TARGET_DIR/.gitignore"
      echo "updated .gitignore (ignored .agents/plugins/$name)"
    fi
  fi
}

# 1. Install rich-plugin into <project>/.agents/plugins/rich-plugin
mkdir -p "$PLUGINS_DIR"
rm -rf "$PLUGINS_DIR/rich-plugin"
cp -R "$SRC" "$PLUGINS_DIR/rich-plugin"
chmod +x "$PLUGINS_DIR/rich-plugin/scripts/init.sh" \
         "$PLUGINS_DIR/rich-plugin/scripts/notify.sh" \
         "$PLUGINS_DIR/rich-plugin/scripts/omniroute_worker.py"
echo "plugged in $PLUGINS_DIR/rich-plugin"

# 2. Plug in ECC (symlinked from local cache)
if [[ "$WITH_ECC" == "1" ]]; then
  link_cached_plugin "ecc" "$ECC_CACHE" "https://github.com/affaan-m/ECC.git"
fi

# 3. Plug in Ponytail (symlinked from local cache)
if [[ "$WITH_PONYTAIL" == "1" ]]; then
  link_cached_plugin "ponytail" "$PONYTAIL_CACHE" "https://github.com/DietrichGebert/ponytail.git"
fi

# 4. Ensure shared OmniRoute env template exists (still overridable by project .env)
mkdir -p "$ENV_DIR"
chmod 700 "$ENV_DIR"
if [[ ! -f "$ENV_FILE" ]]; then
  cp "$SRC/templates/env.example" "$ENV_FILE"
  chmod 600 "$ENV_FILE"
  echo "created $ENV_FILE (edit once with your OmniRoute URL, key, and model)"
fi

# 5. Run project init if inside a git repo
if git -C "$TARGET_DIR" rev-parse --show-toplevel >/dev/null 2>&1; then
  bash "$PLUGINS_DIR/rich-plugin/scripts/init.sh" "$TARGET_DIR"
else
  echo "note    not a git repo yet; run 'git init' then 'bash .agents/plugins/rich-plugin/scripts/init.sh'"
fi
