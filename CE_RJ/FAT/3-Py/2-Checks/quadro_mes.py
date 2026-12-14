# %% [markdown]
# # Quadro do mes: da receita do Informe de Gestao a receita explicada pela tarifa
#
# Uma distribuidora, um mes, tres colunas (livres, cativos e total), valores em MR$ e % sobre o faturamento
# tarifavel total. Le os parquets do mes em `1-Entrega/parquet/<UF>_<ref>/`.
#
# Referencia de cada lado, a mesma do Informe de Gestao:
# - livres: o total faturado (`TOTAL_FAT`), sem ICMS DEVEC e sem SD. As saidas dos livres ja fecham nele
#   (Passo 7c do notebook): os creditos da Base de Subsidios estao nas linhas de APE e de fonte incentivada,
#   o ICMS DEVEC nos tributos e a CIP e demais itens sem coluna em Outros. O quadro so le as saidas;
# - cativos: a soma das colunas de receita e tributos da base (Soma das Receitas). O total faturado dos
#   cativos NAO entra no quadro: o Informe de Gestao dos cativos fecha com a soma das receitas.
#
# Uso: `python quadro_mes.py <UF> <AAAA-MM>`. Grava `2-Checks/quadro_mes/quadro_<UF>_<ref>.csv`.

# %%
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(os.environ.get("PXQ_ROOT", r"C:\python_projects\claude\p_x_q"))
FAT = ROOT / "CE_RJ" / "FAT"
DIR_PARQUET = FAT / "1-Entrega" / "parquet"
DIR_SAIDA = FAT / "2-Checks" / "quadro_mes"

