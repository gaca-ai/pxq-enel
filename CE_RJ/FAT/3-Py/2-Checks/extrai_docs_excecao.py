# %% [markdown]
# ## Extração dos documentos de um motivo da lista de exceções dos cativos, com todas as colunas da base
#
# Para análise dos casos: os documentos do motivo (aba `Docs 2a passada` de `excecoes_cativo_<UF>_<ref>.xlsx`)
# com todas as colunas da base original (parquet documento a documento), a descrição dos códigos SAMP (de-para),
# o resultado do P × Q (receita, valor pela tarifa, diferença) e colunas de apoio para o GD (encargo do GD II
# sobre a energia compensada). Uso: `python extrai_docs_excecao.py <UF> <AAAA-MM> "<início do motivo>"`.

# %%
import os
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(os.environ.get("PXQ_ROOT", r"C:\python_projects\claude\p_x_q"))
UF, REF, MOTIVO = (sys.argv[1:4] if len(sys.argv) >= 4
                   else ("CE", "2026-10", "GD0: RECEITA ACIMA DA ENERGIA"))
FAT = ROOT / "CE_RJ" / "FAT"
sys.path.insert(0, str(FAT / "3-Py" / "lib"))
import de_para_samp  # noqa: E402

ARQ_EXCECOES = FAT / "2-Checks" / "lista_excecoes" / f"excecoes_cativo_{UF}_{REF}.xlsx"
ARQ_DOC = FAT / "src" / "CAT" / "parquet" / f"{UF}_cativo_{REF}_documento.parquet"
ARQ_TARIFA_LONG = ROOT / "common" / "tbl" / "tarifas" / "tarifa_long.csv"
DP = de_para_samp.le(FAT / "src" / "de-para_samp" / "de_para_samp.xlsx")
nome = re.sub(r"[^a-z0-9]+", "_", MOTIVO.lower()).strip("_")[:40]
SAIDA = FAT / "2-Checks" / "gd" / f"docs_{nome}_{UF}_{REF}.xlsx"
PCT_FIO_B_GD2 = {2023: 0.15, 2024: 0.30, 2025: 0.45, 2026: 0.60, 2027: 0.75, 2028: 0.90}   # Lei 14.300, art. 27

# %%
exc = pd.read_excel(ARQ_EXCECOES, sheet_name="Docs 2a passada")
exc = exc[exc["Motivo"].astype(str).str.startswith(MOTIVO) & exc["Documento"].notna()]
docs = set(exc["Documento"].astype("int64").astype(str))
base = pd.read_parquet(ARQ_DOC)
base = base[base["opbel"].astype(str).isin(docs)].copy()
print(f"{MOTIVO}: {len(exc):,} documentos na lista; {len(base):,} encontrados na base")

# descriptions of the SAMP codes, right after each code
for col, mapa in [("tipo_arquivo", "tipo_arquivo"), ("classe_consumo", "classe_consumo"),
                  ("modal_tarifaria", "modal_tarifaria"), ("subgrupo_tarifa", "subgrupo_tarifa")]:
    base.insert(base.columns.get_loc(col) + 1, f"{col} (descrição)", de_para_samp.descreve(base[col], DP[mapa]))

# P x Q result of the document
res = exc.assign(opbel=exc["Documento"].astype("int64").astype(str))[
    ["opbel", "Motivo", "Receita tarifável (R$)", "Valor pela tarifa (R$)", "Diferença (R$)", "Detalhe"]]
res.columns = ["opbel"] + [f"P×Q: {c}" for c in res.columns[1:]]
base["opbel"] = base["opbel"].astype(str)
out = base.merge(res, on="opbel", how="left")

# support columns for GD: charge of GD II on the compensated energy (share of Fio B of the year)
tar = pd.read_csv(ARQ_TARIFA_LONG, sep=";", decimal=",", encoding="utf-8-sig", dtype={"VIGENCIA": str})
vig = tar[(tar["DISTRIBUIDORA"] == UF) & (tar["CAMADA"] == "TA")]
vig = vig[pd.to_datetime(vig["VIGENCIA_INICIO"]) <= pd.Timestamp(REF + "-01") + pd.offsets.MonthEnd(0)]
ult = vig.sort_values("VIGENCIA_INICIO")["VIGENCIA"].iloc[-1]
b1 = vig[(vig["VIGENCIA"] == ult) & (vig["SUBGRUPO"] == "B1") & (vig["SUBCLASSE"] == "Residencial")
         & (vig["MODALIDADE"] == "Convencional") & (vig["DETALHE"] == "Não se aplica")].iloc[0]
encargo_gd2 = PCT_FIO_B_GD2[int(REF[:4])] * b1["TUSD_FioB"] / 1000                   # R$/kWh
out["Análise: encargo GD II (R$/kWh)"] = encargo_gd2
out["Análise: energia compensada implícita pela receita (kWh)"] = out["receita_nsa"] / encargo_gd2
cred = out["creditosutilizados"].abs()
out["Análise: receita = encargo GD II x créditos utilizados (a 1%)"] = (
    (out["cons_nsa_tusd"] == 0) & (cred > 0) & ((cred * encargo_gd2 / out["receita_nsa"] - 1).abs() <= 0.01))

SAIDA.parent.mkdir(parents=True, exist_ok=True)
with pd.ExcelWriter(SAIDA, engine="openpyxl") as xw:
    out.to_excel(xw, sheet_name="Documentos", index=False)
    ws = xw.sheets["Documentos"]
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = ws.dimensions
    pd.DataFrame([
        ("Motivo", MOTIVO), ("Distribuidora / mês", f"{UF} {REF}"), ("Documentos", len(out)),
        ("Colunas", "Todas as colunas da base original (documento a documento), com a descrição dos códigos SAMP "
                    "logo após cada código; colunas 'P×Q:' com o resultado do documento; colunas 'Análise:' de apoio."),
        ("Encargo GD II", f"{PCT_FIO_B_GD2[int(REF[:4])]:.0%} do Fio B da B1 Residencial da vigência {ult}: "
                          f"{encargo_gd2:.4f} R$/kWh (Lei 14.300/2022, art. 27)"),
        ("Unidades", "Energia em kWh e valores em R$, como na base original"),
    ], columns=["Item", "Descrição"]).to_excel(xw, sheet_name="Leia-me", index=False)
print(f"gravado: {SAIDA} ({len(out):,} linhas x {len(out.columns)} colunas)")
