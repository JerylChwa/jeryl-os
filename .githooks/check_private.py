#!/usr/bin/env python3
"""Block personal data from being committed or pushed to this (public) repo.

Run by the git hooks in this folder; enable them once with:
    git config core.hooksPath .githooks

Modes:
    check_private.py staged          files + added lines in the index (pre-commit)
    check_private.py message FILE    a commit message (commit-msg)
    check_private.py range REV...    every commit git rev-list REV... gives (pre-push)

Two kinds of checks:
  1. Paths: private files (raw data, DBs, logs, ...) are blocked even if
     force-added past .gitignore; so are binaries and files over 1 MB.
  2. Content: added lines and commit messages are scanned for personal
     identifiers. That list is itself personal, so it is never stored in the
     repo: it is built at run time from git-ignored local files (apps.json,
     screentime.db, raw/) and your git config.

False positive? Check it carefully, then bypass once with --no-verify.
"""
import fnmatch, json, os, re, sqlite3, subprocess, sys

REPO = subprocess.run(["git", "rev-parse", "--show-toplevel"],
                      capture_output=True, text=True, check=True).stdout.strip()

BLOCKED_PATHS = [
    "raw/*", "logs/*", "bin/*", "*.db", "*.db-*", "*.sqlite*", "*.csv", "*.log",
    "dashboard.html", "apps.json", "sources.json", ".screenshots/*", "CLAUDE.local.md", "*.local.md", ".env*",
]
# Secrets by shape, so a token is blocked wherever it was pasted.
SECRET_PATTERNS = [
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"), "a GitHub token"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{30,}"), "a GitHub token"),
]
MAX_BYTES = 1_000_000
# Binary files that are allowed (still subject to MAX_BYTES): open-licence web fonts.
ALLOWED_BINARIES = ["static/fonts/*.woff2", "frontend/src/fonts/*.woff2"]
# Terms that appear in this repo for reasons unrelated to your usage
# (e.g. "Claude" in Co-Authored-By trailers, "Chrome" as the screenshot tool),
# so never block them. Their bundle IDs are still blocked.
ALLOWED_TERMS = {"claude", "chrome"}
NOREPLY = re.compile(r"noreply", re.I)


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True,
                          check=True, cwd=REPO).stdout


def personal_terms():
    """(term, why) pairs to block, built from local private files."""
    terms = []

    def add(t, why):
        t = (t or "").strip()
        if len(t) >= 4 and t.lower() not in ALLOWED_TERMS:
            terms.append((t, why))

    # Your real app list, minus whatever is already in the public example file.
    public = set()
    try:
        ex = json.load(open(os.path.join(REPO, "apps.example.json")))
        public = {k.lower() for k in ex} | {v[0].lower() for v in ex.values()}
    except (OSError, ValueError):
        pass
    try:
        for bundle, (name, _cat) in json.load(open(os.path.join(REPO, "apps.json"))).items():
            if bundle.lower() not in public: add(bundle, "app bundle ID from apps.json")
            if name.lower() not in public: add(name, "app name from apps.json")
    except (OSError, ValueError):
        pass

    # Device IDs (from the DB and from the raw/ folder names).
    db = os.environ.get("SCREENTIME_DB", os.path.join(REPO, "screentime.db"))
    if os.path.exists(db):
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            for (d,) in con.execute("select device from devices"):
                add(d, "device ID")
            con.close()
        except sqlite3.Error:
            pass
    remote = os.path.join(REPO, "raw", "remote")
    if os.path.isdir(remote):
        for d in os.listdir(remote):
            add(d, "device ID")

    # Real email addresses (not GitHub noreply ones) and your home folder path.
    for scope in (["--global"], ["--system"], []):
        r = subprocess.run(["git", "config", *scope, "--get-all", "user.email"],
                           capture_output=True, text=True, cwd=REPO)
        for e in r.stdout.split():
            if not NOREPLY.search(e): add(e, "your email address")
    add(os.path.expanduser("~"), "your home folder path (use relative paths)")

    seen, out = set(), []
    for t, why in terms:
        if t.lower() not in seen:
            seen.add(t.lower()); out.append((t, why))
    return out


def scan_text(lines, where, terms, problems):
    pats = [(re.compile(r"(?<![\w.])" + re.escape(t) + r"(?![\w])", re.I), t, why)
            for t, why in terms]
    pats += [(p, "(hidden)", why) for p, why in SECRET_PATTERNS]
    for loc, line in lines:
        for pat, t, why in pats:
            if pat.search(line):
                problems.append(f"{where}{loc}: contains {why} ({t!r})")


def check_paths(numstat, sizes, problems):
    for added, path in numstat:
        if any(fnmatch.fnmatch(path, p) for p in BLOCKED_PATHS):
            problems.append(f"{path}: private file (matches blocked path list)")
        elif added == "-" and not any(fnmatch.fnmatch(path, p) for p in ALLOWED_BINARIES):
            problems.append(f"{path}: binary file (not allowed by default)")
        elif sizes.get(path, 0) > MAX_BYTES:
            problems.append(f"{path}: larger than 1 MB")


def added_lines(diff):
    """(file:line, text) for every added line in a -U0 diff."""
    out, path, n = [], "?", 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else line[4:]
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line); n = int(m.group(1)) if m else 0
        elif line.startswith("+"):
            out.append((f"{path}:{n}", line[1:])); n += 1
    return out


def parse_numstat(text):
    rows = []
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            rows.append((parts[0], parts[2]))
    return rows


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "staged"
    terms, problems = personal_terms(), []

    if mode == "staged":
        numstat = parse_numstat(git("diff", "--cached", "--numstat", "--diff-filter=ACMR"))
        sizes = {}
        for _, p in numstat:
            r = subprocess.run(["git", "cat-file", "-s", f":{p}"], capture_output=True,
                               text=True, cwd=REPO)
            sizes[p] = int(r.stdout or 0)
        check_paths(numstat, sizes, problems)
        scan_text(added_lines(git("diff", "--cached", "-U0", "--diff-filter=ACMR")),
                  "", terms, problems)

    elif mode == "message":
        text = open(sys.argv[2]).read()
        lines = [(f"line {i}", l) for i, l in enumerate(text.splitlines(), 1)
                 if not l.startswith("#")]
        scan_text(lines, "commit message ", terms, problems)

    elif mode == "range":
        for sha in git("rev-list", *sys.argv[2:]).split():
            short = sha[:8]
            msg = git("log", "-1", "--format=%B", sha)
            scan_text([(f"line {i}", l) for i, l in enumerate(msg.splitlines(), 1)],
                      f"commit {short} message ", terms, problems)
            numstat = parse_numstat(git("show", "--numstat", "--format=", "--diff-filter=ACMR", sha))
            sizes = {}
            for _, p in numstat:
                r = subprocess.run(["git", "cat-file", "-s", f"{sha}:{p}"],
                                   capture_output=True, text=True, cwd=REPO)
                sizes[p] = int(r.stdout or 0)
            before = len(problems)
            check_paths(numstat, sizes, problems)
            scan_text(added_lines(git("show", "-U0", "--format=", "--diff-filter=ACMR", sha)),
                      "", terms, problems)
            for i in range(before, len(problems)):
                problems[i] = f"commit {short}: " + problems[i]
    else:
        sys.exit(f"unknown mode {mode!r}")

    if problems:
        print("\n✗ BLOCKED: possible personal data (this repo is public)\n", file=sys.stderr)
        for p in problems:
            print("  - " + p, file=sys.stderr)
        print("\nRemove it, or if you're sure it's fine, bypass once with --no-verify.",
              file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
