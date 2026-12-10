# %% [markdown]
# # P x Q por fatura (livres + cativos) e conciliacao com o P x Q consolidado
#
# Junta as aberturas por fatura dos livres (`02_Abertura_PxQ_livres.ipynb`, Passo 11: `livres_por_fatura_mr.parquet`) e dos
# cativos (`04_pxq_cativo.py`, Passo 11: `cativos_por_fatura_mr.parquet`) em um relatorio por mes e distribuidora,
# com as colunas do `regulacao_mr` (formato do Mercado Receita)
# e o total da 2a passada de cada fatura. Nos cativos, o demais BT entra em linhas agrupadas (sem numero de
# documento, com a quantidade de documentos).
#
# Diferenca para o P x Q consolidado (PxQ_regulacao): la a 2a passada fecha cada grupo na receita do grupo; aqui
# fecha cada fatura na propria receita (decisao de 07/12/2026). Receita e quantidades sao as mesmas; o que muda
# e a distribuicao entre os itens (BE, CVA e FIN) e o residuo de faturas sem valor pela tarifa. A conciliacao
# mostra essa diferenca coluna a coluna e por linha do MR.
#
# Uso: `python 06_relatorio_por_fatura.py <UF> <AAAA-MM> [--formato parquet|csv] [--output 1|5]` (padrao: parquet, 1).
#
# `--output 1` grava uma base so; `--output 5` grava uma base por grupo de clientes (coluna `Base`): 1 livres,
# 2 AT cativo, 3 GD, 4 baixa renda, 5 demais cativos (refaturamento, consumo proprio, sem grandeza tarifavel e
# demais BT agrupado). Os cativos seguem o subconjunto da base (`03_prepara_base_cativo.py`): a GD do grupo A fica na
# GD e o refaturamento da baixa renda, nos demais cativos.
#
# | Saida | Conteudo |
# |---|---|
# | `1-Entrega/pxq_por_fatura/pxq_por_fatura_<UF>_<ref>.parquet` (ou `.csv`; com `--output 5`, `_<n>_<base>` no nome) | Uma linha por fatura x dimensoes do MR, valores em R$ |
# | `1-Entrega/pxq_por_fatura/conciliacao_por_fatura_<UF>_<ref>.xlsx` | Resumo (MR$) e diferenca por linha do MR (R$) entre o P x Q consolidado e a soma das faturas |

# %%
import argparse
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ap = argparse.ArgumentParser(description="P x Q fatura a fatura e conciliacao com o P x Q consolidado")
ap.add_argument("uf", choices=["CE", "RJ"])
ap.add_argument("ref", help="mes de referencia, AAAA-MM")
ap.add_argument("--formato", choices=["parquet", "csv"], default="parquet",
                help="formato do relatorio por fatura (padrao: parquet)")
ap.add_argument("--output", choices=["1", "5"], default="1",
                help="1 = uma base; 5 = uma base por grupo (livres, AT cativo, GD, baixa renda, demais cativos)")
args = ap.parse_args()
UF, REF, FORMATO, N_BASES = args.uf, args.ref, args.formato, int(args.output)

ROOT = Path(os.environ.get("PXQ_ROOT", r"C:\python_projects\claude\p_x_q"))
FAT = ROOT / "CE_RJ" / "FAT"
DIR_PARQUET = FAT / "1-Entrega" / "parquet" / f"{UF}_{REF}"
DIR_SAIDA = FAT / "1-Entrega" / "pxq_por_fatura"
ARQ_CONCILIACAO = DIR_SAIDA / f"conciliacao_por_fatura_{UF}_{REF}.xlsx"
# customer groups of the report: captive subset of the base -> group (anything else: other captives)
BASES = {1: ("Livres", "livres"), 2: ("AT cativo", "at_cativo"), 3: ("GD", "gd"), 4: ("Baixa renda", "baixa_renda"),
         5: ("Demais cativos", "demais_cativos")}
BASE_DO_SUBCONJUNTO = {"3_at": 2, "1_gd": 3, "4_baixa_renda": 4}


def arquivo_saida(base):
    """Output file of a group (or of the single base)."""
    sufixo = "" if N_BASES == 1 else f"_{base}_{BASES[base][1]}"
    return DIR_SAIDA / f"pxq_por_fatura_{UF}_{REF}{sufixo}.{FORMATO}"
LINHAS_POR_LOTE = 200_000
MR = 1e6

ID_DOC = ["Base", "Processo", "Source", "Distribuidora", "Documento", "Conta contrato", "Origem", "Qtd. documentos",
          "Subconjunto"]
DIM = ["TipoMercado", "Modalidade", "Subgrupo", "Classe", "Subclasse", "Detalhe", "Agente", "Posto", "OPÇÃO",
       "AnoMes", "Inferência"]
