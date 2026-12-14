# %% [markdown]
# # P x Q dos cativos (CE e RJ) - base SAMP de documentos
#
# Valoriza a base dos cativos preparada pelo `03_prepara_base_cativo.py` (rodar antes, uma vez por mes):
# - `src/CAT/parquet/<UF>_cativo_<ref>_documento.parquet`: GD, refaturamento, AT, baixa renda, consumo proprio e
#   sem grandeza tarifavel, uma linha por documento;
# - `src/CAT/parquet/<UF>_cativo_<ref>_demais_bt_agrupado.parquet`: demais BT, somado por tipo de arquivo, classe,
#   modalidade, subgrupo e data do documento;
# - `src/CAT/parquet/<UF>_cativo_<ref>_cnr.parquet`: documentos de CNR (consumo nao registrado, TOI), fora da
#   valorizacao pela tarifa, do ajuste da Tarifa Social e da 2a passada: a receita vai para a linha "CNR"
#   (tipo de faturamento CNR) junto com os lancamentos nao tarifaveis, com a energia faturada do documento
#   (decisao de 10/12/2026): a energia entra na linha CNR e na conferencia do Informe de Gestao, sem
#   valorizacao pela tarifa do mes.
#
# A logica e a do script de desenvolvimento `2-Checks/pxq_cativo_documento.py` (cenario agrupado), sem
# alteracao de regra (decisao de 01/12/2026): bloco 1 (quantidade x tarifa homologada), faixas sociais e
# ajuste da Tarifa Social, consumo minimo do GD, vigencia do refaturamento identificada pela tarifa e 2a
# passada proporcional por grupo.
#
# Saidas em parquet, no mesmo layout das tabelas dos livres (`02_Abertura_PxQ_livres.ipynb`), com Source = "SAMP CAT",
# para a consolidacao empilhar livres + cativos tabela a tabela
# (`1-Entrega/parquet/<UF>_<ref>/cativo_<tabela>.parquet`):
#
# | Tabela | Conteudo |
# |---|---|
# | `componentes` | Uma linha por grupo; "[1] <item>" bloco 1 na TA, "[2] <item>" bloco 2 na TA, ajustes e totais por camada |
# | `componentes_be` | Mesmas linhas, na base economica (BE), com os totais por camada dos dois blocos |
# | `familias` | Itens agrupados nas sete familias, por camada, nos blocos 1 e 2 |
# | `nao_tarifaveis` | Receita sem tarifa homologada (UD/ER, bandeira, ICMS, PIS, COFINS) e linhas sem tarifa, agrupadas; a linha CNR (tipo de faturamento CNR) fica aqui, com a energia (kWh) das linhas que a tem (CNR e sem tarifa) |
# | `regulacao` | Bloco 2 em BE, CVA e FIN, item a item (layout PxQ_regulacao) |
# | `regulacao_mr` | Bloco 2 no formato do Mercado Receita: TipoMercado (Regular, Refaturamento, GD I/II/III/GD0, SCEE), chave, inferencia e colunas do MR |
# | `conferencia_informe` | Energia e receita por classe x Informe de Gestao do mes (`3-Py/lib/informe_gestao.py`) |
# | `controle` | Uma linha: totais da execucao e resultado das conferencias (a consolidacao so roda com livres e cativos OK) |
#
# Lista de excecoes em Excel, para o faturamento: so os documentos (e grupos dos demais BT) que geram 2a
# passada (P x Q fora de 3% / R$ 1 da receita, ou chave sem tarifa), com o motivo
# (`2-Checks/lista_excecoes/excecoes_cativo_<UF>_<ref>.xlsx`, aba "Docs não explicado"). As inferencias que explicam
# a receita nao geram 2a passada: ficam abertas no P x Q (coluna "Inferência"); o Resumo traz todas, separadas em
# "A confirmar" (a base diverge: Tarifa Social faturada como Desconto Social, GD em classe diferente da base) e
# "Regra de faturamento"; a aba "Inferências" traz so as a confirmar, AT documento a documento e BT agrupado (os
# documentos do BT ficam em `inferencias_cativo_<UF>_<ref>.parquet`) (decisoes de 01/12/2026).
#
# GD I, II e III (decisao de 01/12/2026): no faturamento BT convencional de GD, a classe e inferida pela
# receita (regras do SCEE, Lei 14.300/2022) e o P x Q valoriza o que cada classe paga sobre a energia
# compensada (GD II: percentual do Fio B do ano; GD III: Fio B, 40% do Fio A, TFSEE e P&D). Sem regra que
# explique a receita, ou fora desse escopo (refaturamento, AT, outras modalidades, faixas sociais), GD0.
#
# Valores em R$ nas tabelas (como nos livres); MR$ nos resumos impressos. Energia em kWh nas tabelas do layout
# (como nos livres) e MWh nos resumos; demanda em kW. Converter em notebook, se necessario:
# `jupytext --to ipynb 04_pxq_cativo.py`.

# %% [markdown]
# ## Passo 0 - Parametros

# %%
import datetime as dt
import gc
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(os.environ.get("PXQ_ROOT", r"C:\python_projects\claude\p_x_q"))
UF = os.environ.get("PXQ_UF", "CE")               # CE or RJ
REF = os.environ.get("PXQ_REF", "2026-10")        # accounting month (AAAA-MM)

FAT = ROOT / "CE_RJ" / "FAT"
ARQ_DOC = FAT / "src" / "CAT" / "parquet" / f"{UF}_cativo_{REF}_documento.parquet"
ARQ_AGR = FAT / "src" / "CAT" / "parquet" / f"{UF}_cativo_{REF}_demais_bt_agrupado.parquet"
ARQ_CNR = FAT / "src" / "CAT" / "parquet" / f"{UF}_cativo_{REF}_cnr.parquet"
ARQ_TARIFA_LONG = ROOT / "common" / "tbl" / "tarifas" / "tarifa_long.csv"
ARQ_DE_PARA_SAMP = FAT / "src" / "de-para_samp" / "de_para_samp.xlsx"   # code descriptions for the lists
# PxQ item -> Mercado Receita columns (copied from SP, SP/BW/3-Py/2-Checks/gera_de_para_regulacao_MR.py)
ARQ_DE_PARA_MR = FAT / "tbl" / "de_para_pxq_mr.csv"
DIR_SAIDA = FAT / "1-Entrega" / "parquet" / f"{UF}_{REF}"
ARQ_EXCECOES = FAT / "2-Checks" / "lista_excecoes" / f"excecoes_cativo_{UF}_{REF}.xlsx"
# BT documents with an inference to confirm (the sheet "Inferências" shows the BT grouped)
ARQ_INFERENCIAS = FAT / "2-Checks" / "lista_excecoes" / f"inferencias_cativo_{UF}_{REF}.parquet"
# Management report of the month (energy and revenue check); shared reader with the free-customer notebook
DIR_INFORME = FAT / "2-Checks" / "Informe_Gestao"
sys.path.insert(0, str(FAT / "3-Py" / "lib"))
import informe_gestao  # noqa: E402
import inferencias as catalogo_inferencias  # noqa: E402
import de_para_samp  # noqa: E402
SOURCE = "SAMP CAT"

CHUNK_VALORIZA = 100_000                          # documents valued per block (memory)

# SAMP file types (de-para SAMP, sheet "ARQUIVO DE PARA")
TIPOS_REFAT = {"02", "04", "09", "11", "13"}
TIPOS_GD = {"03", "04", "08", "09", "10", "11", "12", "13"}
TIPO_ARQUIVO_TXT = {"01": "Cativo Faturamento", "02": "Cativo Refaturamento", "03": "GD Faturamento",
                    "04": "GD Refaturamento", "08": "GD I Faturamento", "09": "GD I Refaturamento",
                    "10": "GD II Faturamento", "11": "GD II Refaturamento", "12": "GD III Faturamento",
                    "13": "GD III Refaturamento"}

# re-billing tariff period (sessions.md, 28/11/2026): identified by the implied tariff, nearest
# vintage within the tolerance; otherwise default = equivalent date of the previous month + exception
TOL_VIGENCIA = 0.03
MESES_DEFAULT_REFAT = 1
# billing documents: P x Q vs tariff revenue beyond this goes to the exception list
TOL_TARIFA = 0.03
# minimum billing (custo de disponibilidade) of GD documents, kWh: mono, bi and three-phase
MINIMOS_KWH = (30, 50, 100)
TOL_MINIMO = 0.02                                 # implied energy within 2% of a minimum
# social benefits: free band of the Tarifa Social and discounted band of the Desconto Social, kWh
FAIXA_TS_KWH = 80
FAIXA_DS_KWH = 120
VALOR_MINIMO_BRL = 1.0                            # below this the revenue cannot identify a vintage
# GD class inferred by revenue (SCEE rules, Lei 14.300/2022), BT conventional billing documents only
TIPOS_GD_CLASSIFICA = {"03", "08", "10", "12"}
CLASSE_GD_DO_TIPO = {"03": "GD0", "04": "GD0", "08": "GD I", "09": "GD I", "10": "GD II", "11": "GD II",
                     "12": "GD III", "13": "GD III"}
PCT_FIO_B_GD2 = {2023: 0.15, 2024: 0.30, 2025: 0.45, 2026: 0.60, 2027: 0.75, 2028: 0.90}   # art. 27, by year
PCT_FIO_A_GD3 = 0.40
FIO_A_GD3 = ["TUSD_RB", "TUSD_FR", "TUSD_CCT", "TUSD_CCD", "TUSD_CUSD"]   # TUSD items of the FIO A family
TOL_GD = 0.01                                     # bill value by the rule within 1% of the revenue
# irrigation and aquaculture in the special period (Lei 10.438/2002, art. 25; REN 1.000/2021, art. 186): reduction
# on TUSD and TE of the reserved-period energy, by region and group. CE: Northeast (SUDENE); RJ: other regions.
# The base carries that energy in its own columns (cons_reservado_tusd / receita_reservado)
DESCONTO_IRRIGACAO = {"CE": {"A": 0.90, "B": 0.73}, "RJ": {"A": 0.70, "B": 0.60}}
# registration error (decision of 01/12/2026): demand registered in one key and billed with the tariff of the
# generation key (TUSDg) of the same subgroup; the billed tariff identifies the key (energy checked: no such case)
MODALIDADE_GERACAO = "Geração"
TOL_CHAVE_TARIFA = 0.01                           # implied tariff within 1% of the generation tariff
# compensated energy: tested in two fields of the base (kWh)
COLS_SCEE = ["energia_scee_fp", "enelativainjnaoseaplica"]
# GD II compensated energy inferred by revenue (decision of 04/12/2026): the base brings neither the compensated
# energy ("Energia Ativa Fornecida" / "Energia Atv Inj ... mPT GD2" of the bill) nor its GD class; 12 CE bills of
# Oct/2026 confirm revenue = energy of the base x full tariff + compensated energy x GD II charge (to R$ 0.70).
# Documents no rule explains, with revenue above the energy: compensated energy = excess / GD II charge.
# With the lock (inferred energy <= energy injected in the month by the unit itself, enelativainjnaoseaplica) it is
# a billing rule; without it (credits of another unit, no field to bound them) it is an inference to confirm
COL_INJECAO_PROPRIA = "enelativainjnaoseaplica"
# conferences (R$)
TOL_CONFERENCIA = 0.01

# %% [markdown]
# ## Passo 1 - Ler as bases preparadas (documento, agrupado e CNR)

# %%
COD = ["data", "tipo_arquivo", "classe_consumo", "modal_tarifaria", "subgrupo_tarifa", "subconjunto"]
ENERGIA = {"cons_ponta_tusd": "receita_ponta", "cons_fponta_tusd": "receita_fponta",
           "cons_intermed_tusd": "receita_intermed", "cons_reservado_tusd": "receita_reservado",
           "cons_nsa_tusd": "receita_nsa"}
DEMANDA = {"dem_ponta": "receita_dem_ponta", "dem_fponta": "receita_dem_fponta", "dem_nsa": "receita_dem_nsa"}
ULTRAPASSAGEM = {"ult_dem_ponta": "receita_ult_dem_ponta", "ult_dem_fponta": "receita_ult_dem_fponta",
                 "ult_dem_nsa": "receita_ult_dem_nsa"}
NAO_TARIFAVEIS = list(ULTRAPASSAGEM.values()) + ["receita_bandeira", "icms", "pis", "cofins"]
NUM = list(ENERGIA) + list(ENERGIA.values()) + list(DEMANDA) + list(DEMANDA.values()) \
      + list(ULTRAPASSAGEM) + NAO_TARIFAVEIS + ["total_fat"]
TEXTO_BASE = ["tipo_arquivo", "classe_consumo", "modal_tarifaria", "subgrupo_tarifa", "subconjunto"]

t0 = time.time()
for arq in (ARQ_DOC, ARQ_AGR, ARQ_CNR):
    if not arq.exists():
        raise FileNotFoundError(f"{arq} nao encontrado: rodar antes o 03_prepara_base_cativo.py")
doc = pd.read_parquet(ARQ_DOC, columns=["opbel"] + COD + NUM + COLS_SCEE)
doc["opbel"] = doc["opbel"].astype("int64")
if doc["opbel"].duplicated().any():
    raise ValueError("opbel duplicado na base documento a documento")
doc["ID"] = doc["opbel"]
doc["N_DOCS"] = 1
doc["ORIGEM"] = "DOCUMENTO"
agr = pd.read_parquet(ARQ_AGR, columns=COD + NUM + COLS_SCEE + ["qtd_documentos"])
agr["opbel"] = -(np.arange(len(agr)) + 1)          # negative IDs: groups of the "demais BT" base
agr["ID"] = agr["opbel"]
agr["N_DOCS"] = agr.pop("qtd_documentos").astype("int64")
agr["ORIGEM"] = "AGRUPADO"
base = pd.concat([doc, agr], ignore_index=True)
del doc, agr
gc.collect()
base["data"] = pd.to_datetime(base["data"], format="%Y%m%d")
for c in TEXTO_BASE + ["ORIGEM"]:
    base[c] = base[c].astype(str).astype("category")
base[NUM + COLS_SCEE] = base[NUM + COLS_SCEE].astype("float64")
# CNR (TOI) documents (decision of 10/12/2026): out of the tariff valuation, of the Tarifa Social adjustment and of
# the 2nd pass; the revenue goes to the line "CNR" (billing type CNR) with the non-tariff entries. Grouped here by
# the layout codes; the number of documents and the revenue of each document feed the summaries
CNR_COD = ["tipo_arquivo", "classe_consumo", "subgrupo_tarifa", "subconjunto"]
cnr = pd.read_parquet(ARQ_CNR, columns=["opbel", "modal_tarifaria"] + CNR_COD + NUM)
cnr["opbel"] = cnr["opbel"].astype("int64")
cnr[NUM] = cnr[NUM].astype("float64")
COLS_RECEITA_BASE = list(ENERGIA.values()) + list(DEMANDA.values()) + NAO_TARIFAVEIS
RECEITA_CNR = cnr[COLS_RECEITA_BASE].to_numpy().sum()
RECEITA_CNR_MODULO = cnr[COLS_RECEITA_BASE].sum(axis=1).abs().sum()
cnr["RECEITA_CNR"] = cnr[list(ENERGIA.values()) + list(DEMANDA.values())].sum(axis=1)   # energy and demand revenue
cnr["CONSUMO_CNR"] = cnr[list(ENERGIA)].sum(axis=1)                                      # kWh
cnr["N_DOCS"], cnr["ORIGEM"], cnr["CLASSE_GD"] = 1, "DOCUMENTO", ""
cnr_g = cnr.drop(columns=["opbel", "modal_tarifaria"]).groupby(CNR_COD + ["ORIGEM", "CLASSE_GD"], as_index=False).sum()
# revenue of the base = sum of the energy-related columns (02/12/2026); total_fat is informative only (P28)
RECEITA_BASE = base[list(ENERGIA.values()) + list(DEMANDA.values()) + NAO_TARIFAVEIS].to_numpy().sum() + RECEITA_CNR
TOTAL_FAT_BASE = base["total_fat"].sum() + cnr["total_fat"].sum()
print(f"Base: {int(base['N_DOCS'].sum()) + len(cnr):,} documentos em {len(base):,} linhas "
      f"({int((base['ORIGEM'] == 'AGRUPADO').sum()):,} grupos dos demais BT; {len(cnr):,} documentos de CNR fora da valorizacao), "
      f"receita (soma das colunas) {RECEITA_BASE / 1e6:,.2f} MR$, total_fat {TOTAL_FAT_BASE / 1e6:,.2f} MR$ "
      f"(informativo) ({time.time() - t0:.0f} s)")

# %% [markdown]
# ## Passo 2 - Codigos SAMP -> chave tarifaria
#
# De-para SAMP em `CE_RJ/FAT/src/de-para_samp/de_para_samp.xlsx`. O subgrupo SAMP define o subgrupo
# tarifario, a classe e a subclasse da chave; nas faixas sociais, define tambem o beneficio e a faixa
# do documento inteiro. A modalidade SAMP define a modalidade da chave.

