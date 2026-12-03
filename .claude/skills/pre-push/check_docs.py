#!/usr/bin/env python3
"""Find places where README.md (and other docs) disagree with the code.

    python3 .claude/skills/pre-push/check_docs.py

Mechanical checks only; it can't tell whether prose is still true. Exit code 1 if
anything is found. Prints no data from the database or other private files.
"""
import os, re, subprocess, sys

REPO = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True,
                      text=True, check=True).stdout.strip()
os.chdir(REPO)
README = open("README.md").read()
DOCS = {p: open(p).read() for p in ["README.md", "CLAUDE.md"] +
        subprocess.run(["git", "ls-files", ".claude/skills/*.md"], capture_output=True, text=True).stdout.split()}
TRACKED = subprocess.run(["git", "ls-files"], capture_output=True, text=True).stdout.split()
PY = [f for f in TRACKED if f.endswith(".py") and not f.startswith(".claude/")]
SH = [f for f in TRACKED if f.endswith(".sh")]
problems = []


def section(title):
    m = re.search(rf"^#+ [^\n]*{re.escape(title)}[^\n]*\n(.*?)(?=^#+ |\Z)", README, re.M | re.S)
    return m.group(1) if m else ""


# 1. API routes: server.py decorators vs "METHOD /path" in the README
code_routes = set()
for m in re.finditer(r'@app\.(get|post|put|patch|delete)\("([^"]+)"', open("server.py").read()):
    code_routes.add(f"{m.group(1).upper()} {m.group(2)}")
code_routes |= {"GET /docs", "GET /redoc"}            # FastAPI built-ins
# only the server's API section: other sections quote GitHub's API paths
doc_routes = {f"{m.group(1)} {m.group(2)}" for m in
              re.finditer(r"`(GET|POST|PUT|PATCH|DELETE) (/[^`?\s]*)", section("Server and API") or README)}
for r in sorted(code_routes - doc_routes): problems.append(f"route in server.py, not in README: {r}")
for r in sorted(doc_routes - code_routes): problems.append(f"route in README, not in server.py: {r}")

# 2. Database tables: "create table" in code vs the README's tables table
code_tables = set()
for f in PY:
    code_tables |= set(re.findall(r"create table if not exists (\w+)", open(f).read(), re.I))
doc_tables = set(re.findall(r"^\| `(\w+)` \|", section("Storage") or README, re.M)) & \
             (code_tables | set(re.findall(r"^\| `(\w+)` \|", README, re.M)))
for t in sorted(code_tables - doc_tables): problems.append(f"table created in code, not in README: {t}")

# 3. Environment variables read by code vs the README
code_env = set()
for f in PY: code_env |= set(re.findall(r'environ\.get\("([A-Z_]+)"', open(f).read()))
for f in SH: code_env |= set(re.findall(r'\$\{([A-Z][A-Z_]+):-', open(f).read()))
for v in sorted(code_env):
    if f"`{v}`" not in README: problems.append(f"env var used in code, not in README: {v}")

# 4. Project layout: tracked top-level entries vs the layout block
layout = section("Project layout")
mentioned = set(re.findall(r"^\s*([\w./-]+)", layout, re.M)) - {"```"}
ignore = {".gitignore", "README.md"}
for f in TRACKED:
    top = f.split("/")[0]
    entry = f if "/" not in f else None
    if top in ignore: continue
    if entry and entry not in mentioned:
        problems.append(f"tracked file missing from Project layout: {f}")
    elif not entry and not ({top + "/", f} & mentioned) and not any(m.startswith(top + "/") for m in mentioned):
        problems.append(f"tracked folder missing from Project layout: {top}/")
for m in sorted(mentioned):
    if not m.endswith("/") and "/" not in m and m not in TRACKED and not any(t.endswith("/" + m) for t in TRACKED):
        problems.append(f"Project layout lists something that doesn't exist: {m}")

# 5. File paths mentioned in any doc that don't exist (catches renamed/deleted files)
LOCAL_ONLY = {"raw/", "screentime.db", "dashboard.html", "apps.json", "logs/", "bin/", ".screenshots/",
              "CLAUDE.local.md", "sources.json", ".venv/", "bin/jeryl-os-fetch", "logs/fetch.log", "logs/server.log"}
for doc, text in DOCS.items():
    for p in sorted(set(re.findall(r"`([\w.-]+(?:/[\w.-]+)*\.(?:py|sh|html|json|md|css|c|txt))`", text))):
        p = p.removeprefix("./")
        if p in LOCAL_ONLY or os.path.exists(p) or any(t.endswith("/" + p) for t in TRACKED):
            continue
        problems.append(f"{doc} mentions a file that doesn't exist: {p}")

problems = list(dict.fromkeys(problems))   # same folder can be reported per file
if problems:
    print("Docs out of date:\n  " + "\n  ".join(problems))
    sys.exit(1)
print("Docs check: no mechanical drift found (routes, tables, env vars, layout, file names).")
