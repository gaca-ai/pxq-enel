# %% [markdown]
# # Base dos cativos (SAMP de documentos) separada em subconjuntos
#
# Le a base completa em blocos e grava um parquet por subconjunto, com todas as colunas originais.
# Cada documento cai no primeiro subconjunto em que se encaixa (decisao de 29/11/2026):
#
# | # | Subconjunto | Criterio |
# |---|---|---|
# | 1 | GD (BT e AT) | tipo_arquivo 03, 04, 08 a 13 |
# | 2 | Refaturamento (nao GD) | tipo_arquivo 02 |
# | 3 | Cativos AT (sem GD) | subgrupo_tarifa do grupo A |
# | 4 | Baixa renda | subgrupo_tarifa 2 a 19, 41, 45 a 48, 51, 57, 60 e 62 a 70 |
# | 5 | Consumo proprio | classe_consumo 8 |
# | 6 | Sem grandeza tarifavel | sem energia, demanda nem receita de energia ou demanda |
# | 7 | Demais cativos BT | o restante |
#
# Tipos de arquivo 05, 06 e 07 ficam fora (livres e outros). Converter em notebook, se necessario:
# `jupytext --to ipynb separa_subconjuntos_cativo.py`.

# %% Parametros
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(os.environ.get("PXQ_ROOT", r"C:\python_projects\claude\p_x_q"))
UF, REF = "RJ", "2026-10"
FAT = ROOT / "CE_RJ" / "FAT"
ARQ_BASE_CSV = FAT / "src" / "CAT" / f"{UF}_FAT_Cativo_{REF[:4]}.{REF[5:]}.csv"
DIR_SAIDA = FAT / "src" / "CAT" / "subconjuntos"
CHUNK = 300_000

TIPOS_EXCLUIDOS = {"05", "06", "07"}
TIPOS_GD = {"03", "04", "08", "09", "10", "11", "12", "13"}
TIPOS_REFAT_NAO_GD = {"02"}
SUBGRUPOS_AT = {"20", "21", "22", "23", "24", "25", "26", "27", "28", "29", "52", "53", "54", "55", "56", "58", "66"}
SUBGRUPOS_BAIXA_RENDA = {str(i) for i in range(2, 20)} | {"41", "45", "46", "47", "48", "51", "57", "60"} \
    | {str(i) for i in range(62, 71)}
CLASSE_CONSUMO_PROPRIO = {"8"}
TEXTO = ["mandt", "data", "opbel", "tipo_arquivo", "classe_consumo", "modal_tarifaria", "subgrupo_tarifa", "data_yyyymm"]
GRANDEZAS = ["cons_ponta_tusd", "cons_fponta_tusd", "cons_reservado_tusd", "cons_intermed_tusd", "cons_nsa_tusd",
             "receita_ponta", "receita_fponta", "receita_reservado", "receita_intermed", "receita_nsa",
             "dem_ponta", "dem_fponta", "dem_nsa", "receita_dem_ponta", "receita_dem_fponta", "receita_dem_nsa"]
SUBCONJUNTOS = {1: "1_gd", 2: "2_refaturamento", 3: "3_at", 4: "4_baixa_renda", 5: "5_consumo_proprio",
                6: "6_sem_grandeza_tarifavel", 7: "7_demais_bt"}

# %% Separacao em blocos
DIR_SAIDA.mkdir(parents=True, exist_ok=True)
escritores, resumo = {}, []
for ch in pd.read_csv(ARQ_BASE_CSV, sep=";", decimal=",", thousands=".", dtype={c: str for c in TEXTO},
                      chunksize=CHUNK):
    ch = ch[~ch["tipo_arquivo"].isin(TIPOS_EXCLUIDOS)]
    num = [c for c in ch.columns if c not in TEXTO]
    ch[num] = ch[num].astype("float64")
    sem_grandeza = (ch[GRANDEZAS] == 0).all(axis=1)
    grupo = np.select(
        [ch["tipo_arquivo"].isin(TIPOS_GD), ch["tipo_arquivo"].isin(TIPOS_REFAT_NAO_GD),
         ch["subgrupo_tarifa"].isin(SUBGRUPOS_AT), ch["subgrupo_tarifa"].isin(SUBGRUPOS_BAIXA_RENDA),
         ch["classe_consumo"].isin(CLASSE_CONSUMO_PROPRIO), sem_grandeza],
        [1, 2, 3, 4, 5, 6], default=7)
    for g, nome in SUBCONJUNTOS.items():
        parte = ch[grupo == g]
        if parte.empty:
            continue
        tabela = pa.Table.from_pandas(parte, preserve_index=False)
        if g not in escritores:
            escritores[g] = pq.ParquetWriter(DIR_SAIDA / f"{UF}_cativo_{REF}_{nome}.parquet", tabela.schema)
        escritores[g].write_table(tabela)
        resumo.append({"Subconjunto": nome, "Documentos": len(parte), "total_fat": parte["total_fat"].sum()})
for w in escritores.values():
    w.close()

# %% Resumo e conferencia
res = pd.DataFrame(resumo).groupby("Subconjunto", as_index=False).sum()
res["total_fat (MR$)"] = res.pop("total_fat") / 1e6
res.loc[len(res)] = ["Total", res["Documentos"].sum(), res["total_fat (MR$)"].sum()]
print(res.round(2).to_string(index=False))
res.to_csv(DIR_SAIDA / f"{UF}_cativo_{REF}_resumo.csv", sep=";", decimal=",", index=False, encoding="utf-8-sig")
