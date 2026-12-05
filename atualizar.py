#!/usr/bin/env python3
"""Atualiza historico.json consultando o serviço de resultados da Caixa.

A rotina é deliberadamente conservadora: não apaga registros existentes,
não aceita concursos com dezenas inválidas e interrompe se houver lacunas.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "historico.json"
API_LAST = "https://servicebus2.caixa.gov.br/portaldeloterias/api/resultados?modalidade=Lotof%C3%A1cil"
API_CONTEST = "https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil/{}"
HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "User-Agent": "Mozilla/5.0 (compatible; IA-das-Loterias/1.0)"
}

def get_json(url: str):
    req = Request(url, headers=HEADERS)
    with urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))

def parse_result(raw: dict) -> dict:
    number = int(raw.get("numero") or raw.get("numeroConcurso") or raw.get("concurso"))
    date = raw.get("dataApuracao") or raw.get("data") or ""
    raw_numbers = raw.get("listaDezenas") or raw.get("dezenas")
    if not isinstance(raw_numbers, list) or len(raw_numbers) != 15:
        raise ValueError(f"Concurso {number}: esperado exatamente 15 dezenas.")
    numbers = sorted(int(str(n)) for n in raw_numbers)
    if len(set(numbers)) != 15 or any(n < 1 or n > 25 for n in numbers):
        raise ValueError(f"Concurso {number}: dezenas inválidas: {numbers}")
    return {"concurso": number, "data": date, "dezenas": numbers}

def load_existing() -> dict:
    if not DATA_FILE.exists():
        return {"loteria": "Lotofácil", "versao": 1, "ultimoConcurso": 0,
                "atualizadoEm": None, "concursos": []}
    with DATA_FILE.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data.get("concursos"), list):
        raise ValueError("historico.json não contém uma lista 'concursos'.")
    return data

def main():
    data = load_existing()
    by_number = {}
    for item in data["concursos"]:
        parsed = parse_result(item)
        if parsed["concurso"] in by_number and by_number[parsed["concurso"]] != parsed:
            raise ValueError(f"Conflito duplicado no histórico: {parsed['concurso']}")
        by_number[parsed["concurso"]] = parsed

    latest = get_json(API_LAST)
    latest_number = int(latest.get("numero") or latest.get("numeroConcurso"))
    current_max = max(by_number, default=0)

    if current_max == 0:
        raise RuntimeError(
            "historico.json ainda não possui carga histórica inicial. "
            "Envie a planilha histórica para gerar o arquivo completo antes de ativar a rotina."
        )

    if latest_number <= current_max:
        print(f"Histórico já está atualizado até {current_max}; Caixa informa {latest_number}.")
        return

    additions = []
    for number in range(current_max + 1, latest_number + 1):
        raw = get_json(API_CONTEST.format(number))
        result = parse_result(raw)
        if result["concurso"] != number:
            raise ValueError(f"API retornou concurso {result['concurso']} ao solicitar {number}.")
        additions.append(result)
        time.sleep(0.3)

    merged = dict(by_number)
    for item in additions:
        old = merged.get(item["concurso"])
        if old and old != item:
            raise ValueError(f"Resultado divergente no concurso {item['concurso']}.")
        merged[item["concurso"]] = item

    ordered = [merged[n] for n in sorted(merged)]
    expected = list(range(ordered[0]["concurso"], ordered[-1]["concurso"] + 1))
    actual = [x["concurso"] for x in ordered]
    if actual != expected:
        raise ValueError("Histórico contém lacunas; atualização cancelada para evitar perda de integridade.")

    output = {
        "loteria": "Lotofácil",
        "versao": 1,
        "ultimoConcurso": ordered[-1]["concurso"],
        "atualizadoEm": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "concursos": ordered,
    }
    temp = DATA_FILE.with_suffix(".json.tmp")
    temp.write_text(json.dumps(output, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    temp.replace(DATA_FILE)
    print(f"Atualização concluída: +{len(additions)} concursos; total {len(ordered)}.")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        raise
