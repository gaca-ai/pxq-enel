# %% [markdown]
# # Livres: quadro (a) a (i) mes a mes, para comparar versoes do P x Q
#
# Le as saidas em parquet dos livres de todos os meses processados e grava uma linha por versao, distribuidora
# e mes, em MR$: `2-Checks/proporcional/resumo_livres.csv`. A versao vem da pasta: `<UF>_<ref>` e a versao oficial
# (`oficial`); `<UF>_<ref>_<alternativa>` e uma alternativa testada da tarifa proporcional (03/12/2026).
# Grava tambem a comparacao da 2a passada bruta por versao, so nos meses com alternativa:
# `2-Checks/proporcional/comparacao_2a_passada.csv`.
#
# Uso: `python resumo_livres_meses.py`.

# %%
import os
from pathlib import Path

import pandas as pd

ROOT = Path(os.environ.get("PXQ_ROOT", r"C:\python_projects\claude\p_x_q"))
FAT = ROOT / "CE_RJ" / "FAT"
DIR_PARQUET = FAT / "1-Entrega" / "parquet"
DIR_SAIDA = FAT / "2-Checks" / "proporcional"
MR = 1e6
AJUSTES = {"e_APE": "Ajuste regime APE (R$)", "f_1a_passada": "Ajuste 1ª passada (R$)",
           "g_2a_passada_liquida": "Ajuste 2ª passada (R$)"}

linhas = []
for pasta in sorted(p for p in DIR_PARQUET.iterdir() if p.is_dir()):
    arq_comp, arq_ctrl = pasta / "livres_componentes.parquet", pasta / "livres_controle.parquet"
    if not (arq_comp.exists() and arq_ctrl.exists()):
        continue
    uf, ref, *alt = pasta.name.split("_", 2)
    versao = alt[0] if alt else "oficial"
    comp = pd.read_parquet(arq_comp)
    ctrl = pd.read_parquet(arq_ctrl).iloc[0]
    s = comp[comp["Tarifável?"] == "SIM"]
    a = s["RECEITA DE FORNECIMENTO"].sum()
    lin = {"VERSAO": versao, "UF": uf, "REFERENCIA": ref, "a_receita_tarifavel": a / MR,
           "b_bloco1": s["VALOR CALCULADO (bloco 1)"].sum() / MR}
    lin["c_diferenca"] = lin["b_bloco1"] - lin["a_receita_tarifavel"]
    lin.update({k: s[c].fillna(0.0).sum() / MR for k, c in AJUSTES.items()})
    lin["i_2a_passada_bruta"] = s[AJUSTES["g_2a_passada_liquida"]].fillna(0.0).abs().sum() / MR
    lin["i_pct_de_a"] = lin["i_2a_passada_bruta"] / lin["a_receita_tarifavel"] if a else None
    lin["receita_base"] = comp["RECEITA DE FORNECIMENTO"].sum() / MR
    lin["energia_MWh"] = ctrl.get("PXQ_ENERGIA_MWH")
    lin["informe_dif_receita_pct"] = ctrl.get("INFORME_DIF_RECEITA_PCT")
    lin["conferencias_ok"] = bool(ctrl.get("CONFERENCIAS_OK"))
    lin["executado_em"] = ctrl.get("EXECUTADO_EM")
    linhas.append(lin)

res = pd.DataFrame(linhas).sort_values(["UF", "REFERENCIA", "VERSAO"])
DIR_SAIDA.mkdir(parents=True, exist_ok=True)
saida = DIR_SAIDA / "resumo_livres.csv"
res.to_csv(saida, sep=";", decimal=",", index=False, encoding="utf-8-sig")
with pd.option_context("display.width", 250, "display.max_columns", 30):
    print(res[res["VERSAO"] == "oficial"].drop(columns=["VERSAO", "executado_em"]).round(4).to_string(index=False))
# months with an alternative: block 1, 2nd pass (net and gross) by version, side by side
alt = res.groupby(["UF", "REFERENCIA"])["VERSAO"].transform("nunique") > 1
cmp = (res[alt].pivot_table(index=["UF", "REFERENCIA"], columns="VERSAO",
                            values=["a_receita_tarifavel", "b_bloco1", "e_APE", "g_2a_passada_liquida",
                                    "i_2a_passada_bruta"], aggfunc="sum"))
if len(cmp):
    cmp.columns = [f"{v} | {m}" for m, v in cmp.columns]
    cmp = cmp[sorted(cmp.columns)]
    cmp.to_csv(DIR_SAIDA / "comparacao_2a_passada.csv", sep=";", decimal=",", encoding="utf-8-sig")
    with pd.option_context("display.width", 300, "display.max_columns", 30):
        print(cmp.round(4).to_string())
print(f"gravado: {saida}")
