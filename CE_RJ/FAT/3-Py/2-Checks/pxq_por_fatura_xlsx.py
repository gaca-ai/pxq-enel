# %% [markdown]
# # P x Q dos livres fatura a fatura em Excel
#
# Le a base cliente a cliente dos livres do mes (`livres_por_fatura.parquet`, `02_Abertura_PxQ_livres.ipynb`,
# Passo 11; layout em `3-Py/lib/base_por_fatura.py`) e grava um Excel com quatro abas: `Leia-me`, `Resumo`
# (MR$, MWh, MW), `Por documento` (R$, uma linha por fatura, do calculo pela tarifa ao total faturado, com o
# `TOTAL_FAT` da Base dos Livres ao lado) e `P x Q por fatura` (R$, as linhas da base, com os itens tarifarios).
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
sys.path.insert(0, str(FAT / "3-Py" / "lib"))
import base_por_fatura as bpf  # noqa: E402

UF, REF = (sys.argv[1].upper(), sys.argv[2]) if len(sys.argv) == 3 else ("RJ", "2026-10")
ARQ_PXQ = FAT / "1-Entrega" / "parquet" / f"{UF}_{REF}" / bpf.ARQUIVO["Livres"]
ARQ_LV = FAT / "src" / "LV" / "padronizado" / f"LV_{UF}_{REF}.parquet"
DIR_SAIDA = FAT / "2-Checks" / "pxq_por_fatura"
ARQ_SAIDA = DIR_SAIDA / f"pxq_livres_por_fatura_{UF}_{REF}.xlsx"
MR = 1e6
NOMES = {"D": "D (MW)", "TUSD_E": "TUSD_E (MWh)", "TE_E": "TE_E (MWh)", bpf.RECEITA: "Receita (R$)"}
REC = NOMES[bpf.RECEITA]

# %%
for arq in (ARQ_PXQ, ARQ_LV):
    if not arq.exists():
        raise FileNotFoundError(f"nao encontrado: {arq}")
f = pd.read_parquet(ARQ_PXQ)
f["D"] = f["D"] / 1000.0  # demand kW -> MW (energy is already in MWh)
f = f.rename(columns=NOMES)
tar = f["Tipo de linha"] == bpf.TARIFAVEL
dif = bpf.confere_linhas(f.rename(columns={v: k for k, v in NOMES.items()}))
if dif > 0.01:
    raise ValueError(f"calculo nao fecha na linha: {dif:,.2f} R$")

numericas = [c for c in f.columns if f[c].dtype.kind in "fi" and c != "Qtd. documentos"]
zeradas = [c for c in numericas if f[c].abs().sum() == 0]
detalhe = f.drop(columns=zeradas + ["Processo", "Base", "Subconjunto"])
detalhe["AnoMes"] = pd.to_datetime(detalhe["AnoMes"]).dt.strftime("%Y-%m")

# %%
# one line per document: calculation of the tariff rows, then the other kinds of line, up to the total faturado
lv = pd.read_parquet(ARQ_LV, columns=["Nº doc.", "TOTAL_FAT"])
tot_fat = lv.groupby(lv["Nº doc."].astype(str))["TOTAL_FAT"].sum()


def juntar(s):
    """Distinct non-empty texts of a document, joined."""
    return " | ".join(sorted({x for x in s.astype(str) if x.strip() and x not in ("nan", "<NA>")}))


chave = ["Source", "Documento", "Conta contrato"]
t = f[tar]
doc = t.groupby(chave, dropna=False).agg(
    **{"Agente": ("Agente", "first"), "Subgrupo": ("Subgrupo", "first"), "Modalidade": ("Modalidade", "first"),
       "Classe": ("Classe", "first"), "Detalhe": ("Detalhe", "first"), "Inferência": ("Inferência", juntar),
       "D (MW)": ("D (MW)", "sum"), "TUSD_E (MWh)": ("TUSD_E (MWh)", "sum"), "TE_E (MWh)": ("TE_E (MWh)", "sum"),
       **{c: (c, "sum") for c in bpf.CALCULO}, "Receita tarifável (R$)": (REC, "sum")})