UF, REF = (sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else ("RJ", "2026-10")
PASTA = DIR_PARQUET / f"{UF}_{REF}"
MR = 1e6
COL_REC = "RECEITA DE FORNECIMENTO"
TOL = 0.01          # MR$, tolerance of the closing checks

# (key, label); "=" lines are subtotals
LINHAS = [
    ("INF",   "Receita de fornecimento (Informe de Gestão)"),
    ("DIF",   "(±) Diferença base × Informe"),
    ("BASE",  "= Receita de fornecimento da base original"),
    ("DEVEC", "(+) ICMS DEVEC (fora do Informe)"),
    ("SD",    "(+) SD: suprimento à Elektro (fora do Informe)"),
    ("CP",    "(+) Consumo Próprio (fora do Informe)"),
    ("TOT",   "= Total faturado"),
    ("TRIB",  "(−) Tributos (ICMS, PIS, COFINS e ICMS DEVEC)"),
    ("BAND",  "(−) Bandeira tarifária"),
    ("UDER",  "(−) UD/ER"),
    ("CNR",   "(−) CNR (Consumo Não Registrado)"),
    ("OUTR",  "(−) Outros (CIP, retenção de tributos federais, reativo)"),
    ("TAR",   "= Faturamento tarifável"),
    ("F1",    "Fase 1 - Valorização à tarifa homologada"),
    ("TS",    "(−) Tarifa Social (faixa gratuita)"),
    ("IRR",   "(−) Irrigação e aquicultura"),
    ("APE",   "(−) Autoprodutor: APE"),
    ("FI",    "(−) Fonte incentivada"),
    ("EXP",   "= Receita explicada pela tarifa do PxQ"),
    ("NEXP",  "Não explicado"),
]
COM_PCT = {"TAR", "F1", "TS", "IRR", "APE", "FI", "EXP", "NEXP"}

# calculation columns of the componentes table: current and previous names (renaming of 14/12/2026)
AJUSTES = {
    "TS":  ["Desconto Tarifa Social (R$)", "Ajuste Tarifa Social (R$)"],
    "IRR": ["Desconto irrigação e aquicultura (R$)", "Ajuste irrigação e aquicultura (R$)"],
    "APE": ["Isenção autoprodutor – APE (R$)", "Ajuste regime APE (R$)"],
    "FI":  ["Desconto fonte incentivada (R$)", "Ajuste 1ª passada (R$)"],
}
COL_BLOCO1 = ["Bloco 1", "VALOR CALCULADO (bloco 1)"]


def coluna(df, nomes):
    """Sum of the first column of `nomes` found in df (0 when none exists)."""
    for n in nomes:
        if n in df.columns:
            return df[n].sum()
    return 0.0


def informe(proc):
    """(Informe, P x Q comparable with the Informe, P x Q of Consumo Proprio), in R$."""
    c = pd.read_parquet(PASTA / f"{proc}_conferencia_informe.parquet")
    c = c[c["Grandeza"].str.startswith("Receita")].set_index("Classe")
    cp = c.at["Consumo Próprio", "P x Q"] if "Consumo Próprio" in c.index else 0.0
    return c.at["Total comparável", "Informe"], c.at["Total comparável", "P x Q"], cp


def nao_tarifaveis(comp):
    """Taxes (with ICMS DEVEC), tariff flag, UD/ER, CNR, Outros and ICMS DEVEC of the non-tariff lines (R$, positive)."""
    nt = comp[comp["Tarifável?"] != "SIM"]
    mont = nt["Grp.estatísts.mont."].astype(str).str.upper()
    rec = nt[COL_REC]
    return {"TRIB": rec[mont.isin({"ICMS", "PIS", "COFINS", "ICMS_DEVEC"})].sum(),
            "DEVEC": rec[mont == "ICMS_DEVEC"].sum(),
            "BAND": rec[mont == "RECEITA_BANDEIRA"].sum(),
            "UDER": rec[mont.str.startswith("RECEITA_ULT_DEM") | (mont == "RECEITA_REATIVO")].sum(),
            "CNR": rec[mont == "RECEITA_CNR"].sum(),
            "OUTR": rec[mont == "OUTROS"].sum()}


def fase1(comp):
    """Block 1 and the regulatory discounts of the tariff lines, in R$ (discounts negative)."""
    s = comp[comp["Tarifável?"] == "SIM"]
    v = {"F1": coluna(s, COL_BLOCO1), "TAR": s[COL_REC].sum()}
    for k, nomes in AJUSTES.items():
        v[k] = coluna(s, nomes)
    return v


def livres():
    """Free customers: the outputs close on the total faturado (TOTAL_FAT), credits included (Passo 7c)."""
    comp = pd.read_parquet(PASTA / "livres_componentes.parquet")
    ctr = pd.read_parquet(PASTA / "livres_controle.parquet").iloc[0]
    if "ISENCAO_APE_SUBSIDIO_BRL" not in ctr:
        raise ValueError("livres sem os creditos da Base de Subsidios: rodar de novo o 02_Abertura_PxQ_livres.ipynb")
    inf, pxq, _ = informe("livres")
    v = {"INF": inf, "BASE": pxq, "DIF": pxq - inf, "CP": 0.0}
    v["TOT"] = comp[COL_REC].sum()
    if abs(v["TOT"] - ctr["TOTAL_FAT_BRL"]) / MR > TOL:
        raise ValueError(f"livres: saidas {v['TOT'] / MR:,.2f} x TOTAL_FAT {ctr['TOTAL_FAT_BRL'] / MR:,.2f} MR$")
    v["SD"] = comp.loc[comp["Source"] == "SD", COL_REC].sum()
    # ICMS DEVEC outside the report: the report's own DEVEC table, the one the comparison subtracts
    v["DEVEC"] = v["TOT"] - v["SD"] - v["BASE"]
    v.update(fase1(comp))
    nt = nao_tarifaveis(comp)
    v["TRIB"], v["BAND"], v["UDER"], v["CNR"], v["OUTR"] = (-nt["TRIB"], -nt["BAND"], -nt["UDER"], -nt["CNR"],
                                                             -nt["OUTR"])
    v["_ape_base"] = -ctr["ISENCAO_APE_SUBSIDIO_BRL"]
    v["_ape_angra"] = v["APE"] - v["_ape_base"]
    v["_fi_base"] = -ctr["DESCONTO_FI_CREDITO_BRL"]
    v["_fi_receita"] = v["FI"] - v["_fi_base"]
    v["_trib_ape"] = ctr["TRIB_CREDITO_APE_BRL"]
    v["_devec_base"] = nt["DEVEC"]
    return v


def cativos():
    """Captives: the outputs close on the sum of the revenue columns (Soma das Receitas), the report's reference."""
    comp = pd.read_parquet(PASTA / "cativo_componentes.parquet")
    inf, pxq, cp = informe("cativo")
    v = {"INF": inf, "BASE": pxq, "DIF": pxq - inf, "DEVEC": 0.0, "SD": 0.0, "CP": cp}
    v["TOT"] = v["BASE"] + v["CP"]
    v.update(fase1(comp))
    nt = nao_tarifaveis(comp)
    v["TRIB"], v["BAND"], v["UDER"], v["CNR"] = -nt["TRIB"], -nt["BAND"], -nt["UDER"], -nt["CNR"]
    v["OUTR"] = v["TAR"] - (v["TOT"] + v["TRIB"] + v["BAND"] + v["UDER"] + v["CNR"])
    if abs(v["OUTR"]) / MR > TOL:
        print(f"ATENCAO cativos: {v['OUTR'] / MR:,.2f} MR$ entre a soma das receitas e o faturamento tarifavel "
              f"fora das linhas do quadro")
    return v


# %%
liv, cat = livres(), cativos()
for v in (liv, cat):
    v["EXP"] = v["F1"] + v["TS"] + v["IRR"] + v["APE"] + v["FI"]
    v["NEXP"] = v["TAR"] - v["EXP"]
tot = {k: liv[k] + cat[k] for k, _ in LINHAS}

# closing checks of each column
for nome, v in (("Livres", liv), ("Cativos", cat), ("Total", tot)):
    chk = {"base": v["INF"] + v["DIF"] - v["BASE"],
           "total faturado": v["BASE"] + v["DEVEC"] + v["SD"] + v["CP"] - v["TOT"],
           "tarifavel": v["TOT"] + v["TRIB"] + v["BAND"] + v["UDER"] + v["CNR"] + v["OUTR"] - v["TAR"],
           "explicado": v["TAR"] - v["EXP"] - v["NEXP"]}
    erro = {k: x / MR for k, x in chk.items() if abs(x) / MR > TOL}
    if erro:
        raise ValueError(f"{nome}: quadro nao fecha {erro}")


def num(x):
    if x == 0:
        return ""
    s = f"{x / MR:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s.replace("-", "−") if x < 0 else s


def pct(k):
    if k not in COM_PCT or not tot["TAR"]:
        return ""
    return f"{100 * tot[k] / tot['TAR']:,.1f}%".replace(".", ",").replace("-", "−")


larg = max(len(r) for _, r in LINHAS)
print(f"\n[{UF}] {REF}\n")
print(f"{'Item (MR$)':{larg}s} {'Livres':>9s} {'Cativos':>9s} {f'Total {UF}':>9s} {'% do tarifável (total)':>23s}")
saida = []
for k, rot in LINHAS:
    print(f"{rot:{larg}s} {num(liv[k]):>9s} {num(cat[k]):>9s} {num(tot[k]):>9s} {pct(k):>23s}")
    saida.append({"Item (MR$)": rot, "Livres": round(liv[k] / MR, 2), "Cativos": round(cat[k] / MR, 2),
                  f"Total {UF}": round(tot[k] / MR, 2), "% do tarifável (total)": pct(k)})

notas = [
    "Livres: base original = P x Q comparável com o Informe (total faturado da base SAMP LV menos o ICMS DEVEC da "
    "tabela do Informe). O P x Q dos livres fecha no total faturado (TOTAL_FAT).",
    "Cativos: base original = soma das colunas de receita e tributos da base; o P x Q dos cativos fecha nela.",
    f"ICMS DEVEC: no topo, o da tabela do Informe; na linha de tributos, o dos documentos da base "
    f"({num(liv['_devec_base']) or '0,00'}).",
    f"Tributos (livres): já líquidos dos tributos do crédito de autoprodutor ({num(liv['_trib_ape']) or '0,00'}).",
    "Outros (livres): o que sobra do total faturado de cada documento (CIP, retenção de tributos federais e demais).",
    f"APE: {num(-liv['_ape_angra']) or '0,00'} já na receita (tarifa APE) + "
    f"{num(-liv['_ape_base']) or '0,00'} da Base de Subsídios (crédito no total faturado, sem tributos).",
    f"Fonte incentivada: {num(-liv['_fi_receita']) or '0,00'} já na receita (SUBSCARFI) + "
    f"{num(-liv['_fi_base']) or '0,00'} da Base de Subsídios (crédito no total faturado, sem tributos).",
]
print()
for i, n in enumerate(notas, 1):
    print(f"({i}) {n}")

DIR_SAIDA.mkdir(parents=True, exist_ok=True)
arq = DIR_SAIDA / f"quadro_{UF}_{REF}.csv"
pd.DataFrame(saida).to_csv(arq, sep=";", decimal=",", index=False, encoding="utf-8-sig")
print(f"\ngravado: {arq}")
