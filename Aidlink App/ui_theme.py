"""Shared AidLink desktop theme preferences and palettes.

The theme is stored locally in aidlink_settings.json. Light mode is the default.
This module deliberately contains no account or request data.
"""
import json
from pathlib import Path

SETTINGS_FILE = Path(__file__).with_name("aidlink_settings.json")

PALETTES = {
    "light": {
        "background": "#F4F7F4",
        "surface": "#FFFFFF",
        "surface_alt": "#EAF1EC",
        "sidebar": "#123D32",
        "sidebar_hover": "#205744",
        "primary": "#218653",
        "primary_hover": "#176B42",
        "accent": "#D5E9A7",
        "text": "#1D2B25",
        "muted": "#687A70",
        "border": "#DDE7DF",
        "input": "#FFFFFF",
        "danger": "#B84242",
    },
    "dark": {
        "background": "#101B17",
        "surface": "#192821",
        "surface_alt": "#22362C",
        "sidebar": "#0B1712",
        "sidebar_hover": "#244638",
        "primary": "#4BA879",
        "primary_hover": "#65BB8E",
        "accent": "#C4E49A",
        "text": "#EAF3ED",
        "muted": "#A5B8AC",
        "border": "#30463A",
        "input": "#203329",
        "danger": "#F08080",
    },
}


def load_theme():
    """Return the saved theme name, falling back safely to light."""
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        return data.get("theme", "light") if data.get("theme") in PALETTES else "light"
    except (OSError, ValueError, TypeError):
        return "light"


def save_theme(name):
    """Persist only the visual preference, never user or request information."""
    if name not in PALETTES:
        raise ValueError("Theme must be 'light' or 'dark'.")
    try:
        current = {}
        if SETTINGS_FILE.exists():
            current = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if not isinstance(current, dict):
                current = {}
    except (OSError, ValueError, TypeError):
        current = {}
    current["theme"] = name
    SETTINGS_FILE.write_text(
        json.dumps(current, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def palette(name=None):
    """Return a copy of the requested or currently saved palette."""
    selected = name or load_theme()
    if selected not in PALETTES:
        selected = "light"
    return dict(PALETTES[selected])


def next_theme(name=None):
    """Return the opposite theme name."""
    return "dark" if (name or load_theme()) == "light" else "light"
