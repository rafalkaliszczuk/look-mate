#!/bin/sh
set -eu

repo_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
candidate_rev=$(git -C "$repo_root" rev-parse HEAD)
tmp_dir=$(mktemp -d "${TMPDIR:-/tmp}/look-mate-consumer.XXXXXX")
trap 'rm -rf "$tmp_dir"' EXIT HUP INT TERM

consumer_repo="$tmp_dir/consumer"
mkdir -p "$consumer_repo/views"
git -C "$consumer_repo" init -q

cat > "$consumer_repo/.pre-commit-config.yaml" <<EOF
repos:
  - repo: "$repo_root"
    rev: "$candidate_rev"
    hooks:
      - id: look-mate
EOF

clean_file="$consumer_repo/views/clean sample.lkml"
notes_file="$consumer_repo/notes.txt"
cp "$repo_root/examples/clean.view.lkml" "$clean_file"
git -C "$consumer_repo" add .pre-commit-config.yaml "$clean_file"

run_hook() {
  expected_status=$1
  expected_text=$2

  if output=$(cd "$consumer_repo" && pre-commit run --show-diff-on-failure 2>&1); then
    actual_status=0
  else
    actual_status=$?
  fi

  printf '%s\n' "$output"
  if [ "$actual_status" -ne "$expected_status" ]; then
    echo "Expected pre-commit status $expected_status, got $actual_status." >&2
    return 1
  fi
  if [ -n "$expected_text" ] && ! printf '%s\n' "$output" | grep -F "$expected_text" >/dev/null; then
    echo "Expected pre-commit output to contain: $expected_text" >&2
    return 1
  fi
}

echo 'Checking a clean staged LookML file with a space in its path.'
run_hook 0 Passed

echo 'Checking that an unrelated staged file type is ignored.'
git -C "$consumer_repo" rm --cached -q -- views/clean\ sample.lkml
cp "$repo_root/examples/bad.view.lkml" "$notes_file"
git -C "$consumer_repo" add "$notes_file"
run_hook 0 Skipped

echo 'Checking that a staged LookML violation fails.'
cp "$repo_root/examples/bad.view.lkml" "$clean_file"
git -C "$consumer_repo" add "$clean_file"
run_hook 1 M001

echo 'Checking that the corrected staged LookML file passes.'
cp "$repo_root/examples/clean.view.lkml" "$clean_file"
git -C "$consumer_repo" add "$clean_file"
run_hook 0 Passed

echo "Consumer hook checks passed for candidate $candidate_rev."
