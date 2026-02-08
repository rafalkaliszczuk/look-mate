from look_mate.rules.V001_view_documentation import V001


def test_v001_view_without_docs_fails():
    parsed = {
        "views": [
            {
                "name": "my_view",
                "sql_table_name": "my_table",
            }
        ]
    }
    rule = V001()
    violations = rule.run(parsed, filename="test.view.lkml", source="")
    assert len(violations) == 1
    assert violations[0].rule_code == "V001"


def test_v001_view_with_label_passes():
    parsed = {
        "views": [
            {
                "name": "my_view",
                "label": "My beautiful view",
            }
        ]
    }
    rule = V001()
    violations = rule.run(parsed, filename="test.view.lkml", source="")
    assert len(violations) == 0


def test_v001_view_with_label_short_passes():
    parsed = {"views": [{"name": "my_view", "label_short": "Short label"}]}
    rule = V001()
    violations = rule.run(parsed, filename="test.view.lkml", source="")
    assert len(violations) == 0


def test_v001_view_with_description_passes():
    parsed = {
        "views": [
            {
                "name": "my_view",
                "description": "My beautiful view",
            }
        ]
    }
    rule = V001()
    violations = rule.run(parsed, filename="test.view.lkml", source="")
    assert len(violations) == 0
