# %% [markdown]
# # Perguntas ao Faturamento - cativos (RJ, out/2026)
#
# Lists, one sheet per question, the documents behind each part of the unexplained revenue of the captive
# P x Q, for the billing team to answer. Source: the document-level reference of
# `3-Py/2-Checks/pxq_cativo_documento.py` (`base_documento_<UF>_<ref>.parquet`) plus the SCEE fields of the
# GD documents of the document-level base (`src/CAT/parquet/<UF>_cativo_<ref>_documento.parquet`, subset "1_gd",
# built by `3-Py/1-Entrega/03_prepara_base_cativo.py`).

# %%
import os
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(os.environ.get("PXQ_ROOT", r"C:\python_projects\claude\p_x_q"))
UF, REF = "RJ", "2026-10"
FAT = ROOT / "CE_RJ" / "FAT"
ARQ_BASE = FAT / "2-Checks" / "pxq_cativo_documento" / f"base_documento_{UF}_{REF}.parquet"
ARQ_DOC = FAT / "src" / "CAT" / "parquet" / f"{UF}_cativo_{REF}_documento.parquet"
SAIDA = FAT / "2-Checks" / "lista_excecoes" / f"perguntas_cativo_{UF}_{REF}.xlsx"
MR = 1e6

# %% Read
b = pd.read_parquet(ARQ_BASE)
# column names changed on 30/11/2026 (UD_ER = demand overrun, OUTROS = total_fat minus every column);
# older reference files carry ULTRAPASSAGEM and UD_ER (= the difference)
if "OUTROS" not in b.columns:
    b = b.rename(columns={"UD_ER": "OUTROS", "ULTRAPASSAGEM": "UD_ER"})
b["TARIFA_IMPLICITA"] = np.where(b["ENERGIA_MWH"] != 0, b["RECEITA_TARIFAVEL"] / b["ENERGIA_MWH"], np.nan)

SCEE = ["energia_scee_p", "energia_scee_fp", "energia_scee_int", "energia_scee_res", "energia_scee_nsa"]
INJ = ["enelativainjponta", "enelativainjforaponta", "enelativainjintermediario", "enelativainjreservado",
       "enelativainjnaoseaplica"]
gd = pd.read_parquet(ARQ_DOC, columns=["opbel"] + SCEE + INJ + ["creditosutilizados"],
                     filters=[("subconjunto", "==", "1_gd")])
gd["opbel"] = pd.to_numeric(gd["opbel"]).astype("int64")
for c in SCEE + INJ + ["creditosutilizados"]:
    gd[c] = pd.to_numeric(gd[c], errors="coerce").fillna(0.0)
gd["ENERGIA_COMPENSADA_KWH"] = gd[SCEE].sum(axis=1)
gd["ENERGIA_INJETADA_KWH"] = gd[INJ].sum(axis=1)
gd = gd[["opbel", "ENERGIA_COMPENSADA_KWH", "ENERGIA_INJETADA_KWH", "creditosutilizados"]]

# %% Columns of the sheets (source column -> header)
BASE = {"opbel": "Documento (opbel)", "data": "Data", "tipo_arquivo": "Tipo de arquivo",
        "classe_consumo": "Classe (código SAMP)", "modal_tarifaria": "Modalidade (código SAMP)",
        "subgrupo_tarifa": "Subgrupo (código SAMP)", "SUBGRUPO": "Subgrupo tarifário", "CLASSE": "Classe",
        "SUBCLASSE": "Subclasse"}
VALORES = {"ENERGIA_MWH": "Energia na base (MWh)", "DEMANDA_MW": "Demanda (MW)",
           "RECEITA_TARIFAVEL": "Receita de energia e demanda (R$)", "PXQ": "Valor pela tarifa (P × Q, R$)",
           "DIFERENCA": "Diferença: receita − P × Q (R$)", "TARIFA_IMPLICITA": "Tarifa implícita (R$/MWh)",
           "total_fat": "Total faturado (R$)", "OUTROS": "Outros não tarifáveis (R$)", "MOTIVO": "Motivo"}
GD = {"ENERGIA_COMPENSADA_KWH": "Energia compensada (kWh)", "ENERGIA_INJETADA_KWH": "Energia injetada (kWh)",
      "creditosutilizados": "Créditos utilizados (kWh)", "CONSUMO_MIN_INFERIDO_MWH": "Consumo mínimo inferido (MWh)"}
RESPOSTA = "Observação do Faturamento"


def aba(mask, extra=None, com_gd=False):
    d = b[mask].copy()
    cols = dict(BASE) | (extra or {}) | VALORES
    if com_gd:
        d = d.merge(gd, on="opbel", how="left")
        cols |= GD
    d = d[list(cols)].rename(columns=cols)
    d[RESPOSTA] = ""
    return d.sort_values(VALORES["DIFERENCA"], key=lambda s: s.abs(), ascending=False)


p1 = aba(b["MOTIVO"].eq("GD: RECEITA SEM ENERGIA"), com_gd=True)
p2 = aba(b["MOTIVO"].eq("GD: TARIFA FORA DA FAIXA (COMPENSACAO NAO MODELADA)"), com_gd=True)
p3 = aba(b["SUBCONJUNTO"].eq("4_baixa_renda") & b["MOTIVO"].eq("TARIFA APLICADA FORA DA FAIXA DA CHAVE"),
         extra={"REGIME_TS": "Regra mais próxima testada"})
p4 = aba(b["MOTIVO"].eq("VIGENCIA NAO IDENTIFICADA (DEFAULT)"),
         extra={"VIGENCIA": "Vigência usada (default: mês anterior)"})
