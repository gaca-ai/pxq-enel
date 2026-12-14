# %% [markdown]
# # P x Q dos livres fatura a fatura em Excel
#
# Le o `livres_por_fatura_mr.parquet` do mes (`02_Abertura_PxQ_livres.ipynb`, Passo 11) e grava um Excel com
# quatro abas: `Leia-me`, `Resumo` (MR$, MWh, MW), `Por documento` (R$, uma linha por fatura, com o total faturado
# da Base dos Livres ao lado) e `P x Q por fatura` (R$, uma linha por fatura x posto, com os itens tarifarios).
#
# So livres: os cativos passam do limite de linhas de uma aba do Excel (1.048.576).
#
# Uso: `python pxq_por_fatura_xlsx.py <UF> <AAAA-MM>`.
# Grava `2-Checks/pxq_por_fatura/pxq_livres_por_fatura_<UF>_<ref>.xlsx`.

# %%
import os
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(os.environ.get("PXQ_ROOT", r"C:\python_projects\claude\p_x_q"))
FAT = ROOT / "CE_RJ" / "FAT"
UF, REF = (sys.argv[1].upper(), sys.argv[2]) if len(sys.argv) == 3 else ("RJ", "2026-10")
ARQ_PXQ = FAT / "1-Entrega" / "parquet" / f"{UF}_{REF}" / "livres_por_fatura_mr.parquet"
ARQ_LV = FAT / "src" / "LV" / "padronizado" / f"LV_{UF}_{REF}.parquet"
DIR_SAIDA = FAT / "2-Checks" / "pxq_por_fatura"
ARQ_SAIDA = DIR_SAIDA / f"pxq_livres_por_fatura_{UF}_{REF}.xlsx"
MR = 1e6

# names of the calculation columns: notebook output -> report (decision of 14/12/2026)
NOMES = {
    "Valor calculado (bloco 1)": "Valor tarifa homologada (R$)",
    "Ajuste Tarifa Social (R$)": "Desconto Tarifa Social (R$)",
    "Ajuste irrigação e aquicultura (R$)": "Desconto irrigação e aquicultura (R$)",
    "Ajuste regime APE (R$)": "Isenção autoprodutor – APE (R$)",
    "Ajuste 1ª passada (R$)": "Desconto fonte incentivada (R$)",
    "2ª passada (R$)": "Não explicado (R$)",
    "Resíduo sem item tarifário (R$)": "Receita sem item tarifário (R$)",
    "Total com Tar de aplicação": "Valor à tarifa de aplicação (R$)",
    "RECEITA DE FORNECIMENTO": "Receita de fornecimento (R$)",
    "D": "D (MW)",
    "TUSD_E": "TUSD_E (MWh)",
    "TE_E": "TE_E (MWh)",
}
HOM, TS, IRR, APE, FI, NE, SEM, APL, REC = (NOMES[k] for k in list(NOMES)[:9])
CALCULO = [HOM, TS, IRR, APE, FI, NE, SEM]

# %%
for arq in (ARQ_PXQ, ARQ_LV):
    if not arq.exists():
        raise FileNotFoundError(f"nao encontrado: {arq}")
f = pd.read_parquet(ARQ_PXQ)
f["D"] = f["D"] / 1000.0  # demand kW -> MW (energy is already in MWh)
f = f.rename(columns=NOMES)

# checks: each line closes on the application-tariff value, each document on the revenue
soma = f[CALCULO].sum(axis=1)
d_linha = (soma - f[APL]).abs().max()
d_doc = (soma - f[REC]).groupby(f["Documento"]).sum().abs().max()
if d_linha > 0.01 or d_doc > 0.01:
    raise ValueError(f"calculo nao fecha: linha {d_linha:,.2f} R$, documento {d_doc:,.2f} R$")

numericas = [c for c in f.columns if f[c].dtype.kind in "fi" and c != "Qtd. documentos"]
zeradas = [c for c in numericas if f[c].abs().sum() == 0]
detalhe = f.drop(columns=zeradas)
detalhe["AnoMes"] = pd.to_datetime(detalhe["AnoMes"]).dt.strftime("%Y-%m")

# %%
# one line per document, with the total faturado of the Base dos Livres
lv = pd.read_parquet(ARQ_LV, columns=["Nº doc.", "TOTAL_FAT"])
tot_fat = lv.groupby(lv["Nº doc."].astype(str))["TOTAL_FAT"].sum()


def juntar(s):
    """Distinct non-empty texts of a document, joined."""
    return " | ".join(sorted({x for x in s.astype(str) if x.strip() and x != "nan"}))


doc = f.groupby(["Source", "Documento", "Conta contrato"], dropna=False).agg(
    **{"Agente": ("Agente", "first"), "Subgrupo": ("Subgrupo", "first"), "Modalidade": ("Modalidade", "first"),
       "Classe": ("Classe", "first"), "Detalhe": ("Detalhe", "first"), "Inferência": ("Inferência", juntar),
       "D (MW)": ("D (MW)", "sum"), "TUSD_E (MWh)": ("TUSD_E (MWh)", "sum"), "TE_E (MWh)": ("TE_E (MWh)", "sum"),
       **{c: (c, "sum") for c in CALCULO}, REC: (REC, "sum")}).reset_index()
doc = doc.drop(columns=[c for c in CALCULO if doc[c].abs().sum() == 0])
doc["Total faturado – Base dos Livres (R$)"] = doc["Documento"].astype(str).map(tot_fat)
doc["Não tarifáveis e Outros (R$)"] = doc["Total faturado – Base dos Livres (R$)"] - doc[REC]

