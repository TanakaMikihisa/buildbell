# BuildBell development guide

- Follow the [Git workflow](.agents/rules/dev_base_rules.md) when changing this repository.
- The Python CLI lives at `skills/buildbell/scripts/remote-ios`. The repository entry point, `scripts/remote-ios`, is a symlink to the CLI. Maintain Python 3.8 compatibility.
- `Sources/BuildBell.swift` handles notifications and requests to open apps on the iPhone. Keep `project.yml` and the checked-in `BuildBell.xcodeproj` in sync whenever target settings change.
- After changing the CLI, run `python3 -m unittest discover -s tests` from the repository root. The tests mock SSH and Apple’s tools.
- For the first verification on a physical device, follow the [README setup test](README.md#setup-test) and run `scripts/check_setup.py`. On failure, read `[FAIL]` and `Next step`, fix the issue, and rerun the test. Confirm with the user that the test notification appeared on the iPhone before reporting setup complete.
- When CLI commands or options change, update the corresponding examples in `README.md` and the agent instructions in `skills/buildbell/SKILL.md`.
