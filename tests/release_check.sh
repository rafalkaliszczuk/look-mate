#!/bin/sh
set -eu

repo_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
candidate_ref=${1:-HEAD}
candidate_sha=$(git -C "$repo_root" rev-parse "$candidate_ref^{commit}")
output_dir=${2:-"$repo_root/dist/release-check-$candidate_sha"}

if [ -n "$(git -C "$repo_root" status --porcelain=v1)" ]; then
  echo 'Release verification requires a clean candidate checkout.' >&2
  exit 1
fi

tmp_dir=$(mktemp -d "${TMPDIR:-/tmp}/look-mate-release-check.XXXXXX")
trap 'rm -rf "$tmp_dir"' EXIT HUP INT TERM

source_dir="$tmp_dir/source"
repeat_source_dir="$tmp_dir/repeat-source"
repeat_output_dir="$tmp_dir/repeat-dist"
source_date_epoch=$(git -C "$repo_root" show -s --format=%ct "$candidate_sha")
mkdir -p "$source_dir" "$output_dir"
mkdir -p "$repeat_source_dir" "$repeat_output_dir"
git -C "$repo_root" archive "$candidate_sha" | tar -x -C "$source_dir"
git -C "$repo_root" archive "$candidate_sha" | tar -x -C "$repeat_source_dir"
candidate_version=$(.venv/bin/python -c 'import sys, tomllib; from pathlib import Path; print(tomllib.loads(Path(sys.argv[1]).read_text())["project"]["version"])' "$source_dir/pyproject.toml")
SOURCE_DATE_EPOCH="$source_date_epoch" uv build "$source_dir" --out-dir "$output_dir" --no-build-logs
SOURCE_DATE_EPOCH="$source_date_epoch" uv build "$repeat_source_dir" --out-dir "$repeat_output_dir" --no-build-logs

wheel=
sdist=
for artifact in "$output_dir"/*; do
  case "$artifact" in
    *.whl) wheel=$artifact ;;
    *.tar.gz) sdist=$artifact ;;
  esac
done
test -n "$wheel"
test -n "$sdist"
repeat_wheel=
repeat_sdist=
for artifact in "$repeat_output_dir"/*; do
  case "$artifact" in
    *.whl) repeat_wheel=$artifact ;;
    *.tar.gz) repeat_sdist=$artifact ;;
  esac
done
test -n "$repeat_wheel"
test -n "$repeat_sdist"

.venv/bin/python "$repo_root/tests/normalize_sdist.py" "$sdist" "$source_date_epoch"
.venv/bin/python "$repo_root/tests/normalize_sdist.py" "$repeat_sdist" "$source_date_epoch"

sh "$repo_root/tests/install_distribution.sh" "$wheel" "$candidate_version"
sh "$repo_root/tests/install_distribution.sh" "$sdist" "$candidate_version"

hash_artifact() {
  .venv/bin/python -c 'import hashlib, pathlib, sys; p = pathlib.Path(sys.argv[1]); print(hashlib.sha256(p.read_bytes()).hexdigest())' "$1"
}

if [ "$(hash_artifact "$wheel")" != "$(hash_artifact "$repeat_wheel")" ]; then
  echo 'Repeated clean wheel builds differ for the same candidate SHA.' >&2
  exit 1
fi
if [ "$(hash_artifact "$sdist")" != "$(hash_artifact "$repeat_sdist")" ]; then
  echo 'Repeated normalized source builds differ for the same candidate SHA.' >&2
  exit 1
fi

report="$output_dir/release-check.txt"
{
  printf 'Target repository: https://github.com/rafalkaliszczuk/look-mate\n'
  printf 'Candidate SHA: %s\n' "$candidate_sha"
  printf 'Version: %s\n' "$candidate_version"
  printf 'Python: 3.11, 3.12 (wheel and sdist in separate environments)\n'
  printf 'Wheel: %s\nSHA-256: %s\n' "$wheel" "$(hash_artifact "$wheel")"
  printf 'Sdist: %s\nSHA-256: %s\n' "$sdist" "$(hash_artifact "$sdist")"
  printf 'Reproducibility: two clean builds matched with SOURCE_DATE_EPOCH=%s\n' "$source_date_epoch"
  printf 'Checks: clean and violating examples, parser and configuration JSON, CLI explanation, installed regression\n'
  printf 'PyPI publishing access: not verified; credentials were not inspected\n'
  printf 'Result: passed\n'
} | tee "$report"
