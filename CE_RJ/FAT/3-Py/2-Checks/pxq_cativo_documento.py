# %% [markdown]
# # P x Q dos cativos documento a documento (RJ) - referencia de desenvolvimento
#
# Script de desenvolvimento, nao entregavel. Valoriza a base SAMP de documentos dos cativos
# (`zisu_t_samp_m_dt`) documento a documento e simula a extracao agrupada proposta para a TI
# (AT, GD e refaturamento cliente a cliente; demais BT agrupado por tipo de arquivo, classe, modalidade,
# subgrupo e data do documento, mais a faixa de consumo na baixa renda; desenho de 29/11/2026),
# para medir se o agrupamento altera o resultado. Decisao de 27/11/2026 no `sessions.md`.
#
# Saidas (em `CE_RJ/FAT/2-Checks/pxq_cativo_documento/`):
# - `base_documento_<UF>_<ref>.parquet`: uma linha por documento (referencia);
# - `comparacao_<UF>_<ref>.xlsx` (+ `.parquet`): documento a documento x agrupado, por grupo e por item;
# - `excecoes_cativo_<UF>_<ref>.xlsx`: documentos com inferencia ou fora da regra.
#
# Valores monetarios em MR$ nas planilhas; energia em MWh; demanda em MW (a tarifa de demanda e em R$/kW).
# Converter em notebook, se necessario: `jupytext --to ipynb pxq_cativo_documento.py`.

# %% [markdown]
# ## Passo 0 - Parametros

# %%
import gc
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(os.environ.get("PXQ_ROOT", r"C:\python_projects\claude\p_x_q"))
UF = "RJ"
REF = "2026-10"                                   # accounting month (AAAA-MM)

FAT = ROOT / "CE_RJ" / "FAT"
ARQ_BASE_CSV = FAT / "src" / "CAT" / "entrada" / f"{UF}_FAT_Cativo_{REF[:4]}.{REF[5:]}.csv"
ARQ_BASE_PARQUET = FAT / "src" / "CAT" / "parquet" / f"{UF}_FAT_Cativo_{REF[:4]}.{REF[5:]}.parquet"   # cache of the csv
ARQ_TARIFA_LONG = ROOT / "common" / "tbl" / "tarifas" / "tarifa_long.csv"
DIR_SAIDA = FAT / "2-Checks" / "pxq_cativo_documento"

CHUNK = 500_000                                   # csv rows per block (memory)
CHUNK_VALORIZA = 100_000                          # documents valued per block (memory)

# SAMP file types (de-para SAMP, sheet "ARQUIVO DE PARA")
TIPOS_EXCLUIDOS = {"05", "06", "07"}              # free customers (already in SAMP LV) and others
TIPOS_REFAT = {"02", "04", "09", "11", "13"}
TIPOS_GD = {"03", "04", "08", "09", "10", "11", "12", "13"}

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

# grouped extraction (design of 29/11/2026): low-income consumption bands per document, kWh. The limits
# include the free band of the Tarifa Social (80) and the discounted band of the Desconto Social (120),
# so every document of a group falls on the same side of each band limit
FAIXAS_CONSUMO_KWH = [-np.inf, 30, 80, 100, 120, 220, np.inf]
ROTULOS_FAIXA = ["000-030", "031-080", "081-100", "101-120", "121-220", "221+"]
# low income one row per document instead of grouped by band (scenario switch, development only)
BAIXA_RENDA_INDIVIDUAL = os.environ.get("PXQ_BR_INDIVIDUAL", "0") == "1"
# subsets of the base (decision of 29/11/2026, same rules as 3-Py/1-Entrega/03_prepara_base_cativo.py)
SUBGRUPOS_AT_SAMP = {"20", "21", "22", "23", "24", "25", "26", "27", "28", "29", "52", "53", "54", "55",
                     "56", "58", "66"}
SUBGRUPOS_BAIXA_RENDA = {str(i) for i in range(2, 20)} | {"41", "45", "46", "47", "48", "51", "57", "60"} \
    | {str(i) for i in range(62, 71)}

# %% [markdown]
# ## Passo 1 - Ler a base (csv em blocos -> parquet)
#
# A base completa nao cabe em memoria como texto. Le em blocos so as colunas usadas, descarta os tipos
# de arquivo excluidos e grava um parquet, reaproveitado nas execucoes seguintes.

# %%
COD = ["opbel", "data", "tipo_arquivo", "classe_consumo", "modal_tarifaria", "subgrupo_tarifa"]
ENERGIA = {"cons_ponta_tusd": "receita_ponta", "cons_fponta_tusd": "receita_fponta",
           "cons_intermed_tusd": "receita_intermed", "cons_reservado_tusd": "receita_reservado",
           "cons_nsa_tusd": "receita_nsa"}
