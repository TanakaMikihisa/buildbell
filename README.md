# BuildBell

![BuildBell logo](docs/images/buildbell-icon-rounded.png)

[![MIT license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Latest release](https://img.shields.io/github/v/release/TanakaMikihisa/buildbell)](https://github.com/TanakaMikihisa/buildbell/releases/latest)
[![CLI tests](https://github.com/TanakaMikihisa/buildbell/actions/workflows/cli-tests.yml/badge.svg?branch=main)](https://github.com/TanakaMikihisa/buildbell/actions/workflows/cli-tests.yml)

BuildBell is a Mac CLI that builds an existing iOS app, installs it on a connected iPhone, verifies the installed build, and opens it directly. It can use the local Mac or separate Macs over SSH. The target app is the only app it installs on the iPhone.

## Build and launch

From the BuildBell checkout, use `devices` to find the iPhone’s identifier and pass it to `deploy`. Keep the iPhone unlocked for the launch.

```sh
./scripts/remote-ios devices

./scripts/remote-ios deploy \
  --source ../MyApp --scheme MyApp \
  --device '<device-id>'
```

`deploy` opens the target app by default and exits once CoreDevice accepts the launch request. The terminal prints the artifact directory and reports installation verification. BuildBell selects the only workspace or project in the source directory when it can. Use `--workspace` or `--project` to select one explicitly. Paths are relative to `--source`.

## First-time setup

1. Install Xcode on the Macs that build or install the app. The Mac running BuildBell needs Python 3.8 or newer and `tar`.
2. Pair the iPhone with the Mac that will install the app. Start with a USB data cable, accept the trust prompt, and enable **Settings → Privacy & Security → Developer Mode**. [Pair a device](https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices) · [Enable Developer Mode](https://developer.apple.com/documentation/xcode/enabling-developer-mode-on-a-device)
3. Sign in under **Xcode → Settings → Apple Accounts** on the build Mac and configure the target for automatic signing with your team. A regular Apple Account can use **Personal Team** for testing on your own iPhone. Paid Apple Developer Program membership is optional. Personal Team profiles expire after seven days, and the target needs a Debug configuration that uses supported capabilities. [Apple’s Personal Team limits](https://developer.apple.com/help/account/basics/about-your-developer-account)

For a first CLI build with automatic signing, pair the iPhone with the build Mac and add `--allow-provisioning-updates` to `deploy`. BuildBell passes the iPhone as the Xcode build destination so Xcode can register it and create a profile. If one remote Mac handles both steps, use the same SSH host alias for `--build-host` and `--device-host`. If two Macs handle those steps, use a profile on the build Mac that already covers the iPhone. Pass `--team '<team-id>'` to override the target’s signing team.

## Build, install, or launch separately

```sh
./scripts/remote-ios build --source ../MyApp --scheme MyApp
./scripts/remote-ios install '<artifact-directory>' --device '<device-id>'
./scripts/remote-ios launch --device '<device-id>' --no-console '<app-bundle-id>'
```

The artifact contains `build.zip` and `build.json`. The metadata includes the app’s bundle ID, build version, and source paths. The archive also contains the dSYM when Xcode produces one.

Use `run` with the same build and device arguments as `deploy` to stream the app’s console. `run --no-console` returns after launch.

## Use SSH

Enable **Remote Login** on the remote Mac and configure OpenSSH so the machine running the CLI can connect in batch mode. Use `--build-host` for a separate build Mac and `--device-host` for the Mac paired with the iPhone. Either flag can be used on its own.

```sh
./scripts/remote-ios deploy \
  --source ../MyApp --scheme MyApp \
  --build-host builder-mac --device-host desk-mac --device '<device-id>'
```

A remote build transfers the current contents of `--source`, including uncommitted and untracked files. Use the smallest directory containing the project and its dependencies.

## Use with an agent

Copy the entire [BuildBell skill directory](skills/buildbell/) to `.agents/skills/buildbell/` in the target project or to `~/.agents/skills/buildbell/` for use across projects.

## Upgrade an existing installation

Use `deploy` with your usual build and device arguments. Remove old flags such as `--bell-bundle-id`, `--open-scheme`, and `--mode launch` from scripts. Refresh any copied BuildBell skill with the version from this checkout. You can uninstall the previous BuildBell helper app from the iPhone.

## Troubleshooting

- If the device is missing, unlock it, reconnect the USB cable, and check pairing and Developer Mode in Xcode. A paired device may also work over Wi-Fi where the local network supports the connection.
- If signing fails, confirm the target’s team and that its development profile covers the iPhone. For a Personal Team with an expired profile, retry with `--allow-provisioning-updates`.
- If `deploy` exits with status `4`, the app was installed and verified. Check the launch error, unlock the iPhone if necessary, and retry with `launch`.

## Development

Run `python3 -m unittest discover -s tests` to test the CLI with mocked SSH and Xcode tools. See [AGENTS.md](AGENTS.md) for repository conventions.
