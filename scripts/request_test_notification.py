#!/usr/bin/env python3
"""Ask an installed BuildBell app to schedule a test notification."""

import argparse
from pathlib import Path
import shlex
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "buildbell" / "scripts"))
from buildbell_config import installed_bundle_id, skill_settings


def notification_bundle_id(override):
    return override or installed_bundle_id(skill_settings())


def command_on_mac(host, arguments):
    if host:
        return ["ssh", "-o", "BatchMode=yes", "-T", "--", host, shlex.join(arguments)]
    return arguments


def notification_command(device, device_host, bundle_id):
    return command_on_mac(device_host, [
        "xcrun", "devicectl", "device", "process", "launch",
        "--device", device, "--no-activate", "--terminate-existing", "--",
        bundle_id, "installed", bundle_id,
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", required=True, help="iPhone identifier shown by remote-ios devices")
    parser.add_argument("--device-host", help="SSH alias or user@host for the Mac paired with the iPhone")
    parser.add_argument("--bell-bundle-id", help="Installed BuildBell bundle ID")
    args = parser.parse_args()

    try:
        bundle_id = notification_bundle_id(args.bell_bundle_id)
        subprocess.run(notification_command(args.device, args.device_host, bundle_id), check=True)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Could not request the BuildBell test notification: {error}", file=sys.stderr)
        return 1

    print("BuildBell test notification requested. Check the iPhone to confirm delivery.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
