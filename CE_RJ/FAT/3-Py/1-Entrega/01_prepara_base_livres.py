# %% [markdown]
# # Base dos livres (SAMP LV): preparacao para o P x Q
#
# Le todas as extracoes SAMP LV da pasta `src/LV`, em qualquer formato de entrega, e grava uma base
# padronizada por distribuidora e mes, lida pelo `02_Abertura_PxQ_livres.ipynb`:
# `src/LV/padronizado/LV_<UF>_<AAAA-MM>.parquet` (decisao de 03/12/2026).
#
# | Entrega | Exemplo | Mes |
# |---|---|---|
# | Um arquivo por mes, uma aba | `10.2026_SAMP_RJ LV.XLSX` | do nome do arquivo (`MM.AAAA`) |
# | Varios meses num arquivo, uma aba por mes | `CE LV jan26 a set26.xlsx` (abas `jan26` ... `set26`) | do nome da aba (`mmmaa`) |
#
# Distribuidora: `CE` ou `RJ` no nome do arquivo. Padronizacao, aba a aba:
#
# - prefixo `ZISU_T_SAMP_M_LV-` retirado; nomes tecnicos do SAP trocados pelos do layout (`OPBEL` -> `Nº doc.`,
#   `VKONT` -> `Cta.contrato`, `TARIFTYP` -> `Ctg.tar.`, `TEMP_AREA` -> `ZnTemp.` etc.);
# - colunas fora do layout (`Moeda`, colunas de calculo manual) descartadas e informadas;
# - falta de coluna do layout interrompe a aba;
# - o mes da aba tem de ser o mes da maioria das datas dos documentos; se nao for (aba copiada de outro mes),
#   a aba e descartada e informada;
# - o mesmo mes em duas entregas: vale o arquivo mais recente, com aviso.
#
# Resumo: `src/LV/padronizado/preparacao_resumo.csv` (uma linha por aba lida).

# %% Parametros
import os
import re
from pathlib import Path

import pandas as pd

ROOT = Path(os.environ.get("PXQ_ROOT", r"C:\python_projects\claude\p_x_q"))
DIR_LV = ROOT / "CE_RJ" / "FAT" / "src" / "LV"
DIR_SAIDA = DIR_LV / "padronizado"
# optional filter: only these distributors / months (comma separated); empty = everything found
UFS = [u for u in os.environ.get("PXQ_UFS", "").split(",") if u]
REFS = [r for r in os.environ.get("PXQ_REFS", "").split(",") if r]

PREFIXO = "ZISU_T_SAMP_M_LV-"
# SAP technical names -> layout names (RJ jul/2026 came with the technical names)
NOMES_SAP = {"DATA": "Data", "OPBEL": "Nº doc.", "TIPO_ARQUIVO": "Código Arquivo", "VKONT": "Cta.contrato",
             "TARIFTYP": "Ctg.tar.", "TEMP_AREA": "ZnTemp."}
TEXTO = ["Nº doc.", "Código Arquivo", "Cta.contrato", "CLASSE_CONSUMO", "MODAL_TARIFARIA", "SUBGRUPO_TARIFA",
         "Ctg.tar.", "ZnTemp."]
NUMERO = ["CONS_PONTA_TUSD", "CONS_FPONTA_TUSD", "CONS_RESERVADO_TUSD", "CONS_INTERMED_TUSD", "CONS_NSA_TUSD",
          "RECEITA_PONTA", "RECEITA_FPONTA", "RECEITA_RESERVADO", "RECEITA_INTERMED", "RECEITA_NSA", "TOTAL_FAT",
          "ICMS", "PIS", "COFINS", "RECEITA_BANDEIRA", "DEM_PONTA", "DEM_FPONTA", "DEM_NSA", "ULT_DEM_PONTA",
          "ULT_DEM_FPONTA", "ULT_DEM_NSA", "RECEITA_DEM_PONTA", "RECEITA_DEM_FPONTA", "RECEITA_DEM_NSA",
          "RECEITA_ULT_DEM_PONTA", "RECEITA_ULT_DEM_FPONTA", "RECEITA_ULT_DEM_NSA", "DEM_CONTRAT_PTA",
          "DEM_CONTRAT_FPTA", "DEM_CONTRAT_NSA", "SUBSCARFI", "SUBSGERFI", "SUBSDIST", "RECEITABANDEIRASNP",
          "RECEITABANDEIRASFP", "RECEITABANDEIRASINT", "RECEITABANDEIRASRV", "RECEITABANDEIRASNSA"]
LAYOUT = ["Data"] + TEXTO + NUMERO
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


# %% Funcoes
def uf_do_nome(nome):
    """Distributor in the file name (CE or RJ as a separate token); None when absent or ambiguous."""
    achados = set(re.findall(r"(?<![A-Z])(CE|RJ)(?![A-Z])", nome.upper()))
    return achados.pop() if len(achados) == 1 else None


def mes_da_aba(arquivo, aba, n_abas):
    """Month (AAAA-MM) of a sheet: from the sheet name (mmmaa) or, in a single-sheet file, from the file name."""
    m = re.fullmatch(r"\s*([a-zç]{3})\s*(\d{2})\s*", aba.lower())
    if m and m.group(1) in MESES:
        return f"20{m.group(2)}-{MESES.index(m.group(1)) + 1:02d}"
    m = re.search(r"(\d{2})\.(\d{4})", arquivo.name)
    if n_abas == 1 and m:
        return f"{m.group(2)}-{m.group(1)}"
    return None


