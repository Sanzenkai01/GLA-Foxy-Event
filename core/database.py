import sqlite3
from contextlib import closing
from core.paths import data_dir
from pathlib import Path
from typing import Iterable, Optional


class Database:
    def __init__(self, path: Optional[Path] = None):
        if path is None:
            path = data_dir() / "foxy_database.db"
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = Path(path)
        self._create_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _create_schema(self) -> None:
        with closing(self._connect()) as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS foxy_answers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    text_pt TEXT NOT NULL DEFAULT '',
                    text_en TEXT NOT NULL DEFAULT '',
                    text_es TEXT NOT NULL DEFAULT '',
                    text_pl TEXT NOT NULL DEFAULT '',
                    correct INTEGER NOT NULL CHECK(correct IN (0,1)),
                    source TEXT NOT NULL,
                    last_updated TEXT NOT NULL
                );
                CREATE UNIQUE INDEX IF NOT EXISTS idx_foxy_answer_languages
                    ON foxy_answers(text_pt, text_en, text_es, text_pl);
                CREATE INDEX IF NOT EXISTS idx_foxy_answer_correct
                    ON foxy_answers(correct);
                """
            )

    def replace_all(self, records: Iterable[dict], source: str, updated_at: str) -> int:
        records = list(records)
        if not records:
            raise ValueError("A importacao nao pode substituir a database por uma lista vazia")
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DELETE FROM foxy_answers")
            connection.executemany(
                """
                INSERT INTO foxy_answers
                    (text_pt, text_en, text_es, text_pl, correct, source, last_updated)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        r["text_pt"], r["text_en"], r["text_es"], r["text_pl"],
                        1 if r["correct"] else 0,
                        r.get("source", source),
                        updated_at,
                    )
                    for r in records
                ],
            )
            connection.commit()
        return len(records)

    def count(self) -> int:
        with closing(self._connect()) as connection:
            row = connection.execute("SELECT COUNT(*) AS c FROM foxy_answers").fetchone()
            return int(row["c"])

    def last_updated(self) -> Optional[str]:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT last_updated FROM foxy_answers ORDER BY id DESC LIMIT 1"
            ).fetchone()
            return row["last_updated"] if row else None

    def all_records(self) -> list[dict]:
        with closing(self._connect()) as connection:
            return [dict(row) for row in connection.execute(
                "SELECT id, text_pt, text_en, text_es, text_pl, correct, source, last_updated "
                "FROM foxy_answers"
            )]