DEMANDA = {"dem_ponta": "receita_dem_ponta", "dem_fponta": "receita_dem_fponta", "dem_nsa": "receita_dem_nsa"}
NAO_TARIFAVEIS = ["receita_ult_dem_ponta", "receita_ult_dem_fponta", "receita_ult_dem_nsa",
                  "receita_bandeira", "icms", "pis", "cofins"]
NUM = list(ENERGIA) + list(ENERGIA.values()) + list(DEMANDA) + list(DEMANDA.values()) \
      + NAO_TARIFAVEIS + ["total_fat", "quantidade"]


def le_base():
    """Captive document base, one row per document (opbel), without the excluded file types."""
    if ARQ_BASE_PARQUET.exists() and ARQ_BASE_PARQUET.stat().st_mtime > ARQ_BASE_CSV.stat().st_mtime:
        # self_destruct releases the Arrow buffers as columns are converted (about half the memory)
        tabela = pq.read_table(ARQ_BASE_PARQUET)
        df = tabela.to_pandas(split_blocks=True, self_destruct=True)
        del tabela
        pa.default_memory_pool().release_unused()
        return df
    blocos = []
    for ch in pd.read_csv(ARQ_BASE_CSV, sep=";", decimal=",", thousands=".", usecols=COD + NUM,
                          dtype={c: str for c in COD}, chunksize=CHUNK):
        ch = ch[~ch["tipo_arquivo"].isin(TIPOS_EXCLUIDOS)].copy()
        ch["opbel"] = ch["opbel"].astype("int64")
        ch["data"] = pd.to_datetime(ch["data"], format="%Y%m%d")
        for c in ["tipo_arquivo", "classe_consumo", "modal_tarifaria", "subgrupo_tarifa"]:
            ch[c] = ch[c].astype("category")
        ch[NUM] = ch[NUM].astype("float64")
        blocos.append(ch)
    base = pd.concat(blocos, ignore_index=True)
    for c in ["tipo_arquivo", "classe_consumo", "modal_tarifaria", "subgrupo_tarifa"]:
        base[c] = base[c].astype(str).astype("category")
    if base["opbel"].duplicated().any():
        raise ValueError("opbel duplicado na base")
    base.to_parquet(ARQ_BASE_PARQUET, index=False)
    return base


t0 = time.time()
base = le_base()
print(f"Base: {len(base):,} documentos, total_fat {base['total_fat'].sum() / 1e6:,.2f} MR$ "
      f"({time.time() - t0:.0f} s)")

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

cod = base[["subgrupo_tarifa", "modal_tarifaria"]].drop_duplicates()
sem_de_para = cod[~cod["subgrupo_tarifa"].isin(SUBGRUPOS) | ~cod["modal_tarifaria"].isin(MODALIDADES)]
print("Combinacoes de codigo sem de-para (vao para CHAVE SEM TARIFA):",
      sem_de_para.values.tolist() or "nenhuma")

# %% [markdown]
# ## Passo 3 - Tarifas homologadas
#
# `common/tbl/tarifas/tarifa_long.csv`, vigencias 2022 a 2026. Chave sem acessante e sem detalhe
# (cativo, fora do SCEE). A TA total (TUSD + TE) e usada na valorizacao documento a documento e na
# identificacao da vigencia; os 37 itens nas 4 camadas, no Passo 7.

# %%
tar = pd.read_csv(ARQ_TARIFA_LONG, sep=";", decimal=",", encoding="utf-8-sig", dtype={"VIGENCIA": str})
tar = tar[(tar["DISTRIBUIDORA"] == UF) & (tar["DETALHE"] == NSA) & (tar["ACESSANTE"] == NSA)]
ITENS = [c for c in tar.columns[tar.columns.get_loc("Total TE") + 1:] if c != "ORIGEM"]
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
print("Vigencias:", VIG["VIGENCIA"].tolist())


def vigencia_da_data(datas):
    """Vintage in force on each date (Series of datetimes)."""
    idx = np.searchsorted(VIG["VIGENCIA_INICIO"].values, datas.values, side="right") - 1
    if (idx < 0).any():
        raise ValueError("data anterior a primeira vigencia da tabela de tarifas")
    return pd.Series(VIG["VIGENCIA"].values[idx], index=datas.index)


