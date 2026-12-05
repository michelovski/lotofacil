#!/usr/bin/env python3
"""Valida e atualiza historico.json com os concursos novos da Lotofácil."""
from __future__ import annotations

import json
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "historico.json"
API_LAST = "https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil"
API_CONTEST = "https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil/{}"
HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125 Safari/537.36",
    "Referer": "https://loterias.caixa.gov.br/",
    "Origin": "https://loterias.caixa.gov.br",
}

def get_json(url: str) -> dict:
    request = Request(url, headers=HEADERS)
    with urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))

def normalise_date(value) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, (datetime, date)):
        return value.strftime("%d/%m/%Y")
    return str(value).strip()

def parse_result(raw: dict) -> dict:
    number_value = raw.get("numero") or raw.get("numeroConcurso") or raw.get("concurso")
    if number_value is None:
        raise ValueError("Registro sem número de concurso.")
    number = int(float(str(number_value)))
    raw_numbers = raw.get("listaDezenas") or raw.get("dezenas")
    if not isinstance(raw_numbers, (list, tuple)) or len(raw_numbers) != 15:
        raise ValueError(f"Concurso {number}: esperado exatamente 15 dezenas.")
    numbers = sorted(int(float(str(value))) for value in raw_numbers)
    if len(set(numbers)) != 15 or any(value < 1 or value > 25 for value in numbers):
        raise ValueError(f"Concurso {number}: dezenas inválidas: {numbers}")
    return {
        "concurso": number,
        "data": normalise_date(raw.get("dataApuracao") or raw.get("data")),
        "dezenas": numbers,
    }

def load_history() -> dict:
    if not DATA_FILE.exists():
        raise RuntimeError(
            "historico.json ainda não foi enviado ao repositório. "
            "Envie a carga histórica inicial validada para a raiz do projeto."
        )
    with DATA_FILE.open("r", encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, dict) or not isinstance(data.get("concursos"), list):
        raise ValueError("Formato inválido: historico.json precisa conter uma lista 'concursos'.")
    if not data["concursos"]:
        raise ValueError("historico.json está vazio.")
    return data

def main() -> None:
    data = load_history()
    by_number: dict[int, dict] = {}

    for raw in data["concursos"]:
        item = parse_result(raw)
        contest = item["concurso"]
        if contest in by_number and by_number[contest] != item:
            raise ValueError(f"Concurso duplicado com resultados divergentes: {contest}.")
        by_number[contest] = item

    ordered_numbers = sorted(by_number)
    expected_initial = list(range(ordered_numbers[0], ordered_numbers[-1] + 1))
    if ordered_numbers != expected_initial or ordered_numbers[0] != 1:
        raise ValueError("A base histórica tem lacunas ou não começa no concurso 1.")
    current_max = ordered_numbers[-1]

    latest_raw = get_json(API_LAST)
    latest = parse_result(latest_raw)
    latest_number = latest["concurso"]

    if latest_number < current_max:
        raise ValueError(
            f"A consulta da Caixa retornou {latest_number}, mas o JSON já contém {current_max}. "
            "Nenhum dado foi alterado."
        )
    if latest_number == current_max:
        if by_number[current_max]["dezenas"] != latest["dezenas"]:
            raise ValueError(f"Resultado do concurso {current_max} diverge da consulta atual da Caixa.")
        print(f"Histórico já está atualizado até o concurso {current_max}.")
        return

    additions = []
    for number in range(current_max + 1, latest_number + 1):
        raw = get_json(API_CONTEST.format(number))
        item = parse_result(raw)
        if item["concurso"] != number:
            raise ValueError(f"Foi solicitado o concurso {number}, mas a Caixa retornou {item['concurso']}.")
        additions.append(item)
        time.sleep(0.25)

    combined = dict(by_number)
    for item in additions:
        combined[item["concurso"]] = item

    ordered = [combined[number] for number in sorted(combined)]
    numbers = [item["concurso"] for item in ordered]
    if numbers != list(range(1, numbers[-1] + 1)):
        raise ValueError("A atualização criaria lacunas no histórico. Arquivo preservado.")

    updated = dict(data)
    updated["loteria"] = "Lotofácil"
    updated["versao"] = int(data.get("versao", 1))
    updated["ultimoConcurso"] = ordered[-1]["concurso"]
    updated["atualizadoEm"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    updated["concursos"] = ordered

    temporary = DATA_FILE.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(updated, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    temporary.replace(DATA_FILE)
    print(f"Atualizado: +{len(additions)} concurso(s); total de {len(ordered)}.")

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERRO: {error}", file=sys.stderr)
        raise
