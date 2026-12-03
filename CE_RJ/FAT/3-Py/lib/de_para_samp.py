"""Descriptions of the SAMP codes (CE_RJ/FAT/src/de-para_samp/de_para_samp.xlsx), for the reports read by people
(exception lists, case extractions). The P x Q itself keeps working on the codes."""
from pathlib import Path

import openpyxl

SECOES = {"Lista de Classes de Consumo": "classe_consumo",
          "Lista das Modalidades Tarifárias": "modal_tarifaria",
          "Lista dos Subgrupos Tarifários": "subgrupo_tarifa",
          "Lista dos Detalhes de Fornecimento": "detalhe",
          "Lista do Postos Tarifários": "posto"}


def _codigo(v):
    """Code as the base writes it: integer text, without leading zeros."""
    try:
        return str(int(float(v)))
    except (TypeError, ValueError):
        return None


def le(arq):
    """{field of the base: {code: description}}, with tipo_arquivo from the sheet 'ARQUIVO DE PARA'."""
    wb = openpyxl.load_workbook(Path(arq), read_only=True)
    dp, atual = {}, None
    for c0, c1, *_ in wb["SAMP DE PARA"].iter_rows(values_only=True, max_col=2):
        if isinstance(c0, str) and c0.strip() in SECOES:
            atual = SECOES[c0.strip()]
            dp[atual] = {}
            continue
        cod = _codigo(c0)
        if atual and cod is not None and c1:
            dp[atual][cod] = str(c1).strip()
    dp["tipo_arquivo"] = {}
    for c0, c1, *_ in wb["ARQUIVO DE PARA"].iter_rows(values_only=True, max_col=2):
        cod = _codigo(c0)
        if cod is not None and c1:
            dp["tipo_arquivo"][cod] = str(c1).strip()
    return dp


def descreve(serie, mapa):
    """Description of each code (code kept when it is not in the de-para)."""
    s = serie.astype(str)
    return s.map(lambda v: mapa.get(_codigo(v) or "", v))