# %% [markdown]
# ## Passo 4 - Desdobrar o documento em linhas (grandeza x posto)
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
                           "subgrupo_tarifa"]], attrs], axis=1)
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
# Faturamento: vigencia da data do documento. Refaturamento: vigencia cuja valorizacao fica mais perto
# da receita, dentro de `TOL_VIGENCIA`; sem nenhuma, a regra default e o documento vai para as excecoes.
#
# Tarifa Social (67 e 68): a base mostra documentos com a faixa gratuita (receita = energia acima de
# 80 kWh x tarifa da Tarifa Social) e documentos sem ela (toda a energia na tarifa Baixa Renda). Os dois
# regimes sao candidatos, como as vigencias, mais um terceiro: o Desconto Social (120 kWh na faixa 01 do
# Desconto Social, o resto na Residencial), que explica a maior parte dos documentos 68 fora da faixa.
# Os regimes diferentes da faixa gratuita vao para as excecoes, para confirmacao da area.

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
    lin["QTD_VAL"] = lin["QTD"]
    lin["CONSUMO_MIN_INFERIDO"] = 0.0
    # GD minimum billing (BT energy, outside the social bands)
    gd = lin["tipo_arquivo"].isin(TIPOS_GD) & (lin["GRANDEZA"] == "ENERGIA") \
        & lin["SUBGRUPO"].str.startswith("B").fillna(False) & (lin["FAIXA"] == "") & (lin["T"] > 0)
    e_rev = lin["REC"] / lin["T"]                                       # MWh implied by revenue
    lin["MINIMO_APLICADO"] = False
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
    return lin


COLS_LINHA = ["ID", "N_DOCS", "tipo_arquivo", "SUBGRUPO", "MODALIDADE", "CLASSE", "SUBCLASSE", "SOCIAL",
              "GRANDEZA", "POSTO", "UNIDADE", "VIGENCIA", "FAIXA", "QTD", "REC", "T", "QTD_VAL",
              "CONSUMO_MIN_INFERIDO", "GD_RECEITA_SEM_ENERGIA", "BLOCO1_TA", "AJUSTE_TS"]
TEXTO_LINHA = ["tipo_arquivo", "SUBGRUPO", "MODALIDADE", "CLASSE", "SUBCLASSE", "SOCIAL", "GRANDEZA",
               "POSTO", "UNIDADE", "VIGENCIA", "FAIXA"]


