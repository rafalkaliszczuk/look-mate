# look-mate

Look Mate is a local linter for LookML. It reports naming, documentation and
structural findings without connecting to a Looker instance or querying data.

## Quickstart

You need Python 3.11 or newer and [uv](https://docs.astral.sh/uv/). These steps
run the CLI from this Git checkout, so they do not depend on a PyPI release.

```sh
git clone https://github.com/rafalkaliszczuk/look-mate.git
cd look-mate
uv sync --locked --no-dev --python 3.11
```

Create a small LookML file with one missing measure type:

```sh
cat > orders.view.lkml <<'LKML'
view: orders {
  label: "Orders"
  sql_table_name: orders ;;
  measure: order_count {
    description: "Number of orders"
    sql: ${TABLE}.id ;;
  }
}
LKML
```

Lint the file. The command reports `[M001]`, `measure 'order_count' should have`
`type specified`, and exits with status `1` because it found a violation.
The finding should be on line 4:

```text
[M001] View 'orders': measure 'order_count' should have type specified
```

```sh
.venv/bin/look-mate lint orders.view.lkml
```

Ask the CLI what M001 checks and review its good and bad examples:

```sh
.venv/bin/look-mate explain M001
```

Add `type: count` and `value_format_name: decimal_0` inside the `order_count`
measure, then lint the same file again. It now exits with status `0`.

```lookml
measure: order_count {
  description: "Number of orders"
  type: count
  value_format_name: decimal_0
  sql: ${TABLE}.id ;;
}
```

Run the same lint command again to confirm the file is clean:

```sh
.venv/bin/look-mate lint orders.view.lkml # exit status 0 after the correction
```

The repository also includes a deliberately invalid sample and a clean sample:

```sh
.venv/bin/look-mate lint examples/bad.view.lkml   # findings; exit status 1
.venv/bin/look-mate lint examples/clean.view.lkml # clean; exit status 0
```

## What gets checked

`lint` accepts one or more `.lkml` files or directories. It checks the full
contents of every selected file, even if only one line changed. It does not
compare files with Git history. Use `review` to compare V003 conflicts with a
Git baseline; other rule findings remain visible but unclassified. Overlapping
paths passed to `lint` are checked once.

The linter parses each file independently. It does not resolve dependencies
between files, inherited LookML properties, refinements or model-wide
relationships. Checks that need inherited context can be skipped and reported
when a view uses `extends` or is a refinement. Look Mate does not connect to
Looker, validate a model against a Looker instance, or execute SQL against a
database.

## Review changes against Git

Run `review` from inside a Git repository to compare changed LookML files with
`HEAD`. Use `--base REF` to select another local commit or ref. The command
reads baseline blobs and current working-tree bytes, including staged and
unstaged edits, without changing files or the index. It includes nonignored
untracked `.lkml` files and reports both endpoints of detected renames.

```sh
.venv/bin/look-mate review
.venv/bin/look-mate review --base origin/main
.venv/bin/look-mate review --format json
```

Review groups V003 diagnostics by repository path and view. It reports a
conflict as `new`, `existing` (`unchanged`, `worsened` or `improved`), or
`resolved`, and lists every participating primary key with its source line.
Only V003 is classified. Findings from other rules remain visible as
`uncompared`; configuration drift, parse or input errors, skipped checks,
excluded changed files, deleted files and unpaired renames make the comparison
incomplete. An incomplete report exits `2`, even when it also contains a new
or worsened V003 conflict.

The text report shows the resolved baseline, candidate, changed path scope,
effective configuration status, V003 comparisons, other findings, skipped
checks, errors and reasons the result is incomplete.

| Review exit code | Meaning |
| --- | --- |
| `0` | Complete comparison with no new or worsened V003 conflict. |
| `1` | Complete comparison with a new or worsened V003 conflict. |
| `2` | Input or configuration error, or incomplete comparison. |

`review --format json` writes one deterministic JSON document with
`schema_version: 2`. It identifies the Look Mate engine version, resolved
baseline, working-tree candidate, changed file scope and effective
configuration snapshots. It contains `conflicts`, `uncompared_findings`,
`skipped_checks`, `errors` and
`incomplete_reasons`. Candidate file entries include a SHA-256 digest. The
JSON v1 report from `lint --format json` is unchanged.

## Lint exit codes

| Code | Meaning |
| --- | --- |
| `0` | No findings or analysis errors. Checks skipped because context is incomplete are reported. No files found or all files excluded also returns `0` with an explanation. |
| `1` | At least one lint finding was reported. |
| `2` | Analysis failed because configuration or input was invalid/unreadable, or LookML parsing failed. Errors take precedence over findings from other files. |

## Lint JSON output

Pass `--format json` to write one JSON document to standard output. The
versioned contract has `schema_version: 1` and includes `status`, `counts`,
`findings`, `skipped_checks`, `errors` and `notices`. `status` is `passed`,
`findings` or `error`. `counts` contains integer values for `files_scanned`,
`findings`, `skipped_checks` and `errors`. `findings`, `skipped_checks` and
`errors` are arrays of diagnostics; `notices` is an array of strings for
scan-level information such as no files found or all files excluded.

Each diagnostic has `rule`, project-relative `path`, `line`, `line_end` and
`message`. Rule codes and locations are `null` when unavailable; input and
configuration errors use a `null` rule. Paths outside the project root have
leading `..` segments. Diagnostics are sorted by path, location, rule and
message. Output has no timestamps or terminal formatting.

```sh
.venv/bin/look-mate lint --format json examples/bad.view.lkml
```

JSON uses the same exit codes as text output: `0` for a clean analysis, `1`
for findings, and `2` for analysis errors. Error status takes precedence when
the same run contains findings. Skipped checks remain visible in the report.

## Rules

| Code | Description |
| --- | --- |
| D001 | Primary key dimension must match a naming pattern (default: `_pk$`). |
| D002 | Dimensions must have a description. |
| M001 | Measures must have a type. |
| M002 | Measures must have a description. |
| M003 | Numeric measures must have a value format. |
| N001 | Dimensions, measures, joins and other named blocks must be snake_case. |
| V001 | Views must have a label or description. |
| V002 | One view per file. |
| V003 | One primary key per view. |

## Configuration

Look Mate searches upward from the current directory for `lookmate.toml` or
`pyproject.toml`. Put project settings in `lookmate.toml`:

```toml
exclude = ["generated/*.lkml"]

[rules.D001]
pattern = "_pk$"

[rules.D002]
ignore_hidden = true

[rules.V001]
enabled = false
```

You can put the same settings under `[tool.lookmate]` in `pyproject.toml`.
Unknown rule codes or options, values with the wrong type, malformed TOML and
invalid D001 regular expressions are reported as configuration errors and
return exit code `2`.

D002, M002 and M003 skip hidden fields by default. A field's `hidden: yes` or
`hidden: no` overrides the view's `fields_hidden_by_default` setting. Fields
are visible when both settings are absent. Set `ignore_hidden = false` to
check all fields covered by a rule.

## pre-commit hook

The hook checks selected `.lkml` files, including their full contents. It does
not compare a file with a Git base or limit diagnostics to changed lines.

To try the hook from a local Look Mate checkout, first copy the full commit ID
printed by `git -C /path/to/look-mate rev-parse HEAD` into `rev` below and use
the path to that checkout as `repo`:

```yaml
repos:
  - repo: /path/to/look-mate
    rev: <paste-the-40-character-commit-id-here>
    hooks:
      - id: look-mate
```

The path form is for a local checkout and is not portable to other machines.
For a shared configuration, use the repository URL with a real immutable
commit or published tag. Do not use an unreleased or placeholder tag. After
adding the hook to `.pre-commit-config.yaml`, run the pinned pre-commit CLI
with `uv` and install the Git hook:

```sh
uv tool run --from pre-commit==4.7.0 pre-commit install
uv tool run --from pre-commit==4.7.0 pre-commit run --all-files
```

The first run may need network access to install pre-commit and its hook
environments. These commands do not add pre-commit to Look Mate's runtime
dependencies.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for developer setup, fast checks and
instructions for adding and activating a rule.

## License

MIT
