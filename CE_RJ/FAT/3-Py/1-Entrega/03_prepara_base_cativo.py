# %% [markdown]
# # Base dos cativos (SAMP de documentos): preparacao para o P x Q
#
# Le a base original do mes (`zisu_t_samp_m_dt`, csv ou zip) em blocos e grava tres bases em parquet
# (decisao de 01/12/2026; CNR em 10/12/2026), usadas pelo `04_pxq_cativo.py` (a leitura da base CNR no 04 ainda
# nao foi feita):
#
# | Base | Conteudo | Arquivo |
# |---|---|---|
# | Documento a documento | Subconjuntos 1 a 6 (GD, refaturamento, AT, baixa renda, consumo proprio, sem grandeza tarifavel), uma linha por documento, todas as colunas originais | `src/CAT/parquet/<UF>_cativo_<ref>_documento.parquet` |
# | Demais BT agrupado | Subconjunto 7, somado por tipo de arquivo, classe, modalidade, subgrupo e data do documento | `src/CAT/parquet/<UF>_cativo_<ref>_demais_bt_agrupado.parquet` |
# | CNR (TOI) | Subconjunto 8, documento a documento, todas as colunas originais mais `cnr_valor_inspecao`, `cnr_ligacao` e `cnr_reh` | `src/CAT/parquet/<UF>_cativo_<ref>_cnr.parquet` |
#
# Cada documento cai no primeiro subconjunto em que se encaixa (o CNR, subconjunto 8, e avaliado antes dos demais):
#
# | # | Subconjunto | Criterio |
# |---|---|---|
# | 1 | GD (BT e AT) | tipo_arquivo 03, 04, 08 a 13 |
# | 2 | Refaturamento (nao GD) | tipo_arquivo 02 |
# | 3 | Cativos AT (sem GD) | subgrupo_tarifa do grupo A |
# | 4 | Baixa renda | subgrupo_tarifa 2 a 19, 41, 45 a 48, 51, 57, 60 e 62 a 70 |
# | 5 | Consumo proprio | classe_consumo 8 |
# | 6 | Sem grandeza tarifavel | sem energia, demanda nem receita de energia ou demanda |
# | 7 | Demais cativos BT | o restante (agrupado) |
# | 8 | CNR (consumo nao registrado, TOI) | residuo do `total_fat` igual ao custo administrativo de inspecao (ver abaixo) |
#
# CNR: a fatura complementar de consumo nao registrado (REN 1.000, art. 595) traz o custo administrativo da
# inspecao (art. 597; item XVI da Tabela 5 das REH, `tbl/servicos_cobraveis.csv`), sem tributos. Assim, em
# `total_fat` - (receitas de energia e demanda + `receita_bandeira` + `icms` + `pis` + `cofins`) sobra exatamente
# esse valor. O documento e identificado quando o residuo fica a R$ 0,01 de um valor do item XVI da
# distribuidora (qualquer ligacao e vigencia das REH da tabela; TOI de inspecao anterior a 2025 nao e
# identificado ate a tabela incluir as REH anteriores). Inferencia pela base, regra de faturamento.
#
# Tipos de arquivo 05, 06 e 07 ficam fora (livres, ja na base SAMP LV, e outros). No agrupado, as tarifas
# aplicadas (`tarifa_*`) nao sao somadas (sao receita / quantidade) e `quantidade` vira a soma de consumidores.
# Converter em notebook, se necessario: `jupytext --to ipynb 03_prepara_base_cativo.py`.

# %% Parametros
import io
import os
import re
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(os.environ.get("PXQ_ROOT", r"C:\python_projects\claude\p_x_q"))
UF = os.environ.get("PXQ_UF", "RJ")               # CE or RJ
REF = os.environ.get("PXQ_REF", "2026-10")        # accounting month (AAAA-MM)

