#!/usr/bin/env python3
"""Check an existing BuildBell installation and request a test notification."""

import argparse
import json
import shutil
import subprocess
import sys

from buildbell_config import installed_bundle_id
from request_test_notification import command_on_mac, notification_command


class SetupCheckFailed(Exception):
    """A stage failed and its diagnostics have been printed."""


def run(arguments):
    result = subprocess.run(arguments, check=True, capture_output=True, text=True, timeout=45)
    return result.stdout


def check(stage, advice, operation):
    print(f"[CHECK] {stage}", flush=True)
    try:
        result = operation()
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as error:
        print(f"[FAIL] {stage}", file=sys.stderr)
        if isinstance(error, subprocess.TimeoutExpired):
            detail = "The command did not finish within 45 seconds."
        elif isinstance(error, subprocess.CalledProcessError):
            detail = error.stderr.strip() or error.stdout.strip() or f"Exit status {error.returncode}."
        else:
            detail = str(error)
        print(detail, file=sys.stderr)
        print(f"Next step: {advice}", file=sys.stderr)
        raise SetupCheckFailed from None
    print(f"[PASS] {stage}", flush=True)
    return result


def check_local_tools(use_ssh):
    if sys.version_info < (3, 8):
        raise ValueError("Python 3.8 or newer is required.")
    required = ("tar", "ssh") if use_ssh else ("tar",)
    missing = [tool for tool in required if shutil.which(tool) is None]
    if missing:
        raise ValueError(f"Missing commands: {', '.join(missing)}")


def list_installed_apps(args):
    output = run(command_on_mac(args.device_host, [
        "xcrun", "devicectl", "device", "info", "apps",
        "--device", args.device, "--json-output", "-",
    ]))
    apps = json.loads(output)["result"]["apps"]
    if not isinstance(apps, list) or any(not isinstance(app, dict) for app in apps):
        raise ValueError("devicectl returned an unexpected application list.")
    return apps


def check_buildbell(apps, bundle_id):
    if not any(app.get("bundleIdentifier") == bundle_id for app in apps):
        raise ValueError(f"{bundle_id} was not found on the selected iPhone.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-host", help="SSH alias or user@host for the build Mac (omit to check local Xcode)")
    parser.add_argument("--device-host", help="SSH alias or user@host for the Mac paired with the iPhone")
    parser.add_argument("--device", required=True, help="iPhone identifier shown by remote-ios devices")
    parser.add_argument("--bell-bundle-id", help="Installed BuildBell bundle ID")
    args = parser.parse_args()

    try:
        check("Local tools", "Install the missing tools on the CLI machine, then rerun the check.",
              lambda: check_local_tools(args.build_host or args.device_host))
        if args.build_host:
            check(f"SSH to build Mac ({args.build_host})",
                  "Check the build Mac's SSH alias, network, and key-based login. Try ssh -o BatchMode=yes HOST true.",
                  lambda: run(command_on_mac(args.build_host, ["true"])))
        xcode_stage = "Xcode on the build Mac" if args.build_host else "Local Xcode"
        check(xcode_stage, "Select the full Xcode installation on the checked Mac and finish its first launch.",
              lambda: run(command_on_mac(args.build_host, ["xcodebuild", "-version"])))
        if args.device_host and args.device_host != args.build_host:
            check(f"SSH to device Mac ({args.device_host})",
                  "Check the device Mac's SSH alias, network, and key-based login. Try ssh -o BatchMode=yes HOST true.",
                  lambda: run(command_on_mac(args.device_host, ["true"])))
        check("CoreDevice on the device Mac", "On the Mac paired with the iPhone, select an Xcode that provides devicectl.",
              lambda: run(command_on_mac(args.device_host, ["xcrun", "--find", "devicectl"])))
        apps = check(f"iPhone connection ({args.device})",
                     "Unlock the iPhone, check pairing and Developer Mode, then verify the ID with remote-ios devices.",
                     lambda: list_installed_apps(args))
        bundle_id = check("BuildBell configuration", "Check .env or pass the installed app ID with --bell-bundle-id.",
                          lambda: args.bell_bundle_id or installed_bundle_id())
        check("BuildBell installation", "Install BuildBell using the README, or pass its actual ID with --bell-bundle-id.",
              lambda: check_buildbell(apps, bundle_id))
        check("Test notification request", "Check that the iPhone is unlocked and reachable and that BuildBell opens on it.",
              lambda: run(notification_command(args.device, args.device_host, bundle_id)))
    except SetupCheckFailed:
        return 1

    print('On the iPhone, look for "Installation complete" to confirm delivery.')
    print("If it does not appear, allow notifications for BuildBell in Settings and rerun the check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
