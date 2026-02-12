from look_mate.config import resolve_config


def test_resolve_config_defaults(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    config = resolve_config()
    assert config.rules["D001"].pattern == "_pk$"
    assert config.rules["V001"].enabled is True


def test_resolve_config_from_lookmate_toml(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    config_file = tmp_path / "lookmate.toml"
    config_file.write_text("""
[rules.D001]
pattern = "_id$"
enabled = false
    """)

    config = resolve_config()
    assert config.rules["D001"].pattern == "_id$"
    assert config.rules["D001"].enabled is False
    # V001 should be default
    assert config.rules["V001"].enabled is True


def test_resolve_config_from_pyproject_toml(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    config_file = tmp_path / "pyproject.toml"
    config_file.write_text("""
[tool.lookmate.rules.V001]
enabled = false

[tool.other_tool]
key = "value"
    """)

    config = resolve_config()
    assert config.rules["V001"].enabled is False
    assert config.rules["D001"].enabled is True
