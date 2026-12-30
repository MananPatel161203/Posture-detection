"""Shared UI colors and local theme preference (no network)."""
import json
import os

from .dataset import data_dir

BG = ("#F1F5F9", "#101722")
PANEL = ("#FFFFFF", "#192433")
TEXT = ("#17263A", "#E8EEF5")
MUTED = ("#4D6177", "#A3B4C9")
ACCENT = ("#166B57", "#45D6A5")
GREEN = ("#0A6F50", "#45D6A5")
RED = ("#A52B4B", "#FB7185")
AMBER = ("#8B5A05", "#F5C76C")

PALETTES = {
    "Light": {"bg": "#F1F5F9", "panel": "#FFFFFF", "text": "#17263A", "muted": "#4D6177",
              "grid": "#DCE4ED", "upright": "#10836A", "slouch": "#CC5573", "unknown": "#8295AA",
              "excluded": "#C6B8A0", "coverage": "#396ABB", "highlight": "#176CC1"},
    "Dark": {"bg": "#101722", "panel": "#192433", "text": "#E8EEF5", "muted": "#A3B4C9",
             "grid": "#344255", "upright": "#45D6A5", "slouch": "#FB7185", "unknown": "#8393AA",
             "excluded": "#B6A88E", "coverage": "#7CA9F8", "highlight": "#7CA9F8"},
}


def preference_path():
    return data_dir() / "ui_settings.json"


def load_theme():
    try:
        value = json.loads(preference_path().read_text(encoding="utf-8"))
        mode = value.get("theme") if isinstance(value, dict) else None
        return mode if isinstance(mode, str) and mode in PALETTES else "Dark"
    except (OSError, ValueError):
        return "Dark"


def save_theme(mode):
    if mode not in PALETTES:
        raise ValueError("Unknown theme.")
    path = preference_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    try:
        temp.write_text(json.dumps({"theme": mode}), encoding="utf-8")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
