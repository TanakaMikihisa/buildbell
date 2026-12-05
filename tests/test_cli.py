"""Exercise the SSH, archive, installation, and launch flows without Xcode."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


CLI = Path(__file__).resolve().parents[1] / "scripts" / "remote-ios"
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
    if Path(args[1]).name == "BuildBell.xcodeproj":
        assert not Path(".env").exists()
        assert not Path("private").exists()
    product_dir = Path(args[args.index("-derivedDataPath") + 1]) / "Build/Products/Debug-iphoneos"
    app = product_dir / "Example.app"
    app.mkdir(parents=True)
    info = {
        "CFBundleIdentifier": "dev.example.test",
        "CFBundleExecutable": "Example",
        "CFBundleVersion": "3",
        "CFBundleURLTypes": [{"CFBundleURLSchemes": ["dev.example.test"]}],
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
    if args[1:4] == ["device", "install", "app"]:
        assert (Path(args[-1]) / "Info.plist").is_file()
    elif args[1:4] == ["device", "info", "apps"]:
        version = "2" if os.getenv("STALE_INSTALL") else "3"
        print(json.dumps({"result": {"apps": [
            {"bundleIdentifier": "dev.example.test", "bundleVersion": version}
        ]}}))
    elif args[1:4] == ["device", "process", "launch"]:
        if "org.buildbell.BuildBell" not in args:
            assert args[-1] == "dev.example.test"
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
        fake = bin_path / "fake"
        fake.write_text(FAKE_TOOL)
        fake.chmod(0o755)
        for name in ("ssh", "xcodebuild", "codesign", "ditto", "xcrun"):
            (bin_path / name).symlink_to(fake)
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

    def test_buildbell_passes_signing_over_ssh_without_uploading_local_config(self):
        (self.source / "App Project.xcodeproj").rename(self.source / "BuildBell.xcodeproj")
        config = self.source / "Config"
        config.mkdir()
        (config / "BuildBell.xcconfig").touch()
        (self.source / ".env").write_text(
            "BUILDBELL_BUNDLE_ID=dev.example.bell\nBUILDBELL_DEVELOPMENT_TEAM=EXAMPLETEA\n"
        )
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

    def test_failed_build_cleans_up_without_deploying(self):
        result = self.cli("run", *self.build_args, "--device", "device-id", FAIL_BUILD="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.output.exists())
        self.assertNotIn('"xcrun"', self.log.read_text())
        self.assertEqual(list(self.host_tmp.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
