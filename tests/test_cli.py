"""Exercise the SSH, archive, installation, and launch flows without Xcode."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


CLI = Path(__file__).resolve().parents[1] / "scripts" / "remote-ios"
SKILL_SCRIPTS = CLI.parents[1] / "skills" / "buildbell" / "scripts"
ICON_PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aWZ0AAAAASUVORK5CYII="
FAKE_TOOL = r'''#!/usr/bin/env python3
import base64
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import zipfile

tool, *args = sys.argv
tool = Path(tool).name
with open(os.environ["TOOL_LOG"], "a") as log:
    log.write(json.dumps([tool, *args]) + "\n")
if tool == "ssh":
    os.execv("/bin/sh", ["sh", "-c", args[-1]])
elif tool == "xcodebuild":
    if os.getenv("FAIL_BUILD"):
        sys.exit(65)
    assert Path(args[1]).is_dir()
    assert Path("Unsaved.swift").is_file()
    assert not Path(".git").exists()
    if Path(args[1]).name == "BuildBell.xcodeproj":
        assert not Path(".env").exists()
        assert not Path("skills/buildbell/.env").exists()
        assert not Path("private").exists()
    product_dir = Path(args[args.index("-derivedDataPath") + 1]) / "Build/Products/Debug-iphoneos"
    app = product_dir / "Example.app"
    app.mkdir(parents=True)
    info = {
        "CFBundleIdentifier": "dev.example.test",
        "CFBundleExecutable": "Example",
        "CFBundleVersion": "3",
        "CFBundleURLTypes": [{"CFBundleURLSchemes": ["dev.example.test", "https"]}],
    }
    if display_name := os.getenv("TEST_DISPLAY_NAME"):
        info["CFBundleDisplayName"] = display_name
        info["CFBundleName"] = "Example Internal"
    if icon := os.getenv("TEST_APP_ICON"):
        info["CFBundleIcons"] = {"CFBundlePrimaryIcon": {"CFBundleIconFiles": ["AppIcon60x60"]}}
        data = base64.b64decode(icon)
        (app / "AppIcon60x60@2x.png").write_bytes(data)
        (app / "AppIcon60x60@3x.png").write_bytes(data + bytes(32 * 1024))
        (app / "OtherIcon.png").write_bytes(data + b"other")
    (app / "Info.plist").write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
    dsym = product_dir / "Example.app.dSYM/Contents"
    dsym.mkdir(parents=True)
    (dsym / "Info.plist").write_bytes(plistlib.dumps(info))
elif tool == "ditto":
    if args[:2] == ["-c", "-k"]:
        source, archive = map(Path, args[-2:])
        with zipfile.ZipFile(archive, "w") as bundle:
            for path in source.rglob("*"):
                if path.is_file():
                    bundle.write(path, path.relative_to(source.parent))
    elif args[:2] == ["-x", "-k"]:
        with zipfile.ZipFile(args[-2]) as bundle:
            bundle.extractall(args[-1])
    else:
        shutil.copytree(*args)
elif tool == "xcrun":
    if args[1:4] == ["device", "install", "app"]:
        assert (Path(args[-1]) / "Info.plist").is_file()
    elif args[1:4] == ["device", "info", "apps"]:
        if os.getenv("FAIL_VERIFY"):
            print("Pairing failed: reconnect the iPhone.\nCoreDevice rejected the request.", file=sys.stderr)
            sys.exit(5)
        version = "2" if os.getenv("STALE_INSTALL") else "3"
        print(json.dumps({"result": {"apps": [
            {"bundleIdentifier": "dev.example.test", "bundleVersion": version}
        ]}}))
    elif args[1:4] == ["device", "process", "launch"]:
        if os.getenv("FAIL_NOTIFY"):
            print("Could not start BuildBell on the iPhone.", file=sys.stderr)
            sys.exit(7)
'''


class RemoteIOS(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name).resolve()
        self.source = self.root / "Source checkout"
        self.source.mkdir()
        (self.source / "App Project.xcodeproj").mkdir()
        (self.source / ".git").mkdir()
        (self.source / "Unsaved.swift").touch()
        self.output = self.root / "Build Artifact"
        self.log = self.root / "tools.jsonl"
        self.host_tmp = self.root / "Mac temporary directory"
        self.host_tmp.mkdir()
        bin_path = self.root / "bin"
        bin_path.mkdir()
        for name in ("ssh", "xcodebuild", "codesign", "ditto", "xcrun"):
            fake = bin_path / name
            fake.write_text(FAKE_TOOL)
            fake.chmod(0o755)
        self.env = dict(os.environ, PATH=f"{bin_path}:{os.environ['PATH']}",
                        TMPDIR=str(self.host_tmp), TOOL_LOG=str(self.log),
                        BUILDBELL_BUNDLE_ID="org.buildbell.BuildBell")
        self.build_args = [
            "--source", str(self.source), "--scheme", "Example's iPhone Scheme",
            "--build-host", "build-mac", "--output", str(self.output),
        ]

    def cli(self, *args, **env):
        return subprocess.run([str(CLI), *args], env=dict(self.env, **env),
                              capture_output=True, text=True)

    def test_build_install_launch_over_ssh(self):
        result = self.cli("run", *self.build_args, "--device-host", "device-mac",
                          "--device", "device id", "--no-console")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), str(self.output))
        metadata = json.loads((self.output / "build.json").read_text())
        self.assertEqual(metadata["app"], "Example.app")
        self.assertEqual(metadata["dsym"], "Example.app.dSYM")
        self.assertEqual(metadata["bundle_id"], "dev.example.test")
        self.assertTrue((self.output / "build.zip").is_file())
        calls = [json.loads(entry) for entry in self.log.read_text().splitlines()]
        build = next(call for call in calls if call[0] == "xcodebuild")
        self.assertIn("Example's iPhone Scheme", build)
        self.assertIn("./App Project.xcodeproj", build)
        install, launch = [call for call in calls if call[0] == "xcrun"]
        self.assertIn("device id", install)
        self.assertIn("device id", launch)
        self.assertNotIn("--console", launch)
        self.assertEqual(launch[-1], "dev.example.test")
        self.assertEqual(list(self.host_tmp.iterdir()), [])

    def test_local_deploy_verifies_before_notifying_without_ssh(self):
        result = self.cli("deploy", "--source", str(self.source), "--scheme", "Example's iPhone Scheme",
                          "--output", str(self.output), "--device", "device-id")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = [json.loads(entry) for entry in self.log.read_text().splitlines()]
        self.assertNotIn("ssh", [call[0] for call in calls])
        install, verify, notify = [call for call in calls if call[0] == "xcrun"]
        self.assertEqual(install[3:5], ["install", "app"])
        self.assertEqual(verify[3:5], ["info", "apps"])
        self.assertEqual(notify[-4:], [
            "org.buildbell.BuildBell", "installed", "dev.example.test", "dev.example.test"
        ])
        environment = json.loads(notify[notify.index("--environment-variables") + 1])
        self.assertEqual(environment, {"BUILDBELL_APP_NAME": "Example"})

    def test_deploy_sends_the_display_name_and_primary_icon_over_ssh(self):
        result = self.cli("deploy", *self.build_args, "--device-host", "device-mac",
                          "--device", "device-id", TEST_APP_ICON=ICON_PNG, TEST_DISPLAY_NAME="表示名")
        self.assertEqual(result.returncode, 0, result.stderr)
        notify = json.loads(self.log.read_text().splitlines()[-1])
        self.assertEqual(notify[0], "xcrun")
        environment = json.loads(notify[notify.index("--environment-variables") + 1])
        self.assertEqual(environment, {"BUILDBELL_APP_NAME": "表示名", "BUILDBELL_APP_ICON": ICON_PNG})

    def test_buildbell_passes_signing_over_ssh_without_uploading_local_config(self):
        (self.source / "App Project.xcodeproj").rename(self.source / "BuildBell.xcodeproj")
        config = self.source / "Config"
        config.mkdir()
        (config / "BuildBell.xcconfig").touch()
        (self.source / ".env").write_text(
            "BUILDBELL_BUNDLE_ID=dev.example.bell\nBUILDBELL_DEVELOPMENT_TEAM=EXAMPLETEA\n"
        )
        skill = self.source / "skills" / "buildbell"
        skill.mkdir(parents=True)
        (skill / ".env").write_text("BUILDBELL_BUNDLE_ID=dev.example.bell\n")
        (self.source / "private").mkdir()
        result = self.cli("build", *self.build_args)
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = [json.loads(entry) for entry in self.log.read_text().splitlines()]
        build = next(call for call in calls if call[0] == "xcodebuild")
        self.assertIn("PRODUCT_BUNDLE_IDENTIFIER=dev.example.bell", build)
        self.assertIn("DEVELOPMENT_TEAM=EXAMPLETEA", build)

    def test_deploy_reports_build_failure(self):
        result = self.cli("deploy", *self.build_args, "--device", "device-id", FAIL_BUILD="1")
        self.assertNotEqual(result.returncode, 0)
        calls = [json.loads(entry) for entry in self.log.read_text().splitlines()]
        notify, = [call for call in calls if call[0] == "xcrun"]
        self.assertEqual(notify[-3:], ["failed", "build", "Example's iPhone Scheme"])

    def test_deploy_reports_stale_install_as_verification_failure(self):
        result = self.cli("deploy", *self.build_args, "--device", "device-id", STALE_INSTALL="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Installed build was not found", result.stderr)
        calls = [json.loads(entry) for entry in self.log.read_text().splitlines()]
        self.assertEqual(calls[-1][-3:], ["failed", "verify", "Example's iPhone Scheme"])

    def test_deploy_returns_notification_failure_after_verifying_installation(self):
        result = self.cli("deploy", *self.build_args, "--device", "device-id", FAIL_NOTIFY="1")
        self.assertEqual(result.returncode, 3)
        self.assertIn("Verified installation of dev.example.test.", result.stderr)
        self.assertIn("Could not start BuildBell on the iPhone.", result.stderr)
        self.assertNotIn("BuildBell notification requested.", result.stderr)

    def test_deploy_shows_verification_diagnostic_even_if_notification_fails(self):
        result = self.cli("deploy", *self.build_args, "--device-host", "device-mac",
                          "--device", "device-id", FAIL_VERIFY="1", FAIL_NOTIFY="1",
                          TEST_APP_ICON=ICON_PNG, TEST_DISPLAY_NAME="表示名")
        self.assertEqual(result.returncode, 1)
        detail = "Pairing failed: reconnect the iPhone.\nCoreDevice rejected the request."
        self.assertIn(detail, result.stderr)
        _, verify, notify = [json.loads(entry) for entry in self.log.read_text().splitlines()
                             if entry.startswith('["xcrun"')]
        self.assertIn("info", verify)
        environment = json.loads(notify[notify.index("--environment-variables") + 1])
        self.assertEqual(environment, {"BUILDBELL_DIAGNOSTIC": detail,
                                       "BUILDBELL_APP_NAME": "表示名", "BUILDBELL_APP_ICON": ICON_PNG})
        self.assertEqual(notify[-3:], ["failed", "verify", "Example's iPhone Scheme"])

    def test_deploy_ignores_open_scheme_that_cannot_launch_target(self):
        for scheme in ("unregistered", "https"):
            with self.subTest(scheme=scheme):
                result = self.cli("deploy", *self.build_args, "--output", str(self.root / scheme),
                                  "--device", "device-id", "--open-scheme", scheme)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("Verified installation of dev.example.test.", result.stderr)
                self.assertIn(f"Ignoring --open-scheme {scheme!r}", result.stderr)
                notify = json.loads(self.log.read_text().splitlines()[-1])
                self.assertEqual(notify[-3:], ["org.buildbell.BuildBell", "installed", "dev.example.test"])

    def test_launch_passes_arguments_to_buildbell_over_ssh(self):
        result = self.cli("launch", "--device", "device-id", "--device-host", "device-mac",
                          "--no-console", "--no-activate", "org.buildbell.BuildBell",
                          "installed", "dev.example.test")
        self.assertEqual(result.returncode, 0, result.stderr)
        launch = json.loads(self.log.read_text().splitlines()[-1])
        self.assertIn("--no-activate", launch)
        self.assertNotIn("--console", launch)
        self.assertEqual(launch[-4:], ["--", "org.buildbell.BuildBell", "installed", "dev.example.test"])

        result = self.cli("launch", "--device", "device-id", "--no-console",
                          "dev.example.test", "--", "--literal")
        self.assertEqual(result.returncode, 0, result.stderr)
        launch = json.loads(self.log.read_text().splitlines()[-1])
        self.assertEqual(launch[-3:], ["--", "dev.example.test", "--literal"])

    def test_copied_skill_requires_and_uses_env_beside_skill(self):
        skill = self.root / "copied-skill"
        scripts = skill / "scripts"
        scripts.mkdir(parents=True)
        for name in ("remote-ios", "buildbell_config.py"):
            shutil.copyfile(SKILL_SCRIPTS / name, scripts / name)
        cli = [sys.executable, str(scripts / "remote-ios")]
        environment = dict(self.env, BUILDBELL_BUNDLE_ID="")
        result = subprocess.run([*cli, "devices"], cwd=self.source, env=environment,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn(str(skill / ".env"), result.stderr)
        self.assertIn("next to SKILL.md", result.stderr)
        self.assertFalse(self.log.exists())

        (skill / ".env").write_text("BUILDBELL_BUNDLE_ID=dev.example.bell\n")
        result = subprocess.run([*cli, "deploy", *self.build_args, "--device", "device-id"],
                                cwd=self.source, env=environment, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        notify = json.loads(self.log.read_text().splitlines()[-1])
        self.assertEqual(notify[-4:], ["dev.example.bell", "installed", "dev.example.test", "dev.example.test"])

    def test_failed_build_cleans_up_without_deploying(self):
        result = self.cli("run", *self.build_args, "--device", "device-id", FAIL_BUILD="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.output.exists())
        self.assertNotIn('"xcrun"', self.log.read_text())
        self.assertEqual(list(self.host_tmp.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
