import html
import json
from datetime import datetime
from typing import Iterable

import requests
from bs4 import BeautifulSoup

from core.database import Database


SOURCE_URL = "https://wiki.gla.com.br/Foxy_Quiz_Answers"
API_URL = "https://wiki.gla.com.br/api.php"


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
            updated_at = datetime.now().astimezone().isoformat(timespec="seconds")
            return self.database.replace_all(records, SOURCE_URL, updated_at)
        except ImportError:
            raise
        except requests.RequestException as exc:
            raise ImportError(f"Falha de conexao com a Wiki: {exc}") from exc
        except (ValueError, json.JSONDecodeError) as exc:
            raise ImportError(f"Resposta invalida da Wiki: {exc}") from exc
