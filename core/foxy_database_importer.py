import html
import json
import re
from datetime import datetime
from typing import Iterable

import requests
from bs4 import BeautifulSoup

from core.database import Database


SOURCE_URL = "https://wiki.gla.com.br/Foxy_Quiz_Answers"
API_URL = "https://wiki.gla.com.br/api.php"
GLA_DATABASE_URL = "https://lionheartgla.github.io/Gla-Database/index.html#quiz"
GLA_DATABASE_JS_URL = "https://lionheartgla.github.io/Gla-Database/index.js"


class ImportError(Exception):
    pass


def _decode_json_text(text: str) -> list:
    text = html.unescape(text).strip()
    if not text:
        raise ImportError("O container de dados da Wiki esta vazio")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ImportError(f"O JSON oficial da Wiki e invalido: {exc}") from exc
    if not isinstance(parsed, list):
        raise ImportError("Os dados oficiais nao estao em uma lista")
    return parsed


def extract_records(html_text: str) -> list[dict]:
    soup = BeautifulSoup(html_text, "html.parser")
    container = soup.select_one(".fq-quiz-core-data")
    if container is None:
        raise ImportError("Dados estruturados fq-quiz-core-data nao encontrados na pagina")
    raw = container.get("value") or container.get_text()
    parsed = _decode_json_text(raw)

    records = []
    seen = set()
    for item in parsed:
        if not isinstance(item, dict) or "correct" not in item:
            continue
        correct = item["correct"]
        if not isinstance(correct, bool):
            continue
        languages = {
            lang: str(item.get(lang, "")).strip()
            for lang in ("pt", "en", "es", "pl")
        }
        if not any(languages.values()):
            continue
        key = tuple(languages[lang] for lang in ("pt", "en", "es", "pl"))
        if key in seen:
            continue
        seen.add(key)
        records.append({
            "text_pt": languages["pt"],
            "text_en": languages["en"],
            "text_es": languages["es"],
            "text_pl": languages["pl"],
            "correct": correct,
        })
    if not records:
        raise ImportError("Nenhum registro valido foi extraido da pagina")
    return records


def extract_gla_database_records(js_text: str) -> list[dict]:
    start_marker = "const answers = "
    start = js_text.find(start_marker)
    if start < 0:
        raise ImportError("Lista de perguntas do GLA Database nao encontrada")

    array_start = js_text.find("[", start + len(start_marker))
    if array_start < 0:
        raise ImportError("Dados do GLA Database nao possuem uma lista valida")

    depth = 0
    array_end = -1
    for index in range(array_start, len(js_text)):
        char = js_text[index]
        if char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                array_end = index + 1
                break
    if array_end < 0:
        raise ImportError("Dados do GLA Database estao incompletos")

    raw_array = re.sub(r",\s*\]", "]", js_text[array_start:array_end])
    try:
        parsed = json.loads(raw_array)
    except json.JSONDecodeError as exc:
        raise ImportError(f"Dados do GLA Database invalidos: {exc}") from exc

    records = []
    seen = set()
    for item in parsed:
        if not isinstance(item, dict):
            continue
        text = str(item.get("text", "")).strip()
        answer_type = str(item.get("type", "")).strip().lower()
        if not text or answer_type not in ("true", "false"):
            continue
        if text.startswith("[GLA]"):
            text = text[len("[GLA]"):].strip()
        if not text:
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        records.append({
            "text_pt": text,
            "text_en": "",
            "text_es": "",
            "text_pl": "",
            "correct": answer_type == "true",
            "source": GLA_DATABASE_URL,
        })
    if not records:
        raise ImportError("Nenhum registro valido foi extraido do GLA Database")
    return records


def merge_records(primary: Iterable[dict], supplemental: Iterable[dict]) -> list[dict]:
    merged = list(primary)
    seen = set()
    for record in merged:
        pt = str(record.get("text_pt", "")).strip().lower()
        en = str(record.get("text_en", "")).strip().lower()
        es = str(record.get("text_es", "")).strip().lower()
        pl = str(record.get("text_pl", "")).strip().lower()
        if pt:
            seen.add(("pt", pt))
        seen.update(
            (lang, text)
            for lang, text in (("en", en), ("es", es), ("pl", pl))
            if text
        )

    for record in supplemental:
        pt = str(record.get("text_pt", "")).strip().lower()
        if pt and ("pt", pt) not in seen:
            merged.append(record)
            seen.add(("pt", pt))
    return merged


class FoxyDatabaseImporter:
    def __init__(self, database: Database, timeout: float = 30.0):
        self.database = database
        self.timeout = timeout

    def update(self) -> int:
        try:
            response = requests.get(
                API_URL,
                params={
                    "action": "parse",
                    "page": "Foxy_Quiz_Answers",
                    "prop": "text",
                    "format": "json",
                },
                timeout=self.timeout,
                headers={"User-Agent": "GLA-Foxy-Event/1.0"},
            )
            response.raise_for_status()
            payload = response.json()
            html_text = payload.get("parse", {}).get("text", {}).get("*", "")
            if not html_text:
                raise ImportError("A resposta da Wiki nao contem dados HTML")
            records = extract_records(html_text)

            try:
                gla_response = requests.get(
                    GLA_DATABASE_JS_URL,
                    timeout=self.timeout,
                    headers={"User-Agent": "GLA-Foxy-Event/1.0"},
                )
                gla_response.raise_for_status()
                gla_records = extract_gla_database_records(gla_response.text)
                records = merge_records(records, gla_records)
            except (requests.RequestException, ImportError):
                pass

            updated_at = datetime.now().astimezone().isoformat(timespec="seconds")
            return self.database.replace_all(records, SOURCE_URL, updated_at)
        except ImportError:
            raise
        except requests.RequestException as exc:
            raise ImportError(f"Falha de conexao com a Wiki: {exc}") from exc
        except (ValueError, json.JSONDecodeError) as exc:
            raise ImportError(f"Resposta invalida da Wiki: {exc}") from exc
