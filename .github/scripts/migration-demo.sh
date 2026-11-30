#!/usr/bin/env bash
# Migrate one demo project from one start commit with the program of this checkout (W 000090).
# The demo init also updates with --yes (W 000402).
# Usage: migration-demo.sh <start commit> <kit|init|replaces>
set -euo pipefail

kit=$(git rev-parse --show-toplevel)
start=$(git -C "$kit" rev-parse "$1")
demo=$2
dir=$(mktemp -d)
commit() { git -C "$dir" -c user.name=ci -c user.email=ci@example.invalid commit -q --allow-empty -m "$1"; }

case $demo in
  kit)
    git -C "$kit" worktree add -q --detach "$dir" "$start"
    repo=$(sed -n 's/^KIT_REPO = "\(.*\)"$/\1/p' "$dir"/src/*/project.py)
    config=specs.toml
    if [ -f "$dir/spezi.toml" ]; then config=spezi.toml; fi
    sed -i -e '/^repo = /d' -e '/^own = /d' "$dir/$config"
    printf '\n[upstream."%s"]\nref = "%s"\n' "$repo" "$start" >> "$dir/$config"
    ;;
  init|replaces)
    git -C "$dir" init -q
    git -C "$dir" remote add origin https://github.com/example/demo
    commit empty
    # init takes the kit at its highest tag, else at its default branch. A local clone with the
    # start commit as main and without tags gives init the kit at the start commit.
    source=$(mktemp -d)
    git clone -q --no-checkout --no-tags "$kit" "$source"
    git -C "$source" checkout -q -B main "$start"
    git -C "$source" tag -l | xargs -r git -C "$source" tag -d >/dev/null
    (cd "$dir" && GIT_CONFIG_COUNT=2 \
      GIT_CONFIG_KEY_0="url.$source.insteadOf" GIT_CONFIG_VALUE_0=https://github.com/frederikbeimgraben/spezi.git \
      GIT_CONFIG_KEY_1="url.$source.insteadOf" GIT_CONFIG_VALUE_1=https://github.com/frederikbeimgraben/specs.git \
      nix run "git+file://$kit?rev=$start" -- init --forge github --raw)
    ;;
  *)
    echo "unknown demo $demo; use kit, init or replaces" >&2
    exit 2
    ;;
esac

# replace_rule <number> <name> <title> <kit rule>: a project spec that replaces a rule of the kit.
replace_rule() {
  mkdir -p "$dir/specs/workflow/specs/process"
  cat > "$dir/specs/workflow/specs/process/$1_$2.md" <<EOF
---
id: "$1"
title: $3
kind: workflow
status: approved
owner: ci
updated: 2026-11-29
replaces:
  - "github.com/frederikbeimgraben/spezi:$4"
implementation: null
scope:
  - specs/
---

# $3

A change must start as a spec, except an operational action.

Reason: The demo replaces a rule of the kit.

Test: Review.
EOF
}

git -C "$dir" add -A
commit start
if [ "$demo" = init ]; then
  # W 000402: spezi update --yes in a copy of the demo, before its migration. The kit on GitHub
  # comes from this checkout, so that the update takes the commit of the pull request.
  update=$(mktemp -d)
  cp -a "$dir/." "$update"
  head=$(git -C "$kit" rev-parse HEAD)
  (cd "$update" && GIT_CONFIG_COUNT=1 \
    GIT_CONFIG_KEY_0="url.$kit.insteadOf" GIT_CONFIG_VALUE_0=https://github.com/frederikbeimgraben/spezi.git \
    nix run "$kit" -- update kit "$head" --yes --raw)
  git -C "$update" add -A
  commit_update() { git -C "$update" -c user.name=ci -c user.email=ci@example.invalid commit -q --allow-empty -m "$1"; }
  commit_update updated
  (cd "$update" && nix run "$kit" -- install --raw)
  changed=$(git -C "$update" status --porcelain)
  if [ -n "$changed" ]; then
    echo "spezi install changed files after spezi update:" >&2
    echo "$changed" >&2
    exit 1
  fi
fi
if [ "$demo" = replaces ]; then
  (cd "$dir" && nix run "$kit" -- install --raw)
  git -C "$dir" add -A
  commit migrated-once
  replace_rule 000001 spec-first "A change starts as a spec" 000002
  replace_rule 000002 change-process "A change goes through a pull request" 000003
  git -C "$dir" add -A
fi
(cd "$dir" && nix run "$kit" -- install --raw)
git -C "$dir" add -A
commit migrated
(cd "$dir" && nix run "$kit" -- install --raw)
changed=$(git -C "$dir" status --porcelain)
if [ -n "$changed" ]; then
  echo "the second install changed files:" >&2
  echo "$changed" >&2
  exit 1
fi
