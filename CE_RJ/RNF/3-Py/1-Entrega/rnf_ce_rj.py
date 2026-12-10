# %% [markdown]
# ## RNF de CE e RJ: replicacao do relatorio comercial e abertura por item tarifario
#
# Replica a Renda Nao Faturada (RNF) do relatorio comercial do mes e abre o valor por item tarifario, com a
# composicao do P x Q do faturamento (CE_RJ/FAT) do mesmo mes.
#
# Fontes (CE_RJ/RNF/src/<UF>/<AAAAMM>; parquets do sistema em CE_RJ/RNF/src/parquet):
# | Fonte | Arquivo | O que entra |
# |---|---|---|
# | Sistema BT (grupo B) | `<UF>_RNF_SISTEMA_BT_<AAAAMM>.parquet` (prepara_base_rnf_sistema.py) | versao (lida ou CONSFAT) escolhida mes a mes; lotes estimados liquidos dos ja presentes |
# | Sistema AT (grupo A) | `<UF>_RNF_SISTEMA_AT_<AAAAMM>.parquet` | energia e demanda, versao escolhida mes a mes |
# | Relatorio consolidado | `Fast_<MMAAAA>*<UF>*.xlsb` | aliquotas, totais por classe, fechamento (Check), lotes estimados e expurgados |
# | TOI, Pendentes, Livres | `*<UF>*RNF_TOI_<MMAAAA>*`, `*RNFClientesPendentes_<MMAAAA>*`, `*RNF_Livres_<MMAAAA>*` | energia e valor por grupo e classe |
#
# Metodo:
# 1. Cada fonte vira linhas RNF (fonte, grupo, classe, subgrupo, modalidade, unidade), com energia, valor bruto,
#    PIS/COFINS, valor liquido e bandeira. O total de cada fonte fecha com o relatorio; a diferenca entre o
#    arquivo do sistema e o relatorio vira a linha "Ajuste ao relatorio".
# 2. O valor liquido de cada linha e aberto pela composicao do bloco 2 do P x Q do faturamento do mesmo mes
#    (mesmo processo, subgrupo, modalidade, classe e unidade; sem correspondencia, o criterio e relaxado e o nivel
#    usado fica registrado). A energia da linha e distribuida pela mesma composicao.
# 3. Saidas: relatorio detalhado `1-Entrega/rnf/rnf_<UF>_<ref>.xlsx` e layout Receita Faturada
#    `1-Entrega/receita_nao_faturada/receita_nao_faturada_<UF>_<ref>.xlsx` (provisao, estorno, saldo e saldo YTD, por
#    common/3-Py/rnf_saldo.py), com o modelo comum.
#
# Uso: `python rnf_ce_rj.py <UF> <AAAA-MM>` (ou variaveis PXQ_UF e PXQ_REF).
# O layout segue as regras de `CE_RJ/FAT/3-Py/1-Entrega/consolida_pxq.py` (funcoes de modelo copiadas).

# %%
import copy
import datetime as dt
import glob
import os
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from pyxlsb import open_workbook

# ------------------------------------------------ parameters
ROOT = Path(os.environ.get("PXQ_ROOT", r"C:\python_projects\claude\p_x_q"))
UF = os.environ.get("PXQ_UF", "RJ")
REF = os.environ.get("PXQ_REF", "2026-10")
if len(sys.argv) >= 3 and not sys.argv[1].startswith("-"):
    UF, REF = sys.argv[1].upper(), sys.argv[2]
AAAA, MM = REF[:4], REF[5:7]

BASE = ROOT / "CE_RJ" / "RNF"
# shared RNF rules (provision, reversal, balance, YTD), same as SP
sys.path.insert(0, str(ROOT / "common" / "3-Py"))
import rnf_saldo  # noqa: E402
SRC = BASE / "src" / UF / f"{AAAA}{MM}"     # monthly sources of the distributor
DIR_PARQ = BASE / "src" / "parquet"
DIR_FAT = ROOT / "CE_RJ" / "FAT" / "1-Entrega" / "parquet" / f"{UF}_{REF}"
ARQ_DE_PARA = BASE / "docs" / "CL_SUB_TAR.xlsx"
ARQ_MODELO = ROOT / "common" / "tbl" / "modelo" / "De-Para_Modelo_PyC_sugerido.xlsx"
SAIDA_DET = BASE / "1-Entrega" / "rnf" / f"rnf_{UF}_{REF}.xlsx"
SAIDA_LAY = BASE / "1-Entrega" / "receita_nao_faturada" / f"receita_nao_faturada_{UF}_{REF}.xlsx"

TOL_FATOR = 1e-4          # PIS/COFINS factor of the manual reports: max spread across classes
TOL_RS = 1.0              # R$ tolerance of the conferences
PIS_LIVRES = "fora"       # Livres report: "fora" -> net = gross / (1 + rate); "dentro" -> net = gross * (1 - rate)
MR = 1e6
ESCALA_LAYOUT = 1e3       # layout model in R$ mil


def secao(titulo):
    """Log block: separator line and title (ASCII only, the batch log console breaks accents)."""
    print("-" * 100 + f"\n{titulo}", flush=True)

# commercial tariff code -> (subgroup as in the FAT key, modality)
COD_TARIFA = {"A2_AZ": ("A2", "Azul"), "A3_AZ": ("A3", "Azul"), "A3A_VD": ("A3a", "Verde"), "A3A_AZ": ("A3a", "Azul"),
              "A4_AZ": ("A4", "Azul"), "A4_VD": ("A4", "Verde"), "B1_RESID": ("B1", "Convencional"),
              "B2_RUR": ("B2", "Convencional"), "B3_OUTROS": ("B3", "Convencional"), "B4A_IP": ("B4", "Convencional"),
              "B4B_IP": ("B4", "Convencional"), "A3_GER": ("A3", "Geração"), "A4_GER": ("A4", "Geração")}
# class labels of the commercial reports -> class of the FAT tables
CLASSE_REL = {"RESIDENCIAL": "Residencial", "INDUSTRIAL": "Industrial", "COMERCIAL": "Comercial",
              "COMERCIAL,SERV.OUTR.": "Comercial", "RURAL": "Rural", "PODER PUBLICO": "Poder Público",
              "PODERES PUBLICOS": "Poder Público", "ILUMINACAO PUBLICA": "Iluminação Pública",
              "SERVICOS PUBLICOS": "Serviço Público", "CONSUMO PROPRIO": "Consumo Próprio",
              "USO E DISTRIBUICAO": "Uso da Distribuição", "REVENDA": "Revenda"}
# report class "Residencial" (manual reports) covers the low-income subclasses too
CLASSES_GRUPO = {"Residencial": ["Residencial", "Residencial Baixa Renda"]}
TIPOS = ["RNF", "RNF_LOTES_ESTIMADOS", "RNF_AJUSTE_RELATORIO", "RNF_TOI", "RNF_PENDENTES"]


def norm(texto):
    """Case- and accent-insensitive key."""
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return " ".join(t.upper().split())


def um_arquivo(padrao):
    """Exactly one file matching the pattern (case-insensitive) in src."""
    alvo = re.compile(fnmatch_regex(padrao), re.I)
    achados = [p for p in SRC.iterdir() if p.is_file() and alvo.fullmatch(p.name)]
    if len(achados) != 1:
        raise SystemExit(f"Esperado 1 arquivo para {padrao} em {SRC}; encontrados: {[p.name for p in achados]}")
    return achados[0]


def fnmatch_regex(padrao):
    """Glob pattern -> regex (only * is used)."""
    return ".*".join(re.escape(p) for p in padrao.split("*"))


def le_xlsb(arq, aba):
    """Sheet of an xlsb as {(row, col): value} (0-based)."""
    cel = {}
    with open_workbook(str(arq)) as wb:
        with wb.get_sheet(aba) as sh:
            for r in sh.rows():
                for c in r:
                    if c.v not in (None, ""):
                        cel[(c.r, c.c)] = c.v
    return cel


def acha(cel, texto, col=None):
    """(row, col) of the first cell whose text starts with texto (normalized)."""
    alvo = norm(texto)
    for (r, c), v in sorted(cel.items()):
        if isinstance(v, str) and norm(v).startswith(alvo) and (col is None or c == col):
            return r, c
    raise KeyError(texto)


