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
FAKE_TOOL = r'''#!/usr/bin/env python3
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
    product_dir = Path(args[args.index("-derivedDataPath") + 1]) / "Build/Products/Debug-iphoneos"
    app = product_dir / "Example.app"
    app.mkdir(parents=True)
    info = {
        "CFBundleIdentifier": "dev.example.test",
        "CFBundleExecutable": "Example",
        "CFBundleVersion": "3",
    }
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
    if args[1:4] == ["device", "info", "details"]:
        print(json.dumps({"result": {"hardwareProperties": {
            "reality": "physical", "udid": "00001234-ABCDEF0123456789"
        }}}))
    elif args[1:4] == ["device", "install", "app"]:
        assert (Path(args[-1]) / "Info.plist").is_file()
    elif args[1:4] == ["device", "info", "apps"]:
        if os.getenv("FAIL_VERIFY"):
            print("Pairing failed: reconnect the iPhone.\nCoreDevice rejected the request.", file=sys.stderr)
            sys.exit(5)
        version = "2" if os.getenv("STALE_INSTALL") else "3"
        print(json.dumps({"result": {"apps": [
            {"bundleIdentifier": "dev.example.test", "bundleVersion": version}
        ]}}))
    elif args[1:4] == ["device", "process", "launch"] and os.getenv("FAIL_LAUNCH"):
        print("The device is locked.", file=sys.stderr)
        sys.exit(8)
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
                        TMPDIR=str(self.host_tmp), TOOL_LOG=str(self.log))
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
        install, verify, launch = [call for call in calls if call[0] == "xcrun"]
        self.assertEqual(install[2:5], ["device", "install", "app"])
        self.assertEqual(verify[2:5], ["device", "info", "apps"])
        for call in (install, verify, launch):
            self.assertIn("device id", call)
        self.assertEqual(launch[2:5], ["device", "process", "launch"])
        self.assertNotIn("--console", launch)
        self.assertNotIn("--no-activate", launch)
        self.assertEqual(launch[-1], "dev.example.test")
        self.assertEqual(list(self.host_tmp.iterdir()), [])

    def test_run_does_not_launch_when_verification_fails(self):
        result = self.cli("run", *self.build_args, "--device", "device-id", STALE_INSTALL="1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Installed build was not found", result.stderr)
        calls = [json.loads(entry) for entry in self.log.read_text().splitlines()]
        self.assertEqual([call[2:5] for call in calls if call[0] == "xcrun"],
                         [["device", "install", "app"], ["device", "info", "apps"]])

    def test_local_deploy_verifies_and_launches_without_streaming_logs(self):
        result = self.cli("deploy", "--source", str(self.source), "--scheme", "Example's iPhone Scheme",
                          "--output", str(self.output), "--device", "device-id")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = [json.loads(entry) for entry in self.log.read_text().splitlines()]
        self.assertNotIn("ssh", [call[0] for call in calls])
        install, verify, launch = [call for call in calls if call[0] == "xcrun"]
        self.assertEqual(install[2:5], ["device", "install", "app"])
        self.assertEqual(verify[2:5], ["device", "info", "apps"])
        self.assertEqual(launch[2:5], ["device", "process", "launch"])
        self.assertNotIn("--console", launch)
        self.assertEqual(launch[-1], "dev.example.test")

    def test_deploy_reports_launch_failure_after_verifying_installation(self):
        result = self.cli("deploy", *self.build_args, "--device", "device-id", FAIL_LAUNCH="1")
        self.assertEqual(result.returncode, 4)
        self.assertIn("The device is locked.", result.stderr)
        self.assertIn("The app was installed and verified. Could not launch dev.example.test", result.stderr)

    def test_deploy_can_provision_the_device_on_the_build_mac(self):
        result = self.cli("deploy", *self.build_args, "--device-host", "build-mac",
                          "--device", "device-id", "--allow-provisioning-updates")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = [json.loads(entry) for entry in self.log.read_text().splitlines()]
        build = next(call for call in calls if call[0] == "xcodebuild")
        self.assertEqual(build[build.index("-destination") + 1], "id=00001234-ABCDEF0123456789")
        self.assertIn("-allowProvisioningUpdates", build)
        self.assertIn("-allowProvisioningDeviceRegistration", build)

    def test_launch_passes_app_arguments_over_ssh(self):
        result = self.cli("launch", "--device", "device-id", "--device-host", "device-mac",
                          "--no-console", "--no-activate", "dev.example.test",
                          "arg", "two words")
        self.assertEqual(result.returncode, 0, result.stderr)
        launch = json.loads(self.log.read_text().splitlines()[-1])
        self.assertIn("--no-activate", launch)
        self.assertNotIn("--console", launch)
        self.assertEqual(launch[-4:], ["--", "dev.example.test", "arg", "two words"])

        result = self.cli("launch", "--device", "device-id", "--no-console",
                          "dev.example.test", "--", "--literal")
        self.assertEqual(result.returncode, 0, result.stderr)
        launch = json.loads(self.log.read_text().splitlines()[-1])
        self.assertEqual(launch[-3:], ["--", "dev.example.test", "--literal"])

    def test_copied_skill_can_deploy_without_local_configuration(self):
        scripts = self.root / "copied-skill" / "scripts"
        scripts.mkdir(parents=True)
        cli = scripts / "remote-ios"
        shutil.copyfile(SKILL_SCRIPTS / "remote-ios", cli)
        result = subprocess.run([sys.executable, str(cli), "deploy", *self.build_args, "--device", "device-id"],
                                cwd=self.source, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Launch accepted for dev.example.test.", result.stderr)

    def test_failed_build_cleans_up_without_deploying(self):
        result = self.cli("run", *self.build_args, "--device", "device-id", FAIL_BUILD="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.output.exists())
        self.assertNotIn('"xcrun"', self.log.read_text())
        self.assertEqual(list(self.host_tmp.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
