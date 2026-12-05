# %% [markdown]
# # Quadro do e-mail ("tabela_email"): do Informe de Gestão à receita explicada pela tarifa, mês a mês
#
# Livres + cativos somados, uma tabela por distribuidora, uma coluna por mês consolidado (parquet de livres e
# cativos do mês). Valores em MR$; % sobre o faturamento tarifável. Grava
# `2-Checks/tabela_email/tabela_email_<UF>.csv` e imprime em markdown.
#
# Linhas (mesma composição do e-mail de out/2026):
# - Receita de fornecimento do Informe de Gestão (livres + cativos, "Total comparável" das conferências);
# - (±) diferença base × Informe = base original - Informe;
# - base original = receita da base comparável com o Informe (soma das colunas, sem o TOTAL_FAT);
# - (+) ICMS DEVEC: livres, fora do Informe (tabela DEVEC do Informe, aba 4.1; só RJ);
# - (+) SD da Elektro (livres, fora do Informe); (+) Consumo Próprio (cativos, fora do Informe);
# - = Total faturado = receita da base (soma das colunas) de livres e cativos;
# - (−) tributos, bandeira e UD/ER (ultrapassagem e energia reativa explícita); = faturamento tarifável;
# - Fase 1 (bloco 1), Tarifa Social, irrigação e aquicultura, APE, fonte incentivada; = receita explicada;
#   não explicado (2ª passada líquida e resíduo sem item tarifário).
#
# Uso: `python tabela_email.py [UF ...]` (padrão: RJ e CE).

# %%
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(os.environ.get("PXQ_ROOT", r"C:\python_projects\claude\p_x_q"))
FAT = ROOT / "CE_RJ" / "FAT"
DIR_PARQUET = FAT / "1-Entrega" / "parquet"
DIR_SAIDA = FAT / "2-Checks" / "tabela_email"
DIR_INFORME = FAT / "2-Checks" / "Informe_Gestao"
sys.path.insert(0, str(FAT / "3-Py" / "lib"))
import informe_gestao  # noqa: E402
UFS = sys.argv[1:] or ["RJ", "CE"]
MR = 1e6
COL_REC = "RECEITA DE FORNECIMENTO"
TRIBUTOS = {"ICMS", "PIS", "COFINS"}
AJ = {"TS": "Ajuste Tarifa Social (R$)", "IRR": "Ajuste irrigação e aquicultura (R$)", "APE": "Ajuste regime APE (R$)",
      "FI": "Ajuste 1ª passada (R$)"}
LINHAS = [  # (key, label, gray)
    ("INF", "Receita de fornecimento (Informe de Gestão)", True),
    ("DIF", "(±) Diferença base × Informe", False),
    ("BASE", "= Receita de fornecimento da base original", True),
    ("DEVEC", "(+) ICMS DEVEC (fora do Informe) (1)", False),
    ("SD", "(+) SD: suprimento à Elektro (fora do Informe) (1)", False),
    ("CP", "(+) Consumo Próprio (fora do Informe) (2)", False),
    ("TE", "(±) TE das permissionárias: arquivo da TE × base SAMP (1)", False),
    ("TOT", "= Total faturado", True),
    ("TRIB", "(−) Tributos (ICMS, PIS e COFINS)", False),
    ("BAND", "(−) Bandeira tarifária", False),
    ("UDER", "(−) UD/ER", False),
    ("TAR", "= Faturamento tarifável", True),
    ("F1", "Fase 1 - Valorização à tarifa homologada", False),
    ("TS", "(−) Tarifa Social (faixa gratuita)", False),
    ("IRR", "(−) Irrigação e aquicultura", False),
    ("APE", "(−) Autoprodutor: APE (Angra)", False),
    ("FI", "(−) Fonte incentivada", False),
    ("EXP", "= Receita explicada pela tarifa do P×Q", True),
    ("NEXP", "Não explicado (2ª passada)", False),
]


def informe(pasta, proc):
    """(Informe, P x Q) of the 'Total comparável' revenue and the P x Q of Consumo Próprio, R$."""
    c = pd.read_parquet(pasta / f"{proc}_conferencia_informe.parquet")
    c = c[c["Grandeza"].str.startswith("Receita")].set_index("Classe")
    return c.at["Total comparável", "Informe"], c.at["Total comparável", "P x Q"], c.at["Consumo Próprio", "P x Q"]


