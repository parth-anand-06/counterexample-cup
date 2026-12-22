"""Only completed duels enter the standings. Each match has one immutable ID."""

import os
import sqlite3
from contextlib import closing
from pathlib import Path


class Results:
    def __init__(self, path=None):
        self.mysql = path is None and bool(os.getenv("MYSQL_DATABASE"))
        if not self.mysql:
            self.path = Path(path or Path(__file__).parent / "instance" / "cup.sqlite3")
            self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, closing(db.cursor()) as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS cup_duels (
                  match_id VARCHAR(32) PRIMARY KEY,
                  puzzle VARCHAR(64) NOT NULL,
                  winner VARCHAR(24),
                  best_length INTEGER,
                  elapsed_ms INTEGER,
                  finished_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            db.commit()

    def connect(self):
        if not self.mysql:
            return sqlite3.connect(self.path, timeout=4)
        import mysql.connector
        return mysql.connector.connect(
            host=os.getenv("MYSQL_HOST", "127.0.0.1"),
            port=int(os.getenv("MYSQL_PORT", "3306")),
            user=os.environ["MYSQL_USER"],
            password=os.environ["MYSQL_PASSWORD"],
            database=os.environ["MYSQL_DATABASE"],
            connection_timeout=4,
            charset="utf8mb4",
        )

    def record(self, match_id, puzzle, winner, length, elapsed_ms):
        params = (match_id, puzzle, winner, length, elapsed_ms)
        slots = ", ".join(["%s" if self.mysql else "?"] * len(params))
        duplicate = ("ON DUPLICATE KEY UPDATE match_id=match_id" if self.mysql
                     else "ON CONFLICT(match_id) DO NOTHING")
        with closing(self.connect()) as db, closing(db.cursor()) as cursor:
            cursor.execute(f"""
                INSERT INTO cup_duels (match_id, puzzle, winner, best_length, elapsed_ms)
                VALUES ({slots}) {duplicate}
            """, params)
            db.commit()

    def leaders(self):
        with closing(self.connect()) as db, closing(db.cursor()) as cursor:
            cursor.execute("""
                SELECT LOWER(winner), COUNT(*), MIN(elapsed_ms)
                FROM cup_duels WHERE winner IS NOT NULL
                GROUP BY LOWER(winner)
                ORDER BY COUNT(*) DESC, MIN(elapsed_ms), LOWER(winner)
                LIMIT 20
            """)
            return [dict(name=name, wins=wins, fastest=fastest)
                    for name, wins, fastest in cursor.fetchall()]
