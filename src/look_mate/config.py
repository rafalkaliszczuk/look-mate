import re
import tomllib
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError


class ConfigurationError(ValueError):
    """An invalid Look Mate configuration file or override."""


class RuleConfig(BaseModel):
    """Configuration for a single rule."""

    enabled: StrictBool = True
    model_config = ConfigDict(extra="allow")


class LookMateConfig(BaseModel):
    """Configuration for the LookMate linter."""

    rules: dict[str, RuleConfig] = Field(
        default_factory=lambda: {
            # Dimension rules
            "D001": RuleConfig(enabled=True, pattern="_pk$"),
            "D002": RuleConfig(enabled=True, ignore_hidden=True),
            # View rules
            "V001": RuleConfig(enabled=True),
            "V002": RuleConfig(enabled=True),
            "V003": RuleConfig(enabled=True),
            # Measure rules
            "M001": RuleConfig(enabled=True),
            "M002": RuleConfig(enabled=True, ignore_hidden=True),
            "M003": RuleConfig(enabled=True, ignore_hidden=True),
            # Naming rules
            "N001": RuleConfig(enabled=True),
        }
    )
    exclude: list[str] = Field(default_factory=list)
    project_root: Path = Field(default_factory=Path.cwd)


def find_config(start_path: Optional[Path] = None) -> Optional[Path]:
    """Searches for lookmate.toml or pyproject.toml in the upward directory tree."""
    current = Path(start_path or Path.cwd()).resolve()

    # Search upwards until the root directory
    for directory in [current] + list(current.parents):
        for filename in ["lookmate.toml", "pyproject.toml"]:
            path = directory / filename
            if path.exists():
                return path
    return None


def load_config_file(path: Path) -> dict[str, Any]:
    """Loads TOML and extracts the appropriate section."""
    try:
        with open(path, "rb") as config_file:
            data = tomllib.load(config_file)
    except tomllib.TOMLDecodeError as error:
        raise ConfigurationError(
            f"Invalid TOML in configuration file {path}: {error}"
        ) from error
    except OSError as error:
        raise ConfigurationError(
            f"Cannot read configuration file {path}: {error.strerror or error}"
        ) from error

    if path.name == "pyproject.toml":
        tool = data.get("tool", {})
        if not isinstance(tool, dict):
            raise ConfigurationError(
                f"Invalid configuration file {path} (tool): expected a TOML table"
            )
        lookmate = tool.get("lookmate", {})
        if not isinstance(lookmate, dict):
            raise ConfigurationError(
                f"Invalid configuration file {path} (tool.lookmate): expected a TOML table"
            )
        return lookmate

    return data