FAT = ROOT / "CE_RJ" / "FAT"
DIR_CAT = FAT / "src" / "CAT"
DIR_ENTRADA = DIR_CAT / "entrada"                 # original csv / zip of the month
DIR_PARQUET = DIR_CAT / "parquet"                 # working parquets (outputs of this script)
DIR_OUTROS = DIR_CAT / "outros"                   # other files (preparation summary)
# original base (csv, or a zip with one csv inside), whatever the name pattern of the delivery: a file with the
# distributor (CE or RJ as a separate token) and the month (AAAAMM, AAAA.MM or AAAA-MM) in the name, e.g.
# "RJ_FAT_Cativo_2026.10.csv" or "RJ_202608_SAMP_M_DT_Redsfhit.zip"; without one, the most recent IT zip
# "bt_br<uf>_zisu_t_samp_m_dt_*.zip" (no month in the name). The month is always checked against data_yyyymm
PADRAO_ZIP = f"bt_br{UF.lower()}_zisu_t_samp_m_dt_*.zip"
ARQ_DOC = DIR_PARQUET / f"{UF}_cativo_{REF}_documento.parquet"
ARQ_AGR = DIR_PARQUET / f"{UF}_cativo_{REF}_demais_bt_agrupado.parquet"
ARQ_CNR = DIR_PARQUET / f"{UF}_cativo_{REF}_cnr.parquet"
# service-charge table (Tabela 5 of the REH): item XVI = administrative cost of inspection (CNR / TOI)
ARQ_SERVICOS = FAT / "tbl" / "servicos_cobraveis.csv"
TOL_CNR = 0.011                                   # R$ tolerance between the residual and the table value
ARQ_RESUMO = DIR_OUTROS / f"{UF}_cativo_{REF}_preparacao_resumo.csv"
CHUNK = 300_000                                   # csv rows per block (memory)

TIPOS_EXCLUIDOS = {"05", "06", "07"}
TIPOS_GD = {"03", "04", "08", "09", "10", "11", "12", "13"}
TIPOS_REFAT_NAO_GD = {"02"}
SUBGRUPOS_AT = {"20", "21", "22", "23", "24", "25", "26", "27", "28", "29", "52", "53", "54", "55", "56", "58", "66"}
SUBGRUPOS_BAIXA_RENDA = {str(i) for i in range(2, 20)} | {"41", "45", "46", "47", "48", "51", "57", "60"} \
    | {str(i) for i in range(62, 71)}
CLASSE_CONSUMO_PROPRIO = {"8"}
TEXTO = ["mandt", "data", "opbel", "tipo_arquivo", "classe_consumo", "modal_tarifaria", "subgrupo_tarifa",
         "data_yyyymm"]
RECEITAS = ["receita_ponta", "receita_fponta", "receita_reservado", "receita_intermed", "receita_nsa",
            "receita_dem_ponta", "receita_dem_fponta", "receita_dem_nsa",
            "receita_ult_dem_ponta", "receita_ult_dem_fponta", "receita_ult_dem_nsa"]   # all revenue of energy and demand
GRANDEZAS = ["cons_ponta_tusd", "cons_fponta_tusd", "cons_reservado_tusd", "cons_intermed_tusd", "cons_nsa_tusd",
             "receita_ponta", "receita_fponta", "receita_reservado", "receita_intermed", "receita_nsa",
             "dem_ponta", "dem_fponta", "dem_nsa", "receita_dem_ponta", "receita_dem_fponta", "receita_dem_nsa"]
SUBCONJUNTOS = {1: "1_gd", 2: "2_refaturamento", 3: "3_at", 4: "4_baixa_renda", 5: "5_consumo_proprio",
                6: "6_sem_grandeza_tarifavel", 7: "7_demais_bt", 8: "8_cnr"}
# grouping keys of the "demais BT" base; the document date keeps the tariff period of readjustment months
CHAVES_AGRUPADO = ["data_yyyymm", "tipo_arquivo", "classe_consumo", "modal_tarifaria", "subgrupo_tarifa", "data"]


def arquivo_base():
    """Original base of the month: a csv / zip with distributor and month in the name, or the most recent IT zip."""
    mes = re.compile(rf"{REF[:4]}[.\-]?{REF[5:]}(?!\d)")
    uf = re.compile(rf"(?<![A-Z]){UF}(?![A-Z])")
    nomeados = [a for a in DIR_ENTRADA.iterdir() if a.suffix.lower() in (".csv", ".zip")
                and uf.search(a.name.upper()) and mes.search(a.name) and "preparacao_resumo" not in a.name]
    if nomeados:
        if len(nomeados) > 1:
            print(f"ATENCAO: {len(nomeados)} bases de {UF} {REF}: {[a.name for a in nomeados]}; usada a mais recente")
        return max(nomeados, key=lambda a: a.stat().st_mtime)
    zips = sorted(DIR_ENTRADA.glob(PADRAO_ZIP), key=lambda a: a.stat().st_mtime)
    if not zips:
        raise FileNotFoundError(f"base dos cativos de {UF} {REF} nao encontrada em {DIR_ENTRADA}")
    return zips[-1]


