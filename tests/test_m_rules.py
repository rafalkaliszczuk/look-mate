from look_mate.rules.M001_measure_type import M001


def test_m001_measure_without_type_fails():
    parsed = {
        "views": [
            {
                "name": "sales",
                "measures": [
                    {
                        "name": "total_revenue",
                        "sql": "${TABLE}.revenue",
                        # No type specified
                    }
                ],
            }
        ]
    }
    rule = M001()
    violations = rule.run(parsed, filename="test.view.lkml", source="")

    assert len(violations) == 1
    assert violations[0].rule_code == "M001"
    assert "should have type" in violations[0].message
