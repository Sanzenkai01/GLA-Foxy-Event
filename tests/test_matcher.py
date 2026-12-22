from core.answer_matcher import AnswerMatcher, normalize_text


def record(record_id, pt="", en="", es="", pl="", correct=True):
    return {
        "id": record_id,
        "text_pt": pt,
        "text_en": en,
        "text_es": es,
        "text_pl": pl,
        "correct": 1 if correct else 0,
        "source": "https://wiki.gla.com.br/Foxy_Quiz_Answers",
    }


def test_true_and_false_values():
    matcher = AnswerMatcher(85, 2)
    true_match = matcher.match("Eiichiro Oda e o criador do One Piece.", [
        record(1, pt="Eiichiro Oda é o criador do One Piece.", correct=True)
    ])
    false_match = matcher.match("O sonho do Crocodile era se tornar o Rei dos Piratas.", [
        record(2, pt="O sonho do Crocodile era se tornar o Rei dos Piratas.", correct=False)
    ])
    assert true_match["status"] == "true"
    assert false_match["status"] == "false"


def test_missing_statement_is_not_found():
    matcher = AnswerMatcher(85, 2)
    result = matcher.match("Esta afirmacao nao existe", [
        record(1, pt="Eiichiro Oda é o criador do One Piece.", correct=True)
    ])
    assert result["status"] == "not_found"


def test_small_ocr_error_is_tolerated():
    matcher = AnswerMatcher(85, 2)
    result = matcher.match("Zeu5 e um personagem do 0ne Piece", [
        record(1, en="Zeus is an One Piece character.", pt="Zeus é um personagem do One Piece.", correct=True)
    ])
    assert result["status"] == "true"


def test_conflicting_fact_is_false_instead_of_matching_true_answer():
    matcher = AnswerMatcher(85, 2)
    result = matcher.match(
        "Caso o One Piece fosse ambientado no mundo real, o Luffy seria da Argentina.",
        [
            record(
                8,
                pt=(
                    "Caso o One Piece fosse ambientado no mundo real, "
                    "o Luffy seria do Brasil."
                ),
                correct=True,
            )
        ],
    )

    assert result["status"] == "false"


def test_ocr_typo_in_fact_does_not_count_as_a_conflict():
    matcher = AnswerMatcher(85, 2)
    result = matcher.match(
        "Caso o One Piece fosse ambientado no mundo real, o Luffy seria do Brasi.",
        [
            record(
                8,
                pt=(
                    "Caso o One Piece fosse ambientado no mundo real, "
                    "o Luffy seria do Brasil."
                ),
                correct=True,
            )
        ],
    )

    assert result["status"] == "true"


def test_added_negation_conflicts_with_a_true_answer():
    matcher = AnswerMatcher(85, 2)
    result = matcher.match(
        "Luffy nao e capitao.",
        [record(1, pt="Luffy e capitao.", correct=True)],
    )

    assert result["status"] == "false"


def test_prepared_candidates_refresh_for_a_new_database_snapshot():
    matcher = AnswerMatcher(85, 2)
    text = "Eiichiro Oda e o criador do One Piece."
    assert matcher.match(
        text, [record(1, pt="Eiichiro Oda e o criador do One Piece.", correct=True)]
    )["status"] == "true"

    updated_records = [
        record(1, pt="Eiichiro Oda e o criador do One Piece.", correct=False)
    ]
    assert matcher.match(text, updated_records)["status"] == "false"


def test_ambiguous_match_is_not_found():
    matcher = AnswerMatcher(85, 1)
    result = matcher.match("Luffy", [
        record(1, pt="Luffy é capitão"),
        record(2, pt="Luffy é pirata"),
    ])
    assert result["status"] == "not_found"


def test_exact_ordered_pair_match_wins_over_similar_false_answers():
    matcher = AnswerMatcher(85, 2)
    records = [
        record(
            1,
            pt="Masira e Shoujo têm uma recompensa de 36,000,000 e 23,000,000 de berry, respectivamente.",
            correct=False,
        ),
        record(
            2,
            pt="Masira e Shoujo têm uma recompensa de 23,000,000 e 36,000,000 de berry, respectivamente.",
            correct=True,
        ),
        record(
            3,
            pt="Masira e Shoujo têm uma recompensa de 23,000,000 e 26,000,000 de berry, respectivamente.",
            correct=False,
        ),
    ]

    result = matcher.match(
        "Masira e Shoujo têm uma recompensa de 23,000,000 e 36,000,000 de berry, respectivamente.",
        records,
    )

    assert result["status"] == "true"
    assert result["similarity"] == 100.0


def test_reversed_respectively_pair_is_false():
    matcher = AnswerMatcher(85, 2)
    result = matcher.match(
        "Masira e Shoujo têm uma recompensa de 36,000,000 e 23,000,000 de berry, respectivamente.",
        [
            record(
                1,
                pt="Masira e Shoujo têm uma recompensa de 23,000,000 e 36,000,000 de berry, respectivamente.",
                correct=True,
            ),
        ],
    )

    assert result["status"] == "false"


def test_reversed_ship_names_are_false():
    matcher = AnswerMatcher(85, 2)
    result = matcher.match(
        "O nome dos navios do Masira e do Shoujo é Utan Sonar e Victory Hunter, respectivamente.",
        [
            record(
                1,
                pt='O nome dos navios do Masira e do Shoujo é "Victory Hunter" e "Utan Sonar", respectivamente.',
                correct=True,
            ),
        ],
    )

    assert result["status"] == "false"