# the opening needs the FAT P x Q of the same month (captive and free customers): stop early if missing
faltam_fat = [f"{proc}_{t}.parquet" for proc in ("cativo", "livres") for t in ("componentes", "componentes_be", "familias")
              if not (DIR_FAT / f"{proc}_{t}.parquet").exists()]
if faltam_fat:
    raise SystemExit(f"Sem o P x Q do faturamento de {UF} {REF} em {DIR_FAT}: faltam {', '.join(faltam_fat)}")

# %% [markdown]
# ### 1. Relatorio consolidado (xlsb): aliquotas, totais por classe e lotes estimados

# %%
ARQ_REL = um_arquivo(f"Fast_{MM}{AAAA}*{UF}*.xlsb")
rel = le_xlsb(ARQ_REL, "• Renda Não Faturada •")
r_pis, _ = acha(rel, "Alíquota de PIS")
r_cof, _ = acha(rel, "Alíquota de COFINS")
ALIQ = rel[(r_pis, 2)] + rel[(r_cof, 2)]
secao("LEITURA DO RELATORIO E DO SISTEMA")
print(f"Relatorio: {ARQ_REL.name} | PIS {rel[(r_pis, 2)]:.4f} + COFINS {rel[(r_cof, 2)]:.4f} = {ALIQ:.4f}")


def num(v):
    """Numeric cell value; errors (#N/A comes as '0x7') and blanks count as zero."""
    return float(v) if isinstance(v, (int, float)) else 0.0


def tabela_rel(titulo, fim, cols):
    """Class table of the report between the title row and the total row."""
    r0, _ = acha(rel, titulo)
    r1, _ = acha(rel, fim)
    linhas = []
    for r in range(r0 + 2, r1):
        cl = rel.get((r, 1))
        if isinstance(cl, str):
            linhas.append({"Classe relatório": cl, **{k: num(rel.get((r, c))) for k, c in cols.items()}})
    return pd.DataFrame(linhas)


rel_gb = tabela_rel("BASE CLIENTES COMUNS - GRUPO B", "TOTAL COMERCIAL",
                    {"kWh": 2, "sem_pis": 3, "com_pis": 5, "pis": 7})
rel_ga = tabela_rel("BASE GRANDES CLIENTES - GRUPO A", "Total GRANDES CLIENTES",
                    {"kWh": 2, "sem_pis": 3, "com_pis": 5, "dem_sem_pis": 7, "dem_pis": 8, "pis": 10})
# closing total of the system (sheet Check, current month). Some classes of the class tables may be left out of
# it (seen so far: Consumo Proprio; Revenda in Dec/25 CE): the combination that reproduces the Check total is used,
# for energy and demand at once, and the same classes are left out of the system file lines
from itertools import combinations
CLASSES_CANDIDATAS = {"CONSUMO PROPRIO": "Consumo Próprio", "REVENDA": "Revenda"}   # report label -> real class
chk = le_xlsb(ARQ_REL, "Check")
r_imp, _ = acha(chk, "Importe")
r_dem, _ = acha(chk, "Demanda não faturada")
r_ban, _ = acha(chk, "Bandeira")
CHECK_ENERGIA, CHECK_DEMANDA, CHECK_BANDEIRA = (num(chk.get((r, 3))) for r in (r_imp, r_dem, r_ban))
rotulo = lambda d: d["Classe relatório"].map(norm)
soma = lambda d, cols, fora: d.loc[~rotulo(d).isin(fora), cols].sum().sum()
escolha = None
for k in range(len(CLASSES_CANDIDATAS) + 1):
    for fora in combinations(CLASSES_CANDIDATAS, k):
        ene = soma(rel_gb, ["com_pis"], fora) + soma(rel_ga, ["com_pis"], fora)
        dem = soma(rel_ga, ["dem_sem_pis", "dem_pis"], fora)
        if abs(CHECK_ENERGIA - ene) <= TOL_RS and abs(CHECK_DEMANDA - dem) <= TOL_RS:
            escolha = set(fora)
            break
    if escolha is not None:
        break
if escolha is None:
    raise SystemExit(f"Aba Check (energia R$ {CHECK_ENERGIA:,.2f}, demanda R$ {CHECK_DEMANDA:,.2f}) diferente do "
                     f"total das classes, com ou sem {', '.join(CLASSES_CANDIDATAS)}")
CLASSES_FORA = {CLASSES_CANDIDATAS[c] for c in escolha}
if CLASSES_FORA:
    fora_ene = rel_gb.loc[rotulo(rel_gb).isin(escolha), "com_pis"].sum() + rel_ga.loc[rotulo(rel_ga).isin(escolha), "com_pis"].sum()
    fora_dem = rel_ga.loc[rotulo(rel_ga).isin(escolha), ["dem_sem_pis", "dem_pis"]].sum().sum()
    print(f"Fechamento (aba Check) sem {', '.join(sorted(CLASSES_FORA))}: MR$ {fora_ene / MR:,.3f} de energia e "
          f"MR$ {fora_dem / MR:,.3f} de demanda fora da RNF do sistema")
    rel_gb, rel_ga = rel_gb[~rotulo(rel_gb).isin(escolha)], rel_ga[~rotulo(rel_ga).isin(escolha)]

cc = le_xlsb(ARQ_REL, "CLIENTES COMUNS")
r_le, c_le = acha(cc, "Lotes Estimados")
# the two columns under the title, identified by their labels (order differs between CE and RJ)
cab_le = {norm(cc.get((r_le + 1, c), "")): c for c in range(c_le, c_le + 4)}
LOTES_KWH, LOTES_RS = num(cc.get((r_le + 2, cab_le["CONSUMO"]))), num(cc.get((r_le + 2, cab_le["IMPORTE"])))
# file total without the estimated lots, as the report computes it (block whose title says "Expurgados"): when the
# file already brings those lots, the report drops them and adds the estimate in their place
EXPURG_KWH = EXPURG_RS = None
pos_x = [k for k, v in sorted(cc.items()) if isinstance(v, str) and "EXPURGADOS" in norm(v)]
if pos_x:
    r_x, c_x = pos_x[0]
    cab_x = {c: norm(cc.get((r_x + 1, c), "")) for c in range(c_x, c_x + 6)}
    c_rs = next((c for c, t in cab_x.items() if "VALOR MONETARIO" in t), None)
    c_kwh = next((c for c, t in cab_x.items() if "RNF COM FATOR" in t), None)
    if c_rs and c_kwh:
        EXPURG_RS = EXPURG_KWH = 0.0
        for r in range(r_x + 2, r_x + 40):
            if not isinstance(cc.get((r, c_x)), (int, float)):
                break
            EXPURG_RS += num(cc.get((r, c_rs)))
            EXPURG_KWH += num(cc.get((r, c_kwh)))
if EXPURG_RS is None:
    print("  ATENCAO: bloco 'Expurgados' nao encontrado: lotes estimados somados ao arquivo inteiro")
print(f"Relatorio GB {rel_gb['kWh'].sum() / 1e3:,.0f} MWh / MR$ {rel_gb['com_pis'].sum() / MR:,.2f} | GA energia "
      f"{rel_ga['kWh'].sum() / 1e3:,.0f} MWh / MR$ {rel_ga['com_pis'].sum() / MR:,.2f} | GA demanda MR$ "
      f"{(rel_ga['dem_sem_pis'].sum() + rel_ga['dem_pis'].sum()) / MR:,.2f} | lotes estimados "
      f"{LOTES_KWH / 1e3:,.0f} MWh / MR$ {LOTES_RS / MR:,.2f}")

# %% [markdown]
# ### 2. Sistema (cativos): arquivos AT e BT

# %%
dp = pd.read_excel(ARQ_DE_PARA, sheet_name=0, dtype=str)
SUB_CLASSE = dict(zip(dp["Subclasse"].dropna().str.strip(), dp["Classe"].dropna().str.strip()))


def atributos(df):
    """Class from the subclass; subgroup and modality from the tariff code."""
    faltam = sorted(set(df["subclasse"]) - set(SUB_CLASSE))
    if faltam:
        raise SystemExit(f"Subclasse fora do de-para {ARQ_DE_PARA.name}: {faltam}")
    cods = sorted(set(df["codigo_tarifa"]) - set(COD_TARIFA))
    if cods:
        raise SystemExit(f"Codigo de tarifa sem subgrupo/modalidade: {cods}")
    df["Classe"] = df["subclasse"].map(SUB_CLASSE)
    df["Subgrupo"] = df["codigo_tarifa"].map(lambda c: COD_TARIFA[c][0])
    df["Modalidade"] = df["codigo_tarifa"].map(lambda c: COD_TARIFA[c][1])
    return df