# %%
NSA = "Não se aplica"
RES = ("B1", "Residencial", "Residencial")
BR = ("B1", "Residencial", "Baixa Renda")
# subgroup code -> (SUBGRUPO, CLASSE, SUBCLASSE, social rule)
SUBGRUPOS = {
    "1": RES + ("",),
    "67": BR + ("TS_ATE_FAIXA",), "68": BR + ("TS_ACIMA_FAIXA",),
    "69": RES + ("DS_ATE_FAIXA",), "70": RES + ("DS_ACIMA_FAIXA",),
    "30": ("B2", "Rural", NSA, ""), "31": ("B2", "Rural", "Cooperativa de eletrificação rural", ""),
    "32": ("B2", "Rural", "Serviço público de irrigação rural", ""),
    "33": ("B3", NSA, NSA, ""), "34": ("B3", NSA, NSA, ""), "35": ("B3", NSA, NSA, ""),
    "36": ("B4", "Iluminação pública", "Iluminação pública – B4a", ""),
    "37": ("B4", "Iluminação pública", "Iluminação pública – B4b", ""),
    "20": ("A1", NSA, NSA, ""), "21": ("A2", NSA, NSA, ""), "58": ("A2", NSA, NSA, ""),
    "66": ("A2", NSA, NSA, ""), "22": ("A3", NSA, NSA, ""), "23": ("A3", NSA, NSA, ""),
    "53": ("A3", NSA, NSA, ""), "24": ("A3a", NSA, NSA, ""), "54": ("A3a", NSA, NSA, ""),
    "55": ("A3a", NSA, NSA, ""), "25": ("A4", NSA, NSA, ""), "26": ("A4", NSA, NSA, ""),
    "27": ("A4", NSA, NSA, ""), "28": ("A4", NSA, NSA, ""), "52": ("A4", NSA, NSA, ""),
    "56": ("A4", NSA, NSA, ""), "29": ("AS", NSA, NSA, ""),
}
# old low-income bands (Res. 945/2010 and earlier): Baixa Renda key, cascade discount not modelled
for c in [str(i) for i in range(2, 20)] + ["41", "45", "46", "47", "48", "51", "57", "60",
                                           "62", "63", "64", "65"]:
    SUBGRUPOS[c] = BR + ("BR_ANTIGA",)
MODALIDADES = {"1": "Convencional", "2": "Convencional", "3": "Convencional", "14": "Convencional",
               "4": "Azul", "15": "Azul", "17": "Azul", "5": "Verde", "16": "Verde", "13": "Branca"}
# SAMP consumption class -> "Classe principal" of the layout (names of the de-para CL_SUB_TAR of the livres)
CLASSE_PRINCIPAL = {"1": "Residencial", "2": "Industrial", "3": "Comercial", "4": "Rural", "9": "Rural",
                    "10": "Rural", "5": "Poder Público", "6": "Iluminação Pública", "7": "Serviço Público",
                    "13": "Serviço Público", "8": "Consumo Próprio"}

cod = base[["subgrupo_tarifa", "modal_tarifaria"]].drop_duplicates()
sem_de_para = cod[~cod["subgrupo_tarifa"].isin(SUBGRUPOS) | ~cod["modal_tarifaria"].isin(MODALIDADES)]
print("Combinacoes de codigo sem de-para (vao para CHAVE SEM TARIFA):",
      sem_de_para.values.tolist() or "nenhuma")
sem_classe = sorted(set(base["classe_consumo"].astype(str)) - set(CLASSE_PRINCIPAL))
if sem_classe:
    print(f"ATENCAO: classe(s) SAMP sem de-para de classe principal: {sem_classe} - ficam como '(sem de-para)'")

# %% [markdown]
# ## Passo 3 - Tarifas homologadas
#
# `common/tbl/tarifas/tarifa_long.csv`. Chave sem acessante e sem detalhe (cativo, fora do SCEE). A TA total
# (TUSD + TE) e usada na valorizacao e na identificacao da vigencia; os itens nas 4 camadas, no Passo 6.

# %%
tar = pd.read_csv(ARQ_TARIFA_LONG, sep=";", decimal=",", encoding="utf-8-sig", dtype={"VIGENCIA": str})
tar = tar[(tar["DISTRIBUIDORA"] == UF) & (tar["DETALHE"] == NSA) & (tar["ACESSANTE"] == NSA)]
_NAO_ITEM = {"DISTRIBUIDORA", "VIGENCIA", "ANO_VIGENCIA", "VIGENCIA_INICIO", "VIGENCIA_FIM", "CAMADA",
             "SUBGRUPO", "MODALIDADE", "CLASSE", "SUBCLASSE", "DETALHE", "POSTO", "UNIDADE", "ACESSANTE",
             "Total TUSD", "Total TE", "ORIGEM", "CHAVE"}
ITENS = [c for c in tar.columns if c not in _NAO_ITEM]          # same list and order as the livres
CAMADAS = ["TA", "BE", "CVA", "FIN"]
CHAVE = ["SUBGRUPO", "MODALIDADE", "CLASSE", "SUBCLASSE", "POSTO", "UNIDADE"]
VIG = (tar[["VIGENCIA", "VIGENCIA_INICIO", "VIGENCIA_FIM"]].drop_duplicates()
       .assign(VIGENCIA_INICIO=lambda d: pd.to_datetime(d["VIGENCIA_INICIO"]),
               VIGENCIA_FIM=lambda d: pd.to_datetime(d["VIGENCIA_FIM"]))
       .sort_values("VIGENCIA_INICIO").reset_index(drop=True))
dup = tar.duplicated(["VIGENCIA", "CAMADA"] + CHAVE).sum()
if dup:
    raise ValueError(f"{dup} chave(s) repetida(s) na tabela de tarifas")
TA_TOTAL = (tar[tar["CAMADA"] == "TA"].assign(T=lambda d: d["Total TUSD"] + d["Total TE"])
            .set_index(["VIGENCIA"] + CHAVE)["T"])
SUBCLASSES_POR_VIG = tar.groupby("VIGENCIA")["SUBCLASSE"].unique().map(set).to_dict()
TAR_ITENS = tar.set_index(["VIGENCIA", "CAMADA"] + CHAVE)[ITENS]
TA_ITENS = TAR_ITENS.xs("TA", level="CAMADA")
print("Vigencias:", VIG["VIGENCIA"].tolist())

# Tariff proportionality of the billing (decision of 03/12/2026): the bill weights the vintages by the days of the
# reading cycle (REN 1.000, art. 173, par. 2). Group A is read on the first days of the month: cycle = the calendar
# month before the accounting month, as in the free customers. Low voltage is read throughout the month: cycle =
# DIAS_CICLO_BT days ending on the document date. Checked by the implied tariff in CE Aug-Sep/2026 (TE about -19% in
# the recalculation of 26/08): A4 Verde off-peak, every Sep document at the weight of the days of Aug after 26/08,
# whatever the document date; B1, the new-vintage share grows with the document date as the cycle predicts
DIAS_CICLO_BT = 30
_MES_ANTERIOR = pd.Period(REF, freq="M") - 1
CICLO_AT = (_MES_ANTERIOR.start_time.normalize(), _MES_ANTERIOR.end_time.normalize())


def dias_por_vigencia(ini, fim):
    """Days of the period [ini, fim] in each vintage: {vintage: days}."""
    dias = {}
    for v in VIG.itertuples():
        a, b = max(v.VIGENCIA_INICIO, ini), min(v.VIGENCIA_FIM, fim)
        if b >= a:
            dias[v.VIGENCIA] = (b - a).days + 1
    if not dias:
        raise ValueError(f"nenhuma vigencia cobre o periodo {ini:%d/%m/%Y} a {fim:%d/%m/%Y}")
    return dias


def registra_mistura(dias):
    """Vintage label of a reading cycle. A cycle with more than one vintage gets its own label and tariff rows: the
    vintages weighted by their days (linear, so TA = BE + CVA + FIN still holds); a key missing in one vintage takes
    the others, with the weight redistributed."""
    global TA_TOTAL, TAR_ITENS, TA_ITENS
    if len(dias) == 1:
        return next(iter(dias))
    total = sum(dias.values())
    rot = " + ".join(f"{v} {n}/{total}" for v, n in dias.items())
    if rot in SUBCLASSES_POR_VIG:
        return rot
    niveis_i = ["CAMADA"] + CHAVE
    num_i = pd.concat([TAR_ITENS.xs(v, level="VIGENCIA") * (n / total) for v, n in dias.items()])
    den_i = pd.concat([pd.Series(n / total, index=TAR_ITENS.xs(v, level="VIGENCIA").index) for v, n in dias.items()])
    itens = num_i.groupby(level=niveis_i).sum().div(den_i.groupby(level=niveis_i).sum(), axis=0)
    num_t = pd.concat([TA_TOTAL.xs(v, level="VIGENCIA") * (n / total) for v, n in dias.items()])
    den_t = pd.concat([pd.Series(n / total, index=TA_TOTAL.xs(v, level="VIGENCIA").index) for v, n in dias.items()])
    total_ta = num_t.groupby(level=CHAVE).sum() / den_t.groupby(level=CHAVE).sum()
    TAR_ITENS = pd.concat([TAR_ITENS, pd.concat({rot: itens}, names=["VIGENCIA"])])
    TA_ITENS = TAR_ITENS.xs("TA", level="CAMADA")
    TA_TOTAL = pd.concat([TA_TOTAL, pd.concat({rot: total_ta}, names=["VIGENCIA"])])
    SUBCLASSES_POR_VIG[rot] = set().union(*(SUBCLASSES_POR_VIG[v] for v in dias))
    print(f"vigencia proporcional: {rot}")
    return rot


def vigencia_faturamento(lin):
    """Vintage (or mix of vintages) of billing lines by the reading cycle: group A, the previous calendar month;
    low voltage, DIAS_CICLO_BT days ending on the document date."""
    at = lin["SUBGRUPO"].astype(str).str.startswith("A")
    vig = pd.Series(index=lin.index, dtype=object)
    if at.any():
        vig[at] = registra_mistura(dias_por_vigencia(*CICLO_AT))
    for d in lin.loc[~at, "data"].unique():
        d = pd.Timestamp(d)
        vig[~at & (lin["data"] == d)] = registra_mistura(dias_por_vigencia(d - pd.Timedelta(days=DIAS_CICLO_BT - 1), d))
    return vig

FAMILIA = {
    "FIO A":   ["TUSD_RB", "TUSD_FR", "TUSD_CCT", "TUSD_CCD", "TUSD_CUSD", "TUSDG_T",
                "TE_TRANSPORTE_ITAIPU", "TE_TUST_ITAIPU", "TE_TUST_CI"],
    "FIO B":   ["TUSD_FioB"],
    "ENCARGOS": ["TUSD_CDE_COVID", "TUSD_TFSEE", "TUSD_PeD", "TUSD_ONS", "TUSD_CCC", "TUSD_CDE",
                 "TUSD_PROINFA", "Liminar1", "TUSDG_ONS", "TE_CDE_COVID", "TE_CDE_ELET",
                 "TE_CDE_GD", "TE_PeD", "TE_ESSERR", "TE_CFURH"],
    "PERDAS":  ["TUSD_PT", "TUSD_Per_RB_D", "TUSD_PNT", "TE_Per_RB"],
    "ENERGIA": ["TE_ENERGIA", "TE_ANGRA"],
    "RI":      ["TUSD_RI"],
    "OUTROS":  ["TUSD Subsidio", "TUSD BENEFICIO_L14299", "TUSD Outros",
                "TE Subsidio", "TE BENEFICIO_L14299"],
}
faltando = [c for c in ITENS if c not in {x for l in FAMILIA.values() for x in l}]
if faltando:
    raise ValueError(f"item(ns) da tabela de tarifas sem familia: {faltando}")


def vigencia_da_data(datas):
    """Vintage in force on each date (Series of datetimes)."""
    idx = np.searchsorted(VIG["VIGENCIA_INICIO"].values, datas.values, side="right") - 1
    if (idx < 0).any():
        raise ValueError("data anterior a primeira vigencia da tabela de tarifas")
    return pd.Series(VIG["VIGENCIA"].values[idx], index=datas.index)


# %% [markdown]
# ## Passo 4 - Desdobrar o documento (ou grupo) em linhas (grandeza x posto)
#
# Uma linha por grandeza com quantidade ou receita. Energia em MWh, demanda em kW. Postos: convencional
# tudo em "Nao se aplica"; branca em ponta, intermediario e fora ponta; azul e verde em ponta e fora
# ponta (reservado vai para fora ponta); demanda verde em "Nao se aplica".

# %%
def desdobra(docs):
    """docs: one row per document or per group (columns of the base + ID, N_DOCS). Returns lines."""
    sg = docs["subgrupo_tarifa"].astype(str).map(lambda c: SUBGRUPOS.get(c, (None,) * 4))
    attrs = pd.DataFrame(sg.tolist(), index=docs.index, columns=["SUBGRUPO", "CLASSE", "SUBCLASSE", "SOCIAL"])
    attrs["MODALIDADE"] = docs["modal_tarifaria"].astype(str).map(MODALIDADES)
    cab = pd.concat([docs[["ID", "N_DOCS", "data", "tipo_arquivo", "classe_consumo", "modal_tarifaria",
                           "subgrupo_tarifa", "subconjunto", "ORIGEM"] + COLS_SCEE], attrs], axis=1)
    partes = []
    for q, r in ENERGIA.items():
        m = (docs[q] != 0) | (docs[r] != 0)
        p = cab[m].copy()
        p["GRANDEZA"], p["COL"] = "ENERGIA", q
        p["QTD"], p["REC"] = docs.loc[m, q] / 1000.0, docs.loc[m, r]
        partes.append(p)
    for q, r in DEMANDA.items():
        m = (docs[q] != 0) | (docs[r] != 0)
        p = cab[m].copy()
        p["GRANDEZA"], p["COL"] = "DEMANDA", q
        p["QTD"], p["REC"] = docs.loc[m, q], docs.loc[m, r]
        partes.append(p)
    lin = pd.concat(partes, ignore_index=True)
    mod, col = lin["MODALIDADE"], lin["COL"]
    posto_e = np.select(
        [mod == "Convencional",
         (mod == "Branca") & (col == "cons_ponta_tusd"), (mod == "Branca") & (col == "cons_intermed_tusd"),
         (mod == "Branca") & (col == "cons_fponta_tusd"),
         mod.isin(["Azul", "Verde"]) & (col == "cons_ponta_tusd"),
         mod.isin(["Azul", "Verde"]) & col.isin(["cons_fponta_tusd", "cons_reservado_tusd"])],
        [NSA, "Ponta", "Intermediário", "Fora ponta", "Ponta", "Fora ponta"], default="SEM POSTO")
    posto_d = np.select(
        [mod == "Verde", (mod == "Azul") & (col == "dem_ponta"), (mod == "Azul") & (col == "dem_fponta")],
        [NSA, "Ponta", "Fora ponta"], default="SEM POSTO")
    lin["POSTO"] = np.where(lin["GRANDEZA"] == "ENERGIA", posto_e, posto_d)
    lin["UNIDADE"] = np.where(lin["GRANDEZA"] == "ENERGIA", "MWh", "kW")
    return lin


