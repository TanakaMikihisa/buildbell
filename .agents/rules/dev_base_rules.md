# Git workflow

## Branches and authorization

- Start from `main` on a branch named `<type>/<short-English-purpose>`. Include the issue number when known (`feature/8-add-expense-command`). Update `main` only through a pull request.
- Edit, test, and inspect diffs on the work branch as needed. Commit, push, open a PR, post a PR review, or merge only when the user requests that action. A push or PR request authorizes the commits needed for that request.
- Never commit or push directly to `main`, rewrite its history, delete it, or force-push any branch.

## Commits

- Make one independently reviewable change per commit. Split behavior, tests, CI, and docs when they serve separate purposes.
- Use `<prefix>: <English summary>` within 50 characters. Add an optional body after a blank line. Use `feature`, `fix`, `refactor` (behavior-preserving), `test`, `docs`, `style`, or `chore`.
- Keep credentials, tokens, `.env` files, and local build artifacts out of commits. If a requested commit or push requires editing `.gitignore`, pause and tell the user before editing it.

## Pull requests and history

- Target `main` and use `<prefix>: <English summary>` as the title. Use `## Summary` and `## Implementation` with 1–3 lines each. Say which checks were skipped, why, and what remains to verify.
- If an issue is found later, confirm before renaming the branch to include its number. Confirm whether to link the issue and close it on merge. Follow any instructions the user already gave.
- Before opening a PR, review commits from the merge base. Consolidate unpublished revisions for the same change and keep independent changes separate. Before rewriting unpublished history, record the branch tip and preserve staged, unstaged, and untracked work. Compare the full PR diff against the same base afterward.
- Rebase unpublished branches as needed. On published or shared branches, use new commits or reverts for fixes and a merge commit to bring in `main`. Keep review fixes on the same branch and PR. If published history needs restructuring, cherry-pick the required commits onto a fresh branch from `main` and switch to a new PR.

## Merging

- Merge only at the user's explicit request. Use a merge commit after reviewing the final diff and confirming CI passes and conflicts are resolved.
- After merging, manually delete the local and remote work branch once you confirm no open PR or ongoing work uses it.