# summary by subgroup and modality (MR$, MWh, MW)
valores = [c for c in CALCULO if c in doc.columns] + [REC]
res = doc.groupby(["Subgrupo", "Modalidade"], dropna=False).agg(
    **{"Documentos": ("Documento", "nunique"), "D (MW)": ("D (MW)", "sum"),
       "TUSD_E (MWh)": ("TUSD_E (MWh)", "sum"), "TE_E (MWh)": ("TE_E (MWh)", "sum"),
       **{c.replace("(R$)", "(MR$)"): (c, "sum") for c in valores}}).reset_index()
for c in [c for c in res.columns if "(MR$)" in c]:
    res[c] = res[c] / MR
total = res.drop(columns=["Subgrupo", "Modalidade"]).sum()
res = pd.concat([res, pd.DataFrame([{"Subgrupo": "Total", "Modalidade": "", **total.to_dict()}])],
                ignore_index=True)

# %%
gerado = datetime.fromtimestamp(ARQ_PXQ.stat().st_mtime).strftime("%d/%m/%Y %H:%M")
sem_total = int(doc["Total faturado – Base dos Livres (R$)"].isna().sum())
leia = [
    ["P x Q dos livres, fatura a fatura", f"{UF}, referência {REF}"],
    ["Origem", f"livres_por_fatura_mr.parquet (02_Abertura_PxQ_livres.ipynb, Passo 11), gravado em {gerado}"],
    ["Origem do total faturado", f"Base dos Livres padronizada (LV_{UF}_{REF}.parquet), campo TOTAL_FAT, por Nº doc."],
    ["Abas", "Resumo (MR$, MWh, MW); Por documento (R$, uma linha por fatura); "
             "P x Q por fatura (R$, uma linha por fatura x posto, com os itens tarifários)"],
    ["Cálculo", "Valor tarifa homologada + descontos + isenção APE + não explicado + receita sem item tarifário = "
                "valor à tarifa de aplicação (em cada linha). Somado no documento = receita de fornecimento "
                "(diferença máxima < R$ 0,01). Por posto, receita e valor à tarifa de aplicação podem diferir."],
    ["Itens tarifários", "As colunas de item da aba P x Q por fatura são do valor à tarifa de aplicação"],
    ["Isenção autoprodutor – APE", "Parte pela tarifa (Angra) + crédito da Base de Subsídios"],
    ["Desconto fonte incentivada", "SUBSCARFI já na receita + crédito da Base de Subsídios"],
    ["TE das permissionárias", "Documento SAMP com a energia do arquivo da TE (coluna TE_E); a permissionária está "
                               "na coluna Agente"],
    ["Fora deste arquivo", "Linhas não tarifáveis (tributos, ICMS DEVEC, bandeira, UD/ER, Outros) e as faturas "
                           "DEVEC. A coluna Não tarifáveis e Outros da aba Por documento mostra a diferença."],
    ["Documentos sem total faturado na base", f"{sem_total} (SD: suprimento, fora da Base dos Livres)"],
    ["Unidades", "Demanda em MW; energia em MWh; valores em R$ no detalhe e em MR$ no resumo"],
    ["Colunas omitidas (zeradas em todas as linhas)", ", ".join(zeradas) or "nenhuma"],
]

DIR_SAIDA.mkdir(parents=True, exist_ok=True)
with pd.ExcelWriter(ARQ_SAIDA, engine="openpyxl") as xw:
    pd.DataFrame(leia, columns=["Item", "Descrição"]).to_excel(xw, sheet_name="Leia-me", index=False)
    res.to_excel(xw, sheet_name="Resumo", index=False)
    doc.to_excel(xw, sheet_name="Por documento", index=False)
    detalhe.to_excel(xw, sheet_name="P x Q por fatura", index=False)

# %%
# formatting: header, fonts, number formats, widths, filters
wb = load_workbook(ARQ_SAIDA)
cabecalho = PatternFill("solid", fgColor="1F3864")
congelar = {"Leia-me": "A2", "Resumo": "C2", "Por documento": "D2", "P x Q por fatura": "F2"}
for ws in wb.worksheets:
    for c in ws[1]:
        c.font = Font(name="Arial", bold=True, color="FFFFFF", size=10)
        c.fill = cabecalho
        c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[1].height = 42
    ws.freeze_panes = congelar[ws.title]
    for col in ws.iter_cols(min_row=1, max_row=ws.max_row):
        titulo = str(col[0].value)
        fmt = "#,##0.000" if ("MW" in titulo or "MR$" in titulo) else ("#,##0.00" if "(R$)" in titulo else None)
        for c in col[1:]:
            c.font = Font(name="Arial", size=10)
            if fmt and isinstance(c.value, (int, float)):
                c.number_format = fmt
    for i, col in enumerate(ws.columns, 1):
        if ws.title == "Leia-me":
            largura = 40 if i == 1 else 120
        else:
            largura = min(max(len(str(col[0].value or "")) * 0.9, 10), 45)
        ws.column_dimensions[get_column_letter(i)].width = largura
    if ws.title == "Leia-me":
        for linha in ws.iter_rows(min_row=2):
            linha[1].alignment = Alignment(wrap_text=True, vertical="top")
    else:
        ws.auto_filter.ref = ws.dimensions
wb.save(ARQ_SAIDA)

print(res.round(3).to_string(index=False))
print(f"gravado: {ARQ_SAIDA} ({len(doc):,} documentos, {len(detalhe):,} linhas)")
