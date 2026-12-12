# jeryl-os: rules for working in this repo

## This repo is PUBLIC. Personal data never goes in it.

Personal data = anything about the owner's actual usage or identity: app names or
bundle IDs they use, usage numbers, dates/times of activity, device IDs, email
addresses, absolute home-folder paths, screenshots of the dashboard.

Where it lives (all git-ignored, all local only):

| Path | What |
|---|---|
| `screentime.db` | habit ticks, GitHub evidence, and the old phone events/sessions |
| `sources.json` | GitHub token for the Coding habit (`sources.example.json` is the stand-in) |
| `logs/` | server log |
| `raw/`, `apps.json`, `bin/`, `dashboard.html` | left over from the iPhone-data days (Biome copies, real app map, old helper, old export): no longer used, still ignored |
| `CLAUDE.local.md` | private handoff notes |

Guardrails (`.githooks/`, enabled with `git config core.hooksPath .githooks`):
- **pre-commit** blocks private paths (even with `git add -f`), binaries, files > 1 MB,
  and added lines containing personal identifiers or GitHub tokens
- **commit-msg** scans the commit message the same way
- **pre-push** re-scans every commit being pushed
- The identifier list is built at run time from the local private files above, so it
  never lives in the repo. Add generic false positives to `ALLOWED_TERMS` in
  `.githooks/check_private.py`.

Rules:
1. **Never use `--no-verify`** (or otherwise bypass hooks) without the owner's explicit OK
   for that specific commit.
2. If a hook blocks something, remove the personal data; don't reword around the check.
3. Example data in code, docs and tests must be made up (`com.example.somegame`).
4. Use relative paths in committed files; generate absolute ones at install time.
5. If anything personal is ever pushed, stop and tell the owner: it needs a history
   rewrite + force push, not just a follow-up commit.
6. Hosting secrets (GitHub token, Tailscale key, R2 keys) live as Fly secrets /
   environment variables, never in the repo; committed files carry only placeholders.

## Workflow: one branch and pull request per request

The owner reviews code in pull requests, so `main` only changes through merged PRs.

1. Start each new request on a fresh branch from an up-to-date `main`
   (`git switch main && git pull && git switch -c <short-topic>`).
2. Small commits, one logical change each, docs updated in the same branch.
3. Run the `pre-push` skill, then push the branch and open a PR with `gh pr create`:
   what changed, what to look at when reviewing, how to try it.
4. Never push to `main` and never merge a PR; the owner merges after review.
   Follow-up changes for an open PR go on its branch.
5. Screenshots stay local (`.screenshots/`): never attach them to a PR.
