# -*- coding: utf-8 -*-
"""RNF (Renda Nao Faturada) views of a month in the Receita Faturada layout: provision, reversal of the
previous month's provision, balance and year-to-date balance.

Same rules as SP/RNF/1-Entrega/Abertura_RNF.ipynb (Passo 14), shared here for the other distributors:
  - Provisao  : provision of the month;
  - Estorno   : provision of the previous month with the sign changed (read from the layout base saved
                in that month's detailed output);
  - Saldo     : Provisao + Estorno, the effect of the RNF on the month's revenue;
  - Saldo_YTD : provision of the month - provision of December of the previous year (the intermediate
                reversals cancel out); only when December's output exists.
A month without the previous output gets only Provisao (and Saldo_YTD when December exists).
"""
from pathlib import Path

import pandas as pd

ABA_BASE = "Layout_base"        # sheet of the detailed output with the provision in the layout (R$)


def ref_anterior(ref: str) -> str:
    """Previous month of 'AAAA-MM'."""
    a, m = int(ref[:4]), int(ref[5:7])
    return f"{a - 1}-12" if m == 1 else f"{a}-{m - 1:02d}"


def ref_dezembro(ref: str) -> str:
    """December of the year before 'AAAA-MM' (base of the year-to-date balance)."""
    return f"{int(ref[:4]) - 1}-12"


def le_layout_base(arq: Path, chave: list, valores: list):
    """Layout base (R$) of another month's detailed output, indexed by the layout key, or None when the
    file or the sheet does not exist (month not processed, or written before the sheet existed)."""
    arq = Path(arq)
    if not arq.exists():
        return None
    try:
        x = pd.read_excel(arq, sheet_name=ABA_BASE)
    except ValueError:
        return None
    return x.groupby(chave).sum(numeric_only=True).reindex(columns=valores).fillna(0.0)


def abas_rnf(prov: pd.DataFrame, ant=None, dez=None) -> dict:
    """Sheets of the layout output: {name: table indexed by the layout key, R$}."""
    abas = {"Provisao": prov}
    if ant is not None:
        abas["Estorno"] = -ant
        abas["Saldo"] = prov.add(-ant, fill_value=0.0)
    if dez is not None:
        abas["Saldo_YTD"] = prov.add(-dez, fill_value=0.0)
    return abas


def notas_rnf(ref_ant: str, arq_ant: str, ref_dez: str, arq_dez: str, abas: dict) -> list:
    """Status lines of the reversal and year-to-date views (for the Conferencia sheet and the log)."""
    return [
        f"Estorno: provisão de {ref_ant} ({ABA_BASE} de {arq_ant}) com sinal trocado; Saldo = Provisao + Estorno."
        if "Estorno" in abas else
        f"Sem Estorno e Saldo: {arq_ant} não existe ou não tem a aba {ABA_BASE} (mês anterior não processado).",
        f"Saldo_YTD: provisão do mês - provisão de {ref_dez} ({ABA_BASE} de {arq_dez})."
        if "Saldo_YTD" in abas else
        f"Sem Saldo_YTD: {arq_dez} não existe ou não tem a aba {ABA_BASE} (dezembro anterior não processado).",
    ]
