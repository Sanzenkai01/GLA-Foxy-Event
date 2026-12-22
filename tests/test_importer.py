from core.foxy_database_importer import extract_records, ImportError


def test_boolean_values_are_preserved():
    html = """
    <div class="fq-quiz-core-data">
    [{"pt":"Verdadeiro","en":"True","es":"Verdadero","pl":"Prawda","correct":true},
     {"pt":"Falso","en":"False","es":"Falso","pl":"Falsz","correct":false}]
    </div>
    """
    records = extract_records(html)
    assert records[0]["correct"] is True
    assert records[1]["correct"] is False


def test_missing_data_container_fails():
    try:
        extract_records("<div>sem dados</div>")
        assert False
    except ImportError:
        assert True
