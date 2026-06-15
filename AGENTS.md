## User Workflow Preferences

- Prefer token-efficient work: inspect only the files needed, avoid broad searches through generated folders, summarize long sources instead of pasting them, and avoid live external API calls unless explicitly requested.
- For sales, marketing, and customer-acquisition work, prioritize practical B2B outcomes: better lead quality, clear duplicate handling, low-friction follow-up scripts, and fewer unnecessary AI/search calls.
- When working on the soy customer-acquisition app, optimize for lead quality, deduplication, follow-up conversion, and cost control before adding new AI/search behavior.

## GitHub Workflow Preferences

- Use `github:github` as the light triage entrypoint for repository, PR, and issue summaries.
- Use `github:gh-address-comments` for unresolved PR review comments; separate actionable comments from duplicates, resolved threads, suggestions, and informational comments.
- Use `github:gh-fix-ci` for failing GitHub Actions checks; summarize the root cause first and do not implement fixes until the user approves.
- Use `github:yeet` only when the user explicitly wants to publish local changes; confirm scope before staging, committing, pushing, or opening a draft PR.
- Prefer GitHub connector tools for structured PR and issue data. Use local `gh` only for gaps such as Actions logs, branch PR discovery, or publish flow steps.

## Local Environment Notes

- This workspace is currently an empty Git repository unless project files are added later.
- If GitHub publish or CI workflows are needed, install and authenticate GitHub CLI (`gh`) first.