def mes(uf, ref):
    pasta = DIR_PARQUET / f"{uf}_{ref}"
    liv, cat = pd.read_parquet(pasta / "livres_componentes.parquet"), pd.read_parquet(pasta / "cativo_componentes.parquet")
    comp = pd.concat([liv, cat], ignore_index=True)
    inf_l, cmp_l, _ = informe(pasta, "livres")
    inf_c, cmp_c, cp = informe(pasta, "cativo")
    sd = liv.loc[(liv["Source"] == "SD") & (liv["Flag Cli.Liv./ Cat."] != "SUPRIMENTO"), COL_REC].sum()   # Elektro
    v = {"INF": inf_l + inf_c, "BASE": cmp_l + cmp_c, "SD": sd, "CP": cp, "TOT": comp[COL_REC].sum()}
    try:
        devec = informe_gestao.le_tabela(informe_gestao.localiza(DIR_INFORME, uf, ref),
                                         *informe_gestao.TABELAS["livres"]["devec"], ref).drop("Total").sum()
    except KeyError:
        devec = 0.0                                                      # no DEVEC table (CE)
    v["DEVEC"] = devec
    # TE of the permissionárias: P x Q from the supply file, Informe from the SAMP LV energy revenue; any gap shows here
    v["TE"] = liv[COL_REC].sum() - cmp_l - devec - sd
    v["DIF"] = v["BASE"] - v["INF"]
    nt = comp[comp["Tarifável?"] != "SIM"]
    mont = nt["Grp.estatísts.mont."].astype(str).str.upper()
    v["TRIB"] = -nt.loc[mont.isin(TRIBUTOS), COL_REC].sum()
    v["BAND"] = -nt.loc[mont == "RECEITA_BANDEIRA", COL_REC].sum()
    v["UDER"] = -nt.loc[mont.str.startswith("RECEITA_ULT_DEM") | (mont == "RECEITA_REATIVO"), COL_REC].sum()
    s = comp[comp["Tarifável?"] == "SIM"]
    v["TAR"] = s[COL_REC].sum()
    resto = v["TOT"] + v["TRIB"] + v["BAND"] + v["UDER"] - v["TAR"]      # tariff lines without tariff
    if abs(resto) > 0.01 * MR:
        raise ValueError(f"{uf} {ref}: {resto / MR:,.2f} MR$ fora das linhas do quadro (linhas sem tarifa)")
    v["UDER"] -= resto                                                   # below R$ 10 thousand: kept with UD/ER
    v["F1"] = s["VALOR CALCULADO (bloco 1)"].sum()
    for k, col in AJ.items():
        v[k] = s[col].fillna(0.0).sum() if col in s else 0.0
    v["EXP"] = v["F1"] + v["TS"] + v["IRR"] + v["APE"] + v["FI"]
    v["NEXP"] = v["TAR"] - v["EXP"]
    fecha = v["INF"] + v["DIF"] + v["DEVEC"] + v["SD"] + v["CP"] + v["TE"] - v["TOT"]
    if abs(fecha) > 1.0:
        raise ValueError(f"{uf} {ref}: Informe -> total faturado nao fecha em R$ {fecha:,.2f}")
    return {k: x / MR for k, x in v.items()}


def br(x, pct=False):
    t = f"{x:,.1f}%" if pct else f"{x:,.2f}"
    return t.replace(",", "X").replace(".", ",").replace("X", ".").replace("-", "−")


DIR_SAIDA.mkdir(parents=True, exist_ok=True)
for uf in UFS:
    refs = sorted(p.name.split("_", 1)[1] for p in DIR_PARQUET.glob(f"{uf}_*")
                  if (p / "livres_conferencia_informe.parquet").exists() and (p / "cativo_conferencia_informe.parquet").exists())
    dados = {ref: mes(uf, ref) for ref in refs}
    tab = pd.DataFrame({ref: {k: d[k] for k, _, _ in LINHAS} for ref, d in dados.items()})
    tab.index = [rot for _, rot, _ in LINHAS]
    tab.to_csv(DIR_SAIDA / f"tabela_email_{uf}.csv", sep=";", decimal=",", encoding="utf-8-sig")
    print(f"\n[{uf}] Item (MR$) | " + " | ".join(refs) + " | " + " | ".join(f"% {r}" for r in refs))
    i_tar = [k for k, _, _ in LINHAS].index("TAR")
    for i, (k, rot, _) in enumerate(LINHAS):
        pct = [br(100 * dados[r][k] / dados[r]["TAR"], True) if i >= i_tar else "" for r in refs]
        print(f"{rot} | " + " | ".join(br(dados[r][k]) for r in refs) + " | " + " | ".join(pct))
print(f"\ngravado em {DIR_SAIDA}")
