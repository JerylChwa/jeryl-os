"""Where jeryl-os keeps its files, and reading sources.json.

  screentime.db   all data. $SCREENTIME_DB points elsewhere, e.g. to test on a copy.
  sources.json    {"github": {"token": "..."}}. Git-ignored. $JERYL_OS_SOURCES overrides.

sources.json is read on every check, so edits apply without a restart. A secret can
also come from the environment as $JERYL_OS_<SOURCE>_<KEY> (e.g. $JERYL_OS_GITHUB_TOKEN),
which takes precedence and is how secrets are supplied when the app is hosted.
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
    """A secret, e.g. secret("github", "token"); None if not set up.

    Checks $JERYL_OS_<SOURCE>_<KEY> first (used when hosted, where secrets are
    environment variables), then sources.json (used locally).
    """
    env = os.environ.get(f"JERYL_OS_{source.upper()}_{key.upper()}")
    if env:
        return env
    try:
        return (_read_json(SOURCES).get(source) or {}).get(key) or None
    except (OSError, ValueError):
        return None
