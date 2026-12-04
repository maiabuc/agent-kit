#!/usr/bin/env bash
# Remove agent-kit symlinks (only those pointing into this repo or ~/.config/agent-kit)
# and restore the latest .bak.* backup of each. Usage: scripts/uninstall.sh [--dry-run]
set -euo pipefail

KIT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
CFG="${XDG_CONFIG_HOME:-$HOME/.config}"
AK="$CFG/agent-kit"
DRY=0

case ${1:-} in
  "") ;;
  --dry-run) DRY=1 ;;
  -h|--help) sed -n '2,3p' "$0"; exit 0 ;;
  *) echo "unknown option: $1" >&2; exit 2 ;;
esac

run() { if (( DRY )); then echo "[dry-run] $*"; else "$@"; fi; }
changed=0

unlink_ours() {
  local dst=$1 target latest
  [[ -L $dst ]] || return 0
  target=$(readlink "$dst")
  [[ $target == "$KIT"/* || $target == "$AK"/* ]] || return 0
  run rm "$dst"
  echo "removed  $dst"
  latest=$(compgen -G "$dst.bak.*" | sort | tail -n 1 || true)
  if [[ -n $latest ]]; then
    run mv "$latest" "$dst"
    echo "restored $dst <- $latest"
  fi
  changed=1
}

unlink_ours "$CFG/opencode/AGENTS.md"
unlink_ours "$HOME/.claude/CLAUDE.md"
unlink_ours "$CFG/opencode/plugins/agent-kit.js"
dry_flag=()
(( DRY )) && dry_flag=(--dry-run)
hooks_out=$(python3 "$KIT/scripts/memory_hook.py" claude-settings remove "${dry_flag[@]}")
if [[ -n $hooks_out ]]; then echo "$hooks_out"; changed=1; fi
for base in "$HOME/.agents/skills" "$HOME/.claude/skills"; do
  [[ -d $base ]] || continue
  for dst in "$base"/*; do unlink_ours "$dst"; done
done

(( changed )) || echo "agent-kit: nothing to uninstall."
echo "kept: $AK (rendered rules, .env) and any opencode.json; delete by hand if wanted."
