#!/usr/bin/env bash
# Run a built program in an empty git repository (W 000401).
# Usage: empty-project.sh <path of the program>
set -euo pipefail

spezi="$1"
dir="$(mktemp -d)"
git -C "$dir" init -q
cd "$dir"
"$spezi" init -y --forge github --raw
"$spezi" check --raw
for file in specs/.templates/TEMPLATE.md .claude/skills/spezi-write/SKILL.md; do
  if [ ! -f "$file" ]; then
    echo "init did not write $file" >&2
    exit 1
  fi
done