QTD = ["D", "TUSD_E", "TE_E"]
TOTAIS = ["RECEITA DE FORNECIMENTO", "Total com Tar de aplicação"]
# reconciliation by MR line without the inference: in the livres the consolidated output joins the inferences of
# the group lines, while the invoice report keeps the inference of each document
DIM_CONC = [d for d in DIM if d != "Inferência"]
CONTROLE = ["Valor calculado (bloco 1)", "Ajuste Tarifa Social (R$)", "Ajuste irrigação e aquicultura (R$)",
            "Ajuste regime APE (R$)", "Ajuste 1ª passada (R$)", "2ª passada (R$)", "Resíduo sem item tarifário (R$)"]

# %%
# inputs: per-document opening and consolidated regulacao_mr of each process
# file prefixes: per-invoice opening and the other outputs of each process
PROCESSOS = {"Livres": "livres", "Cativos": "cativos"}
PREFIXO = {"Livres": "livres", "Cativos": "cativo"}
faltando = [p for proc in PROCESSOS for p in (DIR_PARQUET / f"{PROCESSOS[proc]}_por_fatura_mr.parquet",
                                              DIR_PARQUET / f"{PREFIXO[proc]}_regulacao_mr.parquet") if not p.exists()]
if faltando:
    raise FileNotFoundError("rodar antes livres e cativos do mes (saidas por documento): "
                            + ", ".join(p.name for p in faltando))
reg = {proc: pd.read_parquet(DIR_PARQUET / f"{PREFIXO[proc]}_regulacao_mr.parquet") for proc in PROCESSOS}
# MR columns: union of both processes, in the order of the consolidated output
COLS_MR = list(dict.fromkeys(c for r in reg.values() for c in r.columns
                             if c not in ["Source", "Distribuidora"] + DIM + QTD + TOTAIS))
COLUNAS = ID_DOC + DIM + QTD + TOTAIS + COLS_MR + CONTROLE
NUMERICAS = QTD + TOTAIS + COLS_MR + CONTROLE
TEXTO = [c for c in ID_DOC + DIM if c not in ("Qtd. documentos", "AnoMes")]


def padroniza(df, processo):
    """Same columns, order and types in both processes (a column a process lacks enters as zero or empty)."""
    df = df.copy()
    df["Processo"] = processo
    sub = df["Subconjunto"].astype(str) if "Subconjunto" in df else pd.Series("", index=df.index)
    base = 1 if processo == "Livres" else sub.map(BASE_DO_SUBCONJUNTO).fillna(5).astype(int)
    df["Base"] = pd.Series(base, index=df.index).map(lambda b: f"{b} {BASES[b][0]}")
    for c in COLUNAS:
        if c not in df:
            df[c] = 0.0 if c in NUMERICAS else None
    for c in TEXTO:
        df[c] = df[c].astype("string")
    df["Qtd. documentos"] = df["Qtd. documentos"].astype("int64")
    df["AnoMes"] = pd.to_datetime(df["AnoMes"]).astype("datetime64[ms]")
    df[NUMERICAS] = df[NUMERICAS].astype("float64")
    return df[COLUNAS]


def lotes(processo):
    """Batches of the per-document opening of a process (a document is never split between batches)."""
    arq = pq.ParquetFile(DIR_PARQUET / f"{PROCESSOS[processo]}_por_fatura_mr.parquet")
    for i in range(arq.num_row_groups):
        yield padroniza(arq.read_row_group(i).to_pandas(), processo)


# %%
# report, written batch by batch; totals by MR line and by document kept for the reconciliation
DIR_SAIDA.mkdir(parents=True, exist_ok=True)
escritores, esquema, linhas = {}, None, {}
por_linha_mr, por_doc = [], []
saidas = {arquivo_saida(b) for b in (BASES if N_BASES == 5 else [1])}
for arq in saidas:
    if arq.exists():
        arq.unlink()
for processo in PROCESSOS:
    for n_lote, x in enumerate(lotes(processo)):
        numero = x["Base"].str[0].astype(int) if N_BASES == 5 else pd.Series(1, index=x.index)
        for b, parte in x.groupby(numero):
            arq = arquivo_saida(b)
            if FORMATO == "parquet":
                tab = pa.Table.from_pandas(parte, schema=esquema, preserve_index=False)
                esquema = esquema or tab.schema
                if arq not in escritores:
                    escritores[arq] = pq.ParquetWriter(arq, esquema)
                escritores[arq].write_table(tab)
            else:
                novo = arq not in linhas
                parte.to_csv(arq, sep=";", decimal=",", index=False, mode="a", header=novo,
                             encoding="utf-8-sig" if novo else "utf-8", date_format="%Y-%m-%d")
            linhas[arq] = linhas.get(arq, 0) + len(parte)
        por_linha_mr.append(x.groupby(["Processo", "Source"] + DIM_CONC, dropna=False, sort=False)[NUMERICAS].sum())
        chave_doc = x["Documento"].fillna(pd.Series(f"AGRUPADO {n_lote}-" + x.index.astype(str), index=x.index))
        por_doc.append(x.groupby(["Processo", chave_doc])[["2ª passada (R$)", "RECEITA DE FORNECIMENTO"]].sum())
