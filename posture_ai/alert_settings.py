"""Validated, locally persisted audio preferences."""
import json
import os
from dataclasses import asdict, dataclass

from .dataset import data_dir

COOLDOWNS = (2, 5, 10, 15, 30, 60)


@dataclass(frozen=True)
class AlertPreferences:
    enabled: bool = True
    cooldown_seconds: int = 2

    def __post_init__(self):
        if type(self.enabled) is not bool:
            raise ValueError("Audio enabled must be a boolean.")
        if type(self.cooldown_seconds) is not int or self.cooldown_seconds not in COOLDOWNS:
            raise ValueError("Choose a supported alert cooldown.")


def settings_path():
    return data_dir() / "alert_settings.json"


def load_alert_preferences():
    try:
        value = json.loads(settings_path().read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            return AlertPreferences()
        return AlertPreferences(value.get("enabled", True), value.get("cooldown_seconds", 2))
    except (OSError, ValueError):
        return AlertPreferences()


def save_alert_preferences(preferences):
    if not isinstance(preferences, AlertPreferences):
        raise ValueError("Invalid audio preferences.")
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    try:
        temp.write_text(json.dumps(asdict(preferences)), encoding="utf-8")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