VERSOES = {"lida": "", "CONSFAT": "_consfat"}


ARQ_TOTAL = {}            # (level, version suffix) -> (kWh, R$) of the whole file, all classes


def le_sistema(nivel, alvo_rs, extra_rs=0.0):
    """System file of the level with the version (read consumption or CONSFAT) whose value is closest to the
    report total; columns renamed to the chosen version."""
    base_cols = ["rnf_com_fator", "valor_monetario", "bandeira_tarifaria_com_tributo",
                 "renda_nao_faturada_da_demanda_faturada_sem_encargos",
                 "pis_cofins_referente_a_renda_nao_faturada_da_demanda_faturada"]
    d = pd.read_parquet(DIR_PARQ / f"{UF}_RNF_SISTEMA_{nivel}_{AAAA}{MM}.parquet",
                        columns=["subclasse", "codigo_tarifa"] + [c + suf for c in base_cols for suf in VERSOES.values()])
    for suf in VERSOES.values():
        ARQ_TOTAL[(nivel, suf)] = (d[f"rnf_com_fator{suf}"].sum(), d[f"valor_monetario{suf}"].sum())
    if CLASSES_FORA:                                                # same scope as the closing total
        d = d[~d["subclasse"].map(SUB_CLASSE).isin(CLASSES_FORA)]
    extra = lambda suf: extra_rs(suf) if callable(extra_rs) else extra_rs
    if nivel == "BT" and EXPURG_RS is not None:
        # the purged lots make both versions close the report by construction: the version is the one whose
        # whole file is closest to the file the report used (block "Expurgados"), i.e. the least substitution
        dif = {v: abs(ARQ_TOTAL[(nivel, suf)][1] - EXPURG_RS) for v, suf in VERSOES.items()}
        crit = "distancia ao arquivo do relatorio (expurgados os lotes estimados)"
    else:
        dif = {v: abs(d[f"valor_monetario{suf}"].sum() + extra(suf) - alvo_rs) for v, suf in VERSOES.items()}
        crit = "diferenca ao relatorio"
    v = min(dif, key=dif.get)
    suf = VERSOES[v]
    print(f"Sistema {nivel}: versao {v} ({crit}: " +
          ", ".join(f"{k} MR$ {x / MR:,.3f}" for k, x in dif.items()) + ")")
    out = pd.DataFrame({"subclasse": d["subclasse"], "codigo_tarifa": d["codigo_tarifa"],
                        "kwh": d[f"rnf_com_fator{suf}"], "valor": d[f"valor_monetario{suf}"],
                        "band": d[f"bandeira_tarifaria_com_tributo{suf}"],
                        "dem": d[f"renda_nao_faturada_da_demanda_faturada_sem_encargos{suf}"],
                        "dem_pis": d[f"pis_cofins_referente_a_renda_nao_faturada_da_demanda_faturada{suf}"]})
    return atributos(out), v


# estimated lots, net of the same lots already in the file (file total - purged total), per version
lotes_liq = lambda suf: LOTES_RS - (ARQ_TOTAL[("BT", suf)][1] - EXPURG_RS if EXPURG_RS is not None else 0.0)
bt, VERSAO_GB = le_sistema("BT", rel_gb["com_pis"].sum(), lotes_liq)
at, VERSAO_GA = le_sistema("AT", rel_ga["com_pis"].sum())
CHAVE = ["Classe", "Subgrupo", "Modalidade", "subclasse", "codigo_tarifa"]
g_bt = bt.groupby(CHAVE, as_index=False).agg(kWh=("kwh", "sum"), bruto=("valor", "sum"), bandeira=("band", "sum"))
g_at = at.groupby(CHAVE, as_index=False).agg(kWh=("kwh", "sum"), bruto=("valor", "sum"), bandeira=("band", "sum"),
                                             dem=("dem", "sum"), dem_pis=("dem_pis", "sum"))

linhas = []          # one dict per RNF line


def linha(fonte, tipo, proc, grupo, classes, sub, mod, unid, kwh, bruto, liq, bandeira=0.0, det=""):
    linhas.append({"Fonte": fonte, "TipoFaturamento": tipo, "Processo": proc, "Grupo": grupo,
                   "Classe": classes if isinstance(classes, str) else "/".join(classes),
                   "Subgrupo": sub, "Modalidade": mod, "Unidade": unid, "Detalhe": det,
                   "Energia (kWh)": kwh, "Bruto (R$)": bruto, "PIS/COFINS (R$)": bruto - liq,
                   "Líquido (R$)": liq, "Bandeira (R$)": bandeira})


# system values carry PIS/COFINS "por dentro": net = gross * (1 - rate) (report: sem = com * (1 - aliquota))
for _, r in g_bt.iterrows():
    linha("Sistema GB", "RNF", "cativo", r["Subgrupo"][0], r["Classe"], r["Subgrupo"], r["Modalidade"], "E", r["kWh"],
          r["bruto"], r["bruto"] * (1 - ALIQ), r["bandeira"], f"{r['subclasse']} {r['codigo_tarifa']}")
for _, r in g_at.iterrows():
    linha("Sistema GA energia", "RNF", "cativo", r["Subgrupo"][0], r["Classe"], r["Subgrupo"], r["Modalidade"], "E", r["kWh"],
          r["bruto"], r["bruto"] * (1 - ALIQ), r["bandeira"], f"{r['subclasse']} {r['codigo_tarifa']}")
    if r["dem"] or r["dem_pis"]:
        linha("Sistema GA demanda", "RNF", "cativo", r["Subgrupo"][0], r["Classe"], r["Subgrupo"], r["Modalidade"], "D", 0.0,
              r["dem"] + r["dem_pis"], r["dem"], 0.0, f"{r['subclasse']} {r['codigo_tarifa']}")

# bandeira: the file gives it client by client; the closing (Check) total is replicated, keeping the file's
# distribution (by energy when the file has no bandeira)
sis = [l for l in linhas if l["Fonte"] in ("Sistema GB", "Sistema GA energia")]
band_arq = sum(l["Bandeira (R$)"] for l in sis)
if band_arq:
    for l in sis:
        l["Bandeira (R$)"] *= CHECK_BANDEIRA / band_arq
elif CHECK_BANDEIRA:
    kwh_sis = sum(l["Energia (kWh)"] for l in sis)
    for l in sis:
        l["Bandeira (R$)"] = CHECK_BANDEIRA * l["Energia (kWh)"] / kwh_sis
print(f"Bandeira do sistema: arquivo MR$ {band_arq / MR:,.3f} | fechamento (aba Check) MR$ {CHECK_BANDEIRA / MR:,.3f}")

# lots not yet read (estimated by the report from the market energy x last month's tariff): system GB mix
suf_gb = VERSOES[VERSAO_GB]
SUBST_KWH, SUBST_RS = ((ARQ_TOTAL[("BT", suf_gb)][0] - EXPURG_KWH, ARQ_TOTAL[("BT", suf_gb)][1] - EXPURG_RS)
                       if EXPURG_RS is not None else (0.0, 0.0))
if abs(SUBST_RS) > TOL_RS:
    print(f"Lotes estimados: o arquivo ja traz esses lotes (MWh {SUBST_KWH / 1e3:,.0f} / MR$ {SUBST_RS / MR:,.3f}), "
          f"substituidos pela estimativa do relatorio (MWh {LOTES_KWH / 1e3:,.0f} / MR$ {LOTES_RS / MR:,.3f})")
LOTES_KWH, LOTES_RS = LOTES_KWH - SUBST_KWH, LOTES_RS - SUBST_RS
mix_gb = g_bt.assign(p_rs=g_bt["bruto"] / g_bt["bruto"].sum(), p_kwh=g_bt["kWh"] / g_bt["kWh"].sum())
for _, r in mix_gb.iterrows():
    linha("Lotes estimados GB", "RNF_LOTES_ESTIMADOS", "cativo", r["Subgrupo"][0], r["Classe"], r["Subgrupo"], r["Modalidade"], "E",
          LOTES_KWH * r["p_kwh"], LOTES_RS * r["p_rs"], LOTES_RS * r["p_rs"] * (1 - ALIQ), 0.0,
          f"{r['subclasse']} {r['codigo_tarifa']}")

# adjustment to the report totals (clients moved between GA and GB by the report, rounding), same mix


