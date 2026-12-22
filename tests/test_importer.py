from core.foxy_database_importer import (
    extract_gla_database_records,
    extract_records,
    merge_records,
    ImportError,
)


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


def test_gla_database_records_are_extracted():
    js = """
    const answers = [
      {"text":"[GLA] A habilidade Preparation aumenta a velocidade.","type":"true"},
      {"text":"A primeira recompensa do Luffy foi 30,000,000.","type":"false"},
      {"text":"Texto ignorado","type":"unknown"},
    ];
    """
    records = extract_gla_database_records(js)

    assert len(records) == 2
    assert records[0]["text_pt"] == "A habilidade Preparation aumenta a velocidade."
    assert records[0]["correct"] is True
    assert records[1]["correct"] is False


def test_gla_database_records_are_merged_without_wiki_duplicates():
    wiki = [{
        "text_pt": "A habilidade Preparation aumenta a velocidade.",
        "text_en": "",
        "text_es": "",
        "text_pl": "",
        "correct": True,
    }]
    gla = [{
        "text_pt": "A habilidade Preparation aumenta a velocidade.",
        "text_en": "",
        "text_es": "",
        "text_pl": "",
        "correct": True,
        "source": "https://lionheartgla.github.io/Gla-Database/index.html#quiz",
    }, {
        "text_pt": "Uma pergunta exclusiva do GLA Database.",
        "text_en": "",
        "text_es": "",
        "text_pl": "",
        "correct": False,
        "source": "https://lionheartgla.github.io/Gla-Database/index.html#quiz",
    }]

    merged = merge_records(wiki, gla)

    assert len(merged) == 2
