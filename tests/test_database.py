import tempfile
from pathlib import Path

from core.database import Database
from core.foxy_database_importer import extract_records


def test_replace_database_and_count():
    with tempfile.TemporaryDirectory() as directory:
        database = Database(Path(directory) / "foxy.db")
        count = database.replace_all([
            {
                "text_pt": "Teste",
                "text_en": "Test",
                "text_es": "Prueba",
                "text_pl": "Test",
                "correct": True,
            }
        ], "https://wiki.gla.com.br/Foxy_Quiz_Answers", "2026-01-01")
        assert count == 1
        assert database.count() == 1
        assert database.all_records()[0]["correct"] == 1


def test_duplicate_records_are_removed():
    html = """
    <div class="fq-quiz-core-data">[
      {"pt":"Um","en":"One","es":"Uno","pl":"Jedynka","correct":true},
      {"pt":"Um","en":"One","es":"Uno","pl":"Jedynka","correct":true},
      {"pt":"Dois","en":"Two","es":"Dos","pl":"Dwa","correct":false}
    ]</div>
    """
    records = extract_records(html)
    assert len(records) == 2
