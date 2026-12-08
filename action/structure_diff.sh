#!/usr/bin/env bash
set -euo pipefail

work="${RUNNER_TEMP:-$(mktemp -d)}/motif-viewer-structure"
rm -rf "$work"
mkdir -p "$work"
read -r -a references <<< "${MOTIF_AGENTS:?action/structure_diff.sh: agents: input is empty}"
options=()
if [ "${MOTIF_ALL_FUNCTIONS:-false}" = "true" ]; then
  options+=(--all-functions)
fi
python="${MOTIF_PYTHON:-python}"
export PYTHONPATH="${MOTIF_VIEWER_SOURCE:?action/structure_diff.sh: MOTIF_VIEWER_SOURCE: not set}${PYTHONPATH:+:$PYTHONPATH}"
marker="<!-- motif-viewer:structure-diff -->"

motif_viewer() {
  "$python" -m motif.viewer "$@"
}
empty_manifest='{"schema_version": "1", "generated_at": null, "version": null, "agents": [], "nodes": [], "slots": [], "edges": [], "diagnostics": []}'

build_manifest() {
  (cd "$1" && motif_viewer manifest "${@:3}" "${options[@]}" -o "$2")
}

build_base_manifest() {
  local present=()
  for reference in "${references[@]}"; do
    if build_manifest "$1" /dev/null "$reference" 2> /dev/null; then
      present+=("$reference")
    else
      echo "::notice::action/structure_diff.sh: $reference does not load on the base commit; its nodes count as added"
    fi
  done
  if [ "${#present[@]}" -eq 0 ] || ! build_manifest "$1" "$2" "${present[@]}"; then
    printf '%s\n' "$empty_manifest" > "$2"
  fi
}

build_manifest "$PWD" "$work/new.json" "${references[@]}"

base="${MOTIF_BASE_SHA:-}"
if [ -n "$base" ]; then
  prefix="$(git rev-parse --show-prefix)"
  if { git cat-file -e "$base^{commit}" 2> /dev/null \
      || git fetch --quiet --no-tags --depth=1 origin "$base"; } \
    && git worktree add --quiet --detach "$work/base" "$base"; then
    build_base_manifest "$work/base/$prefix" "$work/old.json"
    git worktree remove --force "$work/base"
  else
    echo "::warning::action/structure_diff.sh: $base: cannot check out the base commit; comparing with an empty manifest"
    printf '%s\n' "$empty_manifest" > "$work/old.json"
  fi
else
  printf '%s\n' "$empty_manifest" > "$work/old.json"
fi

motif_viewer diff "$work/old.json" "$work/new.json" --format markdown -o "$work/comment.md"
motif_viewer diff "$work/old.json" "$work/new.json" --format json -o "$work/diff.json"
changed=false
if grep -q '"changed": true' "$work/diff.json"; then
  changed=true
fi

if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  cat "$work/comment.md" >> "$GITHUB_STEP_SUMMARY"
fi
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  {
    echo "changed=$changed"
    echo "markdown=$work/comment.md"
    echo "manifest=$work/new.json"
  } >> "$GITHUB_OUTPUT"
fi

pull_request="${MOTIF_PULL_REQUEST:-}"
if [ "${MOTIF_COMMENT:-true}" != "true" ] || [ -z "$pull_request" ]; then
  exit 0
fi
comments="repos/$GITHUB_REPOSITORY/issues/$pull_request/comments"
existing="$(gh api "$comments?per_page=100" --paginate \
  --jq ".[] | select(.body | startswith(\"$marker\")) | .id" | head -n 1)" || existing=""
if [ -n "$existing" ]; then
  gh api -X PATCH "repos/$GITHUB_REPOSITORY/issues/comments/$existing" -F "body=@$work/comment.md" > /dev/null \
    || echo "::warning::action/structure_diff.sh: could not update the pull request comment"
elif [ "$changed" = "true" ]; then
  gh api -X POST "$comments" -F "body=@$work/comment.md" > /dev/null \
    || echo "::warning::action/structure_diff.sh: could not comment on the pull request"
fi
