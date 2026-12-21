.PHONY: check-fast check-lint check-format check-tests

check-fast: check-lint check-format check-tests

on_failure = { echo "Rerun: make $@" >&2; exit 1; }

check-lint:
	@.venv/bin/ruff check --no-cache --no-fix . || $(on_failure)

check-format:
	@.venv/bin/ruff format --no-cache --check . || $(on_failure)

check-tests:
	@PATH="$(CURDIR)/.venv/bin:$$PATH" PYTHONDONTWRITEBYTECODE=1 \
		.venv/bin/python -m pytest -q -p no:cacheprovider || $(on_failure)