for w in escritores.values():
    w.close()
for arq, n in sorted(linhas.items()):
    print(f"gravado: {arq} ({n:,} linhas)")

# %%
# reconciliation: consolidated P x Q (group factor) x sum of the invoices (own factor)
fat = pd.concat(por_linha_mr).groupby(level=list(range(2 + len(DIM_CONC))), dropna=False).sum()
con = pd.concat([r.assign(Processo=p) for p, r in reg.items()])
con["AnoMes"] = pd.to_datetime(con["AnoMes"]).astype("datetime64[ms]")
for c in ["Source"] + [d for d in DIM if d != "AnoMes"]:
    con[c] = con[c].astype("string")
con = con.groupby(["Processo", "Source"] + DIM_CONC, dropna=False, sort=False)[QTD + TOTAIS + COLS_MR].sum()
idx = con.index.union(fat.index)
cols = QTD + TOTAIS + COLS_MR
dif = fat.reindex(idx)[cols].fillna(0.0) - con.reindex(idx)[cols].fillna(0.0)
dif = dif.loc[:, (dif.abs() > 0.005).any()]
dif = dif[(dif.abs() > 0.005).any(axis=1)]

docs = pd.concat(por_doc).groupby(level=[0, 1]).sum()
ctrl = {p: pd.read_parquet(DIR_PARQUET / f"{PREFIXO[p]}_controle.parquet").iloc[0] for p in PROCESSOS}
resumo = []
for p in PROCESSOS:
    c_tot = con.loc[p].sum()
    f_tot = fat.loc[p].sum()
    d_p = docs.loc[p]
    linhas_res = [
        ("Receita tarifável (MR$)", c_tot["RECEITA DE FORNECIMENTO"] / MR, f_tot["RECEITA DE FORNECIMENTO"] / MR),
        ("Energia com TUSD (MWh)", c_tot["TUSD_E"], f_tot["TUSD_E"]),
        ("Energia com TE (MWh)", c_tot["TE_E"], f_tot["TE_E"]),
        ("Demanda (MW)", c_tot["D"] / 1000.0, f_tot["D"] / 1000.0),
        ("Bloco 2: total dos itens do MR (MR$)", c_tot[COLS_MR].sum() / MR, f_tot[COLS_MR].sum() / MR),
        ("Resíduo sem item tarifário (MR$)", ctrl[p]["RESIDUO_NAO_AJUSTAVEL_BRL"] / MR,
         f_tot["Resíduo sem item tarifário (R$)"] / MR),
        ("1ª passada: desconto de fonte incentivada (MR$)", ctrl[p]["AJUSTE_1A_PASSADA_BRL"] / MR,
         f_tot["Ajuste 1ª passada (R$)"] / MR),
        ("2ª passada líquida (MR$)", ctrl[p]["AJUSTE_2A_PASSADA_BRL"] / MR, f_tot["2ª passada (R$)"] / MR),
        ("2ª passada bruta, soma dos módulos por fatura (MR$)", np.nan, d_p["2ª passada (R$)"].abs().sum() / MR),
        ("Itens do MR: soma dos módulos das diferenças por linha do MR (MR$)", np.nan,
         dif[dif.index.get_level_values(0) == p].reindex(columns=COLS_MR).fillna(0.0).abs().to_numpy().sum() / MR),
    ]
    for item, v_con, v_fat in linhas_res:
        resumo.append({"Processo": p, "Item": item, "P×Q consolidado": v_con, "Fatura a fatura": v_fat,
                       "Diferença": (v_fat - v_con) if pd.notna(v_con) else np.nan})
resumo = pd.DataFrame(resumo)
with pd.ExcelWriter(ARQ_CONCILIACAO) as xw:
    resumo.to_excel(xw, sheet_name="Resumo", index=False)
    dif.reset_index().to_excel(xw, sheet_name="Diferença por linha do MR", index=False)
with pd.option_context("display.width", 200, "display.max_colwidth", 70):
    print(resumo.round(4).to_string(index=False))
print(f"gravado: {ARQ_CONCILIACAO} ({len(dif)} linhas do MR com diferença)")

# the invoice report must keep revenue and quantities of the consolidated P x Q
d_base = dif.reindex(columns=QTD + ["RECEITA DE FORNECIMENTO"]).fillna(0.0).abs().to_numpy().max(initial=0.0)
if d_base > 0.01:
    raise ValueError(f"receita ou quantidades da fatura a fatura diferem do P x Q consolidado ({d_base:,.4f})")
