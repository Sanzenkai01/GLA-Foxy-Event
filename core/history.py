import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional
from core.paths import data_dir


class History:
    def __init__(self, path: Optional[Path] = None):
        self.path = path or (data_dir() / "history.db")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS verification_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    recognized_text TEXT NOT NULL,
                    matched_text TEXT,
                    result TEXT NOT NULL,
                    similarity REAL NOT NULL,
                    language TEXT
                )
                """
            )

    def add(self, recognized_text: str, matched_text: str | None, result: str,
            similarity: float, language: str | None) -> None:
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                """
                INSERT INTO verification_history
                    (created_at, recognized_text, matched_text, result, similarity, language)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now().isoformat(timespec="seconds"),
                    recognized_text, matched_text, result, similarity, language,
                ),
            )

    def list(self, query: str = "", result_filter: str = "all") -> list[dict]:
        clauses = []
        params = []
        if query:
            clauses.append("(recognized_text LIKE ? OR matched_text LIKE ?)")
            params.extend([f"%{query}%", f"%{query}%"])
        if result_filter != "all":
            clauses.append("result = ?")
            params.append(result_filter)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        with sqlite3.connect(self.path) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                "SELECT * FROM verification_history" + where + " ORDER BY id DESC LIMIT 500",
                params,
            ).fetchall()
            return [dict(row) for row in rows]

    def clear(self) -> None:
        with sqlite3.connect(self.path) as connection:
            connection.execute("DELETE FROM verification_history")
