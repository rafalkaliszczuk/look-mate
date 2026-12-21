import pytest

from look_mate.config import LookMateConfig, RuleConfig
from look_mate.linter import Linter


VISIBLE = [
    ("D002", "public_status"),
    ("D002", "public_date"),
    ("M002", "public_count"),
    ("M003", "public_count"),
]
IMPLICIT = [
    ("D002", "status"),
    ("D002", "created"),
    ("M002", "order_count"),
    ("M003", "order_count"),
]
HIDDEN = [
    ("D002", "internal_status"),
    ("D002", "internal_date"),
    ("M002", "internal_count"),
    ("M003", "internal_count"),
]


@pytest.mark.parametrize(
    ("view_setting", "ignore_hidden", "expected"),
    [
        ("fields_hidden_by_default: yes", True, VISIBLE),
        ("fields_hidden_by_default: no", True, VISIBLE + IMPLICIT),
        ("", True, VISIBLE + IMPLICIT),
        ("fields_hidden_by_default: yes", False, VISIBLE + IMPLICIT + HIDDEN),
        ("fields_hidden_by_default: no", False, VISIBLE + IMPLICIT + HIDDEN),
        ("", False, VISIBLE + IMPLICIT + HIDDEN),
    ],
)
def test_field_visibility(view_setting, ignore_hidden, expected):
    source = f"""
    view: orders {{
      {view_setting}
      dimension: status {{ type: string }}
      dimension: internal_status {{ type: string hidden: yes }}
      dimension: public_status {{ type: string hidden: no }}
      dimension_group: created {{ type: time }}
      dimension_group: internal_date {{ type: time hidden: yes }}
      dimension_group: public_date {{ type: time hidden: no }}
      measure: order_count {{ type: count }}
      measure: internal_count {{ type: count hidden: yes }}
      measure: public_count {{ type: count hidden: no }}
    }}
    """
    config = LookMateConfig(
        rules={
            code: RuleConfig(ignore_hidden=ignore_hidden)
            for code in ("D002", "M002", "M003")
        }
    )
    violations = Linter(config).lint_string(source)

    lines = source.splitlines()
    actual = []
    for violation in violations:
        field = lines[violation.line - 1].split()[1]
        assert f"'{field}'" in violation.message
        actual.append((violation.rule_code, field))
    assert sorted(actual) == sorted(expected)
