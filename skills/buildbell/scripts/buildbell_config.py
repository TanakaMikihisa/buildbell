"""Read BuildBell's optional local configuration without executing it."""

import os
import re
from pathlib import Path


DEFAULT_BELL_BUNDLE_ID = "org.buildbell.BuildBell"
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
PATTERNS = {
    "BUILDBELL_BUNDLE_ID": r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*",
    "BUILDBELL_DEVELOPMENT_TEAM": r"[A-Z0-9]{10}",
}


def is_buildbell_checkout(root):
    return (root / "Config" / "BuildBell.xcconfig").is_file()


def read_local_settings(root):
    values = {}
    path = root / ".env"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return values
    for line in lines:
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if key not in PATTERNS:
            continue
        if value and not re.fullmatch(PATTERNS[key], value):
            raise ValueError(f"Invalid {key} in {path}. Use an unquoted value.")
        values[key] = value
    return values


def installed_bundle_id():
    exported = os.environ.get("BUILDBELL_BUNDLE_ID")
    if exported:
        return exported
    for root in (PROJECT_ROOT, Path.cwd()):
        if is_buildbell_checkout(root):
            bundle_id = read_local_settings(root).get("BUILDBELL_BUNDLE_ID")
            if bundle_id:
                return bundle_id
    return DEFAULT_BELL_BUNDLE_ID
