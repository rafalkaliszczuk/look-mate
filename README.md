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
| 1 | At least one violation was found, including LookML parse errors. |
| 2 | Missing arguments or invalid input. A missing or unreadable path fails the run even when other paths are valid. |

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
ignore_hidden = true  # skip hidden dimensions

[rules.V001]
enabled = false  # disable a rule entirely
```

You can also put config under `[tool.lookmate]` in `pyproject.toml` if you prefer keeping everything in one place.

## pre-commit

```yaml
repos:
  - repo: https://github.com/rafalkaliszczuk/look-mate
    rev: v0.1.0
    hooks:
      - id: look-mate
```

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

## License

MIT