p6 = aba(b["total_fat"].eq(0) & b["RECEITA_TARIFAVEL"].abs().ge(1.0),
         extra={"SUBCONJUNTO": "Subconjunto"})

# question 5: the difference covers almost every document; summary of the fixed values per invoice
o = b[b["OUTROS"].abs() > 0.01]
p5 = (o.assign(V=o["OUTROS"].round(2)).groupby("V")
      .agg(Documentos=("opbel", "size"), Valor_MR=("OUTROS", lambda s: s.sum() / MR))
      .sort_values("Documentos", ascending=False).head(200).reset_index()
      .rename(columns={"V": "Valor por documento (R$)", "Valor_MR": "Total (MR$)"}))
p5[RESPOSTA] = ""
p5_sub = (b.groupby("SUBCONJUNTO").agg(Documentos=("opbel", "size"),
                                       Com_outros=("OUTROS", lambda s: int((s.abs() > 0.01).sum())),
                                       Outros_MR=("OUTROS", lambda s: s.sum() / MR),
                                       Total_faturado_MR=("total_fat", lambda s: s.sum() / MR))
          .reset_index().rename(columns={"SUBCONJUNTO": "Subconjunto", "Com_outros": "Documentos com Outros",
                                         "Outros_MR": "Outros (MR$)", "Total_faturado_MR": "Total faturado (MR$)"}))

# %% Read-me
dif = VALORES["DIFERENCA"]
abas = [("P1_GD_receita_sem_energia", p1,
         "GD: receita equivale a mais energia do que a informada, e não a exatamente 30, 50 ou 100 kWh "
         "(consumo mínimo). Que energia está sendo faturada? É possível trazer a energia efetivamente faturada?"),
        ("P2_GD_compensacao", p2,
         "GD: receita abaixo da tarifa homologada, não enquadrada em GD I, GD II nem GD III. Qual campo traz a "
         "energia injetada compensada no ciclo?"),
        ("P3_Baixa_renda", p3,
         "Baixa renda de consumo alto com receita abaixo das três regras: (1) faixa gratuita até 80 kWh e Tarifa "
         "Social acima de 80 kWh; (2) Tarifa Baixa Renda em todo o consumo; (3) Desconto Social. Como foram "
         "faturados? Acumulam benefícios, como Tarifa Social e GD?"),
        ("P4_Refat_sem_vigencia", p4,
         "Refaturamento cuja tarifa não corresponde a nenhuma vigência de 2022 a 2026. É possível trazer a data "
         "ou o mês de referência da fatura original?"),
        ("P5_Outros_valores", p5,
         "Outros não tarifáveis: os 200 valores por documento mais frequentes. O que compõe a diferença entre o "
         "total faturado e as colunas (Energia Reativa, CIP, parcelamentos, juros, multas, serviços)?"),
        ("P6_Total_fat_zero", p6,
         "Total faturado zero com receita de energia. O que zera o total desses documentos?")]
leia = pd.DataFrame([{"Aba": n, "Pergunta": t, "Linhas": len(d),
                      "Diferença líquida (MR$)": d[dif].sum() / MR if dif in d else np.nan,
                      "Diferença absoluta (MR$)": d[dif].abs().sum() / MR if dif in d else np.nan,
                      "Receita (MR$)": d[VALORES["RECEITA_TARIFAVEL"]].sum() / MR if VALORES["RECEITA_TARIFAVEL"] in d
                      else np.nan}
                     for n, d, t in abas])
leia.loc[leia["Aba"] == "P5_Outros_valores", "Receita (MR$)"] = b["OUTROS"].sum() / MR

# %% Write
AZUL, CINZA = PatternFill("solid", fgColor="1F4E79"), PatternFill("solid", fgColor="D9D9D9")


def formata(ws, lin_cab=1):
    for cel in ws[lin_cab]:
        cel.font = Font(bold=True, size=9, color="FFFFFF")
        cel.fill = AZUL
        cel.alignment = Alignment(horizontal="center", wrap_text=True, vertical="center")
    ws.row_dimensions[lin_cab].height = 42
    for col in range(1, ws.max_column + 1):
        cab = str(ws.cell(row=lin_cab, column=col).value)
        ws.column_dimensions[get_column_letter(col)].width = 20
        fmt = ("#,##0.00" if any(x in cab for x in ("R$", "MR$", "kWh", "MWh", "MW")) else
               "0" if "opbel" in cab else "dd/mm/yyyy" if cab == "Data" else None)
        for lin in range(lin_cab + 1, ws.max_row + 1):
            cel = ws.cell(row=lin, column=col)
            if fmt:
                cel.number_format = fmt
            if cab == RESPOSTA:
                cel.fill = CINZA
    ws.auto_filter.ref = f"A{lin_cab}:{get_column_letter(ws.max_column)}{ws.max_row}"
    ws.freeze_panes = ws.cell(row=lin_cab + 1, column=2)


SAIDA.parent.mkdir(parents=True, exist_ok=True)
with pd.ExcelWriter(SAIDA, engine="openpyxl") as xw:
    leia.to_excel(xw, sheet_name="Leia-me", index=False)
    for nome, d, _ in abas:
        d.to_excel(xw, sheet_name=nome, index=False)
    p5_sub.to_excel(xw, sheet_name="P5_Outros_valores", index=False, startcol=len(p5.columns) + 1)
    for ws in xw.book.worksheets:
        formata(ws)
    xw.book["Leia-me"].column_dimensions["B"].width = 90
    for row in xw.book["Leia-me"].iter_rows(min_row=2):
        row[1].alignment = Alignment(wrap_text=True, vertical="top")

print(leia.round(2).to_string(index=False))
print(f"gravado: {SAIDA}")
