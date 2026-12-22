import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from functools import lru_cache

from rapidfuzz import fuzz, process


_NEGATION_TOKENS = {"nao", "not", "never", "nunca", "nie"}
_CANDIDATE_LIMIT = 50
_INDEX_TOKEN_LIMIT = 5


@lru_cache(maxsize=8192)
def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    substitutions = str.maketrans({"0": "o", "1": "i", "5": "s", "8": "b"})
    normalized_tokens = []
    for token in text.split():
        normalized_tokens.append(
            token if token.isdigit() else token.translate(substitutions)
        )
    return " ".join(normalized_tokens)


def _has_conflicting_replacement(recognized: str, expected: str) -> bool:
    recognized_tokens = recognized.split()
    expected_tokens = expected.split()
    if (
        Counter(recognized_tokens) == Counter(expected_tokens)
        and recognized_tokens != expected_tokens
    ):
        return True

    recognized_unique = list((Counter(recognized_tokens) - Counter(expected_tokens)).elements())
    expected_unique = list((Counter(expected_tokens) - Counter(recognized_tokens)).elements())
    if (
        recognized_unique
        and expected_unique
        and not _NEGATION_TOKENS.intersection(recognized_unique)
        and not _NEGATION_TOKENS.intersection(expected_unique)
        and max(
            (
                fuzz.ratio(recognized_token, expected_token)
                for recognized_token in recognized_unique
                for expected_token in expected_unique
            ),
            default=0,
        ) < 60
    ):
        return True

    matcher = SequenceMatcher(
        a=expected_tokens,
        b=recognized_tokens,
        autojunk=False,
    )
    for operation, expected_start, expected_end, actual_start, actual_end in matcher.get_opcodes():
        expected_change = expected_tokens[expected_start:expected_end]
        actual_change = recognized_tokens[actual_start:actual_end]
        if operation == "replace" and expected_change and actual_change:
            if any(
                max(
                    (fuzz.ratio(expected_token, actual_token) for actual_token in actual_change),
                    default=0,
                ) < 60
                for expected_token in expected_change
            ):
                return True
        if operation == "insert" and _NEGATION_TOKENS.intersection(actual_change):
            return True
        if operation == "delete" and _NEGATION_TOKENS.intersection(expected_change):
            return True
    return False


class AnswerMatcher:
    def __init__(self, minimum_similarity: float = 85.0, ambiguous_gap: float = 2.0):
        self.minimum_similarity = minimum_similarity
        self.ambiguous_gap = ambiguous_gap
        self._records_source = None
        self._prepared_records = []
        self._normalized_records = []
        self._token_index = {}

    def match(self, recognized_text: str, records: list[dict]) -> dict:
        recognized = normalize_text(recognized_text)
        if len(recognized) < 3:
            return {"status": "not_found", "similarity": 0.0}

        self._prepare_records(records)
        if not self._prepared_records:
            return {"status": "not_found", "similarity": 0.0}

        exact_candidates = [
            candidate
            for candidate in self._prepared_records
            if candidate["normalized_text"] == recognized
        ]
        if exact_candidates:
            exact_record_ids = {
                candidate["record"]["id"] for candidate in exact_candidates
            }
            if len(exact_record_ids) == 1:
                record = exact_candidates[0]["record"]
                is_correct = int(record["correct"]) == 1
                return {
                    "status": "true" if is_correct else "false",
                    "similarity": 100.0,
                    "matched_text": exact_candidates[0]["matched_text"],
                    "language": exact_candidates[0]["language"],
                    "source": record.get("source", ""),
                }
            return {"status": "not_found", "similarity": 100.0}

        candidates = []
        indexes = self._candidate_indexes(recognized)
        candidates = self._score_candidates(recognized, indexes)
        if (
            candidates
            and candidates[0]["score"] < self.minimum_similarity
            and len(indexes) < len(self._prepared_records)
        ):
            candidates = self._score_candidates(
                recognized, range(len(self._prepared_records))
            )

        if not candidates:
            return {"status": "not_found", "similarity": 0.0}
        candidates.sort(key=lambda item: item["score"], reverse=True)
        best = candidates[0]
        second = candidates[1] if len(candidates) > 1 else None
        if best["score"] < self.minimum_similarity:
            return {"status": "not_found", "similarity": best["score"], "best_match": best}
        if second and abs(best["score"] - second["score"]) < self.ambiguous_gap:
            same_record = best["record"]["id"] == second["record"]["id"]
            if not same_record:
                return {"status": "not_found", "similarity": best["score"], "best_match": best}

        is_correct = int(best["record"]["correct"]) == 1
        if is_correct and _has_conflicting_replacement(
            recognized, best["normalized_text"]
        ):
            is_correct = False
        return {
            "status": "true" if is_correct else "false",
            "similarity": best["score"],
            "matched_text": best["matched_text"],
            "language": best["language"],
            "source": best["record"].get("source", ""),
        }

    def _prepare_records(self, records: list[dict]) -> None:
        if records is self._records_source:
            return

        self._records_source = records
        self._prepared_records = []
        self._token_index = {}
        for record in records:
            for language in ("text_pt", "text_en", "text_es", "text_pl"):
                stored_text = str(record.get(language) or "")
                if not stored_text:
                    continue
                normalized = normalize_text(stored_text)
                index = len(self._prepared_records)
                self._prepared_records.append({
                    "record": record,
                    "matched_text": stored_text,
                    "language": language.replace("text_", ""),
                    "normalized_text": normalized,
                })
                for token in set(normalized.split()):
                    self._token_index.setdefault(token, []).append(index)
        self._normalized_records = [
            candidate["normalized_text"] for candidate in self._prepared_records
        ]

    def _candidate_indexes(self, recognized: str) -> list[int]:
        known_tokens = sorted(
            (
                (len(self._token_index[token]), token)
                for token in set(recognized.split())
                if token in self._token_index
            )
        )
        if not known_tokens:
            return list(range(len(self._prepared_records)))

        indexes = set()
        for _, token in known_tokens[:_INDEX_TOKEN_LIMIT]:
            indexes.update(self._token_index[token])
        return sorted(indexes)

    def _score_candidates(self, recognized: str, indexes) -> list[dict]:
        indexes = list(indexes)
        choices = [self._normalized_records[index] for index in indexes]
        matches = process.extract(
            recognized,
            choices,
            scorer=fuzz.WRatio,
            limit=min(_CANDIDATE_LIMIT, len(choices)),
        )
        return sorted(
            [
                {
                    **self._prepared_records[indexes[match_index]],
                    "score": float(score),
                }
                for _, score, match_index in matches
            ],
            key=lambda candidate: candidate["score"],
            reverse=True,
        )
