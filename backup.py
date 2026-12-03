"""Daily compressed backups of screentime.db, kept outside the repo.

Events older than ~28 days and habit ticks exist only in screentime.db, so
losing that file loses them for good. server.py calls backup_if_due() at
startup and hourly; a new backup is made once a day. Run by hand with:
    .venv/bin/python backup.py

Location: $JERYL_OS_BACKUP_DIR, else iCloud Drive/jeryl-os-backups (synced off
this laptop), else ~/jeryl-os-backups. Keeps the newest KEEP backups.
"""
import datetime as dt, glob, gzip, os, shutil, sqlite3, tempfile

import build_dashboard as bd

KEEP = 30
ICLOUD = os.path.expanduser("~/Library/Mobile Documents/com~apple~CloudDocs")


def backup_dir():
    d = os.environ.get("JERYL_OS_BACKUP_DIR")
    if not d:
        d = os.path.join(ICLOUD, "jeryl-os-backups") if os.path.isdir(ICLOUD) \
            else os.path.expanduser("~/jeryl-os-backups")
    os.makedirs(d, exist_ok=True)
    return d


def backup(dest_dir=None):
    """Consistent snapshot (SQLite backup API, safe while the DB is in use), gzipped."""
    dest_dir = dest_dir or backup_dir()
    stamp = dt.datetime.now().strftime("%Y-%m-%d")
    out = os.path.join(dest_dir, f"screentime-{stamp}.db.gz")
    with tempfile.TemporaryDirectory() as tmp:
        snap = os.path.join(tmp, "snap.db")
        src, dst = sqlite3.connect(bd.DB, timeout=30), sqlite3.connect(snap)
        with dst: src.backup(dst)
        src.close(); dst.close()
        with open(snap, "rb") as f, gzip.open(out + ".part", "wb") as g:
            shutil.copyfileobj(f, g)
    os.replace(out + ".part", out)
    for old in sorted(glob.glob(os.path.join(dest_dir, "screentime-*.db.gz")))[:-KEEP]:
        os.remove(old)
    return out


def backup_if_due():
    """Back up unless today's backup already exists. Returns the path or None."""
    d = backup_dir()
    if os.path.exists(os.path.join(d, f"screentime-{dt.datetime.now():%Y-%m-%d}.db.gz")):
        return None
    return backup(d)


if __name__ == "__main__":
    print("wrote", backup())