# %% [markdown]
# ## Passo 5 - Valorizar (bloco 1, faixas sociais, consumo minimo do GD) e escolher a vigencia
#
# Para cada linha e cada vigencia candidata:
# - faixas sociais: Tarifa Social (67: tudo na faixa 01; 68: 80 kWh por documento na faixa 01, o resto
#   na faixa 02) e Desconto Social (69 e 70, 120 kWh). A faixa 01 da Tarifa Social e gratuita: o valor
#   dela sai do bloco 1 como ajuste da Tarifa Social (regra de SP). Vigencias sem a subclasse
#   "Tarifa Social - faixa" usam a Baixa Renda;
# - GD (BT, energia): quando a energia da base nao explica a receita e a energia implicita pela receita
#   e um custo de disponibilidade (30, 50 ou 100 kWh por documento), a energia valorizada e esse minimo
#   (`consumo_min_inferido` = minimo - energia da base). Fora disso, a energia da base e mantida e o
#   documento vai para as excecoes.
#
# Faturamento: vigencias ponderadas pelos dias do ciclo de leitura (grupo A: mes civil anterior; BT: `DIAS_CICLO_BT`
# dias ate a data do documento). Refaturamento: vigencia cuja valorizacao fica mais perto
# da receita, dentro de `TOL_VIGENCIA`; sem nenhuma, a regra default e o documento vai para as excecoes.
#
# GD do faturamento BT convencional (fora das faixas sociais): a classe (GD I, II ou III) e a regra que explica
# a receita a `TOL_GD`, com o valor da conta = maior entre (energia da rede x tarifa + energia compensada x
# encargo da classe) e o custo de disponibilidade x tarifa. Encargo: GD I nenhum; GD II percentual do Fio B do
# ano (Lei 14.300, art. 27); GD III Fio B + 40% do Fio A + TFSEE + P&D. A energia compensada e testada em
# `energia_scee_fp` e `enelativainjnaoseaplica`. Mais de uma regra explica: vale o tipo de arquivo da base,
# se for uma delas; senao, GD0. O encargo sobre a energia compensada vira uma linha propria (SCEE).
# Nenhuma regra explica e a receita fica acima da energia da base (04/12/2026): GD II com a energia compensada
# inferida pela receita (excesso / encargo da GD II); com trava (ate a energia injetada no mes pela propria UC)
# e regra de faturamento; sem trava (creditos de outra UC), inferencia a confirmar.
#
# Irrigacao e aquicultura no horario especial (Lei 10.438/2002, art. 25; REN 1.000, art. 186): a energia do horario
# reservado (`cons_reservado_tusd`) e valorizada pela tarifa cheia da chave, e a reducao do grupo (CE: A 90%, B 73%;
# RJ: A 70%, B 60%) sai do bloco 1 como ajuste proprio, em todos os itens da TUSD e da TE.
#
# Chave pela tarifa (erro de cadastro): demanda cadastrada numa chave e faturada pela tarifa de demanda da chave de
# geracao (TUSDg) do mesmo subgrupo, a `TOL_CHAVE_TARIFA`, e valorizada pela chave de geracao. A tarifa cobrada vem da
# receita dividida pela demanda, documento a documento. Inferencia a confirmar: os documentos vao para a aba
# "Inferências", fatura a fatura (AT). Na energia o caso nao ocorre (conferido em 01/12/2026).
#
# Tarifa Social (67 e 68): os regimes com faixa gratuita, sem ela (toda a energia na Baixa Renda) e o
# Desconto Social (120 kWh na faixa 01 do Desconto Social, o resto na Residencial) sao candidatos, como as
# vigencias. Os regimes diferentes da faixa gratuita vao para as excecoes, para confirmacao da area.

# %%
def subclasse_social(social, vig):
    """(subclass of band 01, subclass of band 02) for the social rule in the vintage."""
    if social.startswith("TS"):
        if "Residencial Tarifa Social – faixa 01" in SUBCLASSES_POR_VIG[vig]:
            return "Residencial Tarifa Social – faixa 01", "Residencial Tarifa Social – faixa 02"
        return "Baixa Renda", "Baixa Renda"
    if social.startswith("DS"):
        return "Residencial Desconto Social – faixa 01", "Residencial Desconto Social – faixa 02"
    return None, None


def valoriza_candidatas(lin):
    """lin: lines with column VIGENCIA (one candidate per row). Splits social bands, infers GD minimum,
    looks up the TA total. Returns valued lines (one or two per input line)."""
    lin = lin.copy()
    lin["FAIXA"] = ""
    social = lin["SOCIAL"].fillna("")
    eh_faixa = social.isin(["TS_ATE_FAIXA", "TS_ACIMA_FAIXA", "DS_ATE_FAIXA", "DS_ACIMA_FAIXA"]) \
        & (lin["GRANDEZA"] == "ENERGIA")
    # subclass of each band, by vintage
    sub = {(s, v): subclasse_social(s, v) for s, v in lin.loc[eh_faixa, ["SOCIAL", "VIGENCIA"]]
           .drop_duplicates().itertuples(index=False)}
    lim = np.where(social.str.startswith("TS"), FAIXA_TS_KWH, FAIXA_DS_KWH) / 1000.0 * lin["N_DOCS"]
    q01 = np.where(social.str.endswith("ATE_FAIXA"), lin["QTD"],
                   np.sign(lin["QTD"]) * np.minimum(np.abs(lin["QTD"]), lim))
    f1 = lin[eh_faixa].copy()
    f2 = lin[eh_faixa].copy()
    f1["QTD"] = q01[eh_faixa.values]
    f2["QTD"] = lin.loc[eh_faixa, "QTD"] - f1["QTD"]
    # revenue goes with band 02 when the document has it (band 01 of the Tarifa Social is free); the
    # 2nd pass closes both bands of the benefit together, so the split does not change the result
    tem_f2 = (f2["QTD"] != 0).values
    f1["REC"] = np.where(tem_f2, 0.0, f1["REC"])
    f2["REC"] = np.where(tem_f2, f2["REC"], 0.0)
    f1["FAIXA"], f2["FAIXA"] = "01", "02"
    f1["SUBCLASSE"] = [sub[(s, v)][0] for s, v in zip(f1["SOCIAL"], f1["VIGENCIA"])]
    f2["SUBCLASSE"] = [sub[(s, v)][1] for s, v in zip(f2["SOCIAL"], f2["VIGENCIA"])]
    f2 = f2[f2["QTD"] != 0]
    lin = pd.concat([lin[~eh_faixa], f1, f2], ignore_index=True)

    lin["T"] = TA_TOTAL.reindex(pd.MultiIndex.from_frame(lin[["VIGENCIA"] + CHAVE])).values
    lin = chave_pela_tarifa(lin)
    lin["QTD_VAL"] = lin["QTD"]
    lin["CONSUMO_MIN_INFERIDO"] = 0.0
    lin["MINIMO_APLICADO"] = False
    lin, scee = classifica_gd(lin)
    # GD minimum billing (BT energy, outside the social bands)
    gd = lin["tipo_arquivo"].isin(TIPOS_GD) & (lin["GRANDEZA"] == "ENERGIA") \
        & lin["SUBGRUPO"].str.startswith("B").fillna(False) & (lin["FAIXA"] == "") & (lin["T"] > 0)
    e_rev = lin["REC"] / lin["T"]                                       # MWh implied by revenue
    for m_kwh in MINIMOS_KWH:
        m = m_kwh / 1000.0 * lin["N_DOCS"]
        ok = gd & ~lin["MINIMO_APLICADO"] & (lin["QTD"] < e_rev) & ((e_rev / m - 1).abs() <= TOL_MINIMO)
        lin.loc[ok, "QTD_VAL"] = m[ok]
        lin.loc[ok, "CONSUMO_MIN_INFERIDO"] = m[ok] - lin.loc[ok, "QTD"]
        lin.loc[ok, "MINIMO_APLICADO"] = True
    lin["GD_RECEITA_SEM_ENERGIA"] = gd & ~lin["MINIMO_APLICADO"] & (e_rev > lin["QTD"] * (1 + TOL_TARIFA)) \
        & (lin["REC"] > VALOR_MINIMO_BRL)
    lin["BLOCO1_TA"] = lin["QTD_VAL"] * lin["T"]
    lin["AJUSTE_TS"] = np.where(lin["SOCIAL"].fillna("").str.startswith("TS") & (lin["FAIXA"] == "01")
                                & lin["SUBCLASSE"].str.contains("Tarifa Social"), -lin["BLOCO1_TA"], 0.0)
    # irrigation / aquaculture: the reserved-period energy is billed with the reduction of the group
    lin["PCT_IRRIGACAO"] = np.where(lin["COL"] == "cons_reservado_tusd",
                                    np.where(lin["SUBGRUPO"].astype(str).str.startswith("A"),
                                             DESCONTO_IRRIGACAO[UF]["A"], DESCONTO_IRRIGACAO[UF]["B"]), 0.0)
    lin["AJUSTE_IRRIGACAO"] = -lin["BLOCO1_TA"] * lin["PCT_IRRIGACAO"]
    scee = scee.assign(GD_RECEITA_SEM_ENERGIA=False, BLOCO1_TA=scee["QTD_VAL"] * scee["T"], AJUSTE_TS=0.0,
                       PCT_IRRIGACAO=0.0, AJUSTE_IRRIGACAO=0.0)
    return pd.concat([lin, scee], ignore_index=True)


def chave_pela_tarifa(lin):
    """Demand lines billed with the generation tariff (TUSDg) of the same subgroup instead of the tariff of the
    registered key: the line is valued by the generation key. CHAVE_CADASTRO keeps the registered key."""
    lin["CHAVE_CADASTRO"] = ""
    qtd = lin["QTD"].where(lin["QTD"] != 0)
    imp = lin["REC"] / qtd                                               # implied tariff (R$/kW)
    cand = ((lin["GRANDEZA"] == "DEMANDA") & lin["T"].notna() & (imp > 0)
            & (lin["REC"].abs() >= VALOR_MINIMO_BRL) & ((imp / lin["T"] - 1).abs() > TOL_TARIFA))
    if not cand.any():
        return lin
    nsa = np.full(len(lin), NSA, dtype=object)
    chave_g = pd.MultiIndex.from_arrays([lin["VIGENCIA"].values, lin["SUBGRUPO"].values,
                                         np.full(len(lin), MODALIDADE_GERACAO, dtype=object), nsa, nsa, nsa,
                                         np.full(len(lin), "kW", dtype=object)], names=["VIGENCIA"] + CHAVE)
    tg = TA_TOTAL.reindex(chave_g).values
    ok = (cand & ((tg / imp - 1).abs() <= TOL_CHAVE_TARIFA)).fillna(False).values
    lin.loc[ok, "CHAVE_CADASTRO"] = (lin.loc[ok, "SUBGRUPO"].astype(str) + " " + lin.loc[ok, "MODALIDADE"].astype(str))
    for c, v in (("MODALIDADE", MODALIDADE_GERACAO), ("CLASSE", NSA), ("SUBCLASSE", NSA), ("POSTO", NSA)):
        lin.loc[ok, c] = v
    lin.loc[ok, "T"] = tg[ok]
    return lin


def classifica_gd(lin):
    """GD class of the BT conventional billing documents by revenue, and the valued quantities of the rule
    that explains it. Returns (lines with CLASSE_GD / SCEE columns, new SCEE lines)."""
    lin["CLASSE_GD"] = lin["tipo_arquivo"].astype(str).map(CLASSE_GD_DO_TIPO).fillna("")
    lin.loc[lin["CLASSE_GD"] != "", "CLASSE_GD"] = "GD0"
    lin["SCEE"] = ""
    lin["PCT_FIO_B"] = 0.0
    lin["COMP_INFERIDA"] = ""
    elig = (lin["tipo_arquivo"].isin(TIPOS_GD_CLASSIFICA) & (lin["GRANDEZA"] == "ENERGIA")
            & (lin["MODALIDADE"] == "Convencional") & lin["SUBGRUPO"].str.startswith("B").fillna(False)
            & (lin["FAIXA"] == "") & (lin["SOCIAL"].fillna("") == "") & (lin["T"] > 0)
            & (lin["ORIGEM"].astype(str) == "DOCUMENTO") & (lin["REC"] > 0))
    vazio = lin.iloc[0:0].copy()
    if not elig.any():
        return lin, vazio
    g = lin[elig]
    ta = TA_ITENS.reindex(pd.MultiIndex.from_frame(g[["VIGENCIA"] + CHAVE]))
    pct = g["data"].dt.year.map(PCT_FIO_B_GD2).fillna(0.0).values
    f2 = pct * ta["TUSD_FioB"].values                                                   # R$/MWh
    f3 = (ta["TUSD_FioB"] + PCT_FIO_A_GD3 * ta[FIO_A_GD3].sum(axis=1) + ta["TUSD_TFSEE"]
          + ta["TUSD_PeD"]).values
    net, rec, tt = g["QTD"].values, g["REC"].values, g["T"].values
    comp = {c: g[c].values / 1000.0 for c in COLS_SCEE}                                 # MWh
    regras = [("GD I", np.zeros(len(g)), np.zeros(len(g)))] \
        + [("GD II", f2, comp[c]) for c in COLS_SCEE] + [("GD III", f3, comp[c]) for c in COLS_SCEE]
    melhor = {}                       # class -> (error, minimum MWh, encargo, compensated energy)
    for classe, f, e in regras:
        for m_kwh in (0,) + MINIMOS_KWH:
            m = m_kwh / 1000.0
            erro = np.abs(np.maximum(net * tt + e * f, m * tt) / rec - 1)
            atual = melhor.get(classe)
            if atual is None:
                melhor[classe] = [erro, np.full(len(g), m), f.copy(), e.copy()]
                continue
            ok = erro < atual[0]
            atual[0] = np.where(ok, erro, atual[0])
            atual[1] = np.where(ok, m, atual[1])
            atual[2] = np.where(ok, f, atual[2])
            atual[3] = np.where(ok, e, atual[3])
    explica = {k: v[0] <= TOL_GD for k, v in melhor.items()}
    n = sum(v.astype(int) for v in explica.values())
    base_tipo = g["tipo_arquivo"].astype(str).map(CLASSE_GD_DO_TIPO).values
    unica = np.select([explica["GD I"], explica["GD II"], explica["GD III"]], ["GD I", "GD II", "GD III"], "GD0")
    base_explica = np.select([base_tipo == k for k in explica], [explica[k] for k in explica], False)
    classe = np.where(n == 1, unica, np.where((n > 1) & base_explica, base_tipo, "GD0"))
    m_esc = np.select([classe == k for k in melhor], [melhor[k][1] for k in melhor], 0.0)
    f_esc = np.select([classe == k for k in melhor], [melhor[k][2] for k in melhor], 0.0)
    e_esc = np.select([classe == k for k in melhor], [melhor[k][3] for k in melhor], 0.0)
    # no rule explains and the revenue is above the energy: GD II with the compensated energy inferred by revenue
    excesso = rec - net * tt
    inferida = (classe == "GD0") & (n == 0) & (f2 > 0) & (excesso > TOL_GD * rec)
    e_inf = np.where(inferida, excesso / np.where(f2 > 0, f2, 1.0), 0.0)                 # MWh
    trava = inferida & (e_inf <= comp[COL_INJECAO_PROPRIA] * (1 + TOL_GD))
    classe = np.where(inferida, "GD II", classe)
    m_esc = np.where(inferida, 0.0, m_esc)
    f_esc = np.where(inferida, f2, f_esc)
    e_esc = np.where(inferida, e_inf, e_esc)
    classif = classe != "GD0"
    minimo = classif & (m_esc * tt > net * tt + e_esc * f_esc)        # the availability cost is billed
    idx = g.index
    lin.loc[idx, "CLASSE_GD"] = classe
    lin.loc[idx, "COMP_INFERIDA"] = np.select([trava, inferida], ["COM TRAVA", "SEM TRAVA"], "")
    lin.loc[idx[classif], "MINIMO_APLICADO"] = True                  # generic minimum rule skipped
    lin.loc[idx[minimo], "QTD_VAL"] = m_esc[minimo]
    lin.loc[idx[minimo], "CONSUMO_MIN_INFERIDO"] = m_esc[minimo] - net[minimo]
    # charge on the compensated energy: one SCEE line per document of GD II / GD III
    com_scee = classif & ~minimo & (f_esc > 0) & (e_esc > 0)
    scee = lin.loc[idx[com_scee]].copy()
    scee["GRANDEZA"], scee["COL"] = "ENERGIA_SCEE", "energia_scee"
    scee["QTD"], scee["REC"], scee["QTD_VAL"] = 0.0, 0.0, e_esc[com_scee]
    scee["T"] = f_esc[com_scee]
    scee["SCEE"] = classe[com_scee]
    scee["PCT_FIO_B"] = np.where(classe[com_scee] == "GD II", pct[com_scee], 1.0)
    scee["CONSUMO_MIN_INFERIDO"] = 0.0
    scee["MINIMO_APLICADO"] = True
    return lin, scee


COLS_LINHA = ["ID", "N_DOCS", "tipo_arquivo", "classe_consumo", "subgrupo_tarifa", "subconjunto", "ORIGEM",
              "SUBGRUPO", "MODALIDADE", "CLASSE", "SUBCLASSE", "SOCIAL", "GRANDEZA", "COL", "POSTO", "UNIDADE",
              "VIGENCIA", "FAIXA", "CLASSE_GD", "SCEE", "PCT_FIO_B", "INFERENCIA", "CHAVE_CADASTRO", "COMP_INFERIDA",
              "QTD", "REC", "T",
              "QTD_VAL",
              "CONSUMO_MIN_INFERIDO", "GD_RECEITA_SEM_ENERGIA", "BLOCO1_TA", "AJUSTE_TS", "PCT_IRRIGACAO",
              "AJUSTE_IRRIGACAO"]
TEXTO_LINHA = ["tipo_arquivo", "classe_consumo", "subgrupo_tarifa", "subconjunto", "ORIGEM", "SUBGRUPO",
               "MODALIDADE", "CLASSE", "SUBCLASSE", "SOCIAL", "GRANDEZA", "COL", "POSTO", "UNIDADE", "VIGENCIA",
               "FAIXA", "CLASSE_GD", "SCEE", "INFERENCIA", "CHAVE_CADASTRO", "COMP_INFERIDA"]