outros = f[~tar].pivot_table(index=chave, columns="Tipo de linha", values=REC, aggfunc="sum", fill_value=0.0)
outros.columns = [f"{c} (R$)" for c in outros.columns]
doc = doc.join(outros, how="outer").reset_index()
doc = doc[[c for c in doc.columns if doc[c].dtype.kind not in "fi" or doc[c].abs().sum() != 0]]
valores = ["Receita tarifável (R$)"] + list(outros.columns)
doc[valores] = doc[[c for c in valores if c in doc]].fillna(0.0)
doc["Total faturado – P x Q (R$)"] = doc[[c for c in valores if c in doc]].sum(axis=1)
doc["Total faturado – Base dos Livres (R$)"] = doc["Documento"].astype(str).map(tot_fat)
doc["Diferença (R$)"] = doc["Total faturado – P x Q (R$)"] - doc["Total faturado – Base dos Livres (R$)"]

# summary by kind of line and, for the tariff rows, by subgroup and modality (MR$, MWh, MW)
calc = [c for c in bpf.CALCULO if c in doc.columns]
res = doc.groupby(["Subgrupo", "Modalidade"], dropna=False).agg(
    **{"Documentos": ("Documento", "nunique"), "D (MW)": ("D (MW)", "sum"),
       "TUSD_E (MWh)": ("TUSD_E (MWh)", "sum"), "TE_E (MWh)": ("TE_E (MWh)", "sum"),
       **{c.replace("(R$)", "(MR$)"): (c, "sum") for c in calc + valores + ["Total faturado – P x Q (R$)"]
          if c in doc}}).reset_index()
for c in [c for c in res.columns if "(MR$)" in c]:
    res[c] = res[c] / MR
total = res.drop(columns=["Subgrupo", "Modalidade"]).sum()
res["Subgrupo"] = res["Subgrupo"].astype(object).fillna("(sem linha tarifável)")
res = pd.concat([res, pd.DataFrame([{"Subgrupo": "Total", "Modalidade": "", **total.to_dict()}])],
                ignore_index=True)

# %%
gerado = datetime.fromtimestamp(ARQ_PXQ.stat().st_mtime).strftime("%d/%m/%Y %H:%M")
sem_total = int(doc["Total faturado – Base dos Livres (R$)"].isna().sum())
dif_doc = doc["Diferença (R$)"].abs().max()
leia = [
    ["P x Q dos livres, fatura a fatura", f"{UF}, referência {REF}"],
    ["Origem", f"{ARQ_PXQ.name} (base cliente a cliente, 02_Abertura_PxQ_livres.ipynb, Passo 11), gravado em {gerado}"],
    ["Origem do total faturado", f"Base dos Livres padronizada (LV_{UF}_{REF}.parquet), campo TOTAL_FAT, por Nº doc."],
    ["Abas", "Resumo (MR$, MWh, MW); Por documento (R$, uma linha por fatura); "
             "P x Q por fatura (R$, as linhas da base: fatura x posto x tipo de linha)"],
    ["Tipo de linha", "Tarifável: valorizada pela tarifa, com o cálculo e os itens. Demais (ICMS, PIS, COFINS, ICMS "
                      "DEVEC, Bandeira, UD/ER, Outros, Sem tarifa): só a receita"],
    ["Cálculo (linhas tarifáveis)", "Valor tarifa homologada + descontos + isenção APE + não explicado + receita sem "
                                    "item tarifário = valor à tarifa de aplicação + receita sem item tarifário. "
                                    "Somado no documento = receita tarifável. Por posto, receita e valor à tarifa "
                                    "de aplicação podem diferir."],
    ["Itens tarifários", "As colunas de item da aba P x Q por fatura são do valor à tarifa de aplicação"],
    ["Isenção autoprodutor – APE", "Parte pela tarifa (Angra) + crédito da Base de Subsídios"],
    ["Desconto fonte incentivada", "SUBSCARFI já na receita + crédito da Base de Subsídios"],
    ["TE das permissionárias", "Documento SAMP com a energia do arquivo da TE (coluna TE_E); a permissionária está "
                               "na coluna Agente"],
    ["Conferência", f"Total faturado do P x Q x TOTAL_FAT da base, por documento: maior diferença "
                    f"{dif_doc:,.2f} R$. Documentos sem TOTAL_FAT: {sem_total} (SD, suprimento fora da Base dos "
                    f"Livres)"],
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
congelar = {"Leia-me": "A2", "Resumo": "C2", "Por documento": "D2", "P x Q por fatura": "H2"}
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
print(f"gravado: {ARQ_SAIDA} ({len(doc):,} documentos, {len(detalhe):,} linhas; maior diferenca do total "
      f"faturado por documento {dif_doc:,.2f} R$)")
