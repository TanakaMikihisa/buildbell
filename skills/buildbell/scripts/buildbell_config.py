"""Read BuildBell's optional local configuration without executing it."""

import os
import re
from pathlib import Path


DEFAULT_BELL_BUNDLE_ID = "org.buildbell.BuildBell"
SKILL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = SKILL_ROOT.parent.parent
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


def skill_settings():
    path = SKILL_ROOT / ".env"
    if path.is_file():
        return read_local_settings(SKILL_ROOT)
    if SKILL_ROOT == PROJECT_ROOT / "skills" / "buildbell" and is_buildbell_checkout(PROJECT_ROOT):
        return None
    raise ValueError(
        f"Missing BuildBell skill configuration: {path}. "
        "Create .env next to SKILL.md with BUILDBELL_BUNDLE_ID set to the installed BuildBell app ID."
    )


def installed_bundle_id(settings=None):
    exported = os.environ.get("BUILDBELL_BUNDLE_ID")
    if exported:
        return exported
    if settings is not None:
        return settings.get("BUILDBELL_BUNDLE_ID") or DEFAULT_BELL_BUNDLE_ID
    for root in (PROJECT_ROOT, Path.cwd()):
        if is_buildbell_checkout(root):
            bundle_id = read_local_settings(root).get("BUILDBELL_BUNDLE_ID")
            if bundle_id:
                return bundle_id
    return DEFAULT_BELL_BUNDLE_ID
