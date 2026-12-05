# BuildBell

![BuildBell icon, a white bell on a black background](docs/images/buildbell-icon-rounded.png)

BuildBell lets AI agents build and install iOS apps on physical devices from the command line. It uses Xcode’s command-line tools and sends a notification to the iPhone with the result, including when an installation fails. You can also [use SSH](#use-ssh) to build remotely.

## Set up BuildBell

Some setup steps require you to interact with your iPhone. On Macs with Device Hub, agents such as Codex may be able to handle some of those steps for you. Ask your agent to set up and test BuildBell using the instructions in this README and [AGENTS.md](AGENTS.md).

### 1. Prepare your Mac and iPhone

#### On your devices

Connect your iPhone to the Mac that will install the app. If the iPhone asks whether to trust the Mac, tap **Trust**.

On your iPhone, open **Settings → Privacy & Security**, scroll down to **Security**, and tap **Developer Mode**. Turn it on, then tap **Turn On** again after the iPhone restarts. If the option is missing, start pairing the iPhone with Xcode. [Apple’s Developer Mode guide](https://developer.apple.com/documentation/xcode/enabling-developer-mode-on-a-device)

![Developer Mode highlighted in the Security section of the iPhone’s Privacy & Security settings](docs/images/ios-privacy-and-security.png)

If signing requires an Apple Account, sign in to Xcode on the Mac that will build the app.

#### For your agent

Check that the Mac running the CLI has Python 3.8 or later and `tar`. Verify that Xcode and signing are set up on the build Mac and that Xcode’s `devicectl` is available on the Mac connected to the iPhone. Run the following command from the repository root. If several devices are listed, ask the user which iPhone to use.

```sh
./scripts/remote-ios devices
```

### 2. Build and install BuildBell

#### On your Mac

If your agent asks which development team to use for signing, tell it which team to select.

To configure signing once for Xcode and the CLI, copy [`.env.sample`](.env.sample) to `.env` at the repository root. Set `BUILDBELL_BUNDLE_ID` to a unique bundle ID and `BUILDBELL_DEVELOPMENT_TEAM` to your 10-character Apple Developer team ID. Use plain, unquoted `KEY=value` entries. The public bundle ID is `org.buildbell.BuildBell`.

For manual setup, open `BuildBell.xcodeproj` in Xcode and select **BuildBell** under **TARGETS**. Open **Signing & Capabilities** and choose your development team from the **Team** menu.

![The Team menu highlighted in Xcode’s Signing & Capabilities tab](docs/images/xcode-signing-team.png)

Set a unique bundle ID if signing requires one. Select your iPhone as the run destination, click **Run**, and continue to step 3.

#### For your agent

Build and sign the `BuildBell` scheme with the configured team, then install it on the selected iPhone. Pass the artifact directory printed by `build` to `install`. After installation, run `xcrun devicectl device info apps` on the Mac connected to the iPhone and verify that BuildBell’s bundle ID appears in the list.

```sh
./scripts/remote-ios build --source . --project BuildBell.xcodeproj \\
  --scheme BuildBell --team '<team-id>'
./scripts/remote-ios install '<artifact-directory>' --device '<device-id>'
```

Use the device ID from step 1. `--team` overrides the team in `.env`; omit it to use the local setting. For SSH builds of BuildBell, the CLI passes only the bundle ID and team ID to Xcode and leaves `.env` and `private/` on the local machine.

### 3. Allow notifications and verify the test notification

#### On your iPhone

When BuildBell asks to send notifications, tap **Allow**. If you previously declined, enable notifications for BuildBell in **Settings**. After the test runs, confirm that **Installation complete** appears on the iPhone.

#### For your agent

Launch BuildBell so iOS can show the notification permission prompt. Replace `<buildbell-bundle-id>` with the bundle ID of the installed app, which is the ID in `.env` or `org.buildbell.BuildBell` by default.

```sh
./scripts/remote-ios launch --device '<device-id>' \\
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

Exit status `0` means CoreDevice accepted the request. Setup is complete when **Installation complete** appears on the iPhone. If it does not appear, allow notifications for BuildBell in **Settings** and rerun the test. Use the deployment steps below to verify that you can also build and sign the app you want to deploy.

## Deploy your app

To let an AI agent handle deployments, copy the entire [BuildBell skill directory](skills/buildbell/). For Codex, place it in `.agents/skills/buildbell/` under the project root or in `~/.agents/skills/buildbell/` to use it across projects.

### Use the CLI

Find your iPhone’s device ID with `./scripts/remote-ios devices`, then run:

```sh
./scripts/remote-ios deploy \\
  --source ./MyApp --project MyApp.xcodeproj --scheme MyApp \\
  --device '<device-id>'
```

The CLI builds and signs the app, installs it on the iPhone, and checks its bundle ID and build version before asking BuildBell to send a notification. The terminal shows the artifact directory and any build or installation diagnostics.

Tap the notification to see the result in BuildBell. If the target app registers its bundle ID as a URL scheme, tapping a successful installation notification opens the app. If it uses a different registered scheme, pass `--open-scheme <scheme>`.

## Use SSH

Enable **Remote Login** on the remote Mac and configure access from the machine running the CLI, for example with an SSH key. Verify that the connection works without prompts by running a command such as `ssh -o BatchMode=yes builder-mac true`.

- To build on another Mac, add `--build-host builder-mac` to `build`, `run`, `deploy`, or the setup test.
- If the iPhone is connected to another Mac, add `--device-host desk-mac` to `devices`, `install`, `launch`, `run`, `deploy`, or the setup test.

This example specifies both the build Mac and the Mac connected to the iPhone.

```sh
./scripts/remote-ios deploy \\
  --source ./MyApp --project MyApp.xcodeproj --scheme MyApp \\
  --build-host builder-mac --device-host desk-mac --device '<device-id>'
```

## Usage notes

The iPhone must be accessible from the Mac that installs the app. If the connection fails, check the terminal output. The CLI reports when CoreDevice accepts the notification request.

When building on another Mac, BuildBell transfers uncommitted changes and untracked files inside `--source`. Use the smallest source directory that contains the project and its dependencies.

## Development

Run the CLI test suite with `python3 -m unittest discover -s tests`.

To enable the repository’s pre-commit hook, run `git config core.hooksPath .githooks`. Git ignores the local `.env`, and the hook rejects it even if it is force-added. The hook also strips personal signing values saved by Xcode and replaces copies of your local bundle ID in staged text. Review screenshots and other binary assets before staging them.

[MIT License](LICENSE)
