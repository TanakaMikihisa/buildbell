---
name: buildbell
description: Build and sign an iOS app on the local Mac or a Mac reached over SSH, then install and verify it on an iPhone. Use BuildBell on the device to report deployment results. Use this skill for requests to install a Debug build, build without installing, or diagnose a failed deployment.
license: MIT
---

# BuildBell

## Prepare the environment and select a target

Use the [CLI](scripts/remote-ios) bundled with this skill. Run `python3 <skill-directory>/scripts/remote-ios` with the actual path to this skill, regardless of the current working directory.

The CLI needs Python 3.8 or later and `tar`. When using another Mac, configure OpenSSH and verify that you can connect without interactive prompts. The build Mac needs Xcode and a signing setup. The Mac paired with the iPhone needs `xcrun devicectl`.

Run `remote-ios devices` to find the device ID. If the iPhone is paired with a different Mac from the one running the CLI, pass that Mac’s SSH alias using `--device-host` for device operations. If several devices are listed and the request does not identify one, ask the user to choose.

Pass the absolute path of the smallest directory containing the project and its dependencies to `--source`. The build includes uncommitted changes and untracked files in that directory. A remote build transfers those files to the build Mac. Specify `--project` or `--workspace` relative to `--source`, and pass the shared scheme with `--scheme`. To build on another Mac, pass its SSH alias with `--build-host`. The CLI otherwise builds on the Mac running it.

## Deploy the target app

Run `remote-ios deploy` to build, sign, and install the app, verify its bundle ID and build version on the iPhone, and request a notification. BuildBell must already be installed on the iPhone receiving the notification.

The CLI reads `BUILDBELL_BUNDLE_ID` from the environment or the BuildBell checkout’s `.env` and defaults to `org.buildbell.BuildBell`. Pass `--bell-bundle-id` to override it. To override the URL scheme used to open the target app from a notification, pass a scheme the app has registered with `--open-scheme`.

## Build an artifact

Run `remote-ios build` and report the artifact directory it prints.

## Install a signed artifact

Pass the existing artifact directory to `remote-ios install`. After installation, run `xcrun devicectl device info apps` on the Mac connected to the iPhone and compare the installed bundle ID and build version with those of the artifact.

If the user also requested a notification, verify the installation first, then launch BuildBell with the arguments `installed <target-app-bundle-id>`.

## Diagnose a failure

- For a build failure, read the CLI’s standard error and check the project, scheme, signing team, and connection to the build Mac.
- For an installation or verification failure, use `remote-ios devices` to check device connectivity and compare the output of `xcrun devicectl device info apps` with the artifact’s `build.json`.
- If the app is installed and the notification is missing, check the CLI output for launch-request errors, the BuildBell bundle ID on the target iPhone, and the iPhone’s notification settings.

## Report results

Report the artifact path, device, bundle ID, and installation verification result as applicable. If the operation failed, say which step failed. Report when the device accepted the notification request and whether the notification was confirmed on the iPhone.