def separador_decimal(arq):
    """Decimal mark of the numbers in the file ("," or "."): extractions come both ways."""
    if arq.suffix.lower() == ".zip":
        with zipfile.ZipFile(arq) as z, z.open(z.namelist()[0]) as f:
            amostra = io.TextIOWrapper(f, encoding="utf-8", errors="ignore").read(200_000)
    else:
        with open(arq, encoding="utf-8", errors="ignore") as f:
            amostra = f.read(200_000)
    campos = [c for linha in amostra.splitlines()[1:-1] for c in linha.split(";") if not c.startswith('"')]
    virgula = sum(bool(re.fullmatch(r"-?\d+,\d+", c)) for c in campos)
    ponto = sum(bool(re.fullmatch(r"-?\d+\.\d+", c)) for c in campos)
    if virgula == ponto == 0:
        raise ValueError(f"{arq.name}: separador decimal nao identificado")
    return "," if virgula > ponto else "."


def valores_inspecao():
    """Administrative cost of inspection (item XVI, Tabela 5 of the REH) of the distributor, all connections and REH."""
    t = pd.read_csv(ARQ_SERVICOS, sep=";", decimal=",", encoding="utf-8-sig", dtype={"ITEM": str})
    t = t[(t["DISTRIBUIDORA"] == UF) & (t["ITEM"] == "XVI") & t["VALOR_R"].notna()].reset_index(drop=True)
    if t.empty:
        raise ValueError(f"item XVI de {UF} nao encontrado em {ARQ_SERVICOS}")
    return t


def identifica_cnr(ch, tabela):
    """CNR / TOI: the residual of total_fat after revenue, flag revenue and taxes equals an inspection cost value."""
    receita = ch[[c for c in RECEITAS if c in ch.columns]].sum(axis=1)
    residuo = (ch["total_fat"] - receita - ch["receita_bandeira"] - ch["icms"] - ch["pis"] - ch["cofins"]).round(2)
    valores = tabela["VALOR_R"].to_numpy()
    r = residuo.to_numpy()
    prox = np.abs(np.nan_to_num(r, nan=-1e9)[:, None] - valores[None, :]).argmin(axis=1)
    achou = np.abs(r - valores[prox]) <= TOL_CNR           # NaN residual never matches
    return pd.DataFrame({"cnr": achou,
                         "cnr_valor_inspecao": np.where(achou, valores[prox], np.nan),
                         "cnr_ligacao": np.where(achou, tabela["LIGACAO"].to_numpy()[prox], ""),
                         "cnr_reh": np.where(achou, tabela["REH"].to_numpy()[prox], "")}, index=ch.index)


def subconjunto(ch, cnr):
    """Subset number of each document: first rule that fits (CNR first)."""
    sem_grandeza = (ch[GRANDEZAS] == 0).all(axis=1)
    return np.select(
        [cnr, ch["tipo_arquivo"].isin(TIPOS_GD), ch["tipo_arquivo"].isin(TIPOS_REFAT_NAO_GD),
         ch["subgrupo_tarifa"].isin(SUBGRUPOS_AT), ch["subgrupo_tarifa"].isin(SUBGRUPOS_BAIXA_RENDA),
         ch["classe_consumo"].isin(CLASSE_CONSUMO_PROPRIO), sem_grandeza],
        [8, 1, 2, 3, 4, 5, 6], default=7)


