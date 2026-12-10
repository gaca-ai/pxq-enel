# %% [markdown]
# # Classificacao suspeita dos documentos de GD (GD I, GD II, GD III) pela receita - RJ
#
# Para cada documento de GD em BT convencional (faturamento, tipos de arquivo 03, 08, 10 e 12), calcula o
# valor da conta pelas regras do SCEE (Lei 14.300/2022, REN 1.059/2023) e verifica qual explica a receita:
# - GD I: compensacao integral; paga o maior entre o consumo da rede e o custo de disponibilidade;
# - GD II: alem do consumo da rede, paga `PCT_FIO_B_GD2` do Fio B sobre a energia compensada; paga o custo
#   de disponibilidade so quando ele for maior (sem dupla cobranca, entendimento da area tecnica da ANEEL);
# - GD III: 100% do Fio B, 40% do Fio A, TFSEE e P&D sobre a energia compensada.
# A energia compensada e testada em dois campos da base: `energia_scee_fp` e `enelativainjnaoseaplica`.
# Custo de disponibilidade: 30, 50 ou 100 kWh (a fase do cliente nao vem na base).
#
# Saida: `CE_RJ/FAT/2-Checks/gd/classificacao_gd_<UF>_<ref>.xlsx`, para analise da area de faturamento.
# Script de analise, nao entregavel.

# %% Parametros
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(os.environ.get("PXQ_ROOT", r"C:\python_projects\claude\p_x_q"))
UF, REF, VIGENCIA = "RJ", "2026-10", "2026"
FAT = ROOT / "CE_RJ" / "FAT"
ARQ_BASE_CSV = FAT / "src" / "CAT" / "entrada" / f"{UF}_FAT_Cativo_{REF[:4]}.{REF[5:]}.csv"
ARQ_TARIFA_LONG = ROOT / "common" / "tbl" / "tarifas" / "tarifa_long.csv"
ARQ_SAIDA = FAT / "2-Checks" / "gd" / f"classificacao_gd_{UF}_{REF}.xlsx"

TIPOS = {"03": "GD", "08": "GD I", "10": "GD II", "12": "GD III"}       # billing files (SAMP de-para)
SUBGRUPOS = {"1": ("B1", "Residencial", "Residencial"), "30": ("B2", "Rural", "Não se aplica"),
             "35": ("B3", "Não se aplica", "Não se aplica")}
PCT_FIO_B_GD2 = 0.60              # Lei 14.300, art. 27: 60% in 2026
PCT_FIO_A_GD3 = 0.40
MINIMOS_KWH = (30, 50, 100)
TOL = 0.01                        # value within 1% of the revenue
FIO_A = ["TUSD_RB", "TUSD_FR", "TUSD_CCT", "TUSD_CCD", "TUSD_CUSD"]      # TUSD items of the FIO A family

# %% Base e tarifas
COLS = ["opbel", "tipo_arquivo", "classe_consumo", "modal_tarifaria", "subgrupo_tarifa", "cons_nsa_tusd",
        "receita_nsa", "receita_bandeira", "energia_scee_fp", "creditosutilizados", "enelativainjnaoseaplica",
        "saldoatualizadocreditos", "total_fat"]
partes = []
for ch in pd.read_csv(ARQ_BASE_CSV, sep=";", decimal=",", thousands=".", usecols=COLS,
                      dtype={c: str for c in COLS[:5]}, chunksize=500_000):
    partes.append(ch[ch["tipo_arquivo"].isin(TIPOS) & (ch["modal_tarifaria"] == "1")
                     & ch["subgrupo_tarifa"].isin(SUBGRUPOS)])
d = pd.concat(partes, ignore_index=True)

tar = pd.read_csv(ARQ_TARIFA_LONG, sep=";", decimal=",", encoding="utf-8-sig", dtype={"VIGENCIA": str})
tar = tar[(tar["DISTRIBUIDORA"] == UF) & (tar["VIGENCIA"] == VIGENCIA) & (tar["CAMADA"] == "TA")
          & (tar["MODALIDADE"] == "Convencional") & (tar["DETALHE"] == "Não se aplica")
          & (tar["ACESSANTE"] == "Não se aplica") & (tar["UNIDADE"] == "MWh")]
par = {}
for cod, (sg, cl, sc) in SUBGRUPOS.items():
    r = tar[(tar["SUBGRUPO"] == sg) & (tar["CLASSE"] == cl) & (tar["SUBCLASSE"] == sc)].iloc[0]
    par[cod] = {"T": (r["Total TUSD"] + r["Total TE"]) / 1000,                        # R$/kWh
                "GD2": PCT_FIO_B_GD2 * r["TUSD_FioB"] / 1000,
                "GD3": (r["TUSD_FioB"] + PCT_FIO_A_GD3 * r[FIO_A].sum() + r["TUSD_TFSEE"] + r["TUSD_PeD"]) / 1000}
for k in ["T", "GD2", "GD3"]:
    d[k] = d["subgrupo_tarifa"].map(lambda c: par[c][k])

# %% Valores pelas regras e classificacao
net, R = d["cons_nsa_tusd"], d["receita_nsa"]


def valor(f, comp, m):
    """Bill value (R$) for an energy charge f (R$/kWh) on the compensated energy and a minimum m (kWh)."""
    return np.maximum(net * d["T"] + comp * f, m * d["T"])


