"""Database layer — one small adapter for MySQL (primary) and SQLite (fallback).

Both engines expose the same methods, so the ETL code never branches on
the engine except for the schema file and the placeholder style:
MySQL uses %s, SQLite uses ?. `execute()`/`executemany()` translate
automatically.
"""

import os
import sqlite3

import mysql.connector

from etl.config import Config


class Database:
    def __init__(self, engine):
        if engine not in ("mysql", "sqlite"):
            raise ValueError("engine must be 'mysql' or 'sqlite'")
        self.engine = engine
        self.conn = None

    # -- connection ------------------------------------------------------
    def connect(self):
        if self.engine == "mysql":
            # Connect without a database first so we can create it
            # if it does not exist yet (e.g. fresh Docker container).
            self.conn = mysql.connector.connect(
                host=Config.MYSQL_HOST,
                port=Config.MYSQL_PORT,
                user=Config.MYSQL_USER,
                password=Config.MYSQL_PASSWORD,
            )
            cur = self.conn.cursor()
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS {Config.MYSQL_DATABASE}")
            cur.execute(f"USE {Config.MYSQL_DATABASE}")
            cur.close()
        else:
            os.makedirs(os.path.dirname(Config.SQLITE_PATH), exist_ok=True)
            self.conn = sqlite3.connect(Config.SQLITE_PATH)
            self.conn.execute("PRAGMA foreign_keys = ON")
        return self.conn

    # -- helpers ---------------------------------------------------------
    def _sql(self, sql):
        """Translate MySQL %s placeholders to SQLite ? placeholders."""
        return sql.replace("%s", "?") if self.engine == "sqlite" else sql

    def execute(self, sql, params=None):
        cur = self.conn.cursor()
        cur.execute(self._sql(sql), params or ())
        return cur

    def executemany(self, sql, rows):
        cur = self.conn.cursor()
        cur.executemany(self._sql(sql), rows)
        return cur

    def execute_script(self, sql_text):
        """Run a multi-statement schema script. Full-line `--` comments
        are stripped first (they may contain ';'), then the script is
        split on ';' — safe here: our schema files contain no
        semicolons inside statements."""
        lines = [ln for ln in sql_text.splitlines()
                 if not ln.strip().startswith("--")]
        cur = self.conn.cursor()
        for stmt in "\n".join(lines).split(";"):
            stmt = stmt.strip()
            if stmt:
                cur.execute(stmt)

    def fetchone(self, sql, params=None):
        return self.execute(sql, params).fetchone()

    def fetchall(self, sql, params=None):
        return self.execute(sql, params).fetchall()

    def commit(self):
        self.conn.commit()

    def close(self):
        if self.conn:
            self.conn.close()
            self.conn = None