def valoriza(docs):
    """Value documents (or groups) in blocks of CHUNK_VALORIZA and pick the vintage.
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
                     _SEM_T=lin["T"].isna(), _GD_SE=lin["GD_RECEITA_SEM_ENERGIA"])
    r = lin.groupby("ID", observed=True).agg(
        SUBGRUPO=("SUBGRUPO", "first"), MODALIDADE=("MODALIDADE", "first"), CLASSE=("CLASSE", "first"),
        SUBCLASSE=("SUBCLASSE", "first"), SOCIAL=("SOCIAL", "first"),
        ENERGIA_MWH=("_E", "sum"), CONSUMO_MIN_INFERIDO_MWH=("CONSUMO_MIN_INFERIDO", "sum"),
        DEMANDA_MW=("_D", "sum"), RECEITA_TARIFAVEL=("REC", "sum"), BLOCO1_TA=("BLOCO1_TA", "sum"),
        AJUSTE_TS=("AJUSTE_TS", "sum"), SEM_TARIFA=("_SEM_T", "any"), GD_RECEITA_SEM_ENERGIA=("_GD_SE", "any"))
    r["PXQ"] = r["BLOCO1_TA"] + r["AJUSTE_TS"]
    r["DIFERENCA"] = r["RECEITA_TARIFAVEL"] - r["PXQ"]
    return r


def valoriza_bloco(docs):
    """Value one block of documents (or groups) and pick the vintage and the Tarifa Social regime.

    Candidates per document: vintage (billing: the one of the document date; re-billing: every vintage)
    x Tarifa Social regime (TS documents only: with the free band up to 80 kWh, or without it, i.e. all
    energy at the Baixa Renda tariff). The candidate closest to the revenue within the tolerance wins;
    without one, the default (vintage of the rule, free band)."""
    lin = desdobra(docs)
    refat = lin["tipo_arquivo"].isin(TIPOS_REFAT)
    default = vigencia_da_data(lin["data"] - pd.DateOffset(months=MESES_DEFAULT_REFAT))
    lin["VIG_DATA"] = np.where(refat, default, vigencia_da_data(lin["data"]))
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
        REC=("REC", "sum"), BLOCO1=("BLOCO1_TA", "sum"), AJ=("AJUSTE_TS", "sum"), SEM_T=("_SEM_T", "any"))
    por["PXQ"] = por["BLOCO1"] + por["AJ"]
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
    ids["VIG_MOTIVO"] = np.where(~ids["REFAT"], "DATA DO DOCUMENTO",
                                 np.where(achou, "IDENTIFICADA PELA TARIFA", "DEFAULT (MES ANTERIOR)"))
    ids["REGIME_TS"] = np.where(~ids["TS"], "", np.where(achou, ids["REGIME"] + " (IDENTIFICADO)",
                                                         ids["REGIME"] + " (DEFAULT)"))
    esc = cand.merge(ids[["VIGENCIA", "REGIME"]].reset_index(), on=["ID", "VIGENCIA", "REGIME"])
    return esc, ids.drop(columns=["TS", "REGIME"])


# %% [markdown]
# ## Passo 6 - Referencia documento a documento
#
# Linhas nao tarifaveis, com os nomes da Receita Faturada de SP: UD/ER (ultrapassagem de demanda; a base dos
# cativos nao traz energia reativa), Bandeira, ICMS, PIS e COFINS, mais Outros = `total_fat` menos todas as
# colunas (decisao de 30/11/2026: a diferenca e tratada como Outros, nao como UD/ER).

# %%
def outros(docs):
    cols = list(ENERGIA.values()) + list(DEMANDA.values()) + NAO_TARIFAVEIS
    return docs["total_fat"] - docs[cols].sum(axis=1)


def subconjunto(docs):
    """Subset of each document: first rule that fits (same order as 03_prepara_base_cativo.py)."""
    grandezas = list(ENERGIA) + list(ENERGIA.values()) + list(DEMANDA) + list(DEMANDA.values())
    sem_grandeza = (docs[grandezas] == 0).all(axis=1)
    sg, tp = docs["subgrupo_tarifa"].astype(str), docs["tipo_arquivo"].astype(str)
    return np.select([tp.isin(TIPOS_GD), tp.eq("02"), sg.isin(SUBGRUPOS_AT_SAMP), sg.isin(SUBGRUPOS_BAIXA_RENDA),
                      docs["classe_consumo"].astype(str).eq("8"), sem_grandeza],
                     ["1_gd", "2_refaturamento", "3_at", "4_baixa_renda", "5_consumo_proprio",
                      "6_sem_grandeza_tarifavel"], default="7_demais_bt")


base["ID"] = base["opbel"]
base["N_DOCS"] = 1

# extraction simulated for the grouped scenario (Passo 7), built now so the full base can be released:
# AT and GD one row per document; other BT summed by the keys of the proposed SQL
eh_at = base["subgrupo_tarifa"].astype(str).map(lambda c: SUBGRUPOS.get(c, ("",))[0] or "").str.startswith("A")
# design of 29/11/2026: AT, GD and re-billing one row per document; other BT summed by the SQL keys,
# plus the document date (tariff period in readjustment months) and, for low income, the consumption band
eh_br = base["subgrupo_tarifa"].astype(str).isin(SUBGRUPOS_BAIXA_RENDA)
individual = eh_at | base["tipo_arquivo"].isin(TIPOS_GD) | base["tipo_arquivo"].isin(TIPOS_REFAT)
if BAIXA_RENDA_INDIVIDUAL:
    individual |= eh_br
kwh_doc = base[list(ENERGIA)].sum(axis=1)
base["faixa_consumo"] = np.where(eh_br, pd.cut(kwh_doc, FAIXAS_CONSUMO_KWH, labels=ROTULOS_FAIXA, right=True)
                                 .astype(str), "")
CHAVES_SQL = ["tipo_arquivo", "classe_consumo", "modal_tarifaria", "subgrupo_tarifa", "data", "faixa_consumo"]
base["SUBCONJUNTO"] = subconjunto(base)
agr = (base[~individual].groupby(CHAVES_SQL, observed=True)
       .agg(**{c: (c, "sum") for c in NUM}, N_DOCS=("opbel", "size"), SUBCONJUNTO=("SUBCONJUNTO", "first"),
            N_SUB=("SUBCONJUNTO", "nunique")).reset_index())
print(f"grupos com mais de um subconjunto: {int((agr.pop('N_SUB') > 1).sum())} "
      f"(so documentos sem grandeza tarifavel podem cair no grupo de outro subconjunto)")
agr["ID"] = -(np.arange(len(agr)) + 1)                     # negative IDs: groups
grp_docs = pd.concat([base[individual], agr], ignore_index=True)

# document header and non-tariff lines
out = base[["opbel", "data", "tipo_arquivo", "classe_consumo", "modal_tarifaria", "subgrupo_tarifa",
            "total_fat", "receita_bandeira", "icms", "pis", "cofins", "SUBCONJUNTO", "faixa_consumo"]].copy()
out["UD_ER"] = base[["receita_ult_dem_ponta", "receita_ult_dem_fponta", "receita_ult_dem_nsa"]].sum(axis=1)
out["OUTROS"] = out["total_fat"]
for c in list(ENERGIA.values()) + list(DEMANDA.values()) + NAO_TARIFAVEIS:   # column by column (memory)
    out["OUTROS"] -= base[c]
out["GRUPO_SQL"] = np.where(individual, "CLIENTE A CLIENTE", "AGRUPADO")

t0 = time.time()
lin_a, ids_a = valoriza(base)
del base
gc.collect()
print(f"Valorizacao documento a documento: {len(lin_a):,} linhas ({time.time() - t0:.0f} s)")
out = out.merge(ids_a.drop(columns=["REFAT", "VIG_DATA"]), left_on="opbel", right_index=True, how="left")
for c in ["SEM_TARIFA", "GD_RECEITA_SEM_ENERGIA"]:
    out[c] = out[c].astype("boolean").fillna(False).astype(bool)
for c in ["ENERGIA_MWH", "CONSUMO_MIN_INFERIDO_MWH", "DEMANDA_MW", "RECEITA_TARIFAVEL", "BLOCO1_TA",
          "AJUSTE_TS", "PXQ", "DIFERENCA"]:
    out[c] = out[c].fillna(0.0)                              # documents with non-tariff lines only

# exception reason (one per document, by priority)
fora = (out["DIFERENCA"].abs() > TOL_TARIFA * out["RECEITA_TARIFAVEL"].abs()) \
    & (out["DIFERENCA"].abs() >= VALOR_MINIMO_BRL)
out["MOTIVO"] = np.select(
    [out["SUBGRUPO"].astype(str).eq("") | out["MODALIDADE"].astype(str).eq("") | out["SEM_TARIFA"],
     out["VIG_MOTIVO"].eq("DEFAULT (MES ANTERIOR)") & out["RECEITA_TARIFAVEL"].abs().ge(VALOR_MINIMO_BRL),
     out["GD_RECEITA_SEM_ENERGIA"],
     out["SOCIAL"].astype(str).eq("BR_ANTIGA") & fora,
     out["tipo_arquivo"].isin(TIPOS_GD) & fora,
     out["REGIME_TS"].astype(str).str.startswith("SEM GRATUIDADE"),
     out["REGIME_TS"].astype(str).str.startswith("DESCONTO SOCIAL"),
     out["ENERGIA_MWH"].fillna(0).eq(0) & out["DEMANDA_MW"].fillna(0).eq(0)
     & out["RECEITA_TARIFAVEL"].abs().ge(VALOR_MINIMO_BRL),
     out["total_fat"].eq(0) & out["RECEITA_TARIFAVEL"].abs().ge(VALOR_MINIMO_BRL),
     fora,
     out["CONSUMO_MIN_INFERIDO_MWH"].fillna(0).ne(0)],
    ["CHAVE SEM TARIFA", "VIGENCIA NAO IDENTIFICADA (DEFAULT)", "GD: RECEITA SEM ENERGIA",
     "BAIXA RENDA ANTIGA (CASCATA NAO MODELADA)", "GD: TARIFA FORA DA FAIXA (COMPENSACAO NAO MODELADA)",
     "TARIFA SOCIAL SEM FAIXA GRATUITA (TARIFA BAIXA RENDA)",
     "SUBGRUPO DA TARIFA SOCIAL FATURADO COMO DESCONTO SOCIAL", "RECEITA SEM QUANTIDADE", "TOTAL_FAT ZERO COM RECEITA",
     "TARIFA APLICADA FORA DA FAIXA DA CHAVE", "GD: CONSUMO MINIMO INFERIDO"], default="")

# conference: tariff + non-tariff lines = total_fat, document by document
nao_tar = out[["receita_bandeira", "icms", "pis", "cofins", "UD_ER", "OUTROS"]].sum(axis=1)
dif = (out["RECEITA_TARIFAVEL"] + nao_tar - out["total_fat"]).abs().max()
print(f"Conferencia tarifavel + nao tarifavel = total_fat: diferenca maxima R$ {dif:.6f}")

# %% [markdown]
# ## Passo 7 - Itens, camadas e 2a passada (referencia e simulacao agrupada)
#
# Pela linearidade do P x Q, a abertura por item e exata no nivel da chave: quantidade valorizada
# somada por vigencia x chave, vezes a tarifa de cada item nas 4 camadas. A 2a passada fecha cada grupo
# (tipo de faturamento x GD x chave sem posto x vigencia) na receita, proporcionalmente a todos os itens
# e camadas (TA = BE + CVA + FIN se mantem).
#
# Simulacao agrupada: AT, GD e refaturamento cliente a cliente; demais BT somados por tipo de arquivo,
# classe, modalidade, subgrupo SAMP e data do documento, mais a faixa de consumo do documento na baixa
# renda, como no SQL proposto, e valorizados pelas mesmas regras.

# %%
TAR_ITENS = tar.set_index(["VIGENCIA", "CAMADA"] + CHAVE)[ITENS]
GRUPO = ["FATURAMENTO", "GD", "SUBGRUPO", "MODALIDADE", "CLASSE", "SUBCLASSE_GRUPO", "VIGENCIA"]


def abre_itens(lin, cenario):
    """Item x layer opening of the valued lines, closed on revenue by group (2nd pass)."""
    lin = lin[lin["T"].notna()].copy()
    lin["FATURAMENTO"] = np.where(lin["tipo_arquivo"].isin(TIPOS_REFAT), "REFATURAMENTO", "FATURAMENTO")
    lin["GD"] = lin["tipo_arquivo"].isin(TIPOS_GD)
    lin["SUBCLASSE_GRUPO"] = np.where(lin["SOCIAL"].fillna("").str.startswith("TS"), "Tarifa Social",
                                      np.where(lin["SOCIAL"].fillna("").str.startswith("DS"), "Desconto Social",
                                               lin["SUBCLASSE"]))
    lin["QTD_TS"] = np.where(lin["AJUSTE_TS"] != 0, lin["QTD_VAL"], 0.0)
    g = lin.groupby(GRUPO + ["SUBCLASSE", "POSTO", "UNIDADE"], dropna=False, observed=True).agg(
        QTD_VAL=("QTD_VAL", "sum"), QTD_TS=("QTD_TS", "sum"), REC=("REC", "sum"),
        MIN_INF=("CONSUMO_MIN_INFERIDO", "sum"), N_DOCS=("N_DOCS", "sum")).reset_index()
    blocos = []
    for camada in ["TA", "BE", "CVA", "FIN"]:
        t = TAR_ITENS.xs(camada, level="CAMADA").reindex(
            pd.MultiIndex.from_frame(g[["VIGENCIA"] + CHAVE])).fillna(0.0).values
        b1 = g["QTD_VAL"].values[:, None] * t
        aj = -g["QTD_TS"].values[:, None] * t
        blocos.append((camada, b1, aj))
    res = g[GRUPO + ["SUBCLASSE", "POSTO", "UNIDADE", "QTD_VAL", "MIN_INF", "REC"]].reset_index(drop=True)
    partes = [res]
    for camada, b1, aj in blocos:
        partes.append(pd.DataFrame(b1, columns=[f"{camada}|BL1|{i}" for i in ITENS]))
        partes.append(pd.DataFrame(aj, columns=[f"{camada}|AJTS|{i}" for i in ITENS]))
    res = pd.concat(partes, axis=1)
    # 2nd pass by group: factor = revenue / (block 1 + TS adjustment), same factor on every item and layer
    cols_ta = [f"TA|BL1|{i}" for i in ITENS] + [f"TA|AJTS|{i}" for i in ITENS]
    res["PXQ_TA"] = res[cols_ta].sum(axis=1)
    grp = res.groupby(GRUPO, dropna=False, observed=True)[["REC", "PXQ_TA"]].transform("sum")
    fator = np.where(grp["PXQ_TA"].abs() > 1e-9, grp["REC"] / grp["PXQ_TA"], np.nan)
    res["SEGUNDA_PASSADA"] = np.where(np.isnan(fator), 0.0, res["PXQ_TA"] * (fator - 1))
    res["RESIDUO_NAO_AJUSTAVEL"] = np.where(np.isnan(fator), res["REC"], 0.0)
    bl2 = {}
    for camada in ["TA", "BE", "CVA", "FIN"]:
        for i in ITENS:
            base_i = res[f"{camada}|BL1|{i}"] + res[f"{camada}|AJTS|{i}"]
            bl2[f"{camada}|BL2|{i}"] = np.where(np.isnan(fator), 0.0, base_i * fator)
    res = pd.concat([res, pd.DataFrame(bl2)], axis=1)
    res["CENARIO"] = cenario
    return res


itens_a = abre_itens(lin_a, "DOCUMENTO")

t0 = time.time()
lin_b, ids_b = valoriza(grp_docs)
itens_b = abre_itens(lin_b, "AGRUPADO")
print(f"Simulacao agrupada: {len(grp_docs):,} linhas de extracao ({len(agr):,} grupos BT), "
      f"{time.time() - t0:.0f} s")

# %% [markdown]
# ## Passo 8 - Comparacao e gravacao

# %%
DIR_SAIDA.mkdir(parents=True, exist_ok=True)
MR = 1e6


def resumo(itens, lin, ids, n_ext):
    ta_bl1 = itens[[f"TA|BL1|{i}" for i in ITENS]].to_numpy().sum()
    ta_aj = itens[[f"TA|AJTS|{i}" for i in ITENS]].to_numpy().sum()
    sp = itens.groupby(GRUPO, dropna=False, observed=True)["SEGUNDA_PASSADA"].sum()
    d = {
        "Linhas de extracao": n_ext,
        "Receita tarifavel (MR$)": itens["REC"].sum() / MR,
        "Energia valorizada (MWh)": itens.loc[itens["UNIDADE"] == "MWh", "QTD_VAL"].sum(),
        "Consumo minimo inferido (MWh)": itens["MIN_INF"].sum(),
        "Bloco 1 TA (MR$)": ta_bl1 / MR,
        "Ajuste Tarifa Social (MR$)": ta_aj / MR,
        "2a passada liquida (MR$)": itens["SEGUNDA_PASSADA"].sum() / MR,
        "2a passada bruta por grupo (MR$)": sp.abs().sum() / MR,
        "Residuo nao ajustavel (MR$)": itens["RESIDUO_NAO_AJUSTAVEL"].sum() / MR,
        "Refaturamento: vigencia identificada (linhas de extracao)":
            int((ids["VIG_MOTIVO"] == "IDENTIFICADA PELA TARIFA").sum()),
        "Refaturamento: vigencia default (linhas de extracao)": int((ids["VIG_MOTIVO"] == "DEFAULT (MES ANTERIOR)").sum()),
        "Tarifa Social sem faixa gratuita (linhas de extracao)":
            int(ids["REGIME_TS"].astype(str).str.startswith("SEM GRATUIDADE").sum()),
        "Subgrupo da Tarifa Social faturado como Desconto Social (linhas de extracao)":
            int(ids["REGIME_TS"].astype(str).str.startswith("DESCONTO SOCIAL").sum()),
    }
    for camada in ["TA", "BE", "CVA", "FIN"]:
        d[f"Bloco 2 {camada} (MR$)"] = itens[[f"{camada}|BL2|{i}" for i in ITENS]].to_numpy().sum() / MR
    return pd.Series(d)


res_a = resumo(itens_a, lin_a, ids_a, len(out))
res_b = resumo(itens_b, lin_b, ids_b, len(grp_docs))
comp = pd.DataFrame({"Documento a documento": res_a, "Agrupado": res_b})
comp["Diferenca"] = comp["Agrupado"] - comp["Documento a documento"]
# document-level gross difference (what grouping can hide)
comp.loc["2a passada bruta por documento (MR$)"] = [out["DIFERENCA"].abs().sum() / MR, np.nan, np.nan]
print(comp.round(3).to_string())

# by subset: tariff revenue down to the 2nd pass, per extraction line, in both scenarios
SUB_ID_DOC = out.set_index("opbel")["SUBCONJUNTO"]
SUB_ID_AGR = grp_docs.set_index("ID")["SUBCONJUNTO"]
def por_subconjunto(ids, sub_id):
    r = ids[["RECEITA_TARIFAVEL", "BLOCO1_TA", "AJUSTE_TS", "PXQ", "DIFERENCA"]].copy()
    r["DIFERENCA_ABS"] = r["DIFERENCA"].abs()
    r["LINHAS"] = 1
    r = r.groupby(sub_id.reindex(r.index).values).sum()
    r.loc["Total"] = r.sum()
    r[r.columns[:-1]] /= MR
    return r.rename(columns={"DIFERENCA": "2A_PASSADA_LIQ", "DIFERENCA_ABS": "2A_PASSADA_BRUTA"})
ps = por_subconjunto(ids_a, SUB_ID_DOC).join(por_subconjunto(ids_b, SUB_ID_AGR), lsuffix="_DOC", rsuffix="_AGR")
for c in ["RECEITA_TARIFAVEL", "BLOCO1_TA", "AJUSTE_TS", "PXQ", "2A_PASSADA_LIQ", "2A_PASSADA_BRUTA"]:
    ps[f"DIF_{c}"] = ps[f"{c}_AGR"] - ps[f"{c}_DOC"]
print(ps[[c for c in ps.columns if c.startswith(("LINHAS", "DIF_"))]].round(3).to_string())

# by group without the vintage (vintage may differ between scenarios)
GRUPO_CMP = [c for c in GRUPO if c != "VIGENCIA"]
def por_grupo(itens):
    g = itens.groupby(GRUPO_CMP, dropna=False, observed=True)
    r = g.agg(REC=("REC", "sum"), QTD_VAL=("QTD_VAL", "sum"), SEGUNDA_PASSADA=("SEGUNDA_PASSADA", "sum"))
    for camada in ["TA", "BE", "CVA", "FIN"]:
        r[f"BL2_{camada}"] = g.apply(lambda x: x[[f"{camada}|BL2|{i}" for i in ITENS]].to_numpy().sum(),
                                     include_groups=False)
    return r / [MR, 1, MR, MR, MR, MR, MR]
pg = por_grupo(itens_a).join(por_grupo(itens_b), lsuffix="_DOC", rsuffix="_AGR", how="outer").fillna(0.0)
for c in ["REC", "SEGUNDA_PASSADA", "BL2_BE", "BL2_CVA", "BL2_FIN"]:
    pg[f"DIF_{c}"] = pg[f"{c}_AGR"] - pg[f"{c}_DOC"]
pg = pg.reset_index().sort_values("DIF_SEGUNDA_PASSADA", key=np.abs, ascending=False)

# by item and layer, block 2
pi = pd.DataFrame({
    "Documento a documento": {f"{c}|{i}": itens_a[f"{c}|BL2|{i}"].sum() / MR for c in ["TA", "BE", "CVA", "FIN"] for i in ITENS},
    "Agrupado": {f"{c}|{i}": itens_b[f"{c}|BL2|{i}"].sum() / MR for c in ["TA", "BE", "CVA", "FIN"] for i in ITENS}})
pi["Diferenca"] = pi["Agrupado"] - pi["Documento a documento"]
pi.index = pd.MultiIndex.from_tuples([tuple(k.split("|")) for k in pi.index], names=["CAMADA", "ITEM"])

arq_base = DIR_SAIDA / f"base_documento_{UF}_{REF}.parquet"
out.to_parquet(arq_base, index=False)
itens_a.to_parquet(DIR_SAIDA / f"itens_documento_{UF}_{REF}.parquet", index=False)
itens_b.to_parquet(DIR_SAIDA / f"itens_agrupado_{UF}_{REF}.parquet", index=False)

arq_cmp = DIR_SAIDA / f"comparacao_{UF}_{REF}.xlsx"
leia = pd.DataFrame({"Aba": ["Resumo", "Por_subconjunto", "Por_grupo", "Por_item"], "Conteudo": [
    "Totais dos dois cenarios (MR$, MWh) e diferenca. 2a passada bruta por documento: soma do modulo da "
    "diferenca receita - P x Q de cada documento (so no cenario documento a documento)",
    "Por subconjunto da base: linhas de extracao, receita tarifavel, bloco 1, ajuste da Tarifa Social, "
    "P x Q e 2a passada (liquida e bruta por linha de extracao) nos dois cenarios e diferenca (MR$)",
    "Por tipo de faturamento x GD x chave sem posto (sem vigencia): receita, energia valorizada, 2a passada "
    "e bloco 2 por camada nos dois cenarios, ordenado pela diferenca da 2a passada",
    "Bloco 2 por item e camada nos dois cenarios (MR$)"]})
with pd.ExcelWriter(arq_cmp) as xw:
    leia.to_excel(xw, sheet_name="Leia-me", index=False)
    comp.to_excel(xw, sheet_name="Resumo")
    ps.to_excel(xw, sheet_name="Por_subconjunto")
    pg.to_excel(xw, sheet_name="Por_grupo", index=False)
    pi.to_excel(xw, sheet_name="Por_item")

exc = out[out["MOTIVO"] != ""].copy()
exc["TARIFA_IMPLICITA_R$/MWh"] = np.where(exc["ENERGIA_MWH"].fillna(0) != 0,
                                          exc["RECEITA_TARIFAVEL"] / exc["ENERGIA_MWH"], np.nan)
res_exc = exc.groupby("MOTIVO", observed=True).agg(Documentos=("opbel", "size"),
                                    Receita_tarifavel_MR=("RECEITA_TARIFAVEL", "sum"),
                                    Receita_abs_MR=("RECEITA_TARIFAVEL", lambda s: s.abs().sum()),
                                    Diferenca_liq_MR=("DIFERENCA", "sum"),
                                    Diferenca_abs_MR=("DIFERENCA", lambda s: s.abs().sum()))
res_exc[res_exc.columns[1:]] /= MR
arq_exc = FAT / "2-Checks" / "lista_excecoes" / f"excecoes_cativo_{UF}_{REF}.xlsx"
with pd.ExcelWriter(arq_exc) as xw:
    res_exc.to_excel(xw, sheet_name="Resumo")
    exc.head(1_000_000).to_excel(xw, sheet_name="Documentos", index=False)

print(f"\ngravado: {arq_base}\ngravado: {arq_cmp}\ngravado: {arq_exc}")
print(res_exc.round(3).to_string())
