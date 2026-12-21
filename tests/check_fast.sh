#!/bin/sh
# Exercise the contributor command in a disposable project, outside pytest discovery.
set -eu

root=$PWD
project=$(mktemp -d "${TMPDIR:-/tmp}/check-fast.XXXXXXXX")
trap 'rm -rf "$project"' EXIT
cd "$project"
ln -s "$root/.venv" .venv
cp "$root/pyproject.toml" .
# Keep a parent checkout's ignore rules from hiding the fixture from Ruff.
mkdir .git tests
printf 'def test_pass():\n    assert True\n' > tests/test_example.py

check_fast() {
    make -f "$root/Makefile" check-fast
}

expect_failure() {
    cp "$1" original
    if check_fast > output 2>&1; then
        echo "Expected $2 to fail" >&2
        exit 1
    fi
    grep -Fq "Rerun: make $2" output || { cat output; exit 1; }
    cmp original "$1"
}

check_fast
echo 'import os' > example.py
expect_failure example.py check-lint
echo 'value=1' > example.py
expect_failure example.py check-format
rm example.py
printf 'def test_cli():\n    assert False\n' > tests/test_cli.py
expect_failure tests/test_cli.py check-tests
grep -Fq 'tests/test_cli.py::test_cli' output || { cat output; exit 1; }
echo 'Lint, format and CLI test failures produced focused reruns and left inputs intact.'