def parse_config_text(text: str, path: Path) -> dict[str, Any]:
    """Parse TOML configuration text and extract the Look Mate section."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise ConfigurationError(
            f"Invalid TOML in configuration file {path}: {error}"
        ) from error

    if path.name == "pyproject.toml":
        tool = data.get("tool", {})
        if not isinstance(tool, dict):
            raise ConfigurationError(
                f"Invalid configuration file {path} (tool): expected a TOML table"
            )
        lookmate = tool.get("lookmate", {})
        if not isinstance(lookmate, dict):
            raise ConfigurationError(
                f"Invalid configuration file {path} (tool.lookmate): expected a TOML table"
            )
        return lookmate

    return data


def _validate_config_data(
    data: dict[str, Any],
    defaults: dict[str, dict[str, Any]],
    registered_rules: dict[str, dict[str, Any]],
    source: str,
) -> None:
    if not isinstance(data, dict):
        raise ConfigurationError(f"Invalid configuration in {source}: expected a table")

    allowed_keys = {"rules", "exclude"}
    for key in data:
        if key not in allowed_keys:
            raise ConfigurationError(
                f"Invalid configuration in {source} ({key}): unknown option; "
                "valid top-level options are 'rules' and 'exclude'"
            )

    rules = data.get("rules", {})
    if not isinstance(rules, dict):
        raise ConfigurationError(
            f"Invalid configuration in {source} (rules): expected a table"
        )

    for code, options in rules.items():
        if code not in registered_rules:
            raise ConfigurationError(
                f"Invalid configuration in {source} (rules.{code}): unknown rule code"
            )
        if not isinstance(options, dict):
            raise ConfigurationError(
                f"Invalid configuration in {source} (rules.{code}): expected a table"
            )

        for option, value in options.items():
            if option not in registered_rules[code]:
                valid_options = ", ".join(sorted(registered_rules[code]))
                raise ConfigurationError(
                    f"Invalid configuration in {source} (rules.{code}.{option}): "
                    f"unknown option; valid options are {valid_options}"
                )
            expected_value = registered_rules[code][option]
            expected_type = type(expected_value) if expected_value is not None else None
            if expected_type is not None and type(value) is not expected_type:
                type_name = {
                    bool: "a boolean",
                    str: "a string",
                }.get(expected_type, expected_type.__name__)
                raise ConfigurationError(
                    f"Invalid configuration in {source} (rules.{code}.{option}): "
                    f"expected {type_name}"
                )

    if "exclude" in data:
        exclude = data["exclude"]
        if not isinstance(exclude, list) or any(
            not isinstance(pattern, str) for pattern in exclude
        ):
            raise ConfigurationError(
                f"Invalid configuration in {source} (exclude): expected a list of strings"
            )

    d001 = rules.get("D001", {})
    pattern = d001.get("pattern", defaults["D001"]["pattern"])
    try:
        re.compile(pattern)
    except re.error as error:
        raise ConfigurationError(
            f"Invalid configuration in {source} (rules.D001.pattern): "
            f"invalid regular expression: {error}"
        ) from error


def resolve_config(cli_config: Optional[dict] = None) -> LookMateConfig:
    """Combines default settings, file data and CLI overrides."""

    final_data = LookMateConfig().model_dump()
    defaults = final_data["rules"]
    from look_mate.registry import get_all_rules

    registered_rules = {}
    for rule in get_all_rules():
        options = dict(defaults.get(rule.code, {"enabled": True}))
        for option in rule.config_options:
            options.setdefault(option, None)
        registered_rules[rule.code] = options

    config_path = find_config()
    if config_path:
        final_data["project_root"] = config_path.parent
        file_data = load_config_file(config_path)
        _validate_config_data(file_data, defaults, registered_rules, str(config_path))

        if "rules" in file_data:
            for code, cfg in file_data["rules"].items():
                final_data["rules"].setdefault(code, {}).update(cfg)

        if "exclude" in file_data:
            final_data["exclude"] = file_data["exclude"]

    if cli_config is not None:
        _validate_config_data(
            cli_config, defaults, registered_rules, "CLI configuration"
        )
        if "rules" in cli_config:
            for code, cfg in cli_config["rules"].items():
                final_data["rules"].setdefault(code, {}).update(cfg)
        if "exclude" in cli_config:
            final_data["exclude"] = cli_config["exclude"]

    try:
        return LookMateConfig(**final_data)
    except ValidationError as error:
        source = str(config_path) if config_path else "CLI configuration"
        raise ConfigurationError(
            f"Invalid configuration in {source}: {error}"
        ) from error


def resolve_config_data(
    file_data: dict[str, Any] | None,
    *,
    project_root: Path,
    source: str = "configuration snapshot",
) -> LookMateConfig:
    """Resolve an already parsed config snapshot without reading the filesystem."""
    final_data = LookMateConfig().model_dump()
    final_data["project_root"] = project_root
    defaults = final_data["rules"]

    from look_mate.registry import get_all_rules

    registered_rules = {}
    for rule in get_all_rules():
        options = dict(defaults.get(rule.code, {"enabled": True}))
        for option in rule.config_options:
            options.setdefault(option, None)
        registered_rules[rule.code] = options

    if file_data is not None:
        _validate_config_data(file_data, defaults, registered_rules, source)
        if "rules" in file_data:
            for code, cfg in file_data["rules"].items():
                final_data["rules"].setdefault(code, {}).update(cfg)
        if "exclude" in file_data:
            final_data["exclude"] = file_data["exclude"]

    try:
        return LookMateConfig(**final_data)
    except ValidationError as error:
        raise ConfigurationError(
            f"Invalid configuration in {source}: {error}"
        ) from error