def valoriza(docs):
    """Value documents (and groups) in blocks of CHUNK_VALORIZA and pick the vintage.
    Returns (valued lines, one row per ID). Text columns as category to keep memory low."""
    lins, idss = [], []
    for i in range(0, len(docs), CHUNK_VALORIZA):
        lin, ids = valoriza_bloco(docs.iloc[i:i + CHUNK_VALORIZA])
        ids = ids.join(sumario_por_id(lin))
        for c in ids.columns[ids.dtypes == object]:
            ids[c] = ids[c].astype(object).where(ids[c].notna(), "").astype(str).astype("category")
        lin = lin[COLS_LINHA].copy()
        for c in TEXTO_LINHA:
            lin[c] = lin[c].astype(object).where(lin[c].notna(), "").astype(str).astype("category")
        lins.append(lin)
        idss.append(ids)
    lin = pd.concat(lins, ignore_index=True)
    for c in TEXTO_LINHA:                      # blocks may carry different categories
        lin[c] = lin[c].astype(str).astype("category")
    ids = pd.concat(idss)
    for c in ids.columns[ids.dtypes == object]:
        ids[c] = ids[c].astype(str).astype("category")
    return lin, ids


def sumario_por_id(lin):
    """One row per ID: key, quantities, tariff revenue, P x Q and flags."""
    lin = lin.assign(_E=np.where(lin["GRANDEZA"] == "ENERGIA", lin["QTD"], 0.0),
                     _D=np.where(lin["GRANDEZA"] == "DEMANDA", lin["QTD"] / 1000.0, 0.0),
                     _RD=np.where(lin["GRANDEZA"] == "DEMANDA", lin["REC"], 0.0),
                     _SEM_T=lin["T"].isna(), _GD_SE=lin["GD_RECEITA_SEM_ENERGIA"])
    r = lin.groupby("ID", observed=True).agg(
        SUBGRUPO=("SUBGRUPO", "first"), MODALIDADE=("MODALIDADE", "first"), CLASSE=("CLASSE", "first"),
        SUBCLASSE=("SUBCLASSE", "first"), SOCIAL=("SOCIAL", "first"),
        ENERGIA_MWH=("_E", "sum"), CONSUMO_MIN_INFERIDO_MWH=("CONSUMO_MIN_INFERIDO", "sum"),
        DEMANDA_MW=("_D", "sum"), RECEITA_DEMANDA=("_RD", "sum"), RECEITA_TARIFAVEL=("REC", "sum"), BLOCO1_TA=("BLOCO1_TA", "sum"),
        AJUSTE_TS=("AJUSTE_TS", "sum"), AJUSTE_IRRIGACAO=("AJUSTE_IRRIGACAO", "sum"),
        SEM_TARIFA=("_SEM_T", "any"), GD_RECEITA_SEM_ENERGIA=("_GD_SE", "any"), CLASSE_GD=("CLASSE_GD", "max"),
        CHAVE_CADASTRO=("CHAVE_CADASTRO", "max"), COMP_INFERIDA=("COMP_INFERIDA", "max"))
    r["PXQ"] = r["BLOCO1_TA"] + r["AJUSTE_TS"] + r["AJUSTE_IRRIGACAO"]
    r["DIFERENCA"] = r["RECEITA_TARIFAVEL"] - r["PXQ"]
    return r


def valoriza_bloco(docs):
    """Value one block of documents (or groups) and pick the vintage and the Tarifa Social regime.

    Candidates per document: vintage (billing: the one of the document date; re-billing: every vintage)
    x Tarifa Social regime (TS documents only: with the free band up to 80 kWh, without it, or as
    Desconto Social). The candidate closest to the revenue within the tolerance wins; without one, the
    default (vintage of the rule, free band)."""
    lin = desdobra(docs)
    refat = lin["tipo_arquivo"].isin(TIPOS_REFAT)
    default = vigencia_da_data(lin["data"] - pd.DateOffset(months=MESES_DEFAULT_REFAT))
    lin["VIG_DATA"] = default.astype(object)
    if (~refat).any():
        lin.loc[~refat, "VIG_DATA"] = vigencia_faturamento(lin[~refat])
    fat = lin[~refat].assign(VIGENCIA=lambda d: d["VIG_DATA"])
    ref = lin[refat].merge(VIG[["VIGENCIA"]], how="cross")
    cand = pd.concat([fat, ref], ignore_index=True)
    social = cand["SOCIAL"].fillna("")
    ts = social.str.startswith("TS").values
    cand["REGIME"] = np.where(ts, "GRATUIDADE", "")
    sem = cand[ts].assign(SOCIAL="TS_SEM_GRATUIDADE", REGIME="SEM GRATUIDADE")
    ds = cand[ts].assign(SOCIAL=social[ts].str.replace("TS_", "DS_", regex=False).values, REGIME="DESCONTO SOCIAL")
    cand = valoriza_candidatas(pd.concat([cand, sem, ds], ignore_index=True))

    cand["_SEM_T"] = cand["T"].isna()
    por = cand.groupby(["ID", "VIGENCIA", "REGIME"], observed=True).agg(
        REC=("REC", "sum"), BLOCO1=("BLOCO1_TA", "sum"), AJ=("AJUSTE_TS", "sum"), AJI=("AJUSTE_IRRIGACAO", "sum"),
        SEM_T=("_SEM_T", "any"))
    por["PXQ"] = por["BLOCO1"] + por["AJ"] + por["AJI"]
    # a candidate with a key missing in the vintage cannot win (its P x Q would be incomplete)
    por["DIST"] = np.where((por["REC"].abs() >= VALOR_MINIMO_BRL) & ~por["SEM_T"],
                           (por["PXQ"] / por["REC"] - 1).abs(), np.nan)
    por = por.reset_index()
    ids = lin.assign(REFAT=refat, TS=lin["SOCIAL"].fillna("").str.startswith("TS")).groupby("ID").agg(
        REFAT=("REFAT", "first"), TS=("TS", "first"), VIG_DATA=("VIG_DATA", "first"))
    melhor = (por[por["DIST"] <= TOL_VIGENCIA].sort_values("DIST").drop_duplicates("ID")
              .set_index("ID")[["VIGENCIA", "REGIME"]].reindex(ids.index))
    achou = melhor["VIGENCIA"].notna()
    ids["VIGENCIA"] = melhor["VIGENCIA"].where(achou, ids["VIG_DATA"])
    ids["REGIME"] = melhor["REGIME"].where(achou, np.where(ids["TS"], "GRATUIDADE", ""))
    ids["VIG_MOTIVO"] = np.where(~ids["REFAT"], "CICLO DE LEITURA",
                                 np.where(achou, "IDENTIFICADA PELA TARIFA", "DEFAULT (MES ANTERIOR)"))
    ids["REGIME_TS"] = np.where(~ids["TS"], "", np.where(achou, ids["REGIME"] + " (IDENTIFICADO)",
                                                         ids["REGIME"] + " (DEFAULT)"))
    esc = cand.merge(ids[["VIGENCIA", "REGIME", "VIG_MOTIVO"]].reset_index(), on=["ID", "VIGENCIA", "REGIME"])
    esc["INFERENCIA"] = inferencia(esc)
    return esc.drop(columns="VIG_MOTIVO"), ids.drop(columns=["TS", "REGIME"])


INF_TS_DS = "Tarifa Social faturada como Desconto Social"
INF_GD_DIVERGE = "GD classificado pela receita em classe diferente da base"
INF_CHAVE_TARIFA = "Demanda faturada pela tarifa de geracao (cadastro em outra chave)"
INF_COMP_TRAVA = "Energia compensada da GD II inferida pela receita (ate a energia injetada pela UC)"
INF_COMP_SEM = "Energia compensada da GD II inferida pela receita (creditos de outra UC)"
INF_CNR = "TOI/CNR identificado pelo valor fixo da inspecao"          # billing rule: only in the summary
# inferences the billing team has to confirm (the base diverges); the others are billing rules (summary only)
INFERENCIAS_A_CONFIRMAR = {INF_TS_DS, INF_GD_DIVERGE, INF_CHAVE_TARIFA, INF_COMP_SEM}


def inferencia(lin):
    """Inferences that explain the revenue, per line (text joined by ' + '); empty = billed as in the base."""
    partes = [
        np.where(lin["REGIME"] == "DESCONTO SOCIAL", INF_TS_DS, ""),
        np.where(lin["REGIME"] == "SEM GRATUIDADE", "Tarifa Social sem faixa gratuita", ""),
        np.where(lin["VIG_MOTIVO"] == "IDENTIFICADA PELA TARIFA", "Vigencia do refaturamento identificada pela tarifa",
                 ""),
        np.select([~lin["CLASSE_GD"].isin(["GD I", "GD II", "GD III"]),
                   lin["CLASSE_GD"] == lin["tipo_arquivo"].astype(str).map(CLASSE_GD_DO_TIPO)],
                  ["", "GD classificado pela receita"], INF_GD_DIVERGE),
        np.where(lin["CONSUMO_MIN_INFERIDO"] != 0, "Consumo minimo inferido", ""),
        np.where(lin["CHAVE_CADASTRO"].fillna("") != "", INF_CHAVE_TARIFA, ""),
        np.select([lin["COMP_INFERIDA"] == "COM TRAVA", lin["COMP_INFERIDA"] == "SEM TRAVA"],
                  [INF_COMP_TRAVA, INF_COMP_SEM], ""),
    ]
    texto = pd.Series([" + ".join(p for p in t if p) for t in zip(*partes)], index=lin.index)
    return texto


# document (or group) header kept for the exception list and the non-tariff revenue
out = base[["opbel", "ORIGEM", "N_DOCS", "data", "tipo_arquivo", "classe_consumo", "modal_tarifaria",
            "subgrupo_tarifa", "subconjunto", "total_fat", "receita_bandeira", "icms", "pis", "cofins"]
           + list(ULTRAPASSAGEM)].copy()
out["UD_ER"] = base[list(ULTRAPASSAGEM.values())].sum(axis=1)
# total_fat minus every column: informative only, out of the revenue (02/12/2026; P28), column by column (memory)
out["OUTROS"] = out["total_fat"]
for c in list(ENERGIA.values()) + list(DEMANDA.values()) + NAO_TARIFAVEIS:
    out["OUTROS"] -= base[c]
for c, r in ULTRAPASSAGEM.items():
    out[r] = base[r]

t0 = time.time()
lin, ids = valoriza(base)
del base
gc.collect()
print(f"Valorizacao: {len(lin):,} linhas ({time.time() - t0:.0f} s)")
out = out.merge(ids.drop(columns=["REFAT", "VIG_DATA"]), left_on="opbel", right_index=True, how="left")
for c in ["SEM_TARIFA", "GD_RECEITA_SEM_ENERGIA"]:
    out[c] = out[c].astype("boolean").fillna(False).astype(bool)
out["CHAVE_CADASTRO"] = out["CHAVE_CADASTRO"].astype(object).where(out["CHAVE_CADASTRO"].notna(), "").astype(str)
out["COMP_INFERIDA"] = out["COMP_INFERIDA"].astype(object).where(out["COMP_INFERIDA"].notna(), "").astype(str)
for c in ["ENERGIA_MWH", "CONSUMO_MIN_INFERIDO_MWH", "DEMANDA_MW", "RECEITA_DEMANDA", "RECEITA_TARIFAVEL", "BLOCO1_TA",
          "AJUSTE_TS", "AJUSTE_IRRIGACAO", "PXQ", "DIFERENCA"]:
    out[c] = out[c].fillna(0.0)                              # documents with non-tariff lines only

# %% [markdown]
# ## Passo 6 - Itens, camadas e 2a passada
#
# Pela linearidade do P x Q, a abertura por item e exata no nivel da chave: quantidade valorizada somada
# por vigencia x chave, vezes a tarifa de cada item nas 4 camadas. O nao explicado fecha cada documento (fatura) na
# propria receita (decisao de 14/12/2026, base unica cliente a cliente): fator = receita do documento / valor
# calculado do documento (tarifa homologada menos os descontos da Tarifa Social e da irrigacao), o mesmo em todos os
# itens e camadas do documento (TA = BE + CVA + FIN se mantem). Documento sem valor pela tarifa fica com a receita
# como receita sem item tarifario. Os grupos somam os seus documentos: as saidas por grupo sao a soma da base por
# fatura (Passo 11).

# %%
# the GD class (GD I/II/III inferred by revenue, GD0 otherwise) closes on its own: the unexplained revenue of
# GD0 does not spread over the documents the rules explain (decision of 01/12/2026)
GRUPO = ["FATURAMENTO", "GD", "CLASSE_GD", "SUBGRUPO", "MODALIDADE", "CLASSE", "SUBCLASSE_GRUPO", "VIGENCIA"]
DETALHE_LAYOUT = ["tipo_arquivo", "classe_consumo", "subgrupo_tarifa", "subconjunto", "ORIGEM", "COL",
                  "SCEE", "PCT_FIO_B", "INFERENCIA"]


def pesos_scee(g):
    """Weight of each item per row: 1 on normal lines; on SCEE lines, the share of each item the GD class pays
    on the compensated energy (GD II: Fio B x percentage of the year; GD III: Fio B, 40% Fio A, TFSEE, P&D)."""
    w = np.ones((len(g), len(ITENS)))
    eh = (g["SCEE"] != "").values
    if eh.any():
        w[eh] = 0.0
        col = {i: k for k, i in enumerate(ITENS)}
        w[eh, col["TUSD_FioB"]] = g.loc[eh, "PCT_FIO_B"].values
        g3 = (g["SCEE"] == "GD III").values
        for i in FIO_A_GD3:
            w[g3, col[i]] = PCT_FIO_A_GD3
        w[g3, col["TUSD_TFSEE"]] = 1.0
        w[g3, col["TUSD_PeD"]] = 1.0
    return w


def abre_itens(lin):
    """Item x layer opening of the valued lines, closed on revenue by group (2nd pass)."""
    lin = lin[lin["T"].notna()].copy()
    lin["FATURAMENTO"] = np.where(lin["tipo_arquivo"].isin(TIPOS_REFAT), "REFATURAMENTO", "FATURAMENTO")
    lin["GD"] = lin["tipo_arquivo"].isin(TIPOS_GD)
    lin["SUBCLASSE_GRUPO"] = np.where(lin["SOCIAL"].astype(str).str.startswith("TS"), "Tarifa Social",
                                      np.where(lin["SOCIAL"].astype(str).str.startswith("DS"), "Desconto Social",
                                               lin["SUBCLASSE"].astype(str)))
    lin["QTD_TS"] = np.where(lin["AJUSTE_TS"] != 0, lin["QTD_VAL"], 0.0)
    lin["QTD_IRR"] = lin["QTD_VAL"] * lin["PCT_IRRIGACAO"]            # reduction of irrigation, in MWh
    chaves = GRUPO + ["SUBCLASSE", "POSTO", "UNIDADE"] + DETALHE_LAYOUT
    gb = lin.groupby(chaves, dropna=False, observed=True, sort=True)
    gid = gb.ngroup().to_numpy()
    g = gb.agg(
        QTD=("QTD", "sum"), QTD_VAL=("QTD_VAL", "sum"), QTD_TS=("QTD_TS", "sum"), QTD_IRR=("QTD_IRR", "sum"), REC=("REC", "sum"),
        MIN_INF=("CONSUMO_MIN_INFERIDO", "sum"), N_DOCS=("N_DOCS", "sum")).reset_index()
    for c in g.columns[g.dtypes == "category"]:
        g[c] = g[c].astype(str)
    partes = [g]
    w = pesos_scee(g)
    # closing factor of each document (decision of 14/12/2026): document revenue / document calculated value
    ta_g = (TAR_ITENS.xs("TA", level="CAMADA").reindex(pd.MultiIndex.from_frame(g[["VIGENCIA"] + CHAVE]))
            .fillna(0.0).values * w).sum(axis=1)
    qb = (lin["QTD_VAL"] - lin["QTD_TS"] - lin["QTD_IRR"]).to_numpy()
    pxq_l = qb * ta_g[gid]
    ids = lin["ID"].to_numpy()
    pxq_doc = pd.Series(pxq_l).groupby(ids).transform("sum").to_numpy()
    rec_l = lin["REC"].to_numpy()
    rec_doc = pd.Series(rec_l).groupby(ids).transform("sum").to_numpy()
    ok = np.abs(pxq_doc) > 1e-9
    fator_l = np.where(ok, rec_doc / np.where(ok, pxq_doc, 1.0), 0.0)
    g["QTD_FECHADA"] = pd.Series(qb * fator_l).groupby(gid).sum().reindex(range(len(g))).fillna(0.0).to_numpy()
    g["SEM_ITEM"] = pd.Series(np.where(ok, 0.0, rec_l)).groupby(gid).sum().reindex(range(len(g))).fillna(0.0).to_numpy()
    for camada in CAMADAS:
        t = TAR_ITENS.xs(camada, level="CAMADA").reindex(
            pd.MultiIndex.from_frame(g[["VIGENCIA"] + CHAVE])).fillna(0.0).values * w
        partes.append(pd.DataFrame(g["QTD_VAL"].values[:, None] * t, columns=[f"{camada}|BL1|{i}" for i in ITENS]))
        partes.append(pd.DataFrame(-g["QTD_TS"].values[:, None] * t, columns=[f"{camada}|AJTS|{i}" for i in ITENS]))
        partes.append(pd.DataFrame(-g["QTD_IRR"].values[:, None] * t, columns=[f"{camada}|AJIR|{i}" for i in ITENS]))
    res = pd.concat(partes, axis=1)
    # unexplained by document: the closed quantity (quantity x factor of its document) times the tariff of each
    # item and layer; documents without a value by the tariff keep their revenue as revenue without tariff item
    cols_ta = [f"TA|{b}|{i}" for b in ("BL1", "AJTS", "AJIR") for i in ITENS]
    res["PXQ_TA"] = res[cols_ta].sum(axis=1)
    bl2 = {}
    for camada in CAMADAS:
        t = TAR_ITENS.xs(camada, level="CAMADA").reindex(
            pd.MultiIndex.from_frame(g[["VIGENCIA"] + CHAVE])).fillna(0.0).values * w
        for k, i in enumerate(ITENS):
            bl2[f"{camada}|BL2|{i}"] = g["QTD_FECHADA"].to_numpy() * t[:, k]
    res = pd.concat([res, pd.DataFrame(bl2)], axis=1)
    # unexplained = closed value - calculated value (a document without value by the tariff loses its calculated
    # value, if any, and keeps the revenue as revenue without tariff item)
    res["SEGUNDA_PASSADA"] = res[[f"TA|BL2|{i}" for i in ITENS]].sum(axis=1) - res["PXQ_TA"]
    res["RESIDUO_NAO_AJUSTAVEL"] = res["SEM_ITEM"]
    return res