def ajuste(fonte_base, alvo_kwh, alvo_bruto, unid, det):
    base = [l for l in linhas if l["Fonte"] in fonte_base and l["Unidade"] == unid]
    kwh = sum(l["Energia (kWh)"] for l in base)
    rs = sum(l["Bruto (R$)"] for l in base)
    d_kwh, d_rs = alvo_kwh - kwh, alvo_bruto - rs
    liq_rs = sum(l["Líquido (R$)"] for l in base)
    for l in base:
        p = l["Bruto (R$)"] / rs if rs else 0.0
        q = l["Energia (kWh)"] / kwh if kwh else p
        linha("Ajuste ao relatório", "RNF_AJUSTE_RELATORIO", "cativo", l["Grupo"], l["Classe"], l["Subgrupo"],
              l["Modalidade"], unid, d_kwh * q, d_rs * p, d_rs * p * (liq_rs / rs if rs else 1 - ALIQ), 0.0, det)
    return d_kwh, d_rs


aj = {
    "GB energia": ajuste({"Sistema GB", "Lotes estimados GB"}, rel_gb["kWh"].sum(), rel_gb["com_pis"].sum(), "E",
                         f"GB: relatorio - (arquivo {VERSAO_GB} + lotes estimados)"),
    "GA energia": ajuste({"Sistema GA energia"}, rel_ga["kWh"].sum(), rel_ga["com_pis"].sum(), "E",
                         "GA: relatorio - arquivo"),
    "GA demanda": ajuste({"Sistema GA demanda"}, 0.0, rel_ga["dem_sem_pis"].sum() + rel_ga["dem_pis"].sum(), "D",
                         "GA demanda: relatorio - arquivo"),
}
for k, (d_kwh, d_rs) in aj.items():
    print(f"Ajuste ao relatorio {k}: {d_kwh / 1e3:,.1f} MWh | MR$ {d_rs / MR:,.3f}")

# %% [markdown]
# ### 3. TOI e Pendentes: energia e valor por grupo e classe; fator de PIS/COFINS do proprio arquivo

# %%


def le_manual(arq):
    """Group x class energy (kWh) and value (R$) blocks, applied tariff and tariff without PIS/COFINS."""
    ws = openpyxl.load_workbook(arq, data_only=True).worksheets[0]
    cel = {(c.row, c.column): c.value for row in ws.iter_rows() for c in row if c.value is not None}

    def bloco(titulo):
        r, c = next(rc for rc, v in sorted(cel.items()) if isinstance(v, str) and norm(v).startswith(norm(titulo)))
        nomes = [cel.get((r + 1, c + j)) for j in range(8)]
        return {CLASSE_REL[norm(n)] if norm(n) in CLASSE_REL else n: float(cel.get((r + 2, c + j)) or 0.0)
                for j, n in enumerate(nomes) if n}

    out, fatores = {}, []
    for g in ("GA", "GB"):
        kwh, rs, tar = bloco(f"Consumo TICKET LIQUIDO {g}"), bloco(f"Importe TICKET LIQUIDO R$ {g}"), \
            bloco(f"Tarifa Média {g}")
        # tariff without PIS/COFINS: label list to the right ("... sem PIS e COFINS - GA")
        h = next(rc for rc, v in cel.items() if isinstance(v, str) and f"sem PIS e COFINS - {g}" in v)
        sem = {}
        for (rr, cc_), v in cel.items():
            if h[0] < rr <= h[0] + 10 and cc_ == h[1] and isinstance(v, str) and \
                    isinstance(cel.get((rr, cc_ + 1)), (int, float)):
                sem[CLASSE_REL.get(norm(v), v)] = float(cel[(rr, cc_ + 1)])
        for cl, t in tar.items():
            if t and sem.get(cl):
                fatores.append(t / sem[cl])
        out[g] = (kwh, rs)
    band = next((cel.get((rc[0], rc[1] + 1)) for rc, v in cel.items()
                 if isinstance(v, str) and norm(v) == norm("Bandeira (R$)")), 0.0) or 0.0
    tot = {norm(v): float(cel.get((rc[0], rc[1] + 1)) or 0.0) for rc, v in cel.items()
           if isinstance(v, str) and norm(v) in ("RNF (KWH)", "RNF (R$)")}
    return out, fatores, float(band), tot


def classes_incluidas(blocos, tot, arq):
    """Classes summed in the report total 'RNF (R$)'. Some months leave Consumo Proprio out of the total;
    in that case the class is dropped (and reported). Any other mismatch stops the process."""
    soma = sum(sum(rs.values()) for _, rs in blocos.values())
    alvo = tot.get("RNF (R$)", soma)
    if abs(soma - alvo) <= TOL_RS:
        return None, alvo
    cp = sum(rs.get("Consumo Próprio", 0.0) for _, rs in blocos.values())
    if abs(soma - cp - alvo) <= TOL_RS:
        print(f"  {arq.name}: total 'RNF (R$)' sem Consumo Proprio (MR$ {cp / MR:,.3f} fora do total do relatorio)")
        return "Consumo Próprio", alvo
    raise SystemExit(f"{arq.name}: soma das classes (R$ {soma:,.2f}) diferente de 'RNF (R$)' (R$ {alvo:,.2f})")


secao("RELATORIOS MANUAIS (TOI, PENDENTES, LIVRES)")
ALVO_MANUAL = {}
for fonte, tipo, padrao in [("TOI", "RNF_TOI", f"*{UF}*RNF_TOI_{MM}{AAAA}*.xlsx"),
                            ("Pendentes", "RNF_PENDENTES", f"*{UF}*RNFClientesPendentes_{MM}{AAAA}*.xlsx")]:
    arq = um_arquivo(padrao)
    blocos, fatores, band, tot = le_manual(arq)
    fora_total, alvo = classes_incluidas(blocos, tot, arq)
    ALVO_MANUAL[fonte] = alvo
    if not fatores or max(fatores) - min(fatores) > TOL_FATOR:
        raise SystemExit(f"{arq.name}: fator de PIS/COFINS diferente entre classes: {sorted(set(fatores))}")
    fator = float(np.mean(fatores))
    print(f"{fonte}: {arq.name} | fator PIS/COFINS {fator:.5f} (aliquota do relatorio {1 + ALIQ:.5f})")
    tot_kwh = sum(sum(k.values()) for k, _ in blocos.values())
    for g, (kwh, rs) in blocos.items():
        for cl in kwh:
            if (kwh[cl] or rs.get(cl)) and cl != fora_total:
                b = band * kwh[cl] / tot_kwh if tot_kwh else 0.0
                linha(fonte, tipo, "cativo", g[1], CLASSES_GRUPO.get(cl, [cl]), None, None, "ED", kwh[cl],
                      rs.get(cl, 0.0), rs.get(cl, 0.0) / fator, b, f"{g} {cl}")

# %% [markdown]
# ### 4. Livres: linha do mes no informe (energia e valor por classe)

# %%
arq_lv = um_arquivo(f"*{UF}*RNF_Livres_{MM}{AAAA}*.xlsx")
ws = openpyxl.load_workbook(arq_lv, data_only=True).worksheets[0]
r_cab = next(r for r in range(1, 30) if norm(ws.cell(r, 4).value or "").startswith("ENERGIA MEDIDA"))
c_imp = next(c for c in range(5, 40) if norm(ws.cell(r_cab, c).value or "").startswith("IMPORTE"))
c_trib = next(c for c in range(c_imp, 40) if norm(ws.cell(r_cab, c).value or "") == "TRIBUTOS")
n_cl = c_imp - 4                                                    # class columns of the energy block
mes = dt.datetime(int(AAAA), int(MM), 1)
cols = {ws.cell(r_cab + 1, c).value: c for c in range(4, 4 + n_cl)}
# month row: the one whose value adds up to the report total (cell D5). The month column differs between the
# distributors (RJ: billing month = REF; CE: reference month = REF), so the date only confirms the choice.
soma_lin = lambda r: sum(num(ws.cell(r, c + n_cl).value) for c in cols.values())
cand = [r for r in range(r_cab + 2, ws.max_row + 1) if abs(soma_lin(r) - num(ws.cell(5, 4).value)) <= TOL_RS]
if len(cand) != 1:
    raise SystemExit(f"{arq_lv.name}: {len(cand)} linhas somam o total D5; esperado 1")
