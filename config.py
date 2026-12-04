"""Where jeryl-os keeps its files, and what the settings files say.

  screentime.db   all data. $SCREENTIME_DB points elsewhere, e.g. to test on a copy.
  raw/            Biome files, copied there by the fetch helper
  apps.json       bundle id -> [name, category], plus "_doom": the bundle ids that count
                  as doom scrolling. Personal, so git-ignored; apps.example.json stands in.
  habits.json     {"slept_early_by": "00:00"}
  sources.json    {"github": {"token": "..."}}. Git-ignored. $JERYL_OS_SOURCES overrides.

Settings files are read on every request, so edits apply on reload.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("SCREENTIME_DB", os.path.join(HERE, "screentime.db"))
RAW = os.path.join(HERE, "raw")
LOGS = os.path.join(HERE, "logs")
SOURCES = os.environ.get("JERYL_OS_SOURCES", os.path.join(HERE, "sources.json"))

# System screens, not apps you use: left out of every number.
IGNORED_APPS = {"com.apple.ClockAngel", "com.apple.SleepLockScreen", "com.apple.springboard",
                "com.apple.InCallService", "com.apple.CarPlayApp", "com.apple.PosterBoard"}


def _read_json(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def _apps_file() -> dict:
    for name in ("apps.json", "apps.example.json"):
        path = os.path.join(HERE, name)
        if os.path.exists(path):
            return _read_json(path)
    return {}


def apps() -> dict[str, tuple[str, str]]:
    """bundle id -> (name, category). Keys starting with "_" are settings, not apps."""
    return {k: tuple(v) for k, v in _apps_file().items() if not k.startswith("_")}


def doom_apps() -> set[str]:
    """Bundle ids that count as doom scrolling."""
    return set(_apps_file().get("_doom", []))


def app_name(apps: dict, bundle: str) -> tuple[str, str]:
    """(name, category); an unknown app is named after the end of its bundle id."""
    return apps.get(bundle) or (bundle.split(".")[-1], "Other")


def slept_early_by() -> str:
    """"HH:MM": put the phone down by this time to count as having slept early."""
    return _read_json(os.path.join(HERE, "habits.json")).get("slept_early_by", "00:00")


def secret(source: str, key: str) -> str | None:
    """A value from sources.json, e.g. secret("github", "token"); None if not set up."""
    try:
        return (_read_json(SOURCES).get(source) or {}).get(key) or None
    except (OSError, ValueError):
        return None