def padroniza(df):
    """Layout column names; returns the frame in the layout order and the discarded columns."""
    df = df.rename(columns=lambda c: str(c).strip().replace(PREFIXO, ""))
    df = df.rename(columns=NOMES_SAP)
    faltando = [c for c in LAYOUT if c not in df.columns]
    if faltando:
        raise ValueError(f"colunas do layout ausentes: {faltando}")
    descartadas = [c for c in df.columns if c not in LAYOUT]
    return df[LAYOUT].copy(), descartadas


# %% Leitura de todas as entregas
arquivos = sorted(a for a in DIR_LV.glob("*.xls*") if not a.name.startswith("~$"))
resumo, bases = [], {}
for arq in arquivos:
    uf = uf_do_nome(arq.name)
    if uf is None:
        print(f"ATENCAO: {arq.name}: distribuidora nao identificada no nome - arquivo ignorado")
        continue
    if UFS and uf not in UFS:
        continue
    abas = pd.read_excel(arq, sheet_name=None, dtype=object)
    for aba, bruto in abas.items():
        ref = mes_da_aba(arq, aba, len(abas))
        lin = {"ARQUIVO": arq.name, "ABA": aba, "UF": uf, "REFERENCIA": ref, "LINHAS": len(bruto)}
        if ref is None:
            resumo.append({**lin, "SITUACAO": "DESCARTADA: mes nao identificado"})
            print(f"ATENCAO: {arq.name} / {aba}: mes nao identificado - aba ignorada")
            continue
        if REFS and ref not in REFS:
            continue
        df, descartadas = padroniza(bruto)
        df["LINHA_EXCEL"] = df.index + 2                       # header is Excel row 1
        df["ARQUIVO_ORIGEM"] = f"{arq.name} / {aba}"
        df = df[df["Nº doc."].notna()].copy()                  # drops manual check rows at the bottom
        df["Data"] = pd.to_datetime(df["Data"], errors="raise")
        for c in TEXTO:                                        # codes as text, without a trailing ".0"
            df[c] = df[c].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
        df["Código Arquivo"] = df["Código Arquivo"].str.zfill(2)
        for c in NUMERO:
            df[c] = pd.to_numeric(df[c].replace({"": None}), errors="raise").fillna(0.0).astype(float)
        # the sheet month must be the month of most document dates (a sheet copied from another month fails)
        mes_datas = df["Data"].dt.to_period("M").astype(str).value_counts()
        lin.update({"DOCUMENTOS": len(df), "MES_DAS_DATAS": mes_datas.index[0],
                    "PCT_NO_MES": round(mes_datas.get(ref, 0) / len(df), 4),
                    "COLUNAS_DESCARTADAS": " | ".join(descartadas)})
        if mes_datas.index[0] != ref:
            lin["SITUACAO"] = f"DESCARTADA: documentos de {mes_datas.index[0]}"
            print(f"ATENCAO: {arq.name} / {aba}: aba de {ref}, mas {mes_datas.iloc[0]} de {len(df)} documentos "
                  f"sao de {mes_datas.index[0]} - aba ignorada (copia de outro mes?)")
            resumo.append(lin)
            continue
        if (uf, ref) in bases:
            anterior = bases[(uf, ref)]
            mais_recente = arq.stat().st_mtime >= Path(DIR_LV / anterior[1].split(" / ")[0]).stat().st_mtime
            print(f"ATENCAO: {uf} {ref} em duas entregas ({anterior[1]} e {arq.name} / {aba}); vale a mais recente")
            if not mais_recente:
                resumo.append({**lin, "SITUACAO": "DESCARTADA: mes em entrega mais recente"})
                continue
            resumo = [r if not (r["UF"] == uf and r["REFERENCIA"] == ref and r.get("SITUACAO") == "OK")
                      else {**r, "SITUACAO": "DESCARTADA: mes em entrega mais recente"} for r in resumo]
        lin["SITUACAO"] = "OK"
        resumo.append(lin)
        bases[(uf, ref)] = (df, f"{arq.name} / {aba}")
        if descartadas:
            print(f"{arq.name} / {aba}: colunas fora do layout descartadas: {descartadas}")

# %% Gravacao
DIR_SAIDA.mkdir(exist_ok=True)
for (uf, ref), (df, origem) in sorted(bases.items()):
    saida = DIR_SAIDA / f"LV_{uf}_{ref}.parquet"
    df.to_parquet(saida, index=False)
    print(f"gravado: {saida.name} ({len(df)} documentos, {origem})")
res = pd.DataFrame(resumo)
arq_res = DIR_SAIDA / "preparacao_resumo.csv"
if arq_res.exists() and (UFS or REFS):              # partial run: keep the other rows of the summary
    ant = pd.read_csv(arq_res, sep=";", encoding="utf-8-sig", dtype=str)
    ant = ant[~ant.set_index(["UF", "REFERENCIA"]).index.isin(res.set_index(["UF", "REFERENCIA"]).index)]
    res = pd.concat([ant, res], ignore_index=True)
res.sort_values(["UF", "REFERENCIA", "ARQUIVO"]).to_csv(arq_res, sep=";", index=False, encoding="utf-8-sig")
descartes = res[res["SITUACAO"].astype(str).str.startswith("DESCARTADA")]
print(f"\nresumo: {arq_res}")
print(res[res["SITUACAO"] == "OK"].groupby("UF")["REFERENCIA"].apply(lambda s: ", ".join(sorted(s))).to_string())
if len(descartes):
    print("\nABAS DESCARTADAS:")
    print(descartes[["ARQUIVO", "ABA", "REFERENCIA", "SITUACAO"]].to_string(index=False))