r_mes = cand[0]
if mes not in (ws.cell(r_mes, 2).value, ws.cell(r_mes, 3).value):
    raise SystemExit(f"{arq_lv.name}: a linha do total D5 nao e de {REF} ({ws.cell(r_mes, 2).value} / {ws.cell(r_mes, 3).value})")
print(f"  Livres: linha {r_mes} (mes de referencia {ws.cell(r_mes, 2).value:%m/%Y}, faturamento {ws.cell(r_mes, 3).value:%m/%Y})")
aliq_lv = float(ws.cell(r_mes, c_trib).value or 0) + float(ws.cell(r_mes, c_trib + 1).value or 0)
for nome, c in cols.items():
    kwh, rs = float(ws.cell(r_mes, c).value or 0), float(ws.cell(r_mes, c + n_cl).value or 0)
    if kwh or rs:
        liq = rs / (1 + aliq_lv) if PIS_LIVRES == "fora" else rs * (1 - aliq_lv)
        linha("Livres", "RNF", "livres", "A", CLASSE_REL.get(norm(nome), nome), None, None, "ED", kwh, rs, liq, 0.0,
              f"{nome}")
tot_lv = sum(float(ws.cell(r_mes, c + n_cl).value or 0) for c in cols.values())
kwh_lv = sum(float(ws.cell(r_mes, c).value or 0) for c in cols.values())
if abs(tot_lv - num(ws.cell(5, 4).value)) > TOL_RS:
    print(f"  ATENCAO: soma das classes dos livres (R$ {tot_lv:,.2f}) diferente da celula D5 (R$ {num(ws.cell(5, 4).value):,.2f})")
print(f"Livres: {arq_lv.name} | {kwh_lv / 1e3:,.0f} MWh | MR$ {tot_lv / MR:,.2f} | "
      f"aliquota {aliq_lv:.4f} ({PIS_LIVRES})")

L = pd.DataFrame(linhas)

# %% [markdown]
# ### 5. Conferencia dos totais com o relatorio

# %%
alvos = {
    "Sistema GB (inclui lotes estimados)": (["Sistema GB", "Lotes estimados GB"], "GB:", rel_gb["com_pis"].sum()),
    "Sistema GA energia": (["Sistema GA energia"], "GA:", rel_ga["com_pis"].sum()),
    "Sistema GA demanda": (["Sistema GA demanda"], "GA demanda:", rel_ga["dem_sem_pis"].sum() + rel_ga["dem_pis"].sum()),
}
conf = []
for nome, (fontes, det, alvo) in alvos.items():
    v = (L[L["Fonte"].isin(fontes)]["Bruto (R$)"].sum()
         + L[(L["Fonte"] == "Ajuste ao relatório") & L["Detalhe"].str.startswith(det)]["Bruto (R$)"].sum())
    conf.append((nome, alvo, v))
for fonte in ("TOI", "Pendentes"):
    conf.append((fonte, ALVO_MANUAL[fonte], L[L["Fonte"] == fonte]["Bruto (R$)"].sum()))
conf.append(("Livres", tot_lv, L[L["Fonte"] == "Livres"]["Bruto (R$)"].sum()))
CONF_TOT = pd.DataFrame(conf, columns=["Fonte", "Relatório (R$)", "Processo (R$)"])
CONF_TOT["Diferença (R$)"] = CONF_TOT["Processo (R$)"] - CONF_TOT["Relatório (R$)"]
secao("CONCILIACAO COM O RELATORIO (MR$)")
print(CONF_TOT.assign(**{c: CONF_TOT[c] / MR for c in CONF_TOT.columns[1:]}).round(4).to_string(index=False))
if CONF_TOT["Diferença (R$)"].abs().max() > TOL_RS:
    raise SystemExit("Totais do processo diferentes do relatorio")

# %% [markdown]
# ### 6. Composicao do P x Q do faturamento do mesmo mes

# %%
RE_SUB = re.compile(r"^(A1|A2|A3a|A3|A4|AS|B1|B2|B3|B4)(Azul|Verde|Convencional|Branca|Geração|Distribuição)?")
secao("BASE DE COMPOSICAO (P x Q DO FATURAMENTO)")
fat = {}
for proc in ("cativo", "livres"):
    tabs = {t: pd.read_parquet(DIR_FAT / f"{proc}_{t}.parquet") for t in ("componentes", "componentes_be", "familias")}
    m = tabs["componentes"]["Tarifável?"].eq("SIM") & tabs["componentes"]["Tipo de faturamento"].eq("FAT")
    if proc == "cativo":
        m &= tabs["componentes"]["Tipo de mercado (MR)"].eq("Regular")
    else:
        m &= ~tabs["componentes"]["Flag Cli.Liv./ Cat."].isin(["GERAÇÃO", "SUPRIMENTO"])
    tabs = {t: d[m].reset_index(drop=True) for t, d in tabs.items()}
    ta = tabs["componentes"]
    ex = ta["Chave"].astype(str).str.extract(RE_SUB)
    ta["_SUB"], ta["_MOD"] = ex[0], ex[1]
    ta["_UNID"] = np.where(ta["Chave"].astype(str).str.endswith("kW"), "D", "E")
    ta["_PESO"] = ta["[2] Total TA"].fillna(0.0)
    fat[proc] = tabs
    print(f"FAT {proc}: {len(ta)} linhas | bloco 2 MR$ {ta['_PESO'].sum() / MR:,.2f}")


def candidatos(l):
    """FAT rows for an RNF line, relaxing the criteria step by step. Returns (index, level)."""
    ta = fat[l["Processo"]]["componentes"]
    classes = l["Classe"].split("/")
    base = ta["_PESO"].abs() > 0
    if l["Unidade"] in ("E", "D"):
        base &= ta["_UNID"].eq(l["Unidade"])
    if l["Grupo"]:
        base &= ta["_SUB"].fillna("").str.startswith(l["Grupo"])
    niveis = []
    if l["Subgrupo"]:
        niveis += [("subgrupo, modalidade e classe", ta["_SUB"].eq(l["Subgrupo"]) & ta["_MOD"].eq(l["Modalidade"])
                    & ta["Classe principal"].isin(classes)),
                   ("subgrupo e modalidade", ta["_SUB"].eq(l["Subgrupo"]) & ta["_MOD"].eq(l["Modalidade"])),
                   ("subgrupo", ta["_SUB"].eq(l["Subgrupo"]))]
    niveis += [("grupo e classe", ta["Classe principal"].isin(classes)), ("grupo", pd.Series(True, index=ta.index))]
    for nome, m in niveis:
        idx = ta.index[base & m]
        if len(idx) and ta.loc[idx, "_PESO"].sum():
            return idx, nome
    raise SystemExit(f"Linha RNF sem composicao no P x Q do faturamento: {dict(l)}")


COL_ID = ["Source", "Chave", "Classe principal", "Categoria tarifa", "Grp.estatísts.mont.", "Grp.estatísts.quant.",
          "Flag Cli.Liv./ Cat.", "Classe/Sub-classe", "Tipo de mercado (MR)"]
COL_E = ["Consumo TUSD (kWh)", "Consumo TE (kWh)", "TOTAL CONSUMO", "Energia com TUSD (kWh)", "Energia com TE (kWh)"]
COL_D = ["Demanda (kW)", "TOTAL DEMANDA"]

saida = {t: [] for t in ("componentes", "componentes_be", "familias")}
niveis = []
for i, l in L.iterrows():
    idx, nivel = candidatos(l)
    niveis.append(nivel)
    ta = fat[l["Processo"]]["componentes"].loc[idx]
    k_v = l["Líquido (R$)"] / ta["_PESO"].sum()
    e = ta["TOTAL CONSUMO"].fillna(0.0).where(ta["_UNID"].eq("E"), 0.0)
    k_e = l["Energia (kWh)"] / e.sum() if e.sum() and l["Energia (kWh)"] else 0.0
    for t in saida:
        d = fat[l["Processo"]][t].loc[idx]
        v2 = [c for c in d.columns if c.startswith("[2]")]
        out = d[[c for c in COL_ID if c in d.columns]].copy()
        out.insert(0, "Linha RNF", i)
        for c in ("Fonte", "TipoFaturamento", "Classe", "Detalhe"):
            out.insert(1, c if c != "Classe" else "Classe RNF", l[c])
        out["Nível da composição"] = nivel
        out["Tipo de faturamento"] = "FAT"
        for c in COL_E:
            if c in d.columns:
                out[c] = d[c].fillna(0.0) * k_e
        for c in COL_D:
            if c in d.columns:
                out[c] = d[c].fillna(0.0) * k_v
        out["RECEITA DE FORNECIMENTO"] = d["[2] Total TA"].fillna(0.0).values * k_v if "[2] Total TA" in d else \
            ta["_PESO"].values * k_v
        for c in v2:
            out[c] = d[c].fillna(0.0) * k_v
        out["_UNID"] = ta["_UNID"].values
        saida[t].append(out)