itens = abre_itens(lin)
print(f"Abertura por item: {len(itens):,} linhas | nao explicado liquido "
      f"{itens['SEGUNDA_PASSADA'].sum() / 1e6:,.2f} MR$ | residuo nao ajustavel "
      f"{itens['RESIDUO_NAO_AJUSTAVEL'].sum() / 1e6:,.2f} MR$")

# %% [markdown]
# ## Passo 7 - Tabelas no layout dos livres
#
# Uma linha por grupo do layout: Source x classe principal x categoria x tipo de arquivo x classe SAMP x chave
# tarifaria x tipo de faturamento x subconjunto x origem (documento ou agrupado). Correspondencia com os
# livres:
#
# | Coluna do layout | Cativo |
# |---|---|
# | Categoria tarifa | `<subgrupo>_SAMP<codigo do subgrupo SAMP>` |
# | Operacao principal / TEXTO | tipo de arquivo SAMP / "SAMP CAT - " + descricao do tipo |
# | Suboperacao / TEXTO | subconjunto da base / documento a documento ou agrupado |
# | Flag Cli.Liv./ Cat. | "Cliente Cativo" |
# | Classe/Sub-classe | classe de consumo SAMP (codigo) |
# | Qtd. Cta.contrato | documentos |
# | Consumo TUSD e Consumo TE (kWh) | energia faturada (o cativo paga as duas parcelas); TOTAL CONSUMO conta a energia uma vez |
# | Energia com TUSD e com TE (kWh) | energia valorizada (inclui o consumo minimo inferido do GD) |
# | Regime de ajuste | "uniforme" (2a passada proporcional em todos os itens) |
# | Desconto Tarifa Social (R$) | faixa gratuita da Tarifa Social (negativo) |
# | Tipo de mercado (MR) | coluna nova: TipoMercado do Mercado Receita (Regular, Refaturamento - Regular, Sistema de Compensação GD I/II/III/GD0, "- Refaturamento", "- SCEE") |
# | Inferência | coluna nova: o que foi inferido para explicar a receita (vazio = faturado como na base) |
# | Linhas SCEE | encargo da classe de GD sobre a energia compensada: sem receita propria (a receita esta na linha de energia do mesmo grupo), quantidade em "Energia com TUSD" |
# | Desconto irrigação e aquicultura (R$) | reducao do horario reservado (negativo); zerado nos livres |
# | APE, % desconto no fio e 1a passada | zerados (nao se aplicam ao cativo) |

# %%
SUFIXO_POSTO = {"Ponta": "P", "Fora ponta": "FP", "Intermediário": "INT", NSA: ""}
GRP_QUANT_TXT = {"energia_scee": "Energia compensada SCEE (encargo da classe de GD)",
                 "cons_ponta_tusd": "Consumo ponta TUSD", "cons_fponta_tusd": "Consumo fora ponta TUSD",
                 "cons_intermed_tusd": "Consumo intermediario TUSD",
                 "cons_reservado_tusd": "Consumo horario reservado TUSD", "cons_nsa_tusd": "Consumo sem posto TUSD",
                 "dem_ponta": "Demanda ponta", "dem_fponta": "Demanda fora ponta", "dem_nsa": "Demanda unica"}
RECEITA_DA_COL = {**ENERGIA, **DEMANDA, "energia_scee": "sem receita propria (SCEE)"}


def identifica(df):
    """Identification columns of the layout from SAMP codes (df with the DETALHE_LAYOUT columns)."""
    tp = df["tipo_arquivo"].astype(str)
    df["SOURCE"] = SOURCE
    df["CLASSE_PRINCIPAL"] = df["classe_consumo"].astype(str).map(CLASSE_PRINCIPAL).fillna("(sem de-para)")
    df.loc[df["subconjunto"].astype(str) == "4_baixa_renda", "CLASSE_PRINCIPAL"] = "Residencial Baixa Renda"
    sg = df["subgrupo_tarifa"].astype(str)
    df["CATEGORIA_TARIFA"] = sg.map(lambda c: SUBGRUPOS.get(c, ("SEM",))[0]) + "_SAMP" + sg
    df["OPERACAO"] = tp
    df["OPERACAO_TXT"] = "SAMP CAT - " + tp.map(TIPO_ARQUIVO_TXT).fillna(tp)
    df["SUBOPERACAO"] = df["subconjunto"].astype(str)
    df["SUBOPERACAO_TXT"] = np.where(df["ORIGEM"].astype(str) == "AGRUPADO", "Base agrupada (demais BT)",
                                     "Base documento a documento")
    df["FLAG_MERCADO"] = "Cliente Cativo"
    df["CLASSE_SUBCLASSE"] = df["classe_consumo"].astype(str)
    df["TIPO_FATURAMENTO"] = np.where(tp.isin(TIPOS_REFAT), "REFAT", "FAT")
    # market type of the Mercado Receita: regular, re-billing, GD class and the SCEE charge of GD II / III
    refat = tp.isin(TIPOS_REFAT)
    gd = df["CLASSE_GD"].astype(str) if "CLASSE_GD" in df else pd.Series("", index=df.index)
    scee = df["SCEE"].astype(str) if "SCEE" in df else pd.Series("", index=df.index)
    df["TIPO_MERCADO"] = np.select(
        [scee != "", (gd != "") & refat, gd != "", refat],
        ["Sistema de Compensação " + scee + " - SCEE", "Sistema de Compensação " + gd + " - Refaturamento",
         "Sistema de Compensação " + gd, "Refaturamento - Regular"], default="Regular")
    if "INFERENCIA" not in df:
        df["INFERENCIA"] = ""
    return df


def junta(serie, limite=6):
    """Distinct values, in order of appearance, separated by a bar (as in the livres)."""
    vistos, saida = set(), []
    for v in serie:
        t = str(v).strip()
        if t and t.lower() != "nan" and t not in vistos:
            vistos.add(t)
            saida.append(t)
    if len(saida) > limite:
        return " | ".join(saida[:limite]) + f" | ... (+{len(saida) - limite})"
    return " | ".join(saida)


itens = identifica(itens)
posto = np.where(itens["UNIDADE"] == "kW", "D", "E") + itens["POSTO"].map(SUFIXO_POSTO).fillna("")
itens["CHAVE"] = (itens["SUBGRUPO"] + itens["MODALIDADE"] + itens["CLASSE"] + itens["SUBCLASSE"] + NSA + NSA
                  + posto + np.where(itens["UNIDADE"] == "kW", "kW", "MWh"))
itens["GRP_QUANT"] = itens["COL"].str.upper()
itens["GRP_MONT"] = itens["COL"].map(RECEITA_DA_COL).str.upper()
itens["GRP_QUANT_TXT"] = itens["COL"].map(GRP_QUANT_TXT)
eh_e = itens["UNIDADE"] == "MWh"
itens["CONSUMO_TUSD"] = np.where(eh_e, itens["QTD"] * 1000.0, 0.0)          # kWh billed
itens["CONSUMO_TE"] = itens["CONSUMO_TUSD"]
itens["DEMANDA"] = np.where(eh_e, 0.0, itens["QTD"])                          # kW
itens["ENERGIA_COM_TUSD"] = np.where(eh_e, itens["QTD_VAL"] * 1000.0, 0.0)  # kWh valued
# SCEE lines: the compensated energy pays only TUSD items (no TE)
itens["ENERGIA_COM_TE"] = np.where(itens["SCEE"] != "", 0.0, itens["ENERGIA_COM_TUSD"])

CHAVES_DO_GRUPO = ["SOURCE", "CLASSE_PRINCIPAL", "CATEGORIA_TARIFA", "OPERACAO", "OPERACAO_TXT", "FLAG_MERCADO",
                   "CLASSE_SUBCLASSE", "CHAVE", "TIPO_FATURAMENTO", "SUBOPERACAO", "SUBOPERACAO_TXT", "TIPO_MERCADO",
                   "INFERENCIA"]
COLS_VALOR = [c for c in itens.columns if c.count("|") == 2]
SOMA = ["N_DOCS", "CONSUMO_TUSD", "CONSUMO_TE", "DEMANDA", "REC", "SEGUNDA_PASSADA", "RESIDUO_NAO_AJUSTAVEL",
        "ENERGIA_COM_TUSD", "ENERGIA_COM_TE"] + COLS_VALOR
gl = itens.groupby(CHAVES_DO_GRUPO, sort=False)
ident = gl[SOMA].sum()
for c in ["GRP_MONT", "GRP_QUANT", "GRP_QUANT_TXT"]:
    ident[c] = gl[c].agg(junta)
ident = ident.reset_index()
B1 = {c: ident[[f"{c}|BL1|{i}" for i in ITENS]].set_axis(ITENS, axis=1) for c in CAMADAS}
AJ = {c: ident[[f"{c}|AJTS|{i}" for i in ITENS]].set_axis(ITENS, axis=1) for c in CAMADAS}
AJI = {c: ident[[f"{c}|AJIR|{i}" for i in ITENS]].set_axis(ITENS, axis=1) for c in CAMADAS}
B2 = {c: ident[[f"{c}|BL2|{i}" for i in ITENS]].set_axis(ITENS, axis=1) for c in CAMADAS}

ident["LINHAS_ORIGEM"] = ident["N_DOCS"]
ident["TOTAL_CONSUMO"] = ident["CONSUMO_TUSD"]        # the energy once (TUSD and TE are the same kWh)
ident["TOTAL_DEMANDA"] = ident["DEMANDA"]
ident["RECEITA_BRL"] = ident["REC"]
ident["CALCULADO_TA"] = B1["TA"].sum(axis=1)
ident["DIFERENCA_BRL"] = ident["RECEITA_BRL"] - ident["CALCULADO_TA"]
ident["PCT_AJUSTE"] = ident["DIFERENCA_BRL"] / ident["CALCULADO_TA"].replace(0, np.nan)
ident["REGIME"] = "uniforme"
ident["AJUSTE_TARIFA_SOCIAL_BRL"] = AJ["TA"].sum(axis=1)
ident["AJUSTE_IRRIGACAO_BRL"] = AJI["TA"].sum(axis=1)
ident["RECEITA_APE_BRL"] = 0.0
ident["AJUSTE_APE_BRL"] = 0.0
ident["DESC_FIO"] = 0.0
ident["AJUSTE_1A_PASSADA_BRL"] = 0.0
ident["AJUSTE_2A_PASSADA_BRL"] = (B2["TA"].sum(axis=1) - ident["CALCULADO_TA"] - ident["AJUSTE_TARIFA_SOCIAL_BRL"]
                                  - ident["AJUSTE_IRRIGACAO_BRL"])
ident["FAIXA1_PCT"] = np.nan
ident = ident.copy()                                  # de-fragment after the column inserts

IDENTIFICACAO = ["CHAVE", "CLASSE_PRINCIPAL", "CATEGORIA_TARIFA", "GRP_MONT", "GRP_QUANT",
                 "GRP_QUANT_TXT", "OPERACAO", "OPERACAO_TXT", "SUBOPERACAO", "SUBOPERACAO_TXT",
                 "FLAG_MERCADO", "CLASSE_SUBCLASSE", "TIPO_FATURAMENTO", "TIPO_MERCADO", "INFERENCIA",
                 "LINHAS_ORIGEM", "CONSUMO_TUSD", "CONSUMO_TE", "DEMANDA", "TOTAL_CONSUMO", "TOTAL_DEMANDA",
                 "RECEITA_BRL", "CALCULADO_TA", "DIFERENCA_BRL", "PCT_AJUSTE"]
ROTULO = {"TIPO_MERCADO": "Tipo de mercado (MR)", "INFERENCIA": "Inferência","SOURCE": "Source", "CHAVE": "Chave", "CLASSE_PRINCIPAL": "Classe principal",
          "CATEGORIA_TARIFA": "Categoria tarifa", "GRP_MONT": "Grp.estatísts.mont.",
          "GRP_QUANT": "Grp.estatísts.quant.", "GRP_QUANT_TXT": "Grp.estatísts.quant. TEXTO",
          "OPERACAO": "Operação principal", "OPERACAO_TXT": "Operação principal TEXTO",
          "SUBOPERACAO": "Suboperação", "SUBOPERACAO_TXT": "Suboperação TEXTO",
          "FLAG_MERCADO": "Flag Cli.Liv./ Cat.", "CLASSE_SUBCLASSE": "Classe/Sub-classe",
          "TIPO_FATURAMENTO": "Tipo de faturamento",
          "LINHAS_ORIGEM": "Qtd. Cta.contrato", "CONSUMO_TUSD": "Consumo TUSD (kWh)",
          "CONSUMO_TE": "Consumo TE (kWh)", "DEMANDA": "Demanda (kW)",
          "TOTAL_CONSUMO": "TOTAL CONSUMO", "TOTAL_DEMANDA": "TOTAL DEMANDA",
          "RECEITA_BRL": "RECEITA DE FORNECIMENTO",
          "CALCULADO_TA": "VALOR CALCULADO (bloco 1)", "DIFERENCA_BRL": "DIFERENÇA (R$)",
          "PCT_AJUSTE": "DIFERENÇA (%)", "REGIME": "Regime de cálculo",
          "DESC_FIO": "% de desconto no fio",
          "AJUSTE_1A_PASSADA_BRL": "Desconto fonte incentivada (R$)",
          "AJUSTE_2A_PASSADA_BRL": "Não explicado (R$)",
          "FAIXA1_PCT": "% energia na faixa 01 (estimada pela receita)",
          "RECEITA_APE_BRL": "Receita APE incluída (desconto + complemento, R$)",
          "AJUSTE_APE_BRL": "Isenção autoprodutor – APE (R$)",
          "AJUSTE_TARIFA_SOCIAL_BRL": "Desconto Tarifa Social (R$)",
          "AJUSTE_IRRIGACAO_BRL": "Desconto irrigação e aquicultura (R$)",
          "TARIFAVEL_TXT": "Tarifável?",
          "ENERGIA_COM_TUSD": "Energia com TUSD (kWh)", "ENERGIA_COM_TE": "Energia com TE (kWh)"}
ENERGIA_DEVIDA = ["ENERGIA_COM_TUSD", "ENERGIA_COM_TE"]
COLS_AJUSTE = ["REGIME", "AJUSTE_TARIFA_SOCIAL_BRL", "AJUSTE_IRRIGACAO_BRL", "RECEITA_APE_BRL", "AJUSTE_APE_BRL", "DESC_FIO",
               "AJUSTE_1A_PASSADA_BRL", "AJUSTE_2A_PASSADA_BRL", "FAIXA1_PCT"]

# --- revenue out of the opening: non-tariff columns (one entry per column) and tariff lines without tariff
NT_COLS = {"receita_ult_dem_ponta": ("RECEITA_ULT_DEM_PONTA", "ULT_DEM_PONTA", "Ultrapassagem demanda ponta"),
           "receita_ult_dem_fponta": ("RECEITA_ULT_DEM_FPONTA", "ULT_DEM_FPONTA", "Ultrapassagem demanda fora ponta"),
           "receita_ult_dem_nsa": ("RECEITA_ULT_DEM_NSA", "ULT_DEM_NSA", "Ultrapassagem demanda unica"),
           "receita_bandeira": ("RECEITA_BANDEIRA", "", "Bandeira tarifaria"),
           "icms": ("ICMS", "", "ICMS"), "pis": ("PIS", "", "PIS"), "cofins": ("COFINS", "", "COFINS")}
