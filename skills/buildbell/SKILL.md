---
name: buildbell
description: Build and sign an iOS app on the local Mac or a Mac reached over SSH, then install and verify it on an iPhone. Use BuildBell on the device to report deployment results. Use this skill for requests to install a Debug build, build without installing, or diagnose a failed deployment.
license: MIT
---

# BuildBell

## Prepare the environment and select a target

Use the [CLI](scripts/remote-ios) bundled with this skill. Run `python3 <skill-directory>/scripts/remote-ios` with the actual path to this skill, regardless of the current working directory.

When installing this skill outside the BuildBell repository, create `.env` next to `SKILL.md`. Set `BUILDBELL_BUNDLE_ID` to the bundle ID of the BuildBell app installed on the iPhone, for example `BUILDBELL_BUNDLE_ID=com.yourname.BuildBell`. The copied CLI reports the expected path if this file is missing. Keep it out of version control.

The CLI needs Python 3.8 or later and `tar`. When using another Mac, configure OpenSSH and verify that you can connect without interactive prompts. The build Mac needs Xcode and a signing setup. The Mac paired with the iPhone needs `xcrun devicectl`.

Run `remote-ios devices` to find the device ID. If the iPhone is paired with a different Mac from the one running the CLI, pass that Mac’s SSH alias using `--device-host` for device operations. If several devices are listed and the request does not identify one, ask the user to choose.

Pass the absolute path of the smallest directory containing the project and its dependencies to `--source`. The build includes uncommitted changes and untracked files in that directory. A remote build transfers those files to the build Mac. Specify `--project` or `--workspace` relative to `--source`, and pass the shared scheme with `--scheme`. To build on another Mac, pass its SSH alias with `--build-host`. The CLI otherwise builds on the Mac running it.

## Deploy the target app

Run `remote-ios deploy` to build, sign, and install the app, verify its bundle ID and build version on the iPhone, and request a notification. BuildBell must already be installed on the iPhone receiving the notification.

The CLI uses `--bell-bundle-id` first, then the exported `BUILDBELL_BUNDLE_ID`, then `.env`. The CLI bundled in the BuildBell repository can also read the repository root’s `.env`. The default is `org.buildbell.BuildBell`.

The **Open App** button on the installation result screen requires a URL scheme registered in each target app. In that app’s Xcode target, open **Info → URL Types** and enter the app’s bundle ID under **URL Schemes**. Rebuild and deploy the app, then tap the new notification and tap **Open App**.

`deploy` uses a registered scheme matching the bundle ID automatically. For a different registered custom scheme, pass its name without `://` with `--open-scheme`. If a usable scheme is unavailable, the installation result appears without **Open App**. An undeclared or unsupported override also emits a warning.

## Build an artifact

Run `remote-ios build` and report the artifact directory it prints. For automatic signing, add `--allow-provisioning-updates` if signed-in Xcode on the build Mac needs to create or fetch a profile for the selected team. The profile must cover the destination iPhone.

## Install a signed artifact

Pass the existing artifact directory to `remote-ios install`. After installation, run `xcrun devicectl device info apps` on the Mac connected to the iPhone and compare the installed bundle ID and build version with those of the artifact.

If the user also requested a notification, verify the installation first, then run the following command. Add `--device-host <host>` if the device is connected to a different Mac.

```sh
python3 '<skill-directory>/scripts/remote-ios' launch \
  --device '<device-id>' --no-console --no-activate \
  '<buildbell-bundle-id>' installed '<target-app-bundle-id>'
```

To show **Open App** on the result screen for this notification, append the target app’s registered URL scheme as the final argument.

## Diagnose a failure

- For a build failure, read the CLI’s standard error and check the project, scheme, signing team, and connection to the build Mac.
- For an installation or verification failure, read the CLI’s standard error. Use `remote-ios devices` to check device connectivity and compare the output of `xcrun devicectl device info apps` with the artifact’s `build.json`. Tapping a verification failure notification shows **Error details** in BuildBell when available.
- After CoreDevice accepts the request, check the iPhone’s notification settings if the notification is missing.

### CLI exit codes

| Code | Meaning | What to report or check |
| --- | --- | --- |
| `0` | The command succeeded. For `deploy`, the app was installed and verified, and CoreDevice accepted the notification request. | Report acceptance and whether the notification was seen on the iPhone. |
| `1` | An operation failed, such as reading configuration, building, installing, or verifying. | Read standard error and report the failed step and its cause. |
| `2` | The CLI rejected the command-line arguments. | Check the usage message or run the subcommand with `--help`. |
| `3` | For `deploy`, installation and verification succeeded, but the notification request failed. | Report the successful installation and the notification failure. Check the launch error and the installed BuildBell bundle ID. |
| `130` | The CLI caught a keyboard interrupt. | Report that the operation was interrupted. |

`launch` and the launch stage of `run` hand off to `devicectl` or SSH. Once the handoff succeeds, that program supplies the exit code.

## Report results

Report the artifact path, device, bundle ID, and installation verification result as applicable. If the operation failed, say which step failed. Report when the device accepted the notification request and whether the notification was confirmed on the iPhone.