def explica(f, comp):
    """True where some minimum (30/50/100 kWh) makes the rule match the revenue within TOL."""
    ok = pd.Series(False, index=d.index)
    for m in MINIMOS_KWH:
        ok |= ((valor(f, comp, m) / R - 1).abs() <= TOL)
    return ok & (R > 0)


regras = {
    "GD I": explica(0.0, d["energia_scee_fp"]),
    "GD II (energia_scee_fp)": explica(d["GD2"], d["energia_scee_fp"]),
    "GD II (energia injetada)": explica(d["GD2"], d["enelativainjnaoseaplica"]),
    "GD III (energia_scee_fp)": explica(d["GD3"], d["energia_scee_fp"]),
    "GD III (energia injetada)": explica(d["GD3"], d["enelativainjnaoseaplica"]),
}
for k, v in regras.items():
    d["EXPLICA " + k] = v
gd1 = regras["GD I"]
gd2 = regras["GD II (energia_scee_fp)"] | regras["GD II (energia injetada)"]
gd3 = regras["GD III (energia_scee_fp)"] | regras["GD III (energia injetada)"]
n = gd1.astype(int) + gd2.astype(int) + gd3.astype(int)
d["CLASSIFICACAO_SUSPEITA"] = np.select(
    [R <= 0, n == 0, n > 1, gd1, gd2, gd3],
    ["SEM RECEITA", "NAO EXPLICADO", "INDISTINGUIVEL (MAIS DE UMA REGRA)", "GD I", "GD II", "GD III"], default="")
d["TIPO_ARQUIVO_BASE"] = d["tipo_arquivo"].map(TIPOS)
d["DIVERGE_DA_BASE"] = d["CLASSIFICACAO_SUSPEITA"].isin(["GD I", "GD II", "GD III"]) \
    & d["TIPO_ARQUIVO_BASE"].isin(["GD I", "GD II", "GD III"]) & (d["CLASSIFICACAO_SUSPEITA"] != d["TIPO_ARQUIVO_BASE"])
d["ENERGIA_EQUIVALENTE_KWH"] = R / d["T"]           # revenue / full tariff

# %% Saida
ARQ_SAIDA.parent.mkdir(parents=True, exist_ok=True)
resumo = (d.groupby(["TIPO_ARQUIVO_BASE", "CLASSIFICACAO_SUSPEITA"])
          .agg(Documentos=("opbel", "size"), Receita_energia_MR=("receita_nsa", "sum"))
          .assign(Receita_energia_MR=lambda x: x["Receita_energia_MR"] / 1e6).reset_index())
cruz = pd.crosstab(d["TIPO_ARQUIVO_BASE"], d["CLASSIFICACAO_SUSPEITA"], margins=True, margins_name="Total")
leia = pd.DataFrame({"Item": [
    "Escopo", "Regras", "Energia compensada", "Custo de disponibilidade", "Tolerancia", "Tarifas",
    "CLASSIFICACAO_SUSPEITA", "DIVERGE_DA_BASE"], "Descricao": [
    f"Documentos de faturamento de GD (tipos 03, 08, 10 e 12) em BT convencional (B1 residencial, B2 rural, B3), {UF} {REF}",
    "GD I: maior entre consumo da rede x tarifa e custo de disponibilidade. GD II: consumo da rede x tarifa + "
    f"{PCT_FIO_B_GD2:.0%} do Fio B x energia compensada, ou o custo de disponibilidade se for maior. GD III: idem com "
    "100% do Fio B + 40% do Fio A + TFSEE + P&D",
    "Testada em dois campos: energia_scee_fp e enelativainjnaoseaplica (energia injetada)",
    "30, 50 ou 100 kWh (a fase nao vem na base); vale o que explicar a receita",
    f"Valor calculado a ate {TOL:.0%} da receita de energia (receita_nsa, sem tributos e sem bandeira)",
    f"Tarifa de aplicacao {UF} vigencia {VIGENCIA}, sem tributos (common/tbl/tarifas/tarifa_long.csv)",
    "Regra que explica a receita. INDISTINGUIVEL: mais de uma regra explica (ex.: cliente que paga so o custo de "
    "disponibilidade). NAO EXPLICADO: nenhuma regra explica",
    "A classificacao suspeita e uma so e difere do tipo de arquivo da base"]})
with pd.ExcelWriter(ARQ_SAIDA) as xw:
    leia.to_excel(xw, sheet_name="Leia-me", index=False)
    cruz.to_excel(xw, sheet_name="Base_x_suspeita")
    resumo.to_excel(xw, sheet_name="Resumo", index=False)
    cols = ["opbel", "TIPO_ARQUIVO_BASE", "CLASSIFICACAO_SUSPEITA", "DIVERGE_DA_BASE", "classe_consumo",
            "subgrupo_tarifa", "cons_nsa_tusd", "energia_scee_fp", "creditosutilizados", "enelativainjnaoseaplica",
            "saldoatualizadocreditos", "receita_nsa", "ENERGIA_EQUIVALENTE_KWH", "receita_bandeira", "total_fat"] \
        + [c for c in d.columns if c.startswith("EXPLICA ")]
    d[cols].to_excel(xw, sheet_name="Documentos", index=False)
print(cruz.to_string())
print(f"\ngravado: {ARQ_SAIDA}")
