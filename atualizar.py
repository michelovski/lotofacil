#!/usr/bin/env python3
"""Sincroniza a base própria com o dataset público atualizado do ValorFinal.

O arquivo publicado pelo ValorFinal é alimentado por resultados da CAIXA,
validado pelo provedor e distribuído sob CC BY 4.0. Este repositório mantém
uma cópia própria em formato de objetos, compatível com o simulador.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "historico.json"
SOURCE_URL = "https://valorfinal.com.br/data/lotofacil-historico.json"
HEADERS = {
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0 (compatible; IA-das-Loterias/1.0)",
}

def get_json(url: str) -> dict:
    request = Request(url, headers=HEADERS)
    with urlopen(request, timeout=45) as response:
        return json.loads(response.read().decode("utf-8"))

def normalise_date(value) -> str:
    if value is None:
        return ""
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

def parse_source_record(raw) -> dict:
    # O JSON do provedor publica concursos como [número, data, [15 dezenas]].
    if isinstance(raw, list) and len(raw) >= 3:
        raw = {"concurso": raw[0], "data": raw[1], "dezenas": raw[2]}
    if not isinstance(raw, dict):
        raise ValueError("Formato de registro inesperado no JSON de origem.")
    return parse_result(raw)

def load_existing() -> dict:
    if not DATA_FILE.exists():
        raise RuntimeError("historico.json não existe na raiz do repositório.")
    with DATA_FILE.open("r", encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, dict) or not isinstance(data.get("concursos"), list):
        raise ValueError("Formato inválido: esperado objeto JSON com lista 'concursos'.")
    return data

def main() -> None:
    existing = load_existing()
    old_by_number = {}
    for raw in existing["concursos"]:
        item = parse_result(raw)
        number = item["concurso"]
        if number in old_by_number and old_by_number[number]["dezenas"] != item["dezenas"]:
            raise ValueError(f"Histórico próprio contém duplicidade divergente no concurso {number}.")
        old_by_number[number] = item

    if not old_by_number:
        raise ValueError("historico.json não pode estar vazio.")

    old_numbers = sorted(old_by_number)
    if old_numbers != list(range(1, old_numbers[-1] + 1)):
        raise ValueError("Histórico próprio tem lacunas ou não começa no concurso 1.")

    source = get_json(SOURCE_URL)
    raw_records = source.get("concursos")
    if not isinstance(raw_records, list) or not raw_records:
        raise ValueError("O JSON de origem não contém a lista 'concursos'.")

    source_records = [parse_source_record(item) for item in raw_records]
    source_records.sort(key=lambda item: item["concurso"])
    source_numbers = [item["concurso"] for item in source_records]

    if source_numbers != list(range(1, source_numbers[-1] + 1)):
        raise ValueError("A fonte externa contém lacunas, duplicidades ou não começa no concurso 1.")

    source_latest = int(source.get("ultimoConcurso") or source_numbers[-1])
    if source_latest != source_numbers[-1]:
        raise ValueError("Campo ultimoConcurso não confere com o último registro da fonte.")

    source_by_number = {item["concurso"]: item for item in source_records}
    old_latest = old_numbers[-1]
    if source_latest < old_latest:
        raise ValueError(
            f"Fonte externa está atrás da base própria ({source_latest} < {old_latest}); arquivo preservado."
        )

    # Nunca substitui silenciosamente resultados já armazenados.
    for number, old_item in old_by_number.items():
        current = source_by_number.get(number)
        if current is None or current["dezenas"] != old_item["dezenas"]:
            raise ValueError(
                f"Divergência no concurso {number} entre a base própria e a fonte externa. "
                "Arquivo preservado para revisão."
            )

    updated = dict(existing)
    updated["loteria"] = "Lotofácil"
    updated["versao"] = int(existing.get("versao", 1))
    updated["ultimoConcurso"] = source_latest
    updated["atualizadoEm"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    updated["origem"] = "Resultados da CAIXA normalizados pelo ValorFinal (CC BY 4.0)"
    updated["fonte"] = SOURCE_URL
    updated["licencaFonte"] = "CC BY 4.0 — citar ValorFinal"
    updated["concursos"] = source_records

    new_content = json.dumps(updated, ensure_ascii=False, separators=(",", ":")) + "\n"
    old_content = DATA_FILE.read_text(encoding="utf-8")
    if new_content == old_content:
        print(f"Já sincronizado até o concurso {source_latest}; nenhuma alteração.")
        return

    temporary = DATA_FILE.with_suffix(".json.tmp")
    temporary.write_text(new_content, encoding="utf-8")
    temporary.replace(DATA_FILE)
    added = max(0, source_latest - old_latest)
    print(
        f"Sincronização concluída: fonte até {source_latest}; "
        f"{added} concurso(s) novo(s); {len(source_records)} registros validados."
    )

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERRO: {error}", file=sys.stderr)
        raise