L["Nível da composição"] = niveis
TAB = {t: pd.concat(v, ignore_index=True) for t, v in saida.items()}
comp, be, fam = TAB["componentes"], TAB["componentes_be"], TAB["familias"]

# conferences of the opening
c1 = comp["RECEITA DE FORNECIMENTO"].sum() - L["Líquido (R$)"].sum()
c2 = (comp["[2] Total TA"] - comp["RECEITA DE FORNECIMENTO"]).abs().max()
c3 = (be["[2] Total TA"] - be[["[2] Total BE", "[2] Total CVA", "[2] Total FIN"]].sum(axis=1)).abs().max()
c4 = comp["TOTAL CONSUMO"].sum() - L["Energia (kWh)"].sum()
secao("CONFERENCIA DA ABERTURA (todas devem ser zero)")
print(f"Abertura: soma do bloco 2 - liquido R$ {c1:,.2f} | linha TA - receita R$ {c2:,.4f} | TA - (BE+CVA+FIN) "
      f"R$ {c3:,.4f} | energia aberta - energia RNF {c4 / 1e3:,.3f} MWh")
if abs(c1) > TOL_RS or c2 > TOL_RS or c3 > TOL_RS:
    raise SystemExit("Conferencia da abertura nao fecha")
secao("ABERTURA POR NIVEL DE COMPOSICAO (MR$ liquido)")
print(L.groupby(["Fonte", "Nível da composição"])["Líquido (R$)"].sum().div(MR).round(3).to_string())

# %% [markdown]
# ### 7. Layout Receita Faturada (provisao, estorno, saldo e saldo YTD), com o modelo comum
#
# Mesmas regras de `CE_RJ/FAT/3-Py/1-Entrega/consolida_pxq.py`: componente BE -> coluna do modelo (aba
# Instrucoes), Base Financeira e Base CVA pelos totais do bloco 2, opcao de compra pela flag, classe pela classe
# do P x Q. PIS/COFINS repartido entre D e E pela proporcao do bloco 2 da linha RNF; bandeira na linha E.
# Tipo de faturamento: RNF (sistema e livres), RNF_LOTES_ESTIMADOS, RNF_AJUSTE_RELATORIO, RNF_TOI, RNF_PENDENTES.

# %%
OPCAO = {"Cliente Cativo": "CATIVO", "Cliente Livre": "LIVRE", "Cliente Livre Fonte Incentivada": "LIVRE",
         "Cliente Livre APE": "LIVRE", "Cliente Híbrido": "LIVRE", "GERAÇÃO": "GERAÇÃO", "SUPRIMENTO": "SUPRIMENTO",
         "DISTRIBUIÇÃO": "USO D", "USO DISTRIBUIÇÃO": "USO D"}
CLASSE_MOD = {"Residencial": "Residencial", "Residencial Baixa Renda": "Residencial Baixa Renda",
              "Industrial": "Industrial", "Comercial": "Comercial", "Rural": "Rural",
              "Poder Público": "Poderes Públicos", "Iluminação Pública": "Iluminação Pública",
              "Serviço Público": "Serviços Públicos", "Consumo Próprio": "Consumo Próprio"}
OPCOES_SD = {"GERAÇÃO", "SUPRIMENTO", "USO D"}
COL_IDL = ["Responsável", "Competência", "TipoFaturamento", "OpcaoCompra", "Classe", "Unidade"]
COL_UDER, COL_OUTROS, COL_COVID, COL_UD_MW = "UD/ER", "Outros", "Covid Migrantes", "DEMANDA ULTRAPASSAGEM"


def le_modelo():
    """Template workbook, header row (row 3) and component -> model column from 'Instruções'."""
    wb = openpyxl.load_workbook(ARQ_MODELO)
    ws_ = wb["Receita Faturada"]
    cab_ = {norm(ws_.cell(3, c).value): ws_.cell(3, c).value
            for c in range(2, ws_.max_column + 1) if ws_.cell(3, c).value}
    ins = wb["Instruções"]
    de_para_, grupo = {}, None
    for r in range(12, ins.max_row + 1):
        rotulo, comp_ = ins.cell(r, 12).value, ins.cell(r, 14).value
        if rotulo:
            grupo = rotulo
        if comp_ and grupo and norm(grupo) in cab_ and "TOTAL" not in norm(comp_):
            de_para_[str(comp_).strip()] = cab_[norm(grupo)]
    grade_ = [tuple(ws_.cell(r, c).value for c in range(4, 8))
              for r in range(4, ws_.max_row + 1) if ws_.cell(r, 4).value == "FAT"]
    return cab_, de_para_, grade_


cab, de_para, grade = le_modelo()
pre = "[2] "
tar = be.copy()
tar["OPCAO"] = tar["Flag Cli.Liv./ Cat."].map(OPCAO)
tar["CLASSE"] = [o if o in OPCOES_SD else CLASSE_MOD.get(c) for o, c in zip(tar["OPCAO"], tar["Classe principal"])]
tar["UNIDADE"] = tar["_UNID"]
tar["TIPO"] = tar["TipoFaturamento"]
tar["CONSUMO"] = np.where(tar["UNIDADE"] == "D", tar["TOTAL DEMANDA"], tar["TOTAL CONSUMO"]) / 1000
cols_comp = [c for c in be.columns if c.startswith(pre) and not c.startswith(pre + "Total")]
for c in cols_comp:
    destino = de_para.get(c[len(pre):])
    if destino:
        tar[destino] = tar.get(destino, 0.0) + tar[c].fillna(0.0)
sem_coluna = tar[[c for c in cols_comp if c[len(pre):] not in de_para]].fillna(0.0).sum(axis=1)
tar[cab["BASE FINANCEIRA"]] = tar[pre + "Total FIN"].fillna(0.0)
tar[cab["BASE CVA"]] = tar[pre + "Total CVA"].fillna(0.0)
tar[cab["CONSUMO"]] = tar["CONSUMO"]

valores = [c for c in cab.values() if c not in COL_IDL]
valores[valores.index(cab["PIS/COFINS"]):valores.index(cab["PIS/COFINS"])] = [COL_UDER, COL_OUTROS]
valores.insert(valores.index(cab["BANDEIRA"]), COL_COVID)
valores.insert(valores.index(cab["CONSUMO"]) + 1, COL_UD_MW)
qtd = {cab["CONSUMO"], COL_UD_MW}
chave = ["TIPO", "OPCAO", "CLASSE", "UNIDADE"]
fora = []
ok = tar["OPCAO"].notna() & tar["CLASSE"].notna()
for g, r in tar[~ok].groupby(["Flag Cli.Liv./ Cat.", "Classe principal"], dropna=False):
    fora.append(("Classe/opção sem correspondência no modelo", " / ".join(map(str, g)), r["[2] Total TA"].sum()))
blocos = [c for c in valores if c in tar.columns]
agg = tar[ok].groupby(chave)[blocos].sum()

# PIS/COFINS and bandeira of each RNF line: D / E split by the line's block 2, option and class of each FAT row
extra = {}
for i, l in L.iterrows():
    rows = tar[(tar["Linha RNF"] == i) & ok]
    tot = rows["[2] Total TA"].sum()
    for _, r in rows.iterrows():
        p = r["[2] Total TA"] / tot if tot else 1.0 / len(rows)
        k = (r["TIPO"], r["OPCAO"], r["CLASSE"], r["UNIDADE"])
        extra[k + (cab["PIS/COFINS"],)] = extra.get(k + (cab["PIS/COFINS"],), 0.0) + l["PIS/COFINS (R$)"] * p
    e_rows = rows[rows["UNIDADE"] == "E"]
    tot_e = e_rows["[2] Total TA"].sum()
    for _, r in (e_rows if len(e_rows) else rows).iterrows():
        p = (r["[2] Total TA"] / tot_e if tot_e else 1.0 / max(len(e_rows), 1)) if len(e_rows) else \
            (r["[2] Total TA"] / tot if tot else 1.0 / len(rows))
        k = (r["TIPO"], r["OPCAO"], r["CLASSE"], "E")
        extra[k + (cab["BANDEIRA"],)] = extra.get(k + (cab["BANDEIRA"],), 0.0) + l["Bandeira (R$)"] * p
