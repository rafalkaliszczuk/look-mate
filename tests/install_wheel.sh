#!/bin/sh
set -eu

wheel=${1:?Usage: sh tests/install_wheel.sh path/to/look_mate.whl}
repo_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
case "$wheel" in
  /*) ;;
  *) wheel="$repo_root/$wheel" ;;
esac
test -f "$wheel"

tmp_dir=$(mktemp -d "${TMPDIR:-/tmp}/look-mate-wheel.XXXXXX")

for python_version in 3.11 3.12; do
  env_dir="$tmp_dir/python-$python_version"
  uv venv --python "$python_version" "$env_dir"
  uv pip install --python "$env_dir/bin/python" "$wheel"

  (
    cd "$tmp_dir"
    cli="$env_dir/bin/look-mate"

    if "$cli" lint "$repo_root/examples/clean.view.lkml"; then
      clean_status=0
    else
      clean_status=$?
    fi

    if "$cli" lint "$repo_root/examples/bad.view.lkml"; then
      bad_status=0
    else
      bad_status=$?
    fi

    if "$cli" explain M001; then
      explain_status=0
    else
      explain_status=$?
    fi

    printf 'Python %s CLI statuses: lint clean=%s, lint violations=%s, explain M001=%s\n' \
      "$python_version" "$clean_status" "$bad_status" "$explain_status"
    test "$clean_status" -eq 0
    test "$bad_status" -eq 1
    test "$explain_status" -eq 0

    "$env_dir/bin/python" "$repo_root/tests/wheel_regression.py" \
      "$cli" \
      "$repo_root/tests/fixtures/issue31/users_before.view.lkml" \
      "$repo_root/tests/fixtures/issue31/users_second_primary_key.view.lkml"

    "$env_dir/bin/python" "$repo_root/tests/review_cli_regression.py" "$cli"
  )
done

env_dir="$tmp_dir/python-3.10"
uv venv --python 3.10 "$env_dir"
if uv pip install --no-deps --python "$env_dir/bin/python" "$wheel"; then
  echo 'Python 3.10 unexpectedly accepted the wheel.' >&2
  exit 1
fi

echo 'Python 3.10 correctly rejected the wheel.'
