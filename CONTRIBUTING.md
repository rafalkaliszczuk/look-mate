# Contributing to Look Mate

## Set up the checkout

Use Python 3.11 or 3.12. Install [uv](https://docs.astral.sh/uv/), then sync
the locked development dependencies from the repository root:

```sh
uv sync --locked --group dev --python 3.11
```

Use `--python 3.12` to prepare a separate run on Python 3.12. `uv sync` creates
or updates the local `.venv`; repeat it if `uv.lock` changes.

## Run checks

Run the fast local gate after each edit:

```sh
make check-fast
```

It runs Ruff lint, Ruff format checks and all pytest tests. It uses the
repository `.venv`, does not install packages or need Looker credentials, and
returns a nonzero status on failure. The output names the target to rerun:

```sh
make check-lint
make check-format
make check-tests
```

Run the full test suite directly when you need pytest output or want to verify
the suite separately:

```sh
.venv/bin/python -m pytest -q
```

For one test, pass its node ID:

```sh
.venv/bin/python -m pytest tests/test_config.py::test_resolve_config_defaults
```

CI also checks Python 3.11 and 3.12, exercises failure reporting for
`make check-fast`, builds a wheel, tests the installed CLI and tests the
distributed pre-commit hook in a consumer repository. The wheel checks run in
temporary environments; they do not publish a package. To run these optional
integration checks locally, follow the commands in `.github/workflows/ci.yml`.

## Review contract

The Git-aware comparison rules and report semantics are specified in
[Local review contract](docs/review-contract.md). Exercise `review` in a
temporary Git repository when changing its input handling or report format.

## Add and activate a rule

Create a module under `src/look_mate/rules/`, for example
`V004_example_rule.py`. Define a unique rule code and decorate its class with
`@register_rule`. This excerpt shows the registration shape; replace the
placeholder body with logic that returns violations for the rule:

```python
from lkml.tree import DocumentNode

from look_mate.registry import register_rule
from look_mate.rules.base import LintViolation, Rule


@register_rule
class V004(Rule):
    code = "V004"
    description = "Describe the condition this rule reports"
    explanation = "Explain why the condition matters and how to fix it."
    good_example = "view: orders { label: \"Orders\" }"
    bad_example = "view: orders {}"

    def run(
        self, parsed: DocumentNode, filename: str, source: str
    ) -> list[LintViolation]:
        # Inspect the parsed LookML tree and return self._violation(...) for
        # each finding. Keep the rule local to information available here.
        return []
```

The registry imports modules in `src/look_mate/rules/` automatically. To make
the new rule active by default, add it to the default `rules` mapping in
`src/look_mate/config.py`, for example `"V004": RuleConfig(enabled=True)`. A
discovered rule without a default config entry is not initialized by the
linter. Set `enabled=False` if the rule should be available to `explain` and
configuration but opt-in by default.

If the rule has options, declare them in `config_options` and add their
default values to the same `RuleConfig` entry. Document option behavior and
validation, add focused tests for clean and violating LookML, and update the
README rule list. Check discovery, activation and the explanation with:

```sh
.venv/bin/look-mate explain V004
make check-fast
```

## Hook and release checks

The repository hook runs on selected LookML files and checks each file in
full. It is not a Git diff checker. The pre-commit integration test exercises
the hook from the current checkout against a temporary consumer repository:

```sh
uv tool run --from pre-commit==4.7.0 sh tests/pre_commit_consumer.sh
uv tool run --from pre-commit==4.7.0 pre-commit run --all-files
```

The CI integration job also builds the wheel and checks installation and CLI
behavior on supported Python versions. Run the scripts from the repository
root. Do not treat a successful local wheel build as a published release.
