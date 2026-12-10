# -*- coding: utf-8 -*-
"""
Confere o layout Receita Faturada (P x Q de SP: BW + SD) com o Informe de Gestao, por mes, segmento
(cativo, livre) e classe: receita com tributos, energia faturada e demanda faturada.

Uso:
    python check_informe_gestao.py                       # todos os meses com receita_faturada
    python check_informe_gestao.py 2026-01 2026-10       # periodo
    python check_informe_gestao.py --informe <arquivo.xlsb> [meses]
    python check_informe_gestao.py --rf-dir <pasta> [meses]   # layouts de outra pasta (ex.: versao do app da TI);
                                                            # a saida leva o nome da pasta como sufixo
Entradas:
    src/Informe_de_Gestão_<ano>_Enel_Distribuição_SP.xlsb   (padrao; abas 2.1, 2.2 e 3.2)
    1-Entrega/receita_faturada/receita_faturada_<ref>.xlsx
Saida:
    2-Checks/resultados/check_informe_gestao_<ini>_a_<fim>.xlsx  (Resumo, Por classe, Leia-me)

Regras:
- Leitura das tabelas do Informe pela funcao le_tabela do modulo comum de leitura do Informe
  (CE_RJ/FAT/3-Py/lib/informe_gestao.py): tabela pelo titulo, classe pelo rotulo "• NN •", mes pelas colunas
  Ano/Mes. Nada e lido por posicao.
- P x Q = layout Receita Faturada (FAT + REFAT + CNR). Receita = Parcela B a ICMS (com tributos, Covid
  Migrantes, bandeira, UD/ER e Outros), como a Receita de Fornecimento do Informe. Energia = CONSUMO das
  linhas E. Demanda = CONSUMO das linhas D + DEMANDA ULTRAPASSAGEM (o Informe soma a ultrapassagem).
- Segmentos: Cativo = CATIVO + SUPRIMENTO (classe 09 do Informe, permissionaria); Livre = LIVRE + USO D
  (classe 09) + GERACAO (o Informe distribui as geradoras pelas classes; no P x Q ficam numa linha propria).
- Residencial Baixa Renda vai para a classe 01 (Residencial).
- Unidades: MR$, MWh e MW.
"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(os.environ.get("PXQ_BASE", r"C:\python_projects\claude\p_x_q\SP\BW"))
sys.path.insert(0, str(BASE.parents[1] / "CE_RJ" / "FAT" / "3-Py" / "lib"))
from informe_gestao import le_tabela                     # noqa: E402  (shared reader of the report tables)

DIR_RF = BASE / "1-Entrega" / "receita_faturada"
DIR_SAIDA = BASE / "2-Checks" / "resultados"
SEGMENTOS = ("Cativo", "Livres")
# (sheet, title) of each report table, by quantity and segment
TABELAS = {("Receita (MR$)", "Cativo"): ("3.2_Receita de Fornecimento", ["Receita de Fornecimento (Cativo)"]),
           ("Receita (MR$)", "Livres"): ("3.2_Receita de Fornecimento", ["Receita de Fornecimento (Livres)"]),
           ("Energia (MWh)", "Cativo"): ("2.1_Consumo Faturado", ["Consumo Faturado (Cativo)"]),
           ("Energia (MWh)", "Livres"): ("2.1_Consumo Faturado", ["Consumo Faturado (Livres)"]),
           ("Demanda (MW)", "Cativo"): ("2.2_Demanda", ["DEMANDA FATURADA (Cativo)"]),
           ("Demanda (MW)", "Livres"): ("2.2_Demanda", ["DEMANDA FATURADA (Livres)"])}
DIVISOR_INFORME = {"Receita (MR$)": 1e6, "Energia (MWh)": 1e3, "Demanda (MW)": 1e3}   # R$, kWh, kW
# layout class -> report class (names of informe_gestao.CLASSES); SD options -> class 09
CLASSE = {"Residencial": "Residencial", "Residencial Baixa Renda": "Residencial", "Industrial": "Industrial",
          "Comercial": "Comercial", "Rural": "Rural", "Poderes Públicos": "Poder Público",
          "Iluminação Pública": "Iluminação Pública", "Serviços Públicos": "Serviço Público",
          "Consumo Próprio": "Consumo Próprio", "SUPRIMENTO": "Uso da Distribuição",
          "USO D": "Uso da Distribuição", "GERAÇÃO": "Geradoras (P x Q)"}
SEGMENTO = {"CATIVO": "Cativo", "SUPRIMENTO": "Cativo", "LIVRE": "Livres", "USO D": "Livres", "GERAÇÃO": "Livres"}
ROTULO_09 = {"Cativo": "Suprimento (permissionária)", "Livres": "Uso da Distribuição"}


def pxq_mes(ref):
    """Layout of the month by segment x class: revenue (MR$), energy (MWh) and demand (MW, with overrun)."""
    d = pd.read_excel(DIR_RF / f"receita_faturada_{ref}.xlsx", sheet_name="Receita Faturada", header=2)
    d = d[d["OpcaoCompra"].notna() & d["TipoFaturamento"].notna()]
    cols = list(d.columns)
    valores = d.iloc[:, cols.index("Parcela B"):cols.index("ICMS") + 1].apply(pd.to_numeric, errors="coerce")
    d["Receita (MR$)"] = valores.fillna(0.0).sum(axis=1) / 1000.0                       # R$ mil -> MR$
    cons = pd.to_numeric(d["CONSUMO"], errors="coerce").fillna(0.0)
    ultra = pd.to_numeric(d.get("DEMANDA ULTRAPASSAGEM", 0.0), errors="coerce").fillna(0.0)
    d["Energia (MWh)"] = np.where(d["Unidade"] == "E", cons, 0.0)
    d["Demanda (MW)"] = np.where(d["Unidade"] == "D", cons + ultra, 0.0)
    d["Ultrapassagem (MW)"] = np.where(d["Unidade"] == "D", ultra, 0.0)
    d["Segmento"] = d["OpcaoCompra"].map(SEGMENTO)
    d["Classe informe"] = d["Classe"].map(CLASSE)
    sem = d["Segmento"].isna() | d["Classe informe"].isna()
    if sem.any():
        raise ValueError(f"{ref}: opcao ou classe sem de-para: {d.loc[sem, ['OpcaoCompra', 'Classe']].drop_duplicates().values}")
    return d.groupby(["Segmento", "Classe informe"])[
        ["Receita (MR$)", "Energia (MWh)", "Demanda (MW)", "Ultrapassagem (MW)"]].sum()


def confere_mes(ref, informe):
    pxq = pxq_mes(ref)
    linhas = []
    for (grandeza, seg), (aba, titulos) in TABELAS.items():
        inf = le_tabela(informe, aba, titulos, ref) / DIVISOR_INFORME[grandeza]
        total_inf = float(inf.pop("Total"))
        p = pxq.loc[seg, grandeza] if seg in pxq.index.get_level_values(0) else pd.Series(dtype=float)
        classes = list(dict.fromkeys(list(inf.index) + list(p.index)))
        for c in classes:
            vi, vp = float(inf.get(c, 0.0)), float(p.get(c, 0.0))
            if abs(vi) < 1e-9 and abs(vp) < 1e-9:
                continue
            nome = ROTULO_09[seg] if c == "Uso da Distribuição" else c
            ultra = float(pxq.loc[(seg, c), "Ultrapassagem (MW)"]) if grandeza == "Demanda (MW)" and (seg, c) in pxq.index else np.nan
            linhas.append([ref, seg, grandeza, nome, vi, vp, vp - vi, ultra])
        soma_classes = float(inf.sum())
        if abs(soma_classes - total_inf) > 1e-6 * max(1.0, abs(total_inf)):
            print(f"ATENCAO {ref} {seg} {grandeza}: soma das classes do Informe {soma_classes:,.3f} "
                  f"difere do Total {total_inf:,.3f}")
        ultra_tot = float(pxq.loc[seg, "Ultrapassagem (MW)"].sum()) if grandeza == "Demanda (MW)" else np.nan
        linhas.append([ref, seg, grandeza, "Total", total_inf, float(p.sum()), float(p.sum()) - total_inf, ultra_tot])
    return pd.DataFrame(linhas, columns=["Mês", "Segmento", "Grandeza", "Classe", "Informe", "P x Q", "Diferença",
                                         "Ultrapassagem no P x Q (MW)"])


def grava(tab, informe, meses, sufixo=""):
    tab["Diferença (%)"] = tab["Diferença"] / tab["Informe"].where(tab["Informe"].abs() > 1e-9)
    tot = tab[tab["Classe"] == "Total"]
    geral = (tot.groupby(["Mês", "Grandeza"])[["Informe", "P x Q", "Diferença"]].sum().reset_index()
             .assign(Segmento="Total geral"))
    geral["Diferença (%)"] = geral["Diferença"] / geral["Informe"].where(geral["Informe"].abs() > 1e-9)
    resumo = pd.concat([tot.drop(columns=["Classe"]), geral], ignore_index=True)
    ordem = {"Receita (MR$)": 0, "Energia (MWh)": 1, "Demanda (MW)": 2}
    resumo = resumo.sort_values(["Grandeza", "Mês", "Segmento"], key=lambda s: s.map(ordem) if s.name == "Grandeza" else s)
    resumo = resumo[["Grandeza", "Mês", "Segmento", "Informe", "P x Q", "Diferença", "Diferença (%)",
                     "Ultrapassagem no P x Q (MW)"]]
    leia = pd.DataFrame({"Check P x Q x Informe de Gestão (Enel SP)": [
        f"Informe: {Path(informe).name}. Meses: {meses[0]} a {meses[-1]}. Layouts: {DIR_RF}.",
        "P x Q = layout Receita Faturada (BW + SD; FAT + REFAT + CNR). Diferença = P x Q − Informe.",
        "Receita (MR$) com tributos: Parcela B a ICMS do layout x Receita de Fornecimento (aba 3.2).",
        "Energia (MWh): CONSUMO das linhas E x Consumo Faturado (aba 2.1).",
        "Demanda (MW): CONSUMO das linhas D + DEMANDA ULTRAPASSAGEM x Demanda Faturada (aba 2.2). No livre o BW não traz a quantidade da ultrapassagem.",
        "Cativo inclui o suprimento (classe 09 do Informe); Livres inclui o uso da distribuição (classe 09) e as geradoras.",
        "Geradoras: o Informe as distribui pelas classes; no P x Q ficam na linha 'Geradoras (P x Q)'. Por isso o livre só fecha no total do segmento.",
        "Residencial Baixa Renda do layout está na classe Residencial."]})
    DIR_SAIDA.mkdir(parents=True, exist_ok=True)
    arq = DIR_SAIDA / f"check_informe_gestao_{meses[0]}_a_{meses[-1]}{sufixo}.xlsx"
    with pd.ExcelWriter(arq, engine="openpyxl") as w:
        resumo.to_excel(w, sheet_name="Resumo", index=False)
        tab.to_excel(w, sheet_name="Por classe", index=False)
        leia.to_excel(w, sheet_name="Leia-me", index=False)
        for nome in ("Resumo", "Por classe"):
            ws = w.sheets[nome]
            cab = [c.value for c in ws[1]]
            for row in ws.iter_rows(min_row=2):
                for c, nome_col in zip(row, cab):
                    if nome_col == "Diferença (%)":
                        c.number_format = "0.000%"
                    elif nome_col in ("Informe", "P x Q", "Diferença", "Ultrapassagem no P x Q (MW)"):
                        c.number_format = "#,##0.000;-#,##0.000;\"-\""
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 18
        w.sheets["Leia-me"].column_dimensions["A"].width = 140
    return arq, resumo


if __name__ == "__main__":
    args = sys.argv[1:]
    informe = None
    if "--informe" in args:
        i = args.index("--informe")
        informe = Path(args[i + 1])
        del args[i:i + 2]
    sufixo = ""
    if "--rf-dir" in args:
        i = args.index("--rf-dir")
        DIR_RF = Path(args[i + 1])
        sufixo = f"_{DIR_RF.name}"
        del args[i:i + 2]
    disponiveis = sorted(p.stem[-7:] for p in DIR_RF.glob("receita_faturada_????-??.xlsx"))
    if len(args) == 2:
        meses = [m for m in disponiveis if args[0] <= m <= args[1]]
    else:
        meses = args or disponiveis
    if informe is None:
        informe = BASE / "src" / f"Informe_de_Gestão_{meses[-1][:4]}_Enel_Distribuição_SP.xlsb"
    if not informe.exists():
        sys.exit(f"Informe nao encontrado: {informe}")
    tab = pd.concat([confere_mes(ref, informe) for ref in meses], ignore_index=True)
    arq, resumo = grava(tab, informe, meses, sufixo)
    with pd.option_context("display.width", 200, "display.max_rows", 200):
        print(resumo.drop(columns=["Ultrapassagem no P x Q (MW)"]).round(
            {"Informe": 3, "P x Q": 3, "Diferença": 3, "Diferença (%)": 5}).to_string(index=False))
    print(f"gravado: {arq}")
