#!/bin/sh
set -eu

repo_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
candidate_sha=$(git -C "$repo_root" rev-parse HEAD)
output_dir=${1:-"$repo_root/dist/release-check-$candidate_sha"}

if [ -n "$(git -C "$repo_root" status --porcelain=v1)" ]; then
  echo 'Release verification requires a clean candidate checkout.' >&2
  exit 1
fi

candidate_version=$(.venv/bin/python -c 'import tomllib; from pathlib import Path; print(tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"])')
tmp_dir=$(mktemp -d "${TMPDIR:-/tmp}/look-mate-release-check.XXXXXX")
trap 'rm -rf "$tmp_dir"' EXIT HUP INT TERM

source_dir="$tmp_dir/source"
mkdir -p "$source_dir" "$output_dir"
git -C "$repo_root" archive "$candidate_sha" | tar -x -C "$source_dir"
uv build "$source_dir" --out-dir "$output_dir"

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

sh "$repo_root/tests/install_distribution.sh" "$wheel" "$candidate_version"
sh "$repo_root/tests/install_distribution.sh" "$sdist" "$candidate_version"

hash_artifact() {
  .venv/bin/python -c 'import hashlib, pathlib, sys; p = pathlib.Path(sys.argv[1]); print(hashlib.sha256(p.read_bytes()).hexdigest())' "$1"
}

report="$output_dir/release-check.txt"
{
  printf 'Target repository: https://github.com/rafalkaliszczuk/look-mate\n'
  printf 'Candidate SHA: %s\n' "$candidate_sha"
  printf 'Version: %s\n' "$candidate_version"
  printf 'Python: 3.11, 3.12 (wheel and sdist in separate environments)\n'
  printf 'Wheel: %s\nSHA-256: %s\n' "$wheel" "$(hash_artifact "$wheel")"
  printf 'Sdist: %s\nSHA-256: %s\n' "$sdist" "$(hash_artifact "$sdist")"
  printf 'PyPI publishing access: not verified; credentials were not inspected\n'
  printf 'Result: passed\n'
} | tee "$report"