extra_df = (pd.Series(extra, dtype=float).rename_axis(chave + ["COLUNA"]).unstack("COLUNA")
            if extra else pd.DataFrame())
tabela = (pd.concat([agg, extra_df]).groupby(level=[0, 1, 2, 3]).sum().reindex(columns=valores).fillna(0.0))
competencia = dt.datetime(int(AAAA), int(MM), 1)
na_grade = {(op, cl, u) for _, op, cl, u in grade}
notas = []
for k, r in list(tabela.iterrows()):
    tp, k3 = k[0], k[1:]
    if k3 in na_grade:
        continue
    valor = r.drop(list(qtd)).sum()
    alvo = (k3[0], k3[1], "D")
    if k3[2] == "E" and alvo in na_grade:
        if (tp,) + alvo not in tabela.index:
            tabela.loc[(tp,) + alvo, :] = 0.0
        tabela.loc[(tp,) + alvo, COL_OUTROS] += valor
        notas.append(f"{tp} / {' / '.join(k3)} sem linha E no modelo: R$ {valor:,.2f} gravados em Outros da linha D")
    else:
        fora.append(("Opção x classe x unidade fora da grade do modelo", " / ".join((tp,) + k3), valor))


def linhas_layout(tab):
    """Layout rows (R$) of a table indexed by type, option, class and unit, in the model grid order."""
    out = []
    for tp in TIPOS:
        for _, op, cl, u in grade:
            if (tp, op, cl, u) in tab.index:
                r = tab.loc[(tp, op, cl, u)]
                if r.abs().sum() > 0.005:
                    out.append([f"RNF {UF}", competencia, tp, op, cl, u] + list(r.values))
    return out


lin_lay = linhas_layout(tabela)
LAYOUT_BASE = pd.DataFrame([lin[2:] for lin in lin_lay], columns=chave + valores)   # saved in the detailed output

# provision, reversal, balance and YTD balance (common/3-Py/rnf_saldo.py, same rules as SP)
REF_ANT, REF_DEZ = rnf_saldo.ref_anterior(REF), rnf_saldo.ref_dezembro(REF)
ARQ_ANT, ARQ_DEZ = (SAIDA_DET.with_name(f"rnf_{UF}_{r}.xlsx") for r in (REF_ANT, REF_DEZ))
abas_lay = rnf_saldo.abas_rnf(LAYOUT_BASE.set_index(chave),
                              rnf_saldo.le_layout_base(ARQ_ANT, chave, valores),
                              rnf_saldo.le_layout_base(ARQ_DEZ, chave, valores))
NOTAS_SALDO = rnf_saldo.notas_rnf(REF_ANT, ARQ_ANT.name, REF_DEZ, ARQ_DEZ.name, abas_lay)

wb = openpyxl.load_workbook(ARQ_MODELO)
ws = wb["Receita Faturada"]


def insere_coluna(ws_, c_ref, antes, nome, unidade=None, largura=12):
    """New column before (antes=True) or after the reference column, with its header style and widths."""
    larg = {c: ws_.column_dimensions[get_column_letter(c)].width for c in range(1, ws_.max_column + 1)}
    c_nova = c_ref if antes else c_ref + 1
    c_estilo = c_ref + 1 if antes else c_ref
    ws_.insert_cols(c_nova, 1)
    for r in (2, 3, 4):
        ws_.cell(r, c_nova)._style = copy.copy(ws_.cell(r, c_estilo)._style)
    ws_.cell(2, c_nova).value = unidade if unidade is not None else ws_.cell(2, c_estilo).value
    ws_.cell(3, c_nova).value = nome
    for c, w in larg.items():
        if w and c >= c_nova:
            ws_.column_dimensions[get_column_letter(c + 1)].width = w
    ws_.column_dimensions[get_column_letter(c_nova)].width = largura


col = lambda nome: next(c for c in range(2, ws.max_column + 1) if ws.cell(3, c).value == nome)
insere_coluna(ws, col(cab["PIS/COFINS"]), True, COL_OUTROS, largura=10)
insere_coluna(ws, col(COL_OUTROS), True, COL_UDER, largura=10)
insere_coluna(ws, col(cab["BANDEIRA"]), True, COL_COVID, largura=14)
insere_coluna(ws, col(cab["CONSUMO"]), False, COL_UD_MW, unidade="MW", largura=14)
c_ult = max(col(n) for n in valores if n not in qtd)
insere_coluna(ws, c_ult, False, "Total geral", largura=14)
ws.cell(3, col(cab["TOTAL"])).value = "Total tarifável"
estilos = [copy.copy(ws.cell(4, c)._style) for c in range(1, ws.max_column + 1)]
ws.delete_rows(4, ws.max_row)
col_de = {ws.cell(3, c).value: c for c in range(2, ws.max_column + 1)}
l_i, l_z = (get_column_letter(col_de[cab[k]]) for k in ("PARCELA B", "BASE CVA"))
c_pb, c_cva = col_de[cab["PARCELA B"]], col_de[cab["BASE CVA"]]
c_nt = [col_de[n] for n in valores if n not in qtd and n != cab["TOTAL"] and not c_pb <= col_de[n] <= c_cva]


def preenche(ws_, lins):
    """Writes the layout rows (R$ -> R$ mil), the row formulas and the TOTAL row of one sheet."""
    for i, lin in enumerate(lins, start=4):
        for c, st in enumerate(estilos, start=1):
            ws_.cell(i, c)._style = copy.copy(st)
        for nome, v in zip(COL_IDL + valores, lin):
            if nome == cab["TOTAL"]:
                continue                                                # formula below
            if nome not in qtd and nome not in COL_IDL:
                v = v / ESCALA_LAYOUT
            ws_.cell(i, col_de[nome], v)
        ws_.cell(i, col_de["Total tarifável"], f"=SUM({l_i}{i}:{l_z}{i})")
        ws_.cell(i, col_de["Total geral"], f"={get_column_letter(col_de['Total tarifável'])}{i}+"
                 + "+".join(f"{get_column_letter(c)}{i}" for c in c_nt))
        ws_.cell(i, col_de["Competência"]).number_format = "dd/mm/yyyy"
    i_tot = 4 + len(lins)
    ws_.cell(i_tot, col_de["Responsável"], "TOTAL").font = Font(bold=True)
    for nome, c in col_de.items():
        if nome not in COL_IDL and nome != "Responsável":
            letra = get_column_letter(c)
            cel = ws_.cell(i_tot, c, f"=SUM({letra}4:{letra}{i_tot - 1})")
            cel.font = Font(bold=True)
            cel.number_format = ws_.cell(4, c).number_format


# one sheet per view (Provisao, Estorno, Saldo, Saldo_YTD), copied from the prepared model sheet
for nome_aba, tab in abas_lay.items():
    ws_a = wb.copy_worksheet(ws)
    ws_a.title = nome_aba
    preenche(ws_a, linhas_layout(tab))
wb.remove(ws)

fora.append(("Componente BE sem coluna no modelo", "", sem_coluna.sum()))
df_fora = pd.DataFrame(fora, columns=["Categoria", "Detalhe", "R$"])
df_fora = df_fora[df_fora["R$"].abs() > 0.005]
i_valor = [6 + k for k, nome in enumerate(valores) if nome not in qtd]
gravado = sum(sum(lin[i] for i in i_valor) for lin in lin_lay)
total_rnf = L["Líquido (R$)"].sum() + L["PIS/COFINS (R$)"].sum() + L["Bandeira (R$)"].sum()
dif_lay = total_rnf - gravado - df_fora["R$"].sum()
ws_c = wb.create_sheet("Conferencia")
for item in [("Conciliação da provisão (R$)", None),
             ("Total da RNF (líquido + PIS/COFINS + bandeira)", total_rnf),
             ("Gravado no layout (Parcela B a ICMS)", gravado),
             ("Fora do layout (detalhe abaixo)", df_fora["R$"].sum()),
             ("Diferença (deve ser zero)", dif_lay), (None, None),
             ("Categoria fora do layout", "Detalhe", "R$")]:
    ws_c.append(list(item))
for r in df_fora.itertuples(index=False):
    ws_c.append(list(r))