CHAVES_NT = ["tipo_arquivo", "classe_consumo", "subgrupo_tarifa", "subconjunto", "ORIGEM", "CLASSE_GD"]
out["CLASSE_GD"] = out["CLASSE_GD"].astype(object).where(out["CLASSE_GD"].notna(), "").astype(str)
out.loc[out["tipo_arquivo"].isin(TIPOS_GD) & (out["CLASSE_GD"] == ""), "CLASSE_GD"] = "GD0"
partes = []
for col, (mont, quant, texto) in NT_COLS.items():
    m = out[col].abs() > 1e-9
    if not m.any():
        continue
    p = out[m].groupby(CHAVES_NT, observed=True).agg(RECEITA_BRL=(col, "sum"), LINHAS_ORIGEM=("N_DOCS", "sum"))
    if quant:
        q = [k for k, v in ULTRAPASSAGEM.items() if v == col][0]
        p["DEMANDA"] = out[m].groupby(CHAVES_NT, observed=True)[q].sum()
    else:
        p["DEMANDA"] = 0.0
    p = p.reset_index()
    p["GRP_MONT"], p["GRP_QUANT"], p["GRP_QUANT_TXT"], p["SITUACAO"] = mont, quant, texto, "NÃO"
    partes.append(p)
# CNR (TOI) documents: one entry for the revenue of the energy and demand columns (with the energy in kWh) and one
# for each other non-tariff column, all marked "CNR" (billing type, market type and inference set after identifica)
for col, (mont, quant, texto) in {"RECEITA_CNR": ("RECEITA_CNR", "", "Receita do consumo nao registrado (CNR/TOI)"),
                                  **NT_COLS}.items():
    m = cnr_g[col].abs() > 1e-9
    if not m.any():
        continue
    p = cnr_g.loc[m, CHAVES_NT].copy()
    p["RECEITA_BRL"], p["LINHAS_ORIGEM"] = cnr_g.loc[m, col], cnr_g.loc[m, "N_DOCS"]
    p["DEMANDA"] = cnr_g.loc[m, [k for k, v in ULTRAPASSAGEM.items() if v == col][0]] if quant else 0.0
    p["CONSUMO_TUSD"] = cnr_g.loc[m, "CONSUMO_CNR"] if col == "RECEITA_CNR" else 0.0
    p["GRP_MONT"], p["GRP_QUANT"], p["GRP_QUANT_TXT"], p["SITUACAO"], p["CNR"] = mont, quant, texto, "NÃO", True
    partes.append(p)
# tariff lines whose key has no tariff in the vintage (or no SAMP de-para)
st = lin[lin["T"].isna()]
if len(st):
    st = st.assign(DEMANDA=np.where(st["UNIDADE"] == "kW", st["QTD"], 0.0),
                   CONSUMO_TUSD=np.where(st["UNIDADE"] == "MWh", st["QTD"] * 1000.0, 0.0))
    p = st.groupby(CHAVES_NT + ["COL"], observed=True).agg(
        RECEITA_BRL=("REC", "sum"), LINHAS_ORIGEM=("N_DOCS", "sum"), DEMANDA=("DEMANDA", "sum"),
        CONSUMO_TUSD=("CONSUMO_TUSD", "sum")).reset_index()
    p["GRP_MONT"] = p["COL"].astype(str).map(RECEITA_DA_COL).str.upper()
    p["GRP_QUANT"] = p["COL"].astype(str).str.upper()
    p["GRP_QUANT_TXT"] = p["COL"].astype(str).map(GRP_QUANT_TXT)
    p["SITUACAO"] = "SEM TARIFA"
    partes.append(p.drop(columns="COL"))
fora = pd.concat(partes, ignore_index=True)
for c in fora.columns[fora.dtypes == "category"]:
    fora[c] = fora[c].astype(str)
fora = identifica(fora)
# CNR (TOI): billing type CNR, regular market type and the inference (the line "CNR" of the P x Q)
_cnr = fora["CNR"].eq(True)
fora.loc[_cnr, "TIPO_FATURAMENTO"] = "CNR"
fora.loc[_cnr, "TIPO_MERCADO"] = "Regular"
fora.loc[_cnr, "INFERENCIA"] = INF_CNR
for c in ["CONSUMO_TUSD", "DEMANDA"]:
    fora[c] = fora[c].fillna(0.0) if c in fora else 0.0
fora["CONSUMO_TE"] = fora["CONSUMO_TUSD"]
fora["TOTAL_CONSUMO"] = fora["CONSUMO_TUSD"]
fora["TOTAL_DEMANDA"] = fora["DEMANDA"]


def familias_por_camada(bloco):
    """Sum of the items of each family, per layer."""
    return pd.DataFrame({f"{camada} · {fam}": bloco[camada][[i for i in lista if i in ITENS]].sum(axis=1)
                         for camada in CAMADAS for fam, lista in FAMILIA.items()})


def monta_aba(colunas_b1, colunas_b2, extra=None, extra_b1=None):
    """Same construction as the livres (02_Abertura_PxQ_livres.ipynb, Passo 11)."""
    esq = ident[IDENTIFICACAO].copy()
    esq.insert(0, "SOURCE", ident["SOURCE"].values)
    esq["TARIFAVEL_TXT"] = "SIM"
    corpo = pd.concat([esq.reset_index(drop=True),
                       colunas_b1.add_prefix("[1] ").reset_index(drop=True),
                       ident[COLS_AJUSTE].reset_index(drop=True),
                       colunas_b2.add_prefix("[2] ").reset_index(drop=True)], axis=1)
    if extra is not None:
        corpo = pd.concat([corpo, extra.add_prefix("[2] ").reset_index(drop=True)], axis=1)
    if extra_b1 is not None:
        corpo = pd.concat([corpo, extra_b1.add_prefix("[1] ").reset_index(drop=True)], axis=1)
    corpo = pd.concat([corpo, ident[ENERGIA_DEVIDA].reset_index(drop=True)], axis=1)

    # lines out of the opening, at the end, grouped by kind of entry
    g2 = fora.groupby(["SOURCE", "SITUACAO", "CATEGORIA_TARIFA", "FLAG_MERCADO", "GRP_MONT", "TIPO_FATURAMENTO"],
                      dropna=False, sort=False)
    nt = g2.agg(**{c: (c, junta) for c in ["CLASSE_PRINCIPAL", "CLASSE_SUBCLASSE", "GRP_QUANT",
                                           "GRP_QUANT_TXT", "OPERACAO", "OPERACAO_TXT",
                                           "SUBOPERACAO", "SUBOPERACAO_TXT"]})
    for c in ["LINHAS_ORIGEM", "CONSUMO_TUSD", "CONSUMO_TE", "DEMANDA", "TOTAL_CONSUMO", "TOTAL_DEMANDA",
              "RECEITA_BRL"]:
        nt[c] = g2[c].sum()
    nt = nt.reset_index()
    nt["CHAVE"] = np.where(nt["SITUACAO"] == "SEM TARIFA", "(chave sem tarifa na tabela de tarifas)", "")
    nt["TIPO_MERCADO"] = g2["TIPO_MERCADO"].agg(junta).values
    nt["INFERENCIA"] = g2["INFERENCIA"].agg(junta).replace("", np.nan).values      # only the CNR lines carry it
    nt["TARIFAVEL_TXT"] = nt["SITUACAO"]
    nt = nt.reindex(columns=corpo.columns)
    nt[[c for c in corpo.columns if c.startswith("[")]] = np.nan
    nt[["CALCULADO_TA", "DIFERENCA_BRL", "PCT_AJUSTE"] + COLS_AJUSTE] = np.nan
    return pd.concat([corpo, nt], ignore_index=True).rename(columns=ROTULO)


_totais = pd.DataFrame({f"Total {c}": B2[c].sum(axis=1) for c in CAMADAS})
_totais_b1 = pd.DataFrame({f"Total {c}": B1[c].sum(axis=1) for c in CAMADAS})
aba_componentes = monta_aba(B1["TA"], B2["TA"], extra=_totais)
aba_componentes_be = monta_aba(B1["BE"], B2["BE"], extra=_totais, extra_b1=_totais_b1)
aba_familias = monta_aba(familias_por_camada(B1), familias_por_camada(B2))

CAMADAS_REG = ["BE", "CVA", "FIN"]
_reg = monta_aba(pd.DataFrame(index=ident.index), pd.concat([B2[c].add_prefix(f"{c} ") for c in CAMADAS_REG], axis=1))
_reg = _reg.rename(columns=lambda n: n[4:] if n.startswith("[2] ") else n)
COLS_ITENS_REG = [f"{c} {i}" for c in CAMADAS_REG for i in ITENS]
COLS_QTD_REG = [ROTULO[c] for c in ["ENERGIA_COM_TUSD", "ENERGIA_COM_TE", "DEMANDA"]]
COLS_ID_REG = ["Source"] + [ROTULO[c] for c in IDENTIFICACAO if c not in
               ("CONSUMO_TUSD", "CONSUMO_TE", "DEMANDA", "TOTAL_CONSUMO", "TOTAL_DEMANDA",
                "RECEITA_BRL", "CALCULADO_TA", "DIFERENCA_BRL", "PCT_AJUSTE")]
aba_regulacao = _reg[COLS_ID_REG + COLS_QTD_REG + [ROTULO["RECEITA_BRL"]] + COLS_ITENS_REG].copy()
aba_regulacao["Covid Migrantes"] = np.nan

# non-tariff revenue, grouped (the livres list it line by line; the captive base has millions of documents);
# the market type (GD class) lets the consolidation place taxes and charges of GD customers in their SCEE option
COLS_NT = {"FLAG_MERCADO": "Flag Cli.Liv./ Cat.", "CLASSE_PRINCIPAL": "Classe principal",
           "CLASSE_SUBCLASSE": "Classe/Sub-classe", "CATEGORIA_TARIFA": "Categoria tarifa",
           "GRP_MONT": "Grp.estatísts.mont.", "GRP_QUANT": "Grp.estatísts.quant.", "OPERACAO": "Operação principal",
           "SUBOPERACAO": "Suboperação", "TIPO_FATURAMENTO": "Tipo de faturamento",
           "TIPO_MERCADO": "Tipo de mercado (MR)", "CONSUMO_TUSD": "Consumo TUSD (kWh)",
           "DEMANDA": "Demanda (kW)",
           "RECEITA_BRL": "RECEITA DE FORNECIMENTO", "SITUACAO": "Tarifável?", "LINHAS_ORIGEM": "Qtd. Cta.contrato"}
aba_nao_tarifaveis = fora[list(COLS_NT)].rename(columns=COLS_NT)
aba_nao_tarifaveis.insert(0, "Source", SOURCE)

# %% [markdown]
# ### Regulacao no formato do Mercado Receita
#
# Dimensoes do Mercado Receita (TipoMercado, Modalidade, Subgrupo, Classe, Subclasse, Detalhe, Agente, Posto,
# OPCAO, AnoMes) mais a inferencia; quantidades D (kW), TUSD_E e TE_E (MWh, energia valorizada); bloco 2 nas
# colunas do MR pelo de-para `tbl/de_para_pxq_mr.csv` (o mesmo de SP, comum a livres e cativos): BE na coluna economica,
# CVA na `CVA_*`, FIN na `FinCT_*`. Itens na mesma coluna sao somados (ex.: TUSD_PeD + TE_PeD -> PeD); item
# sem coluna no MR fica com o nome do P x Q ("<camada> <item>"). Valores em R$.

