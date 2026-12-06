# BuildBell development guide

- Follow the [Git workflow](.agents/rules/dev_base_rules.md) when changing this repository.
- The Python CLI lives at `skills/buildbell/scripts/remote-ios`. The repository entry point at `scripts/remote-ios` runs that CLI. Maintain Python 3.8 compatibility.
- `deploy` builds, installs, verifies, and directly launches the target app by default. Use `build` for artifact-only workflows and `run` for console streaming.
- After changing the CLI, run `python3 -m unittest discover -s tests` from the repository root. The tests mock SSH and Apple’s tools.
- For physical device verification, use `deploy` with the target app and report installation and launch separately. Exit status `4` means the app was installed and verified but the launch failed.
- When CLI commands or options change, update the examples in `README.md` and the agent instructions in `skills/buildbell/SKILL.md`.
