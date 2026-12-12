"""Opening screentime.db.

The tables are created by habits.init(), here, when the server starts. (Databases
from before 2026-12-10 also hold the old phone tables, events and sessions; nothing
reads them any more.)
"""
import sqlite3

import config
import habits
import localtime


def connect() -> sqlite3.Connection:
    # check_same_thread=False: FastAPI may open the connection on one worker
    # thread and use it on another. Each request still has its own connection.
    con = sqlite3.connect(config.DB, timeout=10, check_same_thread=False)
    # WAL lets reads and writes overlap, and is the mode Litestream replicates
    # from when the app is hosted. It is sticky and harmless locally too.
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    return con


def init(con: sqlite3.Connection):
    habits.init(con, localtime.today())