ws_c.append([])
ws_c.append(["Gravado por tipo de faturamento (R$)", None])
for tp in TIPOS:
    ws_c.append([tp, sum(sum(lin[i] for i in i_valor) for lin in lin_lay if lin[2] == tp)])
ws_c.append([])
ws_c.append(["Total por aba (R$; Parcela B a ICMS)", None])
for nome_aba, tab in abas_lay.items():
    ws_c.append([nome_aba, sum(sum(lin[i] for i in i_valor) for lin in linhas_layout(tab))])
ws_c.append([])
for nota in notas + ["Valores em R$ mil (padrão do modelo da área); CONSUMO em MWh (E) ou MW (D)."] + NOTAS_SALDO:
    ws_c.append([nota])
for row in ws_c.iter_rows():
    for cel in row:
        if isinstance(cel.value, float):
            cel.number_format = "#,##0.00"
ws_c.column_dimensions["A"].width = 60
ws_c.column_dimensions["B"].width = 40
ws_c.column_dimensions["C"].width = 18
if "Instruções" in wb.sheetnames:
    wb.move_sheet("Instruções", offset=len(wb.sheetnames))
SAIDA_LAY.parent.mkdir(parents=True, exist_ok=True)
# write to a temporary file; the final name only exists after the reconciliation closes
tmp_lay = SAIDA_LAY.with_name(SAIDA_LAY.stem + ".tmp.xlsx")
wb.save(tmp_lay)
secao("LAYOUT GRAVADO")
print(f"layout: {len(lin_lay)} linhas | gravado MR$ {gravado / MR:,.2f} | fora MR$ {df_fora['R$'].sum() / MR:,.2f} | "
      f"diferenca R$ {dif_lay:,.2f}")
if abs(dif_lay) > TOL_RS:
    tmp_lay.unlink(missing_ok=True)
    raise SystemExit("Conciliacao do layout nao fecha")
tmp_lay.replace(SAIDA_LAY)
print(f"abas: {', '.join(abas_lay)}" + ("" if "Estorno" in abas_lay else f" | sem Estorno/Saldo: falta o Layout_base de {REF_ANT}")
      + ("" if "Saldo_YTD" in abas_lay else f" | sem Saldo_YTD: falta o Layout_base de {REF_DEZ}"))
print(f"gravado: {SAIDA_LAY}")

# %% [markdown]
# ### 8. Relatorio detalhado

# %%
resumo = (L.groupby(["Fonte", "TipoFaturamento"], sort=False)
          [["Energia (kWh)", "Bruto (R$)", "PIS/COFINS (R$)", "Líquido (R$)", "Bandeira (R$)"]].sum().reset_index())
resumo.loc[len(resumo)] = ["TOTAL", ""] + list(resumo.iloc[:, 2:].sum())
res_mr = resumo.rename(columns={"Energia (kWh)": "Energia (MWh)", "Bruto (R$)": "Bruto (MR$)",
                                "PIS/COFINS (R$)": "PIS/COFINS (MR$)", "Líquido (R$)": "Líquido (MR$)",
                                "Bandeira (R$)": "Bandeira (MR$)"})
res_mr["Energia (MWh)"] /= 1e3
for c in res_mr.columns[3:]:
    res_mr[c] /= MR

# families (block 2, TA and layers) by source
fam_cols = [c for c in fam.columns if c.startswith("[2] ")]
familias = fam.groupby(["Fonte", "Flag Cli.Liv./ Cat.", "Classe principal"])[fam_cols].sum().div(MR).reset_index()

# class reconciliation: system lines (report class = numeric class field) vs real class (subclass)
cl_proc = (L[L["Fonte"].str.startswith(("Sistema", "Lotes", "Ajuste"))]
           .assign(G=lambda d: np.where(d["Grupo"] == "A", "GA", "GB"))
           .groupby("Classe")["Bruto (R$)"].sum().div(MR))
rel_cl = pd.concat([rel_gb.assign(v=rel_gb["com_pis"]), rel_ga.assign(v=rel_ga["com_pis"] + rel_ga["dem_sem_pis"]
                                                                       + rel_ga["dem_pis"])])
rel_cl["Classe"] = rel_cl["Classe relatório"].map(lambda c: CLASSE_REL.get(norm(c), c))
cl_rel = rel_cl.groupby("Classe")["v"].sum().div(MR)
concil = pd.DataFrame({"Relatório comercial (MR$)": cl_rel, "Processo, classe real (MR$)": cl_proc}).fillna(0.0)
concil.loc["Residencial (com Baixa Renda)"] = concil.loc[[c for c in concil.index if c.startswith("Residencial")]].sum()
concil["Diferença (MR$)"] = concil.iloc[:, 1] - concil.iloc[:, 0]
concil = concil.reset_index().rename(columns={"index": "Classe"})

conferencias = pd.DataFrame([
    ("Totais por fonte = relatório", CONF_TOT["Diferença (R$)"].abs().max()),
    ("Bloco 2 aberto = líquido da RNF", c1),
    ("Linha: TA = receita", c2),
    ("Linha: TA = BE + CVA + FIN", c3),
    ("Energia aberta = energia da RNF (kWh)", c4),
    ("Layout: total - gravado - fora", dif_lay),
], columns=["Conferência", "Diferença (R$)"])
conferencias["OK"] = conferencias["Diferença (R$)"].abs() <= TOL_RS

leia = pd.DataFrame({"Leia-me": [
    f"RNF {UF} {REF}: replicação do relatório comercial e abertura por item tarifário.",
    "Resumo: energia (MWh) e valores (MR$) por fonte; o total fecha com o relatório (aba Conferencia).",
    "Linhas_RNF: uma linha por fonte, classe, subgrupo e modalidade (R$), com o nível de correspondência usado na composição.",
    "Componentes, Componentes_BE e Familias: bloco 2 aberto por item (R$), na composição do P x Q do faturamento do mesmo mês.",
    "Layout_base: a provisão no layout Receita Faturada (R$); fonte do estorno do mês seguinte e do Saldo_YTD.",
    "Conciliacao_classe: classe do relatório (campo CLASSE do arquivo) x classe real (subclasse), sistema e lotes (MR$).",
    "Critérios do relatório replicados: GB e GA na versão do arquivo escolhida mês a mês, com os lotes estimados "
    "líquidos dos lotes já presentes no arquivo; "
    "TOI e Pendentes com o fator de PIS/COFINS do próprio arquivo; Livres com PIS/COFINS "
    f"({'por fora' if PIS_LIVRES == 'fora' else 'por dentro'}).",
]})
drop_aux = lambda d: d.drop(columns=[c for c in ("_UNID",) if c in d.columns])
SAIDA_DET.parent.mkdir(parents=True, exist_ok=True)
tmp_det = SAIDA_DET.with_name(SAIDA_DET.stem + ".tmp.xlsx")      # renamed only after a complete write
with pd.ExcelWriter(tmp_det, engine="openpyxl") as xw:
    leia.to_excel(xw, sheet_name="Leia-me", index=False)
    res_mr.to_excel(xw, sheet_name="Resumo", index=False)
    L.to_excel(xw, sheet_name="Linhas_RNF", index_label="Linha RNF")
    concil.to_excel(xw, sheet_name="Conciliacao_classe", index=False)
    familias.to_excel(xw, sheet_name="Familias", index=False)
    drop_aux(comp).to_excel(xw, sheet_name="Componentes", index=False)
    drop_aux(be).to_excel(xw, sheet_name="Componentes_BE", index=False)
    LAYOUT_BASE.to_excel(xw, sheet_name="Layout_base", index=False)
    CONF_TOT.to_excel(xw, sheet_name="Conferencia", index=False)
    conferencias.to_excel(xw, sheet_name="Conferencia", index=False, startrow=len(CONF_TOT) + 3)
    for wsx in xw.book.worksheets:
        wsx.column_dimensions["A"].width = 38
        for row in wsx.iter_rows(min_row=2):
            for cel in row:
                if isinstance(cel.value, float):
                    cel.number_format = "#,##0.00" if wsx.title not in ("Resumo", "Conciliacao_classe", "Familias") \
                        else "#,##0.000"
tmp_det.replace(SAIDA_DET)
print(f"gravado: {SAIDA_DET}")
secao("RESUMO POR FONTE")
print(res_mr.round(3).to_string(index=False))
print("TODAS AS CONFERENCIAS OK" if conferencias["OK"].all() else "ATENCAO: CONFERENCIA COM DIFERENCA")
