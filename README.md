# BuildBell

![BuildBell icon, a white bell on a black background](docs/images/buildbell-icon-rounded.png)

[![Build requires macOS and Xcode](https://img.shields.io/badge/build-macOS%20%2B%20Xcode-147EFB)](#1-prepare-your-mac-and-iphone)
[![BuildBell app supports iOS 16 and later](https://img.shields.io/badge/BuildBell%20app-iOS%2016%2B-147EFB)](#2-build-and-install-buildbell)
[![MIT license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Latest release](https://img.shields.io/github/v/release/TanakaMikihisa/buildbell)](https://github.com/TanakaMikihisa/buildbell/releases/latest)
[![CLI tests](https://github.com/TanakaMikihisa/buildbell/actions/workflows/cli-tests.yml/badge.svg?branch=main)](https://github.com/TanakaMikihisa/buildbell/actions/workflows/cli-tests.yml)

BuildBell lets AI agents build and install iOS apps on physical devices from the command line. It uses Xcode’s command-line tools and asks the BuildBell app on the iPhone to notify you of the result, including failures. You can also [use SSH](#use-ssh) to build remotely.

## Set up BuildBell

Some setup steps require you to interact with your iPhone. On Macs with Device Hub, agents such as Codex may be able to handle some of those steps for you. Ask your agent to set up and test BuildBell using the instructions in this README and [AGENTS.md](AGENTS.md).

### 1. Prepare your Mac and iPhone

#### On your devices

**Start with USB.** Unlock your iPhone and connect it to the Mac that will install the app using a data-capable USB cable. If the Mac asks to allow the accessory, click **Allow**. On the iPhone, tap **Trust** when the **Trust This Computer?** alert appears and enter your passcode if prompted. If Xcode shows a **Pair** button for the iPhone, click it. [Apple’s guide to the trust alert](https://support.apple.com/en-us/109054)

<img src="https://cdsassets.apple.com/live/7WUAS350/images/ios/ios-16-iphone-14-pro-trust-this-computer-prompt.png" alt="The iPhone’s Trust This Computer? alert, with Trust and Don’t Trust buttons" width="260">

Once paired, the Mac can install and launch apps over Wi-Fi when both devices are on the same network, IPv6 is enabled, and the network allows them to communicate. A guest network may block communication between devices, and an unstable connection can interrupt an install. Keep the cable connected through the first setup test for the most reliable connection. See [how to verify Wi-Fi installation](#can-i-unplug-the-cable-and-install-over-wi-fi-without-ssh). [Apple’s guide to wired and wireless pairing](https://developer.apple.com/documentation/xcode/managing-your-simulated-and-physical-devices-in-device-hub)

On your iPhone, open **Settings → Privacy & Security**, scroll down to **Security**, and tap **Developer Mode**. Turn it on, then tap **Turn On** again after the iPhone restarts. If the option is missing, start pairing the iPhone with Xcode. [Apple’s Developer Mode guide](https://developer.apple.com/documentation/xcode/enabling-developer-mode-on-a-device)

![Developer Mode highlighted in the Security section of the iPhone’s Privacy & Security settings](docs/images/ios-privacy-and-security.png)

Sign in under **Xcode → Settings → Apple Accounts** on the Mac that will build the app. Xcode uses this account to manage development signing. [Apple’s guide to running apps on physical devices](https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices)

#### For your agent

Check that the Mac running the CLI has Python 3.8 or later and `tar`. Verify that Xcode and signing are set up on the build Mac and that Xcode’s `devicectl` is available on the Mac connected to the iPhone. Run the following command from the repository root. If several devices are listed, ask the user which iPhone to use.

```sh
./scripts/remote-ios devices
```

### 2. Build and install BuildBell

#### On your Mac

Copy [`.env.sample`](.env.sample) to `.env` at the repository root to share signing settings between Xcode and the CLI. Use plain, unquoted `KEY=value` entries.

- **Bundle ID (`BUILDBELL_BUNDLE_ID`)**. Choose a unique ID for your copy, such as `com.yourname.BuildBell`, replacing `yourname` with a name you choose. Keep this ID for the launch command and skill setup. The project’s default is `org.buildbell.BuildBell`.
- **Signing team (`BUILDBELL_DEVELOPMENT_TEAM`)**. Pick an existing team available to your Apple Account in Xcode. For personal testing, choose your **Personal Team** if Xcode offers it. In `.env` or with `--team`, use that team’s Apple-assigned 10-character ID. Xcode’s **Team** menu shows the team by name.

To set up signing in Xcode, open `BuildBell.xcodeproj` and select **BuildBell** under **TARGETS**. Under **Signing & Capabilities**, enable **Automatically manage signing** and select your team. If prompted to register the iPhone, select it as the run destination and click **Register Device**.

![The Team menu highlighted in Xcode’s Signing & Capabilities tab](docs/images/xcode-signing-team.png)

After selecting a team in Xcode, run this command from the repository root to display the resolved team ID.

```sh
xcodebuild -project BuildBell.xcodeproj -scheme BuildBell -showBuildSettings \
  | awk '$1 == "DEVELOPMENT_TEAM" && $2 == "=" { print $3; exit }'
```

If you prefer to enter the bundle ID in Xcode, set it in **Signing & Capabilities** and use the same ID in the CLI setup below. To install from Xcode, select your iPhone as the run destination, click **Run**, and continue to step 3.

#### For your agent

Build and sign the `BuildBell` scheme with the configured team, then install it on the selected iPhone. If the build Mac still needs a signing certificate or development provisioning profile, add `--allow-provisioning-updates` to let signed-in Xcode create or fetch them. The profile must cover the iPhone. If the device is missing from the profile, register it in Xcode as described above, then rerun the build.

Pass the artifact directory printed by `build` to `install`. After installation, run `xcrun devicectl device info apps --device '<device-id>'` on the Mac connected to the iPhone and verify that BuildBell’s bundle ID appears.

```sh
./scripts/remote-ios build --source . --project BuildBell.xcodeproj \
  --scheme BuildBell --allow-provisioning-updates
./scripts/remote-ios install '<artifact-directory>' --device '<device-id>'
```

Use the device ID from step 1. To override the configured signing team, pass `--team '<team-id>'` with the Apple-assigned ID. You can omit `--allow-provisioning-updates` when the build Mac already has a suitable certificate and profile. For SSH builds of BuildBell, the CLI passes the configured bundle ID and team ID to Xcode and keeps the local `.env` files and root `private/` on the CLI machine.

### 3. Allow notifications and verify the test notification

#### On your iPhone

When BuildBell asks to send notifications, tap **Allow**. If notifications are off, tap **Open Notification Settings** in BuildBell and turn on **Allow Notifications**. Return to BuildBell and look for **Ready to receive notifications.** After the test runs, confirm that **Installation complete** appears on the iPhone.

#### For your agent

Launch BuildBell so iOS can show the notification permission prompt. Replace `<buildbell-bundle-id>` with the bundle ID of the installed app, which is the ID in `.env` or `org.buildbell.BuildBell` by default.

```sh
./scripts/remote-ios launch --device '<device-id>' \
  --no-console '<buildbell-bundle-id>'
```

### Setup test

After installing BuildBell and allowing notifications, run the [setup test](scripts/check_setup.py) from the repository root.

```sh
python3 scripts/check_setup.py --device '<device-id>'
```

The setup test and `deploy` use the bundle ID in `.env` automatically. Use `--bell-bundle-id '<buildbell-bundle-id>'` to override it.

The test checks the CLI environment, Xcode and CoreDevice, the iPhone connection, the BuildBell installation, and the request to send a test notification. If you specify another Mac, it also checks the SSH connection.

On failure, the test stops and prints `[FAIL]` with the step name, details, and a `Next step` suggestion. It exits with status `1`. For example, if you see `[FAIL] BuildBell installation`, install BuildBell on the selected iPhone or rerun the test with the installed app’s bundle ID. See the [setup troubleshooting Q&A](#setup-troubleshooting-qa) for common failures.

Exit status `0` means CoreDevice accepted the request. Setup is complete when **Installation complete** appears on the iPhone. If it does not appear, open BuildBell and check whether it shows **Open Notification Settings**. Enable notifications if prompted, then rerun the test. Use the deployment steps below to verify that you can also build and sign the app you want to deploy.

## Deploy your app

To let an AI agent handle deployments, copy the entire [BuildBell skill directory](skills/buildbell/). For Codex, place it in `.agents/skills/buildbell/` under the project root or in `~/.agents/skills/buildbell/` to use it across projects.

In the copied skill directory, create a local `.env` beside `SKILL.md`. Set `BUILDBELL_BUNDLE_ID` to the ID of BuildBell installed on your iPhone. For example, if you chose `com.yourname.BuildBell` during setup, use the following entry.

```dotenv
BUILDBELL_BUNDLE_ID=com.yourname.BuildBell
```

The copied CLI requires this file. Keep it out of version control. The repository’s `./scripts/remote-ios` also supports the `.env` at the BuildBell repository root.

### Open the target app from a notification (optional)

To open the installed app by tapping its success notification, register a custom URL scheme **in each target app**. The setup belongs to the app you deploy.

1. In Xcode, select the target app under **Targets**, then open **Info → URL Types**.
2. Add a URL type. Enter the target app’s bundle ID, such as `com.example.MyApp`, in both **Identifier** and **URL Schemes**. Enter the scheme without `://`.
3. Rebuild and deploy the app. Tap the new **Installation complete** notification to open the app. If iOS cannot open it, use **Open App** in BuildBell to retry. `deploy` uses a registered scheme that matches the target app’s bundle ID automatically. To use another registered scheme, pass `--open-scheme <scheme>`.

Without a registered scheme, BuildBell displays the installation result. Choose a scheme unique to your app so iOS can route the link to it. [Apple’s guide to custom URL schemes](https://developer.apple.com/documentation/xcode/defining-a-custom-url-scheme-for-your-app)

### Use the CLI

Find your iPhone’s device ID with `./scripts/remote-ios devices`, then run:

```sh
./scripts/remote-ios deploy \
  --source ./MyApp --project MyApp.xcodeproj --scheme MyApp \
  --device '<device-id>'
```

The CLI builds and signs the app, installs it on the iPhone, and checks its bundle ID and build version before asking BuildBell to send a notification. The terminal shows the artifact directory and any build, installation, or verification diagnostics.

The notification shows the target app’s name above the result, such as **Installation complete** or **Build failed**. When `deploy` finds a small PNG for the primary icon in the built app, BuildBell attaches it to the notification and shows it on the installation result screen. Otherwise the result screen shows a generic app icon.

`deploy` exits with status `0` when CoreDevice accepts the notification request after verifying the installation. Status `3` means the app was installed and verified but the notification request failed. If verification fails and a notification arrives, tap it to see **Error details** in BuildBell.

If `--open-scheme` specifies an undeclared or unsupported scheme, the CLI warns and the result screen omits **Open App**.

To request a success notification after using `install` on its own, first verify the target app’s bundle ID and build version with `xcrun devicectl device info apps --device '<device-id>'` on the device Mac. Then pass the `installed` event and target bundle ID to `launch`.

```sh
./scripts/remote-ios launch --device '<device-id>' --no-console --no-activate \
  '<buildbell-bundle-id>' installed '<target-app-bundle-id>'
```

To open the target app when this notification is tapped, append the target app’s registered URL scheme as the final argument.

## Use SSH

Enable **Remote Login** on the remote Mac and configure access from the machine running the CLI, for example with an SSH key. Verify that the connection works without prompts by running a command such as `ssh -o BatchMode=yes builder-mac true`.

Use your own SSH aliases in place of the example names `builder-mac` and `desk-mac`.

- To build on another Mac, add `--build-host builder-mac` to `build`, `run`, `deploy`, or the setup test.
- If the iPhone is connected to another Mac, add `--device-host desk-mac` to `devices`, `install`, `launch`, `run`, `deploy`, or the setup test.

This example specifies both the build Mac and the Mac connected to the iPhone.

```sh
./scripts/remote-ios deploy \
  --source ./MyApp --project MyApp.xcodeproj --scheme MyApp \
  --build-host builder-mac --device-host desk-mac --device '<device-id>'
```

## Usage notes

The iPhone must be accessible from the Mac that installs the app. If the connection fails, check the terminal output. The CLI reports when CoreDevice accepts the notification request.

When building on another Mac, BuildBell transfers uncommitted changes and untracked files inside `--source`. Use the smallest source directory that contains the project and its dependencies.

## Development

Run the CLI test suite with `python3 -m unittest discover -s tests`.

To enable the repository’s pre-commit hook, run `git config core.hooksPath .githooks`. Git ignores the local `.env`, and the hook rejects it even if it is force-added. The hook also strips personal signing values saved by Xcode and replaces copies of your local bundle ID in staged text. Review screenshots and other binary assets before staging them.

## Setup troubleshooting Q&A

### Why is my iPhone missing or unavailable over USB?

Unlock the iPhone and keep it awake. If the Mac asks to allow the accessory, click **Allow**. If the iPhone asks whether to trust the Mac, tap **Trust**. Check under **Locations** in Finder. If the iPhone is missing there, connect it directly with a data-capable cable and try another port. If Finder shows it, open Xcode’s Device Hub or **Devices and Simulators**, then run `./scripts/remote-ios devices` again. [Apple’s guide to USB recognition](https://support.apple.com/en-us/108643)

### Finder sees my iPhone. Why does CoreDevice still say it must be paired?

Select the iPhone in Device Hub and click **Pair** if prompted. On the connected Mac, you can also run `xcrun devicectl manage pair --device '<device-id>'`. Follow any prompts on the iPhone and verify that **Developer Mode** is on. If Developer Mode is missing from **Settings → Privacy & Security**, start pairing in Xcode first. If the setup test reports CoreDevice error `4016`, check that the iPhone is unlocked, reachable, and paired before retrying. [Apple’s pairing guide](https://developer.apple.com/documentation/xcode/managing-your-simulated-and-physical-devices-in-device-hub) · [Apple’s Developer Mode guide](https://developer.apple.com/documentation/xcode/enabling-developer-mode-on-a-device)

### Can I unplug the cable and install over Wi-Fi without SSH?

Yes. Pair the iPhone with the Mac, put both on the same Wi-Fi network with IPv6 enabled, and disconnect the cable. Keep the iPhone unlocked while testing and rerun `./scripts/remote-ios devices`. You can confirm the transport by running `xcrun devicectl list devices --quiet --json-output -` and finding `"transportType": "localNetwork"` and `"tunnelState": "connected"` in the iPhone’s record. Run the same install and setup test commands on that Mac.

If the iPhone disappears after unplugging, check that both devices are on the same network and use a network that lets them communicate with each other. You can reconnect by USB to confirm pairing. With iOS 27 or later and a compatible Xcode, you can also start pairing over Wi-Fi from **Pair Nearby Device** in Device Hub. [Apple’s guide to wired and wireless pairing](https://developer.apple.com/documentation/xcode/managing-your-simulated-and-physical-devices-in-device-hub)

### Why does the setup test fail at Xcode or CoreDevice?

Check the active developer directory with `xcode-select -p`, then run `xcodebuild -version` and `xcrun --find devicectl`. If the active directory points to Command Line Tools or an older Xcode, select a full Xcode installation that supports the iPhone’s iOS version and open it once to finish setup. Run these checks on the Mac named in the failed step, especially if you use different Macs for building and installing. [Apple’s Xcode compatibility table](https://developer.apple.com/xcode/system-requirements/)

### Why does the build say that no provisioning profile matches?

Check that the build Mac is signed in to Xcode with access to the selected team and that `BUILDBELL_DEVELOPMENT_TEAM` contains the team’s 10-character ID. Use a unique `BUILDBELL_BUNDLE_ID` and make sure the development profile covers that ID and the target iPhone. For automatic signing, use `--allow-provisioning-updates` to let Xcode create or fetch the profile. If Xcode asks you to register the iPhone, select it as the run destination and register it before rebuilding. [Apple’s guide to development provisioning](https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices)

### Why does the setup test say BuildBell is missing when I can see it on the iPhone?

Check that `--device` points to the intended iPhone. On the Mac connected to it, run `xcrun devicectl device info apps --device '<device-id>'` and compare the installed BuildBell bundle ID with `BUILDBELL_BUNDLE_ID` in `.env`. Set the variable to the installed ID or pass `--bell-bundle-id '<installed-id>'` to the setup test or `deploy`. When running the copied skill’s CLI, put its `.env` beside `SKILL.md`.

### Why did the notification request fail with CoreDevice error 10004?

CoreDevice could not determine the process ID of the launched app. Keep the iPhone unlocked and connected, open BuildBell to make sure it launches, then wait for it to finish opening and rerun the [setup test](#setup-test). If the same error repeats, check whether BuildBell opens normally from the iPhone’s Home Screen and review the failed step’s output.

### Why did the setup test pass but no notification appeared?

A pass means that CoreDevice accepted the request. The final check is whether **Installation complete** appears on the iPhone. Open BuildBell, tap **Open Notification Settings** if shown, and turn on **Allow Notifications**. This is also the first check if BuildBell reports that notifications are **not authorized**, including after a reinstall. Return to BuildBell and rerun the test. If permission is already on, check Notification Center and whether Focus or Scheduled Summary is delaying the alert. [Apple’s notification settings guide](https://support.apple.com/guide/iphone/change-notification-settings-iph7c3d96bab/ios)

### Why does `deploy` exit with status 3?

The target app was installed and verified. The request to launch BuildBell for a notification failed. Read the terminal’s launch error, check that the configured BuildBell bundle ID matches the installation, and confirm that BuildBell opens on the iPhone. Use the [setup test](#setup-test) to check the notification separately. You can verify the installed app without rebuilding it.

### Why does tapping the notification open BuildBell instead of my app?

BuildBell shows the result when it has no supported URL scheme for the target app. Register a custom scheme in that app’s Xcode target under **Info → URL Types**, rebuild and deploy, then tap the new notification. `deploy` uses a registered scheme matching the target app’s bundle ID automatically. For a different registered scheme, pass `--open-scheme '<scheme>'`. See [how to set up a target app’s URL scheme](#open-the-target-app-from-a-notification-optional).

[MIT License](LICENSE)
