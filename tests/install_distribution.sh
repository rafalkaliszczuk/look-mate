#!/bin/sh
set -eu

distribution=${1:?Usage: sh tests/install_distribution.sh path/to/distribution expected-version}
expected_version=${2:?Usage: sh tests/install_distribution.sh path/to/distribution expected-version}
repo_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
case "$distribution" in
  /*) ;;
  *) distribution="$repo_root/$distribution" ;;
esac
test -f "$distribution"

tmp_dir=$(mktemp -d "${TMPDIR:-/tmp}/look-mate-distribution.XXXXXX")
trap 'rm -rf "$tmp_dir"' EXIT HUP INT TERM

for python_version in 3.11 3.12; do
  env_dir="$tmp_dir/python-$python_version"
  uv venv --python "$python_version" "$env_dir"
  uv pip install --python "$env_dir/bin/python" "$distribution"

  (
    cd "$tmp_dir"
    cli="$env_dir/bin/look-mate"
    "$env_dir/bin/python" "$repo_root/tests/release_artifact_smoke.py" \
      "$cli" "$expected_version" "$repo_root"
    "$env_dir/bin/python" "$repo_root/tests/wheel_regression.py" \
      "$cli" \
      "$repo_root/tests/fixtures/issue31/users_before.view.lkml" \
      "$repo_root/tests/fixtures/issue31/users_second_primary_key.view.lkml"
  )
done

case "$distribution" in
  *.whl)
    env_dir="$tmp_dir/python-3.10"
    uv venv --python 3.10 "$env_dir"
    if uv pip install --no-deps --python "$env_dir/bin/python" "$distribution"; then
      echo 'Python 3.10 unexpectedly accepted the wheel.' >&2
      exit 1
    fi
    echo 'Python 3.10 correctly rejected the wheel.'
    ;;
esac
