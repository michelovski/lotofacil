#!/usr/bin/env python3
"""Constrói e atualiza historico.json usando os serviços do Portal Loterias CAIXA.

Primeira execução: baixa a planilha histórica disponibilizada pelo portal.
Execuções seguintes: consulta o último concurso e busca somente os faltantes.

A rotina é conservadora: não apaga registros existentes e interrompe diante
de dados inválidos, lacunas ou divergências.
"""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import date, datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "historico.json"
API_LAST = "https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil"
API_CONTEST = "https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil/{}"
DOWNLOAD_HISTORY = "https://servicebus2.caixa.gov.br/portaldeloterias/api/resultados/download?modalidade=Lotof%C3%A1cil"
HEADERS = {
    "Accept": "application/json, application/octet-stream, */*",
    "User-Agent": "Mozilla/5.0 (compatible; IA-das-Loterias/1.0)",
    "Referer": "https://loterias.caixa.gov.br/",
}

def read_url(url: str) -> bytes:
    request = Request(url, headers=HEADERS)
    with urlopen(request, timeout=60) as response:
        return response.read()

def get_json(url: str) -> dict:
    return json.loads(read_url(url).decode("utf-8"))

def normalise_date(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (datetime, date)):
        return value.strftime("%d/%m/%Y")
    try:
        parsed = pd.to_datetime(value, dayfirst=True, errors="coerce")
        if pd.notna(parsed):
            return parsed.strftime("%d/%m/%Y")
    except Exception:
        pass
    return str(value).strip()

def parse_result(raw: dict) -> dict:
    number_value = raw.get("numero") or raw.get("numeroConcurso") or raw.get("concurso")
    if number_value is None or pd.isna(number_value):
        raise ValueError("Registro sem número de concurso.")
    number = int(float(str(number_value)))
    date_value = raw.get("dataApuracao") or raw.get("data") or ""
    raw_numbers = raw.get("listaDezenas") or raw.get("dezenas")
    if not isinstance(raw_numbers, (list, tuple)) or len(raw_numbers) != 15:
        raise ValueError(f"Concurso {number}: esperado exatamente 15 dezenas.")
    numbers = sorted(int(float(str(n))) for n in raw_numbers)
    if len(set(numbers)) != 15 or any(n < 1 or n > 25 for n in numbers):
        raise ValueError(f"Concurso {number}: dezenas inválidas: {numbers}")
    return {
        "concurso": number,
        "data": normalise_date(date_value),
        "dezenas": numbers,
    }

def download_initial_history() -> list[dict]:
    print("historico.json não existe. Baixando a base histórica do Portal Loterias CAIXA...")
    file_bytes = read_url(DOWNLOAD_HISTORY)
    frame = pd.read_excel(BytesIO(file_bytes), sheet_name=0)
    columns = {re.sub(r"[^a-z0-9]", "", str(col).lower()): col for col in frame.columns}

    contest_col = columns.get("concurso")
    if contest_col is None:
        raise ValueError(f"Planilha da Caixa sem coluna 'Concurso'. Colunas recebidas: {list(frame.columns)}")

    ball_cols = []
    for idx in range(1, 16):
        col = columns.get(f"bola{idx}")
        if col is None:
            raise ValueError(f"Planilha da Caixa sem a coluna Bola{idx}.")
        ball_cols.append(col)

    date_col = columns.get("datasorteio") or columns.get("data")
    records = []
    for _, row in frame.iterrows():
        contest_value = row[contest_col]
        if pd.isna(contest_value):
            continue
        raw = {
            "concurso": contest_value,
            "dezenas": [row[col] for col in ball_cols],
            "data": row[date_col] if date_col is not None else "",
        }
        records.append(parse_result(raw))

    records.sort(key=lambda item: item["concurso"])
    if not records:
        raise ValueError("A planilha histórica da Caixa veio vazia.")
    numbers = [item["concurso"] for item in records]
    if len(set(numbers)) != len(numbers):
        raise ValueError("A planilha histórica contém concursos duplicados.")
    expected = list(range(numbers[0], numbers[-1] + 1))
    if numbers != expected:
        raise ValueError("A planilha histórica contém lacunas na numeração dos concursos.")
    if numbers[0] != 1:
        raise ValueError(f"Histórico não começou no concurso 1 (começou em {numbers[0]}).")

    print(f"Carga inicial validada: {len(records)} concursos, do {numbers[0]} ao {numbers[-1]}.")
    return records

def load_existing() -> dict:
    if not DATA_FILE.exists():
        return {"loteria": "Lotofácil", "versao": 1, "ultimoConcurso": 0, "atualizadoEm": None, "concursos": []}
    with DATA_FILE.open("r", encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data.get("concursos"), list):
        raise ValueError("historico.json não contém uma lista 'concursos'.")
    return data

def save_history(records: list[dict]) -> None:
    output = {
        "loteria": "Lotofácil",
        "versao": 1,
        "ultimoConcurso": records[-1]["concurso"],
        "atualizadoEm": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "origem": "Portal Loterias CAIXA",
        "concursos": records,
    }
    temp_file = DATA_FILE.with_suffix(".json.tmp")
    temp_file.write_text(json.dumps(output, ensure_ascii=False, separators=(",", ":")) + "\\n", encoding="utf-8")
    temp_file.replace(DATA_FILE)

def main() -> None:
    data = load_existing()
    by_number = {}
    for item in data["concursos"]:
        parsed = parse_result(item)
        contest = parsed["concurso"]
        if contest in by_number and by_number[contest] != parsed:
            raise ValueError(f"Conflito duplicado no histórico: {contest}")
        by_number[contest] = parsed

    if not by_number:
        for item in download_initial_history():
            by_number[item["concurso"]] = item

    latest_raw = get_json(API_LAST)
    latest_result = parse_result(latest_raw)
    latest_number = latest_result["concurso"]
    current_max = max(by_number)

    if latest_number in by_number and by_number[latest_number]["dezenas"] != latest_result["dezenas"]:
        raise ValueError(f"Resultado do concurso {latest_number} diverge entre histórico e consulta atual da Caixa.")

    additions = []
    if latest_number > current_max:
        for number in range(current_max + 1, latest_number + 1):
            raw = get_json(API_CONTEST.format(number))
            result = parse_result(raw)
            if result["concurso"] != number:
                raise ValueError(f"API retornou concurso {result['concurso']} ao solicitar {number}.")
            additions.append(result)
            time.sleep(0.25)

    for item in additions:
        contest = item["concurso"]
        if contest in by_number and by_number[contest] != item:
            raise ValueError(f"Resultado divergente no concurso {contest}.")
        by_number[contest] = item

    ordered = [by_number[number] for number in sorted(by_number)]
    expected = list(range(ordered[0]["concurso"], ordered[-1]["concurso"] + 1))
    actual = [item["concurso"] for item in ordered]
    if actual != expected or actual[0] != 1:
        raise ValueError("Histórico contém lacunas ou não começa no concurso 1. JSON não foi alterado.")

    if additions or not DATA_FILE.exists():
        save_history(ordered)
        print(f"Histórico salvo: {len(ordered)} concursos; último concurso {ordered[-1]['concurso']}.")
    else:
        print(f"Histórico já está atualizado até o concurso {current_max}; nenhum arquivo alterado.")

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERRO: {error}", file=sys.stderr)
        raise
