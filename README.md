# look-mate

A LookML linter, which catches naming issues, missing documentation, and structural mistakes before they hit production.

Built on top of [`lkml`](https://github.com/joshtemple/lkml) for parsing, with a simple rule system that's easy to extend.

## Install

```bash
pip install look-mate
```

Or with `uv`:

```bash
uv add look-mate
```

## Usage

```bash
look-mate lint .
look-mate lint path/to/views/
look-mate lint bad.view.lkml
look-mate lint --format json .
```
<img width="753" height="218" alt="image" src="https://github.com/user-attachments/assets/3a21e76a-4bac-4a56-b641-d92aa224e0e8" />

To understand what a rule actually checks:

```bash
look-mate explain M001
```

<img width="1086" height="345" alt="image" src="https://github.com/user-attachments/assets/180ed6a5-59db-4cb6-924d-6c40742d742c" />

`look-mate lint` requires at least one `.lkml` file or directory. It checks each
file once, even when paths overlap. Exclusion patterns are matched against paths
relative to the project root.

| Exit code | Meaning |
|-----------|---------|
| 0 | No violations. If no LookML files were found or all were excluded, the command reports zero files checked and explains why. |
| 1 | At least one lint finding was found. |
| 2 | Analysis failed, a path was invalid or unreadable, or configuration was invalid. A failed input takes precedence over findings in other files. |

### JSON output

`look-mate lint --format json` writes one JSON document to standard output.
The versioned contract uses `schema_version: 1` and contains `status`, scan
`counts`, `findings`, `skipped_checks`, `errors`, and `notices`. Each diagnostic
has a `rule`, project-relative `path`, `line`, `line_end`, and `message`. The
rule or location is `null` when it is unavailable; configuration and input
errors have a `null` rule. Paths outside the project root are represented with
leading `..` segments. Diagnostics are sorted by path, location, rule, and
message. The document has no timestamps or terminal formatting.

```json
{
  "schema_version": 1,
  "status": "findings",
  "counts": {
    "files_scanned": 1,
    "findings": 1,
    "skipped_checks": 0,
    "errors": 0
  },
  "findings": [
    {
      "rule": "M001",
      "path": "views/orders.view.lkml",
      "line": 4,
      "line_end": null,
      "message": "View 'orders': measure 'order_count' should have type specified"
    }
  ],
  "skipped_checks": [],
  "errors": [],
  "notices": []
}
```

Exit code `0` means no findings or analysis errors; skipped checks remain
visible in the document. Exit code `1` means findings were reported. Exit code
`2` means analysis failed, including a LookML parser error, invalid
configuration, or an invalid/unreadable input. Error status takes precedence
when a run also has findings.

## Rules

| Code | Description |
|------|-------------|
| D001 | Primary key dimension must match naming pattern (default: `_pk$`) |
| D002 | Dimensions must have a description |
| M001 | Measures must have a type |
| M002 | Measures must have a description |
| M003 | Measures must have a value format |
| N001 | Dimensions, measures, joins etc. must be snake_case |
| V001 | Views must have a label or description |
| V002 | One view per file |
| V003 | One primary key per view |

## Configuration

Create a `lookmate.toml` in your project root:

```toml
exclude = ["generated/*.lkml"]

[rules.D001]
pattern = "_pk$"  # custom regex for your PK convention

[rules.D002]
ignore_hidden = true  # skip hidden dimensions and dimension groups

[rules.V001]
enabled = false  # disable a rule entirely
```

D002, M002 and M003 skip hidden fields by default. A field's `hidden: yes` or `hidden: no` overrides the view's `fields_hidden_by_default` setting. Fields are visible when both settings are absent. Set `ignore_hidden = false` for a rule to check all fields it covers.

### Partial model context

The linter parses each file without resolving the full LookML model. In a view
refinement (`view: +orders`) or a view that uses `extends`, inherited properties
may be defined in another file. Look Mate reports the checks it skips for this
incomplete context and why, instead of treating an absent local property as a
definite violation. Checks based on local declarations, such as primary-key
naming, still run. Full dependency resolution is outside this release.

You can also put config under `[tool.lookmate]` in `pyproject.toml` if you prefer keeping everything in one place.

Look Mate validates configuration before linting files. Unknown rule codes or options, values with the wrong type, malformed TOML, and invalid D001 regular expressions report the configuration file and return exit code 2.

## pre-commit

```yaml
repos:
  - repo: https://github.com/rafalkaliszczuk/look-mate
    rev: v0.1.0
    hooks:
      - id: look-mate
```

The hook lints the full contents of each selected `.lkml` file. It does not
compare files with a Git base or limit diagnostics to changed lines.

## Writing a new rule

Rules live in `src/look_mate/rules/`. Each rule is a class that extends `Rule` and gets picked up automatically by the registry.

```python
from look_mate.rules.base import Rule, LintViolation
from look_mate.registry import register_rule
from lkml.tree import DocumentNode

@register_rule
class V004(Rule):
    code = "V004"
    description = "Views must have sql_table_name or derived_table defined"

    def run(self, parsed: DocumentNode, filename: str, source: str) -> list[LintViolation]:
        violations = []
        for view in self._get_views(parsed):
            # your logic here
            pass
        return violations
```

That's it. The `@register_rule` decorator handles discovery.

## Contributor checks

From the repository root, use `uv` and Make on a POSIX system. Set up the
local `.venv` once and repeat setup when the lockfile changes. This step
may need network access. Python 3.11 and 3.12 are tested in CI.

```sh
uv sync --locked --group dev --python 3.11
```

After each edit, run the same command as CI.

```sh
make check-fast
```

This runs pinned Ruff lint and format checks followed by all pytest tests
under `tests/`, including new CLI contract tests as they land. It uses
`.venv` directly, needs no network or Looker credentials, installs nothing
and leaves source files unchanged. Tests can use temporary files.

On failure, the command exits nonzero and prints the target to rerun.
Use `make check-lint`, `make check-format` or `make check-tests`. For one
test, pass its reported node ID to pytest, for example
`.venv/bin/python -m pytest tests/test_config.py::test_resolve_config_defaults`.

CI also runs `sh tests/check_fast.sh` against a temporary project to verify
failure handling. A separate integration job installs the wheel in a clean
environment and runs the external pre-commit hooks.

### Measuring the feedback loop

Run one warm-up, then time ten complete invocations including process startup.
Report the median and slowest run separately from pass/fail results. If the
median repeatedly increases on the same machine, time each target separately
to find the slowdown. A single slow run does not fail CI.

```sh
.venv/bin/python - <<'PY'
import statistics
import subprocess
import time

def check():
    start = time.perf_counter()
    subprocess.run(["make", "check-fast"], check=True)
    return time.perf_counter() - start

check()
times = [check() for _ in range(10)]
print("Seconds:", [round(t, 3) for t in times])
print(f"Median {statistics.median(times):.3f}s, slowest {max(times):.3f}s")
PY
```

## License

MIT
