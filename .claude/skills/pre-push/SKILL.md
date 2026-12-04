---
name: pre-push
description: Checklist to run before every git push in jeryl-os. Checks that README.md, CLAUDE.md and the skill docs still match the code, fixes stale docs in their own commit, re-checks privacy, then pushes the branch and opens a pull request for review. Use whenever you are about to push, the user asks to push, or asks whether the docs are up to date.
---

# Before pushing

The repo is public and the README is its front page, so a push is when stale docs
become visible. Do every step before running `git push`.

## 1. See what's going out

```bash
git fetch -q && git log --oneline origin/main..HEAD
git diff --stat origin/main...HEAD
```

Note every behaviour change in these commits: new or removed routes, files, tables,
config keys, pages, commands, setup steps, limitations.

## 2. Tests

```bash
.venv/bin/python -m unittest discover tests
(cd frontend && npm test && npm run build)
```

Both must pass (the build includes the TypeScript type check). Fix failures before going on.

## 3. Mechanical doc check

```bash
python3 .claude/skills/pre-push/check_docs.py
```

It compares the docs with the code: API routes (`server.py`), database tables,
environment variables, the Project layout block, and file names mentioned in
README.md, CLAUDE.md and `.claude/skills/*.md`. Fix everything it reports. If it
reports a false positive, improve the script rather than ignoring it.

## 4. Read for meaning

The script can't tell whether prose is still true. Using the list from step 1,
re-read the README sections each change touches and fix what's stale:

- intro paragraph and architecture diagram
- Components: what each page shows, how figures are computed, the API table
- Setup and usage: commands, the "how do I…" table, config files
- Limitations: remove fixed ones, add new known gaps
- CLAUDE.md private-paths table, if private files were added or removed
- skills in `.claude/skills/` that mention changed files or commands

Keep the README's style: plain, professional, short sentences, tables and simple
ASCII diagrams. Describe the system, not the history ("habits have weekly targets",
not "we changed habits to have…").

## 5. Commit doc fixes separately

One commit, e.g. `Bring README up to date`, separate from code commits. The git hooks
run as usual; never use `--no-verify` (see CLAUDE.md).

## 6. Privacy

Docs must not contain the owner's real app names, usage numbers, dates of activity,
device IDs, email or absolute home paths. Example data is made up. The pre-push hook
re-scans every outgoing commit, but check your own doc edits too.

## 7. Push the branch and open a PR

Work happens on a branch, one per request (see "Workflow" in CLAUDE.md). Push that
branch and open a pull request against `main` with `gh pr create`: what changed,
what to look at when reviewing, and how to try it. Mention what the docs check
found and fixed. Never push to `main` or merge; the owner reviews and merges.
Then update the open-PR notes in CLAUDE.local.md.
