import tomllib
from pathlib import Path
from typing import Optional, Any
from pydantic import BaseModel, Field, ConfigDict
import sys

from pydantic import ValidationError


class RuleConfig(BaseModel):
    """Configuration for a single rule."""

    enabled: bool = True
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
    with open(path, "rb") as f:
        data = tomllib.load(f)

    # If it's pyproject.toml, search in [tool.lookmate]
    if path.name == "pyproject.toml":
        return data.get("tool", {}).get("lookmate", {})

    return data


def resolve_config(cli_config: Optional[dict] = None) -> LookMateConfig:
    """Combines default settings, file data and CLI overrides."""

    final_data = LookMateConfig().model_dump()

    config_path = find_config()
    if config_path:
        final_data["project_root"] = config_path.parent
        file_data = load_config_file(config_path)

        if "rules" in file_data:
            for code, cfg in file_data["rules"].items():
                if code in final_data["rules"]:
                    final_data["rules"][code].update(cfg)
                else:
                    final_data["rules"][code] = cfg

        if "exclude" in file_data:
            final_data["exclude"] = file_data["exclude"]

    if cli_config:
        if "rules" in cli_config:
            for code, cfg in cli_config["rules"].items():
                if code in final_data["rules"]:
                    final_data["rules"][code].update(cfg)
                else:
                    final_data["rules"][code] = cfg
        if "exclude" in cli_config:
            final_data["exclude"] = cli_config["exclude"]

    try:
        return LookMateConfig(**final_data)
    except ValidationError as e:
        print(f"Configuration error: {e}")
        sys.exit(1)
