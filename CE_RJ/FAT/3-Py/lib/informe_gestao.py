"""Management report (Informe de Gestão) of CE and RJ: reading and check of the P x Q outputs.

Used by the free-customer notebook (02_Abertura_PxQ_livres.ipynb) and by the captive script (04_pxq_cativo.py), so the two
processes compare with the report in the same way.

Particularities of the reports (they are not standardized between CE and RJ):
- file name: RJ "Informe_de_Gestão_<AAAAMM>_(Enel Distribuição RJ).xlsb"; CE
  "Informe de Gestão <AAAA> (Enel Distribuição CE)_<AAAAMM>.xlsb". The file is found by distributor and month;
- captive table title: CE "Consumo Faturado (Cativo) - KWh", RJ "Cativos A + B" (sheet 2.1);
- CE captive tables carry a second, unlabeled total (without "Uso da Distribuição") next to "Total": the
  columns are always located by label, never by position;
- a row of a past month may carry a text note in the month column (CE, Sep/2025): it is skipped;
- the ICMS DEVEC table (sheet 4.1) exists only in RJ.

What the report means (checked on Oct/2026, decisions of 01/12/2026):
- "Receita de Fornecimento" (sheet 3.2) includes ICMS, PIS and COFINS and has no revenue for "Consumo Próprio";
- captives and free customers: the revenue compared is the sum of the energy-related columns of the base
  (tariff revenue + flag + demand overrun + taxes); the billed total (total_fat / TOTAL_FAT) is not used, since
  what it carries beyond those columns is unknown until the bills are checked (02/12/2026; P16, P28);
- captives: the report energy and revenue carry "Uso da Distribuição", which is not in the captive base;
- free customers: without the ICMS DEVEC (RJ) and without the SD (the report has no SD); the energy includes the
  SD (Elektro).
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd

# report class code -> "Classe principal" of the P x Q layout
CLASSES = {"01": "Residencial", "02": "Industrial", "03": "Comercial", "04": "Rural", "05": "Poder Público",
           "06": "Iluminação Pública", "07": "Serviço Público", "08": "Consumo Próprio",
           "09": "Uso da Distribuição"}
# (sheet, accepted titles) of each table, by process
TABELAS = {
    "livres": {"energia": ("2.1_Consumo Faturado", ["Consumo Faturado (Livres)"]),
               "receita": ("3.2_Receita de Fornecimento", ["Receita de Fornecimento (Livres)"]),
               "devec": ("4.1_ICMS", ["DEVEC"])},
    "cativo": {"energia": ("2.1_Consumo Faturado", ["Consumo Faturado (Cativo)", "Cativos A + B"]),
               "receita": ("3.2_Receita de Fornecimento", ["Receita de Fornecimento (Cativo)"])},
}
# classes left out of the comparable total: no revenue in the report (Consumo Próprio); not in the captive base
FORA_DA_COMPARACAO = {"livres": {"receita": {"Consumo Próprio"}, "energia": set()},
                      "cativo": {"receita": {"Consumo Próprio", "Uso da Distribuição"},
                                 "energia": {"Uso da Distribuição"}}}
TOL_INFORME_PCT = 0.01            # comparable total within 1% of the report


def localiza(pasta, uf, ref):
    """Report of the distributor and month (AAAA-MM) in the folder, whatever the name pattern; None if absent."""
    pasta = Path(pasta)
    if not pasta.exists():
        return None
    aaaamm = ref.replace("-", "")
    achados = [a for a in pasta.glob("*.xlsb")
               if "inform" in a.name.lower() and f"distribuição {uf.lower()})" in a.name.lower() and aaaamm in a.name]
    return max(achados, key=lambda a: a.stat().st_mtime) if achados else None


def _linhas(arquivo, aba):
    from pyxlsb import open_workbook
    with open_workbook(str(arquivo)) as wb:
        with wb.get_sheet(aba) as sh:
            return [[c.v for c in r] for r in sh.rows()]


def le_tabela(arquivo, aba, titulos, ref):
    """Values of the month in the table whose title starts with one of `titulos`: one per class (CLASSES names)
    and "Total" (the column labelled "Total"). Raises KeyError when no table has the title."""
    linhas = _linhas(arquivo, aba)
    ini = next((i for i, r in enumerate(linhas)
                if any(isinstance(v, str) and any(v.strip().startswith(t) for t in titulos) for v in r)), None)
    if ini is None:
        raise KeyError(f"{aba}: tabela {titulos} nao encontrada")
    cab = next(i for i in range(ini, len(linhas)) if "Total" in linhas[i])
    c_tot = linhas[cab].index("Total")
    c_ano = linhas[cab].index("Ano") if "Ano" in linhas[cab] else 1
    c_mes = linhas[cab].index("Mês") if "Mês" in linhas[cab] else 2
    # class labels ("• 01 •\nRESIDENCIAL"): first row after the title that carries them; tables without their
    # own labels (RJ DEVEC) use the labels of the table above, same columns
    def tem_rotulo(i):
        return any(isinstance(v, str) and v.strip().startswith("•") for v in linhas[i])
    prox_titulo = next((i for i in range(cab + 1, len(linhas))
                        if any(isinstance(v, str) and v.strip() == "Total" for v in linhas[i])), len(linhas))
    lab = next((i for i in range(ini, prox_titulo) if tem_rotulo(i)), None)
    if lab is None:
        lab = next(i for i in range(ini, -1, -1) if tem_rotulo(i))
    inicio_dados = max(lab, cab) + 1
    col_classe = {}
    for j, v in enumerate(linhas[lab]):
        m = re.match(r"•\s*(\d{2})\s*•", str(v).strip())
        if m and m.group(1) in CLASSES:
            col_classe[CLASSES[m.group(1)]] = j
    ano_alvo, mes_alvo = int(ref[:4]), int(ref[5:7])
    ano = None
    for r in linhas[inicio_dados:]:
        if len(r) <= c_tot:
            continue
        if isinstance(r[c_ano], (int, float)):
            ano = int(r[c_ano])
        elif isinstance(r[c_ano], str) and r[c_ano].strip().startswith("Total") and ano == ano_alvo:
            break
        if ano == ano_alvo and isinstance(r[c_mes], (int, float)) and int(r[c_mes]) == mes_alvo:
            valores = {k: float(r[j] or 0.0) for k, j in col_classe.items()}
            valores["Total"] = float(r[c_tot] or 0.0)
            return pd.Series(valores)
    raise KeyError(f"{aba} / {titulos}: mes {ref} nao encontrado")


def confere(processo, uf, ref, arquivo, energia_kwh, receita_brl):
    """Check of the P x Q against the report, by class.

    energia_kwh: P x Q billed energy by class (kWh). receita_brl: P x Q revenue by class (R$), as the report
    defines it for the process (see the module docstring); for the free customers the ICMS DEVEC of the report
    is subtracted here. Returns (table by class, fields of the control table)."""
    vazio = {"INFORME_ARQUIVO": None, "INFORME_ENERGIA_MWH": np.nan, "PXQ_ENERGIA_MWH": np.nan,
             "INFORME_DIF_ENERGIA_PCT": np.nan, "INFORME_RECEITA_BRL": np.nan, "PXQ_RECEITA_BRL": np.nan,
             "INFORME_DIF_RECEITA_PCT": np.nan, "INFORME_OK": None}
    if arquivo is None:
        print(f"ATENCAO: Informe de Gestao de {uf} {ref} nao encontrado - conferencia nao feita")
        return pd.DataFrame(), vazio
    tab = TABELAS[processo]
    inf_e = le_tabela(arquivo, *tab["energia"], ref) / 1000.0                       # MWh
    inf_r = le_tabela(arquivo, *tab["receita"], ref)
    pxq_r = receita_brl.copy()
    if "devec" in tab:
        try:
            devec = le_tabela(arquivo, *tab["devec"], ref).drop("Total")
            pxq_r = pxq_r.sub(devec, fill_value=0.0)
            print(f"ICMS DEVEC do Informe retirado da receita dos livres: {devec.sum() / 1e6:,.2f} MR$")
        except KeyError:
            pass                                                                     # no DEVEC table (CE)
    partes, campos = [], {"INFORME_ARQUIVO": Path(arquivo).name}
    for grandeza, inf, pxq, rotulo in (("energia", inf_e, energia_kwh / 1000.0, "Energia (MWh)"),
                                       ("receita", inf_r, pxq_r, "Receita com tributos (R$)")):
        classes = [c for c in CLASSES.values() if c in inf.index or c in pxq.index]
        d = pd.DataFrame({"Informe": inf.reindex(classes).fillna(0.0), "P x Q": pxq.reindex(classes).fillna(0.0)})
        d["Na comparação"] = ~d.index.isin(FORA_DA_COMPARACAO[processo][grandeza])
        d["Diferença"] = d["P x Q"] - d["Informe"]
        d["Diferença (%)"] = d["Diferença"] / d["Informe"].where(d["Informe"] != 0)
        tot = d[d["Na comparação"]][["Informe", "P x Q"]].sum()
        dif_pct = (tot["P x Q"] - tot["Informe"]) / tot["Informe"] if tot["Informe"] else np.nan
        d.loc["Total comparável"] = [tot["Informe"], tot["P x Q"], True, tot["P x Q"] - tot["Informe"], dif_pct]
        d.insert(0, "Grandeza", rotulo)
        partes.append(d.rename_axis("Classe").reset_index())
        chave = "ENERGIA_MWH" if grandeza == "energia" else "RECEITA_BRL"
        campos[f"INFORME_{chave}"] = tot["Informe"]
        campos[f"PXQ_{chave}"] = tot["P x Q"]
        campos[f"INFORME_DIF_{grandeza.upper()}_PCT"] = dif_pct
    campos["INFORME_OK"] = bool(abs(campos["INFORME_DIF_ENERGIA_PCT"]) <= TOL_INFORME_PCT
                                and abs(campos["INFORME_DIF_RECEITA_PCT"]) <= TOL_INFORME_PCT)
    tabela = pd.concat(partes, ignore_index=True)
    tabela.insert(0, "Referência", ref)
    tabela.insert(0, "Distribuidora", uf)
    tabela.insert(0, "Processo", processo.upper())
    # print: energy in MWh, revenue in MR$
    imp = tabela.copy()
    eh_r = imp["Grandeza"].str.startswith("Receita")
    imp.loc[eh_r, ["Informe", "P x Q", "Diferença"]] = imp.loc[eh_r, ["Informe", "P x Q", "Diferença"]] / 1e6
    imp["Grandeza"] = imp["Grandeza"].str.replace("(R$)", "(MR$)", regex=False)
    print(f"Conferencia com o Informe de Gestao ({Path(arquivo).name}):")
    print(imp.drop(columns=["Processo", "Distribuidora", "Referência"]).round(
        {"Informe": 2, "P x Q": 2, "Diferença": 2, "Diferença (%)": 4}).to_string(index=False))
    print(("Informe de Gestao: OK" if campos["INFORME_OK"] else
           f"ATENCAO: diferenca acima de {TOL_INFORME_PCT:.0%} do Informe de Gestao") +
          f" (energia {campos['INFORME_DIF_ENERGIA_PCT']:+.2%}, receita {campos['INFORME_DIF_RECEITA_PCT']:+.2%})")
    return tabela, campos
