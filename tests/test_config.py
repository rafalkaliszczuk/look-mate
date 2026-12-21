import pytest

from look_mate.config import ConfigurationError, resolve_config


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


def test_resolve_config_accepts_cli_overrides(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "lookmate.toml").write_text('[rules.D001]\npattern = "_id$"\n')

    config = resolve_config({"rules": {"D001": {"pattern": "_key$"}}})

    assert config.rules["D001"].pattern == "_key$"


@pytest.mark.parametrize(
    "content, expected",
    [
        ("[rules.X999]\nenabled = false\n", "X999"),
        ("[rules.D001]\nenabeld = false\n", "enabeld"),
        ('[rules.D001]\nenabled = "false"\n', "enabled"),
        ("[rules.D001]\npattern = 42\n", "pattern"),
        ('exclude = "views/**"\n', "exclude"),
        ("[rules.D001\nenabled = false\n", "TOML"),
        ('[rules.D001]\npattern = "["\n', "pattern"),
    ],
)
def test_resolve_config_rejects_invalid_configuration(
    tmp_path, monkeypatch, content, expected
):
    monkeypatch.chdir(tmp_path)
    config_file = tmp_path / "lookmate.toml"
    config_file.write_text(content)

    with pytest.raises(ConfigurationError) as error:
        resolve_config()

    assert str(config_file) in str(error.value)
    assert expected in str(error.value)