# %%
# PxQ item -> (MR economic column, MR CVA column, MR FinCT column), shared with the livres (empty = no column)
_dp = pd.read_csv(ARQ_DE_PARA_MR, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
DE_PARA_MR = {r.ITEM_PXQ: (r.COLUNA_MR_BE or None, r.COLUNA_MR_CVA or None, r.COLUNA_MR_FIN or None)
              for r in _dp.itertuples()}
sem_de_para_mr = [i for i in ITENS if i not in DE_PARA_MR]
if sem_de_para_mr:
    raise ValueError(f"item(ns) sem de-para para o Mercado Receita: {sem_de_para_mr}")
COL_MR = {}                                       # "<camada>|BL2|<item>" -> MR column
for camada, k in (("BE", 0), ("CVA", 1), ("FIN", 2)):
    for i in ITENS:
        COL_MR[f"{camada}|BL2|{i}"] = DE_PARA_MR[i][k] or f"{camada} {i}"
DIM_MR = {"TIPO_MERCADO": "TipoMercado", "MODALIDADE": "Modalidade", "SUBGRUPO": "Subgrupo", "CLASSE": "Classe",
          "SUBCLASSE": "Subclasse", "DETALHE_MR": "Detalhe", "AGENTE_MR": "Agente", "POSTO": "Posto",
          "OPCAO_MR": "OPÇÃO", "ANOMES": "AnoMes", "INFERENCIA": "Inferência"}
mr = itens.assign(DETALHE_MR=np.select([itens["SCEE"] != "", itens["COL"] == "cons_reservado_tusd"],
                                        ["SCEE", "IRRIG./AQUIC."], NSA), AGENTE_MR=NSA, OPCAO_MR="CATIVO",
                  ANOMES=pd.Timestamp(f"{REF}-01"),
                  D=np.where(itens["UNIDADE"] == "kW", itens["QTD_VAL"], 0.0),
                  TUSD_E=itens["ENERGIA_COM_TUSD"] / 1000.0, TE_E=itens["ENERGIA_COM_TE"] / 1000.0,
                  TOTAL_TA=itens[[f"TA|BL2|{i}" for i in ITENS]].sum(axis=1))
_valores = mr[list(COL_MR)].T.groupby(pd.Series(COL_MR)).sum().T          # items sharing an MR column summed
ORDEM_MR = list(dict.fromkeys(COL_MR.values()))
mr = pd.concat([mr[list(DIM_MR) + ["D", "TUSD_E", "TE_E", "REC", "TOTAL_TA"]], _valores[ORDEM_MR]], axis=1)
aba_regulacao_mr = (mr.groupby(list(DIM_MR), sort=False, dropna=False).sum().reset_index()
                    .rename(columns={**DIM_MR, "REC": "RECEITA DE FORNECIMENTO",
                                     "TOTAL_TA": "Total com Tar de aplicação"}))
aba_regulacao_mr.insert(0, "Distribuidora", UF)
aba_regulacao_mr.insert(0, "Source", SOURCE)

# %% [markdown]
# ## Passo 8 - Conferencias
#
# | Conferencia | O que garante |
# |---|---|
# | 1. Bloco 2 + receita sem item tarifario = receita (total; cada documento e conferido no Passo 11) | A abertura fecha no faturado |
#
# O nao explicado fecha cada documento (Passo 6); os grupos somam os seus documentos. Um documento pode ter linhas
# em mais de um grupo (por exemplo, faixas da Tarifa Social), por isso a conferencia por grupo vale so no total.
# | 2. TA = BE + CVA + FIN no bloco 2 | As camadas continuam coerentes depois do ajuste |
# | 3. Tarifavel + nao tarifavel = receita da base (soma das colunas) | Nenhum real se perdeu no desdobramento |
# | 4. Regulacao: receita e BE + CVA + FIN x Componentes | A saida de Regulacao e a mesma abertura |
# | 5. Regulacao MR: soma das colunas do MR = TA do bloco 2 | Nenhum item ficou fora do de-para |

# %%
MR = 1e6
d1 = abs(itens[[f"TA|BL2|{i}" for i in ITENS]].to_numpy().sum() + itens["RESIDUO_NAO_AJUSTAVEL"].sum()
         - itens["REC"].sum())
d2 = (B2["TA"].sum(axis=1) - B2["BE"].sum(axis=1) - B2["CVA"].sum(axis=1) - B2["FIN"].sum(axis=1)).abs().max()
tarifavel = ident["RECEITA_BRL"].sum()
nao_tarifavel = fora["RECEITA_BRL"].sum()
d3 = abs(tarifavel + nao_tarifavel - RECEITA_BASE)
d4 = max(abs(aba_regulacao[ROTULO["RECEITA_BRL"]].sum() - aba_componentes[ROTULO["RECEITA_BRL"]].sum()),
         (aba_regulacao[COLS_ITENS_REG].sum(axis=1).iloc[:len(ident)]
          - aba_componentes[[f"[2] {i}" for i in ITENS]].sum(axis=1).iloc[:len(ident)]).abs().max())
d5 = abs(aba_regulacao_mr[ORDEM_MR].to_numpy().sum() - B2["TA"].to_numpy().sum())
CONFERENCIAS = {"1. bloco 2 + sem item x receita, total": d1, "2. TA = BE + CVA + FIN no bloco 2": d2,
                "3. tarifavel + nao tarifavel x receita base": d3, "4. regulacao x componentes": d4,
                "5. regulacao MR x TA do bloco 2": d5}
for k, v in CONFERENCIAS.items():
    print(f"{k:.<45} diferenca maxima R$ {v:,.6f}")
OK = all(v <= TOL_CONFERENCIA for v in CONFERENCIAS.values())
print("\nTODAS AS CONFERENCIAS OK" if OK else "\nATENCAO: CONFERENCIA COM DIFERENCA - saidas marcadas como nao OK")

resumo = pd.Series({
    "Receita da base - soma das colunas (MR$)": RECEITA_BASE / MR,
    "Total faturado - total_fat, informativo (MR$)": TOTAL_FAT_BASE / MR,
    "Receita nao tarifavel (MR$)": nao_tarifavel / MR,
    "Receita CNR, inclusa na nao tarifavel (MR$)": RECEITA_CNR / MR,
    "Receita tarifavel (MR$)": tarifavel / MR,
    "Energia faturada (MWh)": ident["CONSUMO_TUSD"].sum() / 1000.0,
    "Consumo minimo inferido (MWh)": (ident["ENERGIA_COM_TUSD"].sum() - ident["CONSUMO_TUSD"].sum()) / 1000.0,
    "Bloco 1 TA (MR$)": ident["CALCULADO_TA"].sum() / MR,
    "Ajuste Tarifa Social (MR$)": ident["AJUSTE_TARIFA_SOCIAL_BRL"].sum() / MR,
    "Ajuste irrigacao e aquicultura (MR$)": ident["AJUSTE_IRRIGACAO_BRL"].sum() / MR,
    "Nao explicado liquido (MR$)": ident["AJUSTE_2A_PASSADA_BRL"].sum() / MR,
    "Residuo nao ajustavel (MR$)": ident["RESIDUO_NAO_AJUSTAVEL"].sum() / MR,
    **{f"Bloco 2 {c} (MR$)": B2[c].to_numpy().sum() / MR for c in CAMADAS},
})
print(resumo.round(3).to_string())

# %% [markdown]
# ## Passo 9 - Lista de excecoes (Excel, para o faturamento)
#
# So os documentos (e grupos dos demais BT) que geram 2a passada: P x Q fora de `TOL_TARIFA` da receita
# (e diferenca de pelo menos R$ 1) ou chave sem tarifa. Um motivo por linha, o primeiro que se aplica.
# As inferencias que explicam a receita ficam em aba propria ("Inferências"), um documento por linha, e abertas no
# P x Q (coluna "Inferência"). Abas: Resumo (motivos e inferencias), Docs não explicado, Inferências.

# %%
sem_chave = out["SUBGRUPO"].astype(str).isin(["", "nan"]) | out["MODALIDADE"].astype(str).isin(["", "nan"]) \
    | out["SEM_TARIFA"]
gera_2a = ((out["DIFERENCA"].abs() > TOL_TARIFA * out["RECEITA_TARIFAVEL"].abs())
           & (out["DIFERENCA"].abs() >= VALOR_MINIMO_BRL)) | (sem_chave & out["RECEITA_TARIFAVEL"].abs().ge(VALOR_MINIMO_BRL))
eh_gd = out["tipo_arquivo"].isin(TIPOS_GD)
out["MOTIVO"] = np.where(gera_2a, np.select(
    [sem_chave,
     out["VIG_MOTIVO"].astype(str).eq("DEFAULT (MES ANTERIOR)"),
     eh_gd & out["GD_RECEITA_SEM_ENERGIA"],
     out["SOCIAL"].astype(str).eq("BR_ANTIGA"),
     eh_gd,
     out["ENERGIA_MWH"].eq(0) & out["DEMANDA_MW"].eq(0),
     out["total_fat"].eq(0)],
    ["CHAVE SEM TARIFA", "VIGENCIA NAO IDENTIFICADA (DEFAULT)", "GD0: RECEITA ACIMA DA ENERGIA (NENHUMA REGRA EXPLICA)",
     "BAIXA RENDA ANTIGA (CASCATA NAO MODELADA)", "GD0: TARIFA FORA DA FAIXA (NENHUMA REGRA EXPLICA)",
     "RECEITA SEM QUANTIDADE", "TOTAL_FAT ZERO COM RECEITA"],
    default="TARIFA APLICADA FORA DA FAIXA DA CHAVE"), "")


def lista_documentos(d, motivo):
    """Documents (or groups) in the columns of the exception lists, same as the livres (02_Abertura_PxQ_livres.ipynb)."""
    sg = d["subgrupo_tarifa"].astype(str)
    detalhe = ("vigencia " + d["VIGENCIA"].astype(str) + " (" + d["VIG_MOTIVO"].astype(str).str.lower() + ")"
               + np.where(d["CLASSE_GD"].astype(str) != "", "; " + d["CLASSE_GD"].astype(str), "")
               + np.where(d["REGIME_TS"].astype(str) != "",
                          "; Tarifa Social: " + d["REGIME_TS"].astype(str).str.lower(), "")
               + np.where(d["CHAVE_CADASTRO"] != "", "; cadastro " + d["CHAVE_CADASTRO"] + ", demanda faturada pela "
                          "tarifa de " + d["SUBGRUPO"].astype(str) + " " + MODALIDADE_GERACAO + " (TUSDg)", ""))
    return pd.DataFrame({
        "Source": SOURCE, "Distribuidora": UF, "Motivo": motivo,
        "Documento": d["opbel"].where(d["ORIGEM"].astype(str) == "DOCUMENTO").astype("Int64"),   # groups: none
        "Conta contrato": "", "Nome (cadastro)": "", "Origem": d["ORIGEM"].astype(str), "Qtd. documentos": d["N_DOCS"],
        "Data": d["data"], "Tipo de arquivo": d["tipo_arquivo"].astype(str),
        "Tipo de faturamento": np.where(d["tipo_arquivo"].isin(TIPOS_REFAT), "REFAT", "FAT"),
        "Categoria tarifa": sg.map(lambda c: SUBGRUPOS.get(c, ("SEM",))[0]) + "_SAMP" + sg,
        "Classe/Sub-classe": d["classe_consumo"].astype(str), "Subconjunto": d["subconjunto"].astype(str),
        "Energia (MWh)": d["ENERGIA_MWH"], "Demanda (MW)": d["DEMANDA_MW"],
        "Receita tarifável (R$)": d["RECEITA_TARIFAVEL"], "Valor pela tarifa (R$)": d["PXQ"],
        "Diferença (R$)": d["DIFERENCA"],
        "Tarifa implícita (R$/MWh)": np.where(d["ENERGIA_MWH"] != 0, d["RECEITA_TARIFAVEL"] / d["ENERGIA_MWH"], np.nan),
        "Tarifa implícita da demanda (R$/kW)": np.where(d["DEMANDA_MW"] != 0, d["RECEITA_DEMANDA"]
                                                        / (d["DEMANDA_MW"] * 1000.0), np.nan),
        "Total faturado (R$)": d["total_fat"], "Detalhe": detalhe}).reset_index(drop=True)


def resumo_lista(lista, coluna):
    """Summary by reason (or by inference, one row per inference of the document), in MR$."""
    x = lista.assign(**{coluna: lista[coluna].str.split(" + ", regex=False)}).explode(coluna)
    r = x.groupby(coluna).agg(**{
        "Linhas": (coluna, "size"), "Documentos": ("Qtd. documentos", "sum"),
        "Receita tarifável (MR$)": ("Receita tarifável (R$)", "sum"),
        "Receita em módulo (MR$)": ("Receita tarifável (R$)", lambda v: v.abs().sum()),
        "Diferença líquida (MR$)": ("Diferença (R$)", "sum"),
        "Diferença em módulo (MR$)": ("Diferença (R$)", lambda v: v.abs().sum())})
    if coluna == "Motivo":
        r.loc["Total"] = r.sum()
    r[r.columns[2:]] /= MR
    return r


exc = out[out["MOTIVO"] != ""]
excecoes = lista_documentos(exc, exc["MOTIVO"]).sort_values("Diferença (R$)", key=abs, ascending=False)
res_exc = resumo_lista(excecoes, "Motivo")

# inferences that explain the revenue, one row per document (the P x Q shows them in the column "Inferência")
_partes = [
    np.where(out["REGIME_TS"].astype(str).str.startswith("DESCONTO SOCIAL (IDENT"), INF_TS_DS, ""),
    np.where(out["REGIME_TS"].astype(str).str.startswith("SEM GRATUIDADE (IDENT"), "Tarifa Social sem faixa gratuita", ""),
    np.where(out["VIG_MOTIVO"].astype(str) == "IDENTIFICADA PELA TARIFA",
             "Vigencia do refaturamento identificada pela tarifa", ""),
    np.select([~out["CLASSE_GD"].astype(str).isin(["GD I", "GD II", "GD III"]),
               out["CLASSE_GD"].astype(str) == out["tipo_arquivo"].astype(str).map(CLASSE_GD_DO_TIPO)],
              ["", "GD classificado pela receita"], INF_GD_DIVERGE),
    np.where(out["CONSUMO_MIN_INFERIDO_MWH"] != 0, "Consumo minimo inferido", ""),
    np.where(out["CHAVE_CADASTRO"] != "", INF_CHAVE_TARIFA, ""),
    np.select([out["COMP_INFERIDA"] == "COM TRAVA", out["COMP_INFERIDA"] == "SEM TRAVA"], [INF_COMP_TRAVA, INF_COMP_SEM], ""),
]
out["INFERENCIA_DOC"] = [" + ".join(p for p in t if p) for t in zip(*_partes)]
_inf = out[out["INFERENCIA_DOC"] != ""]
_todas = (lista_documentos(_inf, _inf["INFERENCIA_DOC"]).rename(columns={"Motivo": "Inferência"})
          .assign(**{"Gera não explicado": (_inf["MOTIVO"] != "").values}))
res_inf = resumo_lista(_todas, "Inferência")
# CNR (TOI) documents are not valued by the tariff and are not in the lists: one row with their documents and revenue
# (MR$; the revenue of the CNR line goes in "Receita tarifável", difference zero by construction)
if len(cnr):
    res_inf.loc[INF_CNR] = pd.Series({"Linhas": len(cnr), "Documentos": len(cnr),
                                      "Receita tarifável (MR$)": RECEITA_CNR / MR,
                                      "Receita em módulo (MR$)": RECEITA_CNR_MODULO / MR,
                                      "Diferença líquida (MR$)": 0.0, "Diferença em módulo (MR$)": 0.0})
res_inf.insert(0, "Tipo", np.where(res_inf.index.isin(INFERENCIAS_A_CONFIRMAR), "A confirmar", "Regra de faturamento"))
# sheet "Inferências": only the inferences to confirm; AT document by document, BT grouped (the captive base has
# no customer identifier); the BT documents go to a parquet next to the list
_conf = _todas.assign(**{"Inferência": _todas["Inferência"].str.split(" + ", regex=False).map(
    lambda v: " + ".join(p for p in v if p in INFERENCIAS_A_CONFIRMAR))})
_conf = _conf[_conf["Inferência"] != ""]
_at = _conf["Categoria tarifa"].str.startswith("A")
_chaves_bt = ["Source", "Distribuidora", "Inferência", "Tipo de arquivo", "Tipo de faturamento", "Categoria tarifa",
              "Classe/Sub-classe", "Subconjunto"]
_bt = (_conf[~_at].groupby(_chaves_bt, dropna=False)
       .agg(**{c: (c, "sum") for c in ["Qtd. documentos", "Energia (MWh)", "Demanda (MW)", "Receita tarifável (R$)",
                                        "Valor pela tarifa (R$)", "Diferença (R$)", "Total faturado (R$)"]},
            **{"Gera não explicado": ("Gera não explicado", "any")}).reset_index()
       .assign(Origem="AGRUPADO", Detalhe="documentos em " + ARQ_INFERENCIAS.name))
_bt["Tarifa implícita (R$/MWh)"] = _bt["Receita tarifável (R$)"] / _bt["Energia (MWh)"].where(_bt["Energia (MWh)"] != 0)
inferencias = pd.concat([_conf[_at], _bt.reindex(columns=_conf.columns)], ignore_index=True)
inferencias = inferencias.sort_values("Receita tarifável (R$)", key=abs, ascending=False)
print(res_exc.round(3).to_string())
print(res_inf.round(3).to_string())

# %% [markdown]
# ## Passo 10 - Gravacao

# %%
DIR_SAIDA.mkdir(parents=True, exist_ok=True)
TABELAS = {"componentes": aba_componentes, "componentes_be": aba_componentes_be, "familias": aba_familias,
           "nao_tarifaveis": aba_nao_tarifaveis, "regulacao": aba_regulacao, "regulacao_mr": aba_regulacao_mr}
for nome, df in TABELAS.items():
    df = df.copy()
    for c in df.columns[df.dtypes == object]:
        df[c] = df[c].astype(str).replace({"nan": None, "None": None})
    df.to_parquet(DIR_SAIDA / f"cativo_{nome}.parquet", index=False)

# check against the management report: billed energy (tariff lines plus the non-tariff lines that carry energy,
# CNR / TOI and lines without tariff) and revenue as the report defines it
# for the captives (tariff revenue + flag + demand overrun + taxes), by class
def _classe(s):
    return s.replace({"Residencial Baixa Renda": "Residencial"})
_sim = aba_componentes[aba_componentes["Tarifável?"] == "SIM"]
_nt = aba_nao_tarifaveis
_energia = pd.concat([_sim.groupby(_classe(_sim["Classe principal"]))["TOTAL CONSUMO"].sum(),
                      _nt.groupby(_classe(_nt["Classe principal"]))["Consumo TUSD (kWh)"].sum()]).groupby(level=0).sum()
_receita = pd.concat([_sim.groupby(_classe(_sim["Classe principal"]))["RECEITA DE FORNECIMENTO"].sum(),
                      _nt.groupby(_classe(_nt["Classe principal"]))["RECEITA DE FORNECIMENTO"].sum()]).groupby(level=0).sum()
conferencia_informe, campos_informe = informe_gestao.confere(
    "cativo", UF, REF, informe_gestao.localiza(DIR_INFORME, UF, REF), _energia, _receita)
if len(conferencia_informe):
    conferencia_informe.to_parquet(DIR_SAIDA / "cativo_conferencia_informe.parquet", index=False)

controle = pd.DataFrame([{
    "PROCESSO": "CATIVO", "SOURCE": SOURCE, "DISTRIBUIDORA": UF, "REFERENCIA": REF,
    "EXECUTADO_EM": dt.datetime.now().isoformat(timespec="seconds"),
    "BASES": f"{ARQ_DOC.name} | {ARQ_AGR.name} | {ARQ_CNR.name}",
    "DOCUMENTOS": int(out["N_DOCS"].sum()) + len(cnr), "DOCUMENTOS_CNR": len(cnr), "RECEITA_CNR_BRL": RECEITA_CNR,
    "RECEITA_BASE_BRL": RECEITA_BASE, "TOTAL_FAT_BRL": TOTAL_FAT_BASE, "RECEITA_TARIFAVEL_BRL": tarifavel, "RECEITA_NAO_TARIFAVEL_BRL": nao_tarifavel,
    "BLOCO1_TA_BRL": ident["CALCULADO_TA"].sum(), "AJUSTE_TARIFA_SOCIAL_BRL": ident["AJUSTE_TARIFA_SOCIAL_BRL"].sum(),
    "AJUSTE_IRRIGACAO_BRL": ident["AJUSTE_IRRIGACAO_BRL"].sum(), "AJUSTE_APE_BRL": 0.0, "AJUSTE_1A_PASSADA_BRL": 0.0,
    "AJUSTE_2A_PASSADA_BRL": ident["AJUSTE_2A_PASSADA_BRL"].sum(),
    "RESIDUO_NAO_AJUSTAVEL_BRL": ident["RESIDUO_NAO_AJUSTAVEL"].sum(),
    "BLOCO2_TA_BRL": B2["TA"].to_numpy().sum(),
    **{f"LINHAS_{n.upper()}": len(df) for n, df in TABELAS.items()},
    **{f"CONF_{i + 1}_DIF_BRL": v for i, v in enumerate(CONFERENCIAS.values())},
    "CONFERENCIAS_OK": OK,
    # incentivized-source discount (1st pass) x subsidy informed by the base: livres only
    "DESCONTO_1A_PASSADA_BRL": 0.0, "SUBSIDIO_INFORMADO_BRL": np.nan, "DIF_SUBSIDIO_BRL": np.nan, "SUBSIDIO_OK": None,
    **campos_informe,
}])
controle.to_parquet(DIR_SAIDA / "cativo_controle.parquet", index=False)

ARQ_EXCECOES.parent.mkdir(parents=True, exist_ok=True)
catalogo_inferencias.confere("Cativos", res_inf.index, INFERENCIAS_A_CONFIRMAR)
DP_SAMP = de_para_samp.le(ARQ_DE_PARA_SAMP)


def para_leitura(df):
    """Exception lists read by the billing team: SAMP codes replaced by the de-para description."""
    df = df.copy()
    df["Tipo de arquivo"] = de_para_samp.descreve(df["Tipo de arquivo"], DP_SAMP["tipo_arquivo"])
    df["Categoria tarifa"] = de_para_samp.descreve(df["Categoria tarifa"].astype(str).str.split("_SAMP").str[-1],
                                                   DP_SAMP["subgrupo_tarifa"])
    df["Classe/Sub-classe"] = de_para_samp.descreve(df["Classe/Sub-classe"], DP_SAMP["classe_consumo"])
    return df.rename(columns={"Categoria tarifa": "Subgrupo tarifário", "Classe/Sub-classe": "Classe de consumo"})



with pd.ExcelWriter(ARQ_EXCECOES) as xw:
    catalogo_inferencias.grava_leia_me(xw, "Cativos")
    res_exc.to_excel(xw, sheet_name="Resumo")
    res_inf.to_excel(xw, sheet_name="Resumo", startrow=len(res_exc) + 3)
    para_leitura(excecoes.head(1_000_000)).to_excel(xw, sheet_name="Docs não explicado", index=False)
    para_leitura(inferencias.head(1_000_000)).to_excel(xw, sheet_name="Inferências", index=False)
para_leitura(_conf[~_at]).astype({"Documento": "float64"}).to_parquet(ARQ_INFERENCIAS, index=False)
print(f"\ngravado: {DIR_SAIDA} ({', '.join(f'cativo_{n}' for n in list(TABELAS) + ['conferencia_informe', 'controle'])})")
print(f"gravado: {ARQ_EXCECOES}")
print(f"gravado: {ARQ_INFERENCIAS} ({int((~_at).sum()):,} documentos de BT com inferencia a confirmar)")
if max(len(excecoes), len(inferencias)) > 1_000_000:
    print(f"ATENCAO: {len(excecoes):,} linhas de excecao; a aba Documentos traz so as primeiras 1.000.000")


# %% [markdown]
# ## Passo 11 - Base cliente a cliente (base unica)
#
# Uma linha por documento (fatura) x dimensoes do Mercado Receita x tipo de linha (decisao de 14/12/2026), no
# layout comum aos livres (`3-Py/lib/base_por_fatura.py`). As linhas tarifaveis trazem o calculo (valor tarifa
# homologada, descontos, nao explicado e receita sem item tarifario) e os itens do Mercado Receita; as demais
# (ICMS, PIS, COFINS, bandeira, UD/ER, CNR e linhas sem tarifa) trazem so a receita. O demais BT entra em linhas
# agrupadas (sem numero de documento, com a quantidade de documentos). Somas: a base inteira = receita da base
# (Soma das Receitas, referencia do Informe de Gestao dos cativos); as linhas tarifaveis = `regulacao_mr`, coluna a
# coluna, e o nao explicado = o dos grupos (as saidas por grupo sao a soma desta base). Gravada em lotes em
# `cativos_por_fatura.parquet`.

# %%
import pyarrow as pa
import pyarrow.parquet as pq
import base_por_fatura as bpf  # noqa: E402

ARQ_POR_FATURA = DIR_SAIDA / bpf.ARQUIVO["Cativos"]
LINHAS_POR_LOTE = 100_000
# MR column of each item, per layer, as a matrix (items x MR columns): the same de-para of the regulacao_mr
MAPA_MR = {}
for _c in CAMADAS_REG:
    MAPA_MR[_c] = np.zeros((len(ITENS), len(ORDEM_MR)))
    for _k, _i in enumerate(ITENS):
        MAPA_MR[_c][_k, ORDEM_MR.index(COL_MR[f"{_c}|BL2|{_i}"])] = 1.0


DIF_DOCUMENTO = [0.0]           # largest difference between a document's tariff revenue and its calculation


def base_do(subconjunto):
    """Customer group of the base from the captive subset."""
    return pd.Series(subconjunto, dtype=object).astype(str).map(bpf.BASE_DO_SUBCONJUNTO).fillna(bpf.BASES[5])


def documentos_tarifaveis(d):
    """Tariff rows of the valued lines (all lines of each document in d), with the calculation and the MR items."""
    d = d.copy()
    d["QTD_TS"] = np.where(d["AJUSTE_TS"] != 0, d["QTD_VAL"], 0.0)
    d["QTD_IRR"] = d["QTD_VAL"] * d["PCT_IRRIGACAO"]
    w = pesos_scee(d)
    idx = pd.MultiIndex.from_frame(d[["VIGENCIA"] + CHAVE].astype(str))
    t = {c: TAR_ITENS.xs(c, level="CAMADA").reindex(idx).fillna(0.0).values * w for c in CAMADAS}
    ta = t["TA"].sum(axis=1)
    qb = (d["QTD_VAL"] - d["QTD_TS"] - d["QTD_IRR"]).to_numpy()
    pxq = qb * ta
    ids = d["ID"].to_numpy()
    pxq_doc = pd.Series(pxq).groupby(ids).transform("sum").to_numpy()
    rec_doc = pd.Series(d["REC"].to_numpy()).groupby(ids).transform("sum").to_numpy()
    ok = np.abs(pxq_doc) > 1e-9
    fator = np.where(ok, rec_doc / np.where(ok, pxq_doc, 1.0), 0.0)
    d[bpf.HOMOLOGADA] = d["QTD_VAL"].to_numpy() * ta
    d[bpf.TARIFA_SOCIAL] = -d["QTD_TS"].to_numpy() * ta
    d[bpf.IRRIGACAO] = -d["QTD_IRR"].to_numpy() * ta
    d[bpf.VALOR_APLICACAO] = pxq * fator
    d[bpf.NAO_EXPLICADO] = d[bpf.VALOR_APLICACAO] - pxq          # same rule as the groups (Passo 6)
    d[bpf.SEM_ITEM] = np.where(ok, 0.0, d["REC"])
    fecha = pd.Series(d[bpf.VALOR_APLICACAO].to_numpy() + d[bpf.SEM_ITEM].to_numpy() - d["REC"].to_numpy())
    DIF_DOCUMENTO[0] = max(DIF_DOCUMENTO[0], float(fecha.groupby(ids).sum().abs().max()))
    valores = sum(((qb * fator)[:, None] * t[c]) @ MAPA_MR[c] for c in CAMADAS_REG)
    d = identifica(d)
    d["DETALHE_MR"] = np.select([d["SCEE"].astype(str) != "", d["COL"].astype(str) == "cons_reservado_tusd"],
                                ["SCEE", "IRRIG./AQUIC."], NSA)
    d["AGENTE_MR"], d["OPCAO_MR"], d["ANOMES"] = NSA, "CATIVO", pd.Timestamp(f"{REF}-01")
    e = d["UNIDADE"].astype(str) == "MWh"
    d["D"] = np.where(e, 0.0, d["QTD_VAL"])
    d["TUSD_E"] = np.where(e, d["QTD_VAL"], 0.0)
    d["TE_E"] = np.where(d["SCEE"].astype(str) != "", 0.0, d["TUSD_E"])
    chaves = ["ID", "ORIGEM", "N_DOCS", "subconjunto"] + list(DIM_MR)
    for c in chaves:
        if c not in ("ANOMES", "N_DOCS"):
            d[c] = d[c].astype(str)
    num = ["D", "TUSD_E", "TE_E", "REC", bpf.VALOR_APLICACAO] + [c for c in bpf.CALCULO if c in d]
    x = pd.concat([d[chaves + num].reset_index(drop=True), pd.DataFrame(valores, columns=ORDEM_MR)], axis=1)
    x = x.groupby(chaves, sort=False, dropna=False).sum().reset_index()
    x["Tipo de linha"] = bpf.TARIFAVEL
    return x


def documentos_nao_tarifaveis():
    """Rows out of the tariff valuation, revenue only: taxes, tariff flag and UD/ER of every document (out), the
    CNR documents (revenue of energy and demand in the line CNR, the other columns in their own rows) and the
    tariff lines without tariff."""
    tipo_col = {"icms": "ICMS", "pis": "PIS", "cofins": "COFINS", "receita_bandeira": "Bandeira",
                **{r: "UD/ER" for r in ULTRAPASSAGEM.values()}}
    cab = ["opbel", "ORIGEM", "N_DOCS", "tipo_arquivo", "classe_consumo", "modal_tarifaria", "subgrupo_tarifa",
           "subconjunto", "CLASSE_GD"]
    partes = []
    for fonte, df in (("base", out), ("cnr", cnr)):
        for col, tipo in {**tipo_col, **({"RECEITA_CNR": "CNR"} if fonte == "cnr" else {})}.items():
            m = df[col].abs() > 1e-9
            if not m.any():
                continue
            p = df.loc[m, [c for c in cab if c in df]].copy()
            p["REC"], p["Tipo de linha"] = df.loc[m, col].to_numpy(), tipo
            p["TUSD_E"] = df.loc[m, "CONSUMO_CNR"].to_numpy() / 1000.0 if tipo == "CNR" else 0.0
            partes.append(p)
    st = lin[lin["T"].isna()]
    if len(st):
        p = st.groupby(["ID", "ORIGEM", "N_DOCS", "tipo_arquivo", "classe_consumo", "subgrupo_tarifa",
                        "subconjunto"], observed=True, dropna=False).agg(REC=("REC", "sum")).reset_index()
        p = p.rename(columns={"ID": "opbel"})
        _cab = out.drop_duplicates("opbel").set_index("opbel")
        p["modal_tarifaria"] = p["opbel"].map(_cab["modal_tarifaria"].astype(str)).to_numpy()
        p["CLASSE_GD"] = p["opbel"].map(_cab["CLASSE_GD"].astype(str)).to_numpy()
        p["Tipo de linha"], p["TUSD_E"] = "Sem tarifa", 0.0
        partes.append(p)
    x = pd.concat(partes, ignore_index=True)
    for c in x.columns[x.dtypes == "category"]:
        x[c] = x[c].astype(str)
    return x


def identifica_nao_tarifaveis(x):
    """Mercado Receita dimensions of a batch of the rows out of the tariff valuation."""
    x = x.copy()
    x["CLASSE_GD"] = x["CLASSE_GD"].astype(object).where(x["CLASSE_GD"].notna(), "").astype(str) \
        if "CLASSE_GD" in x else ""
    x["N_DOCS"] = x["N_DOCS"].fillna(1).astype("int64")
    x["ORIGEM"] = x["ORIGEM"].astype(object).where(x["ORIGEM"].notna(), "DOCUMENTO").astype(str)
    x = identifica(x)
    sg = x["subgrupo_tarifa"].astype(str).map(lambda c: SUBGRUPOS.get(c, (None,) * 4))
    attrs = pd.DataFrame(sg.tolist(), index=x.index, columns=["SUBGRUPO", "CLASSE", "SUBCLASSE", "SOCIAL"])
    x = pd.concat([x, attrs], axis=1)
    x["MODALIDADE"] = x["modal_tarifaria"].astype(str).map(MODALIDADES)
    x.loc[x["Tipo de linha"] == "CNR", "TIPO_MERCADO"] = "Regular"
    x["INFERENCIA"] = np.where(x["Tipo de linha"] == "CNR", INF_CNR, "")
    x["DETALHE_MR"], x["AGENTE_MR"], x["POSTO"], x["OPCAO_MR"] = NSA, NSA, NSA, "CATIVO"
    x["ANOMES"] = pd.Timestamp(f"{REF}-01")
    x["ID"] = x["opbel"]
    return x


def no_layout(x):
    """Common layout of the base (3-Py/lib/base_por_fatura.py)."""
    x = x.copy()
    doc = x["ORIGEM"].astype(str) == "DOCUMENTO"
    x["Documento"] = pd.Series(np.where(doc, x["ID"].astype(str), None), index=x.index, dtype="string")
    x = x.rename(columns={**DIM_MR, "ORIGEM": "Origem", "N_DOCS": "Qtd. documentos", "subconjunto": "Subconjunto",
                          "REC": bpf.RECEITA})
    x["Processo"], x["Source"], x["Distribuidora"] = "Cativos", SOURCE, UF
    x["Base"] = base_do(x["Subconjunto"]).to_numpy()
    return bpf.padroniza(x, ORDEM_MR)


# tariff rows in batches without breaking a document (all its lines in the same batch), then the other rows
_val = lin[lin["T"].notna()].sort_values("ID", kind="stable").reset_index(drop=True)
_por_id = _val.groupby("ID", sort=False).size()
_lote_id = (_por_id.cumsum().to_numpy() - 1) // LINHAS_POR_LOTE
_lote = np.repeat(_lote_id, _por_id.to_numpy())
_tot, _tot_tipo = {}, {}
_escritor, _esquema, _linhas_doc, _dif_linhas = None, None, 0, 0.0


def _grava(x):
    """Write a batch and keep the totals for the checks."""
    global _escritor, _esquema, _linhas_doc, _dif_linhas
    tab = pa.Table.from_pandas(x, preserve_index=False) if _esquema is None else \
        pa.Table.from_pandas(x, schema=_esquema, preserve_index=False)
    if _escritor is None:
        _esquema = tab.schema
        _escritor = pq.ParquetWriter(ARQ_POR_FATURA, _esquema)
    _escritor.write_table(tab)
    _linhas_doc += len(x)
    _dif_linhas = max(_dif_linhas, bpf.confere_linhas(x))
    tar = x["Tipo de linha"] == bpf.TARIFAVEL
    for c in bpf.QUANTIDADES + [bpf.RECEITA, bpf.VALOR_APLICACAO] + bpf.CALCULO + ORDEM_MR:
        _tot[c] = _tot.get(c, 0.0) + x.loc[tar, c].sum()
    for k, v in x.groupby("Tipo de linha")[bpf.RECEITA].sum().items():
        _tot_tipo[k] = _tot_tipo.get(k, 0.0) + v


for _k in np.unique(_lote):
    _grava(no_layout(documentos_tarifaveis(_val[_lote == _k])))
del _val
gc.collect()
_nt = documentos_nao_tarifaveis()
for _ini in range(0, len(_nt), LINHAS_POR_LOTE):
    _grava(no_layout(identifica_nao_tarifaveis(_nt.iloc[_ini:_ini + LINHAS_POR_LOTE])))
del _nt
gc.collect()
_escritor.close()

# checks: whole base = revenue of the base; tariff rows = regulacao_mr (column by column) and groups
_rec_total = sum(_tot_tipo.values())
CONF_DOC = {"base inteira x receita da base (Soma das Receitas)": _rec_total - RECEITA_BASE,
            "tarifaveis: receita x regulacao_mr": _tot[bpf.RECEITA] - aba_regulacao_mr["RECEITA DE FORNECIMENTO"].sum(),
            "tarifaveis: D x regulacao_mr": _tot["D"] - aba_regulacao_mr["D"].sum(),
            "tarifaveis: TUSD_E x regulacao_mr": _tot["TUSD_E"] - aba_regulacao_mr["TUSD_E"].sum(),
            "tarifaveis: TE_E x regulacao_mr": _tot["TE_E"] - aba_regulacao_mr["TE_E"].sum(),
            "tarifaveis: itens do MR x regulacao_mr (maior coluna)":
                max(abs(_tot[c] - aba_regulacao_mr[c].sum()) for c in ORDEM_MR),
            "nao explicado x grupos": _tot[bpf.NAO_EXPLICADO] - ident["AJUSTE_2A_PASSADA_BRL"].sum(),
            "receita sem item tarifario x grupos": _tot[bpf.SEM_ITEM] - ident["RESIDUO_NAO_AJUSTAVEL"].sum(),
            "calculo x valor a tarifa de aplicacao (maior linha)": _dif_linhas,
            "valor a tarifa de aplicacao + sem item x receita (maior documento)": DIF_DOCUMENTO[0]}
print(f"\nBase cliente a cliente: {_linhas_doc:,} linhas | nao explicado {_tot[bpf.NAO_EXPLICADO] / 1e6:,.2f} MR$ | "
      f"receita sem item tarifario {_tot[bpf.SEM_ITEM] / 1e6:,.2f} MR$")
print("  receita por tipo de linha (MR$): "
      + "; ".join(f"{k} {v / 1e6:,.2f}" for k, v in sorted(_tot_tipo.items(), key=lambda kv: -abs(kv[1]))))
for _k, _v in CONF_DOC.items():
    print(f"  {_k:.<60} diferenca {_v:,.6f}")
if max(abs(v) for v in CONF_DOC.values()) > TOL_CONFERENCIA:
    raise ValueError("base cliente a cliente nao confere com as saidas por grupo")
_antigo = DIR_SAIDA / "cativos_por_fatura_mr.parquet"      # name used until 14/12/2026
if _antigo.exists():
    _antigo.unlink()
print(f"gravado: {ARQ_POR_FATURA}")
