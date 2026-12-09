"""Where jeryl-os keeps its files, and reading sources.json.

  screentime.db   all data. $SCREENTIME_DB points elsewhere, e.g. to test on a copy.
  sources.json    {"github": {"token": "..."}}. Git-ignored. $JERYL_OS_SOURCES overrides.

sources.json is read on every check, so edits apply without a restart.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("SCREENTIME_DB", os.path.join(HERE, "screentime.db"))
SOURCES = os.environ.get("JERYL_OS_SOURCES", os.path.join(HERE, "sources.json"))


def _read_json(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def secret(source: str, key: str) -> str | None:
    """A value from sources.json, e.g. secret("github", "token"); None if not set up."""
    try:
        return (_read_json(SOURCES).get(source) or {}).get(key) or None
    except (OSError, ValueError):
        return None
