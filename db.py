"""Opening screentime.db.

The phone tables (events, sessions, ...) are created by parse_biome.py. The
habit tables are created by habits.init(), here, when the server starts. Unlike
the phone tables they can't be rebuilt from Biome, so they're never dropped.
"""
import sqlite3

import config
import habits
import localtime


def connect() -> sqlite3.Connection:
    # check_same_thread=False: FastAPI may open the connection on one worker
    # thread and use it on another. Each request still has its own connection.
    return sqlite3.connect(config.DB, timeout=10, check_same_thread=False)


def init(con: sqlite3.Connection):
    habits.init(con, localtime.today())