# %% Leitura em blocos: documento a documento gravado direto; demais BT somado bloco a bloco
t0 = time.time()
arq = arquivo_base()
DECIMAL = separador_decimal(arq)
print(f"base: {arq.name} (decimal '{DECIMAL}')")
TABELA_CNR = valores_inspecao()
print(f"CNR: {len(TABELA_CNR)} valores do item XVI de {UF} em {ARQ_SERVICOS.name}")
escritor_doc, partes_agr, partes_cnr, resumo = None, [], [], []
for ch in pd.read_csv(arq, sep=";", decimal=DECIMAL, thousands="." if DECIMAL == "," else None, dtype={c: str for c in TEXTO}, chunksize=CHUNK):
    # codes come with leading zeros in some extractions ("01") and without in others ("1"): file type
    # always with two digits, the other codes without leading zeros
    ch["tipo_arquivo"] = ch["tipo_arquivo"].str.strip().str.zfill(2)
    for c in ["classe_consumo", "modal_tarifaria", "subgrupo_tarifa"]:
        v = ch[c].str.strip().str.lstrip("0")
        ch[c] = v.mask(v == "", "0")
    meses = set(ch["data_yyyymm"].unique())
    if meses != {REF.replace("-", "")}:
        raise ValueError(f"base com mes contabil diferente de {REF}: {sorted(meses)}")
    ch = ch[~ch["tipo_arquivo"].isin(TIPOS_EXCLUIDOS)].copy()
    num = [c for c in ch.columns if c not in TEXTO]
    ch[num] = ch[num].astype("float64")
    cnr = identifica_cnr(ch, TABELA_CNR)
    ch["subconjunto"] = pd.Series(subconjunto(ch, cnr["cnr"].to_numpy()), index=ch.index).map(SUBCONJUNTOS)
    resumo.append(ch.groupby("subconjunto").agg(documentos=("opbel", "size"), total_fat=("total_fat", "sum")))

    partes_cnr.append(ch[ch["subconjunto"] == SUBCONJUNTOS[8]].join(
        cnr[["cnr_valor_inspecao", "cnr_ligacao", "cnr_reh"]]))
    doc = ch[~ch["subconjunto"].isin([SUBCONJUNTOS[7], SUBCONJUNTOS[8]])]
    tabela = pa.Table.from_pandas(doc, preserve_index=False)
    if escritor_doc is None:
        escritor_doc = pq.ParquetWriter(ARQ_DOC, tabela.schema)
    escritor_doc.write_table(tabela.cast(escritor_doc.schema))

    bt = ch[ch["subconjunto"] == SUBCONJUNTOS[7]]
    somar = [c for c in num if not c.startswith("tarifa_")]
    partes_agr.append(bt.groupby(CHAVES_AGRUPADO).agg(**{c: (c, "sum") for c in somar},
                                                      qtd_documentos=("opbel", "size")))
escritor_doc.close()

# blocks may split one group: sum again
agr = pd.concat(partes_agr).groupby(level=CHAVES_AGRUPADO).sum().reset_index()
agr["subconjunto"] = SUBCONJUNTOS[7]
agr.to_parquet(ARQ_AGR, index=False)
cnr_df = pd.concat(partes_cnr).reset_index(drop=True)
cnr_df.to_parquet(ARQ_CNR, index=False)

# %% Resumo e conferencia
res = pd.concat(resumo).groupby(level=0).sum()
res.index.name = "Subconjunto"
res["base"] = np.select([res.index == SUBCONJUNTOS[7], res.index == SUBCONJUNTOS[8]], ["agrupado", "cnr"], "documento")
res["total_fat (MR$)"] = res.pop("total_fat") / 1e6
res.loc["Total"] = [res["documentos"].sum(), "", res["total_fat (MR$)"].sum()]
print(res.round(2).to_string())

doc_lido = pq.read_table(ARQ_DOC, columns=["total_fat"]).column("total_fat").to_numpy().sum()
dif = abs(doc_lido + agr["total_fat"].sum() + cnr_df["total_fat"].sum() - res.loc["Total", "total_fat (MR$)"] * 1e6)
print(f"\nlinhas: documento {pq.ParquetFile(ARQ_DOC).metadata.num_rows:,} | agrupado {len(agr):,} "
      f"(de {int(agr['qtd_documentos'].sum()):,} documentos) | cnr {len(cnr_df):,}")
if len(cnr_df):
    c = cnr_df.groupby(["cnr_reh", "cnr_ligacao"]).agg(documentos=("opbel", "size"), total_fat=("total_fat", "sum"))
    c["total_fat (MR$)"] = c.pop("total_fat") / 1e6
    print("\nCNR por REH e ligacao:\n" + c.round(3).to_string())
else:
    print("\nATENCAO: nenhum documento CNR identificado")
print(f"conferencia total_fat (documento + agrupado + cnr x base): diferenca R$ {dif:,.2f}")
if dif > 0.01:
    raise ValueError("total_fat das duas bases nao fecha com a base original")
res.to_csv(ARQ_RESUMO, sep=";", decimal=",", encoding="utf-8-sig")
print(f"gravado: {ARQ_DOC}\ngravado: {ARQ_AGR}\ngravado: {ARQ_CNR}\ngravado: {ARQ_RESUMO} ({time.time() - t0:.0f} s)")
