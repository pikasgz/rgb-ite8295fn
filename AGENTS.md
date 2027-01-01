# AGENTS.md

## Git clone protocol

- When providing a `git clone` command for a GitHub repository, use its SSH remote URL (`git@github.com:OWNER/REPOSITORY.git`) instead of HTTPS.
- Prefer SSH URLs consistently for public and private GitHub repositories. This requires the user's SSH key to be configured with GitHub and authorized for private repositories.

## Universal Rules

- Keep every `AGENTS.md` file and every Markdown (`.md`) file in this repository in English.
- Write source code, code comments, docstrings, prompts, technical messages, help text, and command-line output in English.
- Read the root and all applicable nested `AGENTS.md` files before making changes; follow the most specific applicable instructions unless they conflict with an explicit user requirement.
- Keep changes focused on the requested task. Avoid unrelated edits, unnecessary refactoring, and unrequested dependencies; preserve established interfaces and compatibility.
- Never commit or publish credentials, secrets, private data, or confidential infrastructure details.
- Inspect affected files and references before editing. Run relevant available checks, review the complete diff, and report exactly what was and was not validated. Never claim a test or runtime check was performed when it was not.
- Use SSH remote URLs (`git@github.com:OWNER/REPOSITORY.git`) in GitHub `git clone` commands; assume the user's SSH key must be configured and authorized.

## Pull Request Branch Cleanup

- After a pull request is successfully merged, delete its source branch when it is a task or temporary branch and is no longer needed. Never delete the target branch, a protected branch, or a branch still used by other work.
- Enable GitHub's "Automatically delete head branches" repository setting whenever repository administration permissions allow it. If that setting is unavailable or disabled, explicitly delete the merged source branch after verifying the PR is merged and the branch is safe to remove.
- Do not leave merged task branches behind; verify the source branch is gone after cleanup.

## Pull Request Merge Strategy

- Merge every pull request using GitHub's **Squash and merge** method. Do not use **Create a merge commit** or **Rebase and merge**.
