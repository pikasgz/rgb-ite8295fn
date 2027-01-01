# AGENTS.md

## Git clone protocol

- When providing a `git clone` command for a GitHub repository, use its SSH remote URL (`git@github.com:OWNER/REPOSITORY.git`) instead of HTTPS.
- Prefer SSH URLs consistently for public and private GitHub repositories. This requires the user's SSH key to be configured with GitHub and authorized for private repositories.

## Universal Rules

### Language
- Keep every `AGENTS.md` file and every Markdown (`.md`) file in this repository in English.
- Write source code, comments, docstrings, prompts, technical messages, help text, and command-line output in English.

### Instruction Scope
- Read the root `AGENTS.md` and every applicable nested `AGENTS.md` before making changes.
- Follow the most specific applicable instructions. Resolve conflicts in favor of explicit user requirements and document any necessary deviation.
- Keep universal instructions self-contained. Do not refer to files, scripts, paths, or conventions that belong to another repository.
- Keep repository-specific rules in this repository's own `AGENTS.md`; do not copy unrelated project rules into the universal baseline.

### Implementation and Safety
- Inspect affected files, callers, dependencies, and relevant references before editing.
- Keep changes focused. Avoid unrelated refactoring, unnecessary dependencies, and unrequested behavior changes; preserve established interfaces and compatibility.
- Never commit or publish credentials, secrets, private data, or confidential infrastructure details.
- Review the complete diff before publishing. Run relevant available checks and report exactly what was and was not validated. Never claim a test or runtime check was performed when it was not.

### Git and Pull Request Workflow
- Do not make development changes directly on the default, stable, or release branch.
- Start each task from the latest target branch and create a dedicated branch for the change.
- Use a focused branch name, such as `feature/<description>`, `fix/<description>`, or `docs/<description>`.
- Commit related changes to the task branch and open a pull request against the same target branch from which the task branch was created.
- Keep each pull request focused on one logical change. Describe its purpose, implementation, compatibility impact, and validation.
- If a pull request already exists for the task, make subsequent related changes on that same branch and update that pull request instead of opening another.
- Address review feedback on the pull-request branch. Do not merge until the required review and checks have passed.
- Do not bypass this workflow unless the user explicitly authorizes an exception or a repository-specific policy documents a necessary alternative.
- Never force-push or rewrite shared branch history unless explicitly authorized.

### GitHub Clone URLs
- Use SSH remote URLs (`git@github.com:OWNER/REPOSITORY.git`) in GitHub `git clone` commands.
- Assume the user's SSH key must be configured with GitHub and authorized for private repositories.

## Pull Request Merge Strategy

- Merge every pull request using GitHub's **Squash and merge** method. Do not use **Create a merge commit** or **Rebase and merge**.
