# BuildBell

![BuildBell icon, a white bell on a black background](docs/images/buildbell-icon-rounded.png)

BuildBell lets AI agents build and install iOS apps on physical devices from the command line. It uses Xcode’s command-line tools and asks the BuildBell app on the iPhone to notify you of the result, including failures. You can also [use SSH](#use-ssh) to build remotely.

## Set up BuildBell

Some setup steps require you to interact with your iPhone. On Macs with Device Hub, agents such as Codex may be able to handle some of those steps for you. Ask your agent to set up and test BuildBell using the instructions in this README and [AGENTS.md](AGENTS.md).

### 1. Prepare your Mac and iPhone

#### On your devices

Connect your iPhone to the Mac that will install the app. If the iPhone asks whether to trust the Mac, tap **Trust**.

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

On failure, the test stops and prints `[FAIL]` with the step name, details, and a `Next step` suggestion. It exits with status `1`. For example, if you see `[FAIL] BuildBell installation`, install BuildBell on the selected iPhone or rerun the test with the installed app’s bundle ID.

Exit status `0` means CoreDevice accepted the request. Setup is complete when **Installation complete** appears on the iPhone. If it does not appear, open BuildBell and check whether it shows **Open Notification Settings**. Enable notifications if prompted, then rerun the test. Use the deployment steps below to verify that you can also build and sign the app you want to deploy.

## Deploy your app

To let an AI agent handle deployments, copy the entire [BuildBell skill directory](skills/buildbell/). For Codex, place it in `.agents/skills/buildbell/` under the project root or in `~/.agents/skills/buildbell/` to use it across projects.

In the copied skill directory, create a local `.env` beside `SKILL.md`. Set `BUILDBELL_BUNDLE_ID` to the ID of BuildBell installed on your iPhone. For example, if you chose `com.yourname.BuildBell` during setup, use the following entry.

```dotenv
BUILDBELL_BUNDLE_ID=com.yourname.BuildBell
```

The copied CLI requires this file. Keep it out of version control. The repository’s `./scripts/remote-ios` also supports the `.env` at the BuildBell repository root.

### Open the target app from a notification (optional)

To open the target app when you tap a successful installation notification, register a custom URL scheme **in each target app**. The setup belongs to the app you deploy.

1. In Xcode, select the target app under **Targets**, then open **Info → URL Types**.
2. Add a URL type. Enter the target app’s bundle ID, such as `com.example.MyApp`, in both **Identifier** and **URL Schemes**. Enter the scheme without `://`.
3. Rebuild and deploy the app, then tap the new notification. `deploy` uses a registered scheme that matches the target app’s bundle ID automatically. To use another registered scheme, pass `--open-scheme <scheme>`.

If you skip this setup, tapping the notification opens BuildBell to show the installation result. Choose a scheme unique to your app so iOS can route the link to it. [Apple’s guide to custom URL schemes](https://developer.apple.com/documentation/xcode/defining-a-custom-url-scheme-for-your-app)

### Use the CLI

Find your iPhone’s device ID with `./scripts/remote-ios devices`, then run:

```sh
./scripts/remote-ios deploy \
  --source ./MyApp --project MyApp.xcodeproj --scheme MyApp \
  --device '<device-id>'
```

The CLI builds and signs the app, installs it on the iPhone, and checks its bundle ID and build version before asking BuildBell to send a notification. The terminal shows the artifact directory and any build, installation, or verification diagnostics.

`deploy` exits with status `0` when CoreDevice accepts the notification request after verifying the installation. Status `3` means the app was installed and verified but the notification request failed. If verification fails and a notification arrives, tap it to see **Error details** in BuildBell.

If `--open-scheme` specifies an undeclared or unsupported scheme, the CLI warns and the notification opens BuildBell to show the result.

To request a success notification after using `install` on its own, first verify the target app’s bundle ID and build version with `xcrun devicectl device info apps --device '<device-id>'` on the device Mac. Then pass the `installed` event and target bundle ID to `launch`.

```sh
./scripts/remote-ios launch --device '<device-id>' --no-console --no-activate \
  '<buildbell-bundle-id>' installed '<target-app-bundle-id>'
```

To open the target app from this notification, append its registered URL scheme as the final argument.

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

[MIT License](LICENSE)
