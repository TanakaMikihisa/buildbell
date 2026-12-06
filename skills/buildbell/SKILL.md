---
name: buildbell
description: Build and sign an iOS app locally or over SSH, then install, verify, and launch it directly on an iPhone. Use this skill to deploy a Debug build, build without installing, or diagnose a failed deployment.
license: MIT
---

# BuildBell

Run the [bundled CLI](scripts/remote-ios) with `python3 <skill-directory>/scripts/remote-ios`. It needs Python 3.8 or later and `tar`. The build Mac needs Xcode and a development signing setup. The Mac paired with the iPhone needs Xcode’s `devicectl`. The target app is the only app the CLI installs on the iPhone.

## Prepare the target and run it

1. Run `remote-ios devices` to find the iPhone. Add `--device-host <host>` if the iPhone is paired with a different Mac. If more than one eligible iPhone is connected, ask the user to choose.
2. Select the shared Xcode scheme. Pass the smallest directory containing the project and its dependencies as `--source`. The CLI can select a sole workspace or project in that directory. If needed, pass `--workspace` or `--project` relative to `--source`. A remote build transfers uncommitted and untracked files in the source directory.
3. Run `remote-ios deploy` to build, install, verify the bundle ID and build version, and open the target app on the unlocked iPhone. It returns after CoreDevice accepts the launch request. Use `remote-ios run` when the user asks for console streaming.

```sh
python3 '<skill-directory>/scripts/remote-ios' deploy \
  --source '<source-directory>' --project MyApp.xcodeproj --scheme MyApp \
  --device '<device-id>'
```

Use `--build-host <host>` if another Mac builds the app. Use `--team <team-id>` only when you need to override the target’s signing team. The iPhone requires development signing. For a Personal Team, sign in to Xcode with a regular Apple Account and configure automatic signing for the target. Paid Developer Program membership is optional for personal testing. Add `--allow-provisioning-updates` when Xcode needs to create or refresh a profile. For initial setup, keep the iPhone paired with the build Mac so the CLI can pass it to Xcode for device registration. A separate build Mac needs a profile that already covers the iPhone.

## Build or use an existing artifact

- Run `remote-ios build` for a signed artifact without installing. Report the artifact directory.
- Run `remote-ios install '<artifact-directory>' --device '<device-id>'` to install an existing artifact. To verify separately, compare the installed bundle ID and build version from `xcrun devicectl device info apps` with the artifact’s `build.json`.
- Run `remote-ios launch --device '<device-id>' --no-console '<target-app-bundle-id>'` to open an already installed app. Add `--device-host` as needed.

## CLI exit codes

| Code | Meaning |
| --- | --- |
| `0` | The command completed. For `deploy`, installation was verified and CoreDevice accepted the launch request. |
| `1` | A CLI operation failed. Read the terminal error for the failed step. |
| `2` | The CLI rejected the arguments. |
| `4` | For `deploy`, installation was verified but the target app could not launch. Retry with `launch` after resolving the reported error. |
| `130` | The CLI caught a keyboard interrupt. |

`launch` and the launch stage of `run` hand off to CoreDevice or SSH, which supplies the final exit code. Report the artifact path, target device, bundle ID, and installation and launch results. Report what appeared on the phone only when observed on the device.
