#!/usr/bin/env bash
# Install agent-kit: render the global rules, link them and the skills into each harness.
# Usage: scripts/install.sh [--memory-dir PATH] [--dry-run]
set -euo pipefail

KIT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
CFG="${XDG_CONFIG_HOME:-$HOME/.config}"
AK="$CFG/agent-kit"
RULES="$AK/AGENTS.md"
MEMORY_DIR="$HOME/memory"
DRY=0
STAMP=$(date +%Y%m%d%H%M%S)
declare -a SUMMARY=()

while [[ $# -gt 0 ]]; do
  case $1 in
    --memory-dir) MEMORY_DIR=${2:?--memory-dir needs a path}; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    -h|--help) sed -n '2,3p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

MEMORY_DIR=${MEMORY_DIR/#\~/$HOME}
if [[ ! -f $MEMORY_DIR/preferences.md ]]; then
  echo "error: $MEMORY_DIR/preferences.md not found. Clone the memory repo or pass --memory-dir PATH." >&2
  exit 1
fi
MEMORY_DIR=$(cd "$MEMORY_DIR" && pwd)

note() { SUMMARY+=("$1"); }
info() { echo "note: $1" >&2; }
run() { if (( DRY )); then echo "[dry-run] $*"; else "$@"; fi; }

# Write stdin to $1 only if the content differs (keeps re-runs no-ops).
write_if_changed() {
  local dst=$1 tmp
  tmp=$(mktemp)
  cat > "$tmp"
  if [[ -f $dst ]] && cmp -s "$tmp" "$dst"; then rm -f "$tmp"; return 1; fi
  if (( DRY )); then echo "[dry-run] write $dst"; rm -f "$tmp"; return 0; fi
  mkdir -p "$(dirname "$dst")"
  mv "$tmp" "$dst"
}

# Symlink $2 -> $1; back up anything else already at $2.
link() {
  local src=$1 dst=$2
  if [[ -L $dst && $(readlink "$dst") == "$src" ]]; then return 0; fi
  run mkdir -p "$(dirname "$dst")"
  if [[ -e $dst || -L $dst ]]; then
    run mv "$dst" "$dst.bak.$STAMP"
    note "backup  $dst -> $dst.bak.$STAMP"
  fi
  run ln -s "$src" "$dst"
  note "link    $dst -> $src"
}

# Render a template: replaces {{MEMORY_DIR}}, {{KIT_DIR}}, {{CODE_MODEL}}, {{CHEAP_MODEL}}.
render() {
  MEMORY_DIR=$MEMORY_DIR KIT_DIR=$KIT CODE=${code_model:-} CHEAP=${cheap_model:-} awk '{
    gsub(/\{\{MEMORY_DIR\}\}/, ENVIRON["MEMORY_DIR"]); gsub(/\{\{KIT_DIR\}\}/, ENVIRON["KIT_DIR"])
    gsub(/\{\{CODE_MODEL\}\}/, ENVIRON["CODE"]); gsub(/\{\{CHEAP_MODEL\}\}/, ENVIRON["CHEAP"]); print
  }' "$1"
}

# Read tiers.<tier>.model from models/routing.yaml (flat YAML, no parser needed).
tier_model() {
  awk -v tier="$1" '
    /^[^ #]/ { in_tiers = ($1 == "tiers:") }
    in_tiers && /^  [a-z_]+:/ { cur = $1; sub(":", "", cur) }
    in_tiers && cur == tier && /^    model:/ { print $2; exit }
  ' "$KIT/models/routing.yaml"
}

# 1. Render global rules.
code_model=$(tier_model code)
cheap_model=$(tier_model cheap)

if render "$KIT/templates/AGENTS.global.md.tmpl" | write_if_changed "$RULES"; then
  note "render  $RULES (memory: $MEMORY_DIR)"
fi

# 2. Link rules into each harness.
link "$RULES" "$CFG/opencode/AGENTS.md"
link "$RULES" "$HOME/.claude/CLAUDE.md"

# 3. Link skills (shared ~/.agents/skills is read by OpenCode; Claude Code reads ~/.claude/skills).
for dir in "$KIT"/skills/*/; do
  name=$(basename "$dir")
  link "$KIT/skills/$name" "$HOME/.agents/skills/$name"
  link "$KIT/skills/$name" "$HOME/.claude/skills/$name"
done

# 4. OpenCode config: create once, never overwrite.
oc="$CFG/opencode/opencode.json"
if [[ -e $oc ]]; then
  info "$oc exists, not touched; merge these keys by hand: \$schema, model=openrouter/$code_model, small_model=openrouter/$cheap_model, provider.openrouter.options.apiKey={env:OPENROUTER_API_KEY}, instructions=[$MEMORY_DIR/preferences.md]"
elif [[ -z $code_model || -z $cheap_model || $code_model == TBD || $cheap_model == TBD ]]; then
  info "$oc not created yet: fill tiers.code and tiers.cheap in models/routing.yaml, then re-run"
else
  render "$KIT/harnesses/opencode/opencode.json.tmpl" | write_if_changed "$oc" && note "render  $oc"
fi

# 5. Enforcement hooks: OpenCode plugin, Claude Code SessionStart/Stop hooks.
plugin="$AK/opencode/agent-kit.js"
if render "$KIT/harnesses/opencode/agent-kit.js.tmpl" | write_if_changed "$plugin"; then
  note "render  $plugin"
fi
link "$plugin" "$CFG/opencode/plugins/agent-kit.js"
dry_flag=()
(( DRY )) && dry_flag=(--dry-run)
while IFS= read -r line; do
  [[ -n $line ]] && note "${line#\[dry-run\] }"
done < <(python3 "$KIT/scripts/memory_hook.py" claude-settings add "${dry_flag[@]}")

# 6. Secrets file: create once with 600, never overwrite.
if [[ ! -e $AK/.env ]]; then
  run mkdir -p "$AK"
  run install -m 600 "$KIT/.env.example" "$AK/.env"
  note "create  $AK/.env (chmod 600): add OPENROUTER_API_KEY"
fi

if (( ${#SUMMARY[@]} == 0 )); then
  echo "agent-kit: already installed, nothing to do."
else
  (( DRY )) && echo "agent-kit: would do:" || echo "agent-kit: done:"
  printf '  %s\n' "${SUMMARY[@]}"
fi
