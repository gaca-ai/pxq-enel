# %% [markdown]
# ## Consolidacao do P x Q de CE e RJ: parquet -> Excel
#
# Junta as saidas em parquet dos livres (notebook `02_Abertura_PxQ_livres.ipynb`) e dos cativos (`04_pxq_cativo.py`) de uma
# distribuidora e um mes e gera os mesmos produtos de SP:
#
# | Arquivo | Conteudo |
# |---|---|
# | `1-Entrega/pxq/pxq_<UF>_<ref>.xlsx` | Leia-me, Resumo (quadro 5.1 do README), Componentes, Componentes_BE, Familias, Nao_tarifaveis_linha, Conferencia_Informe e Controle |
# | `1-Entrega/pxq_regulacao/PxQ_regulacao_<UF>_<ref>.xlsx` | Entrega para a Regulacao: PxQ_regulacao (bloco 2 em BE, CVA e FIN) e Regulacao_MR (formato do Mercado Receita) |
# | `1-Entrega/receita_faturada/receita_faturada_<UF>_<ref>.xlsx` | O P x Q no layout Receita Faturada (modelo `common/tbl/modelo/De-Para_Modelo_PyC_sugerido.xlsx`), com a aba Conferencia |
#
# Livres e cativos ficam empilhados nas mesmas abas; a coluna `Source` separa os processos (SAMP, SD, TE
# permissionarias nos livres; SAMP CAT nos cativos).
#
# Bloqueio: o mes so e consolidado com os dois processos gravados (todas as tabelas), a tabela de controle de cada
# um com `CONFERENCIAS_OK` e as tabelas de cada processo da mesma execucao. Caso contrario, nenhum Excel e gerado e
# o motivo e listado.
#
# Layout Receita Faturada: mesmas regras do conversor de SP (`SP/BW/3-Py/1-Entrega/gera_receita_faturada.py`), com
# as diferencas do SAMP:
# - opcao de compra: livres (fonte incentivada e APE inclusive) em LIVRE; DISTRIBUICAO em USO D; cativos pelo tipo de
#   mercado: GD I em SCEE - GD1, GD II e GD III em SCEE - GD2, GD0 e regular em CATIVO;
# - nao tarifaveis pelo nome do SAMP: ICMS, PIS e COFINS, bandeira, ultrapassagem e energia reativa explicita
#   (UD/ER); a receita e a soma das colunas da base, sem o TOTAL_FAT (02/12/2026);
# - o SAMP nao separa os tributos em parcela TE e TUSD: o valor e repartido entre D e E pela proporcao do bloco 2
#   total da mesma opcao, classe e tipo de faturamento;
# - refaturamento (REFAT, REFAT estorno e REFAT conta nova) na grade REFAT; nao ha CNR na base SAMP;
# - sem calendario de leitura (a base SAMP nao traz o lote).
#
# Uso: `python 05_consolida_pxq.py <UF> <AAAA-MM>` (ou variaveis PXQ_UF e PXQ_REF).

# %%
import copy
import datetime as dt
import os
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(os.environ.get("PXQ_ROOT", r"C:\python_projects\claude\p_x_q"))
UF = os.environ.get("PXQ_UF", "RJ")               # CE or RJ
REF = os.environ.get("PXQ_REF", "2026-10")        # accounting month (AAAA-MM)
if len(sys.argv) >= 3 and not sys.argv[1].startswith("-"):
    UF, REF = sys.argv[1].upper(), sys.argv[2]

BASE = ROOT / "CE_RJ" / "FAT"
sys.path.insert(0, str(BASE / "3-Py" / "lib"))
DIR_PARQUET = BASE / "1-Entrega" / "parquet" / f"{UF}_{REF}"
DIR_PXQ = BASE / "1-Entrega" / "pxq"
DIR_REG = BASE / "1-Entrega" / "pxq_regulacao"
DIR_RF = BASE / "1-Entrega" / "receita_faturada"
# Receita Faturada model shared by all distributors (copy of SP's suggested model, with the GERACAO / E row)
ARQ_MODELO = ROOT / "common" / "tbl" / "modelo" / "De-Para_Modelo_PyC_sugerido.xlsx"

PROCESSOS = {"livres": "Livres e geradoras (3-Py/1-Entrega/02_Abertura_PxQ_livres.ipynb)",
             "cativo": "Cativos (3-Py/1-Entrega/04_pxq_cativo.py)"}
TABELAS = ["componentes", "componentes_be", "familias", "nao_tarifaveis", "regulacao", "regulacao_mr",
           "conferencia_informe", "controle"]
JANELA_EXECUCAO_MIN = 60          # tables of one process must come from the same run (minutes before controle)
MR = 1e6                          # R$ -> MR$
ESCALA_LAYOUT = 1e3               # Receita Faturada model is filled in R$ mil (same as SP)

# %% [markdown]
# ### Bloqueio: os dois processos do mes, completos e com as conferencias OK

# %%
motivos, dados = [], {}
for proc in PROCESSOS:
    arqs = {t: DIR_PARQUET / f"{proc}_{t}.parquet" for t in TABELAS}
    faltam = [a.name for a in arqs.values() if not a.exists()]
    if faltam:
        motivos.append(f"{proc}: faltam {', '.join(faltam)} em {DIR_PARQUET}")
        continue
    for t, a in arqs.items():
        dados[(proc, t)] = pd.read_parquet(a)
    ctrl = dados[(proc, "controle")]
    if len(ctrl) != 1:
        motivos.append(f"{proc}: tabela de controle com {len(ctrl)} linhas (esperada 1)")
        continue
    c = ctrl.iloc[0]
    if not bool(c["CONFERENCIAS_OK"]):
        motivos.append(f"{proc}: CONFERENCIAS_OK = False na tabela de controle")
    if str(c["DISTRIBUIDORA"]) != UF or str(c["REFERENCIA"]) != REF:
        motivos.append(f"{proc}: controle de {c['DISTRIBUIDORA']} {c['REFERENCIA']} (esperado {UF} {REF})")
    # every table written in the same run as the control table (the control table is written last)
    t_ctrl = arqs["controle"].stat().st_mtime
    antigas = [a.name for t, a in arqs.items()
               if t_ctrl - a.stat().st_mtime > JANELA_EXECUCAO_MIN * 60 or a.stat().st_mtime - t_ctrl > 60]
    if antigas:
        motivos.append(f"{proc}: tabelas de outra execucao: {', '.join(antigas)}")
if motivos:
    print(f"CONSOLIDACAO BLOQUEADA ({UF} {REF}):")
    for m in motivos:
        print(" -", m)
    raise SystemExit(1)
print(f"{UF} {REF}: livres e cativos completos, conferencias OK")


def empilha(tabela):
    """Livres and captive rows of one table, with the union of the columns (livres order first; a column
    that only one process has is placed right after its predecessor in that process)."""
    a, b = dados[("livres", tabela)], dados[("cativo", tabela)]
    ordem = list(a.columns)
    for i, col in enumerate(b.columns):
        if col not in ordem:
            ant = b.columns[i - 1] if i else None
            ordem.insert(ordem.index(ant) + 1 if ant in ordem else len(ordem), col)
    return pd.concat([a.reindex(columns=ordem), b.reindex(columns=ordem)], ignore_index=True)


comp = empilha("componentes")
be = empilha("componentes_be")
fam = empilha("familias")
nt = empilha("nao_tarifaveis")
reg = empilha("regulacao")
reg_mr = empilha("regulacao_mr")
conf_inf = empilha("conferencia_informe")
controle = empilha("controle")
if not (comp["Chave"].fillna("").equals(be["Chave"].fillna(""))
        and comp["RECEITA DE FORNECIMENTO"].equals(be["RECEITA DE FORNECIMENTO"])):
    raise ValueError("Componentes e Componentes_BE fora da mesma ordem de linhas")

# %% [markdown]
# ### Base cliente a cliente: a consolidacao e a soma dela
#
# A base unica (`livres_por_fatura.parquet` e `cativos_por_fatura.parquet`, mesmo layout, decisao de 14/12/2026) e a
# fonte: as tabelas por grupo usadas abaixo sao a soma dela. Bloqueio: a soma da base de cada processo tem de
# reproduzir o total faturado (livres) ou a soma das receitas (cativos) e, nas linhas tarifaveis, a receita, as
# quantidades e cada item do `regulacao_mr` (diferenca ate R$ 0,01). Leitura em lotes, so das colunas somadas.

# %%
import pyarrow.parquet as pq
import base_por_fatura as bpf

REF_BASE = {"livres": "TOTAL_FAT_BRL", "cativo": "RECEITA_BASE_BRL"}
for proc, nome in (("livres", "Livres"), ("cativo", "Cativos")):
    arq = DIR_PARQUET / bpf.ARQUIVO[nome]
    if not arq.exists():
        raise SystemExit(f"CONSOLIDACAO BLOQUEADA ({UF} {REF}): falta {arq.name} (rodar o processo de {nome} de novo)")
    rmr = dados[(proc, "regulacao_mr")]
    itens = [c for c in rmr.columns if c not in ["Source", "Distribuidora"] + bpf.DIMENSOES + bpf.QUANTIDADES
             + ["RECEITA DE FORNECIMENTO", "Total com Tar de aplicação"]]
    pf = pq.ParquetFile(arq)
    faltam = [c for c in itens if c not in pf.schema_arrow.names]
    if faltam:
        raise SystemExit(f"CONSOLIDACAO BLOQUEADA ({UF} {REF}): {arq.name} sem as colunas {faltam}")
    soma_tar, soma_tudo = pd.Series(0.0, index=bpf.QUANTIDADES + [bpf.RECEITA] + itens), 0.0
    for lote in pf.iter_batches(batch_size=500_000, columns=["Tipo de linha"] + list(soma_tar.index)):
        x = lote.to_pandas()
        soma_tudo += x[bpf.RECEITA].sum()
        soma_tar += x.loc[x["Tipo de linha"] == bpf.TARIFAVEL, soma_tar.index].sum()
    dif = {"base inteira x " + REF_BASE[proc]: soma_tudo - float(dados[(proc, "controle")].iloc[0][REF_BASE[proc]])}
    dif.update({f"tarifaveis: {c}": soma_tar[c] - rmr[c if c != bpf.RECEITA else "RECEITA DE FORNECIMENTO"].sum()
                for c in soma_tar.index})
    pior = max(dif, key=lambda k: abs(dif[k]))
    print(f"{arq.name}: {pf.metadata.num_rows:,} linhas | receita {soma_tudo / MR:,.2f} MR$ | maior diferenca "
          f"({pior}) {dif[pior]:,.6f}")
    if abs(dif[pior]) > 0.01:
        raise SystemExit(f"CONSOLIDACAO BLOQUEADA ({UF} {REF}): {arq.name} nao soma as tabelas do processo "
                         f"({pior}: {dif[pior]:,.2f} R$)")

# %% [markdown]
# ### Quadro-resumo (README, secao 5.1): do valor pela tarifa ao valor faturado
#
# Linhas tarifaveis (`Tarifável? = SIM`) de cada processo. (h) e o residuo sem item tarifario (receita menos o
# bloco 2 na TA); (i) soma o modulo da 2a passada linha a linha do P x Q (grupo), por isso e um piso da 2a passada
# bruta documento a documento. A identidade (b) + (d) + (d') + (e) + (f) + (g) + (h) = (a) e conferida.

# %%
ITENS_QUADRO = [
    ("(a) Receita faturada (base tarifável)", "a"),
    ("(b) Bloco 1 (tarifa cheia)", "b"),
    ("(c) Diferença a explicar, (b) − (a)", "c"),
    ("(d) Tarifa Social (faixa gratuita)", "d"),
    ("(d') Irrigação e aquicultura (horário reservado)", "d2"),
    ("(e) Isenção APE", "e"),
    ("(f) Fonte incentivada", "f"),
    ("(g) Não explicado, líquido", "g"),
    ("(h) Resíduo sem item tarifário", "h"),
    ("(i) Não explicado, bruto (soma dos módulos)", "i"),
]
COLS_AJ = {"d": "Desconto Tarifa Social (R$)", "d2": "Desconto irrigação e aquicultura (R$)",
           "e": "Isenção autoprodutor – APE (R$)", "f": "Desconto fonte incentivada (R$)", "g": "Não explicado (R$)"}


def quadro(df):
    """Items (a) to (i) in R$ for the tariff rows of one process (or both)."""
    s = df[df["Tarifável?"] == "SIM"]
    soma = lambda col: float(s[col].fillna(0.0).sum()) if col in s else 0.0
    q = {"a": soma("RECEITA DE FORNECIMENTO"), "b": soma("VALOR CALCULADO (bloco 1)")}
    q["c"] = q["b"] - q["a"]
    q.update({k: soma(c) for k, c in COLS_AJ.items()})
    q["h"] = q["a"] - soma("[2] Total TA")
    q["i"] = float(s[COLS_AJ["g"]].fillna(0.0).abs().sum()) if COLS_AJ["g"] in s else 0.0
    q["total"] = float(df["RECEITA DE FORNECIMENTO"].fillna(0.0).sum())
    fecha = q["b"] + sum(q[k] for k in COLS_AJ) + q["h"] - q["a"]
    if abs(fecha) > 1.0:
        print(f"ATENCAO: quadro 5.1 nao fecha em R$ {fecha:,.2f}")
    return q


Q = {"Livres": quadro(comp[comp.index < len(dados[("livres", "componentes")])]),
     "Cativos": quadro(comp[comp.index >= len(dados[("livres", "componentes")])])}
Q["Total"] = quadro(comp)
linhas_q = []
for rot, k in ITENS_QUADRO:
    linhas_q.append([rot] + [Q[p][k] / MR for p in Q] + [Q[p][k] / Q[p]["a"] if Q[p]["a"] else np.nan for p in Q])
linhas_q.append(["Não tarifáveis (tributos, ICMS DEVEC, bandeira, ultrapassagem, energia reativa, Outros)"]
                + [(Q[p]["total"] - Q[p]["a"]) / MR for p in Q] + [np.nan] * 3)
linhas_q.append(["Receita da base (livres: total faturado; cativos: soma das colunas)"]
                + [Q[p]["total"] / MR for p in Q] + [np.nan] * 3)
resumo = pd.DataFrame(linhas_q, columns=["Item", "Livres (MR$)", "Cativos (MR$)", "Total (MR$)",
                                         "Livres (% de (a))", "Cativos (% de (a))", "Total (% de (a))"])
print(resumo.round(4).to_string(index=False))

# %% [markdown]
# ### Excel do P x Q e da Regulacao

# %%
AZUL, BRANCO = "1F4E79", "FFFFFF"
LEIA_ME = [
    ("Resumo", "Quadro da seção 5.1 do README (itens (a) a (i)), por processo e total, em MR$ e em % de (a), mais os não "
               "tarifáveis e o total faturado.", "Acompanhamento do mês"),
    ("Componentes", "Uma linha por grupo (chave tarifária x classe x operação x tipo de faturamento), livres e cativos "
                    "empilhados (coluna Source). \"[1] <item>\": bloco 1 (tarifa homologada) na TA; \"[2] <item>\": bloco 2 "
                    "(entrega, fecha na receita); \"[2] Total TA/BE/CVA/FIN\"; colunas de ajuste (Tarifa Social, irrigação e "
                    "aquicultura, APE, fonte incentivada e não explicado); \"Tipo de mercado (MR)\" e \"Inferência\"; energia sobre a qual a "
                    "TUSD e a TE são devidas.", "Layout Receita Faturada; checks Bl1 x Bl2 e contra o Mercado Receita"),
    ("Componentes_BE", "Mesmas linhas e colunas de Componentes, na base econômica (BE), com os totais por camada dos dois "
                       "blocos.", "Layout Receita Faturada"),
    ("Familias", "Os itens agrupados nas sete famílias (Fio A, Fio B, encargos, perdas, energia, RI, outros), por camada, "
                 "nos blocos 1 e 2.", "Checks contra o Mercado Receita"),
    ("Nao_tarifaveis_linha", "Receita sem tarifa homologada (ultrapassagem, energia reativa, bandeira, ICMS, PIS e COFINS) e "
                             "linhas sem tarifa: uma linha por lançamento nos livres; agrupada por tipo de arquivo, classe, "
                             "subgrupo e classe de GD nos cativos, com o tipo de mercado.",
     "Layout Receita Faturada (Bandeira, UD/ER, Outros, PIS/COFINS, ICMS e DEMANDA ULTRAPASSAGEM)"),
    ("Conferencia_Informe", "P x Q x Informe de Gestão, por classe: energia (MWh) e receita com tributos, sem Consumo "
                            "Próprio (MR$). A meta é fechar os totais; a abertura por classe é informativa.",
     "Validação do mês"),
    ("Controle", "Uma linha por processo: totais, conferências internas e CONFERENCIAS_OK. A consolidação só roda com os "
                 "dois processos OK.", "Bloqueio da consolidação"),
]


def formata(ws, larg_a=34, larg=22):
    """Header style, widths, filter, frozen header and number formats (same look as SP's pxq)."""
    for cel in ws[1]:
        cel.font = Font(bold=True, color=BRANCO)
        cel.fill = PatternFill("solid", fgColor=AZUL)
    for i in range(1, ws.max_column + 1):
        ws.column_dimensions[get_column_letter(i)].width = larg_a if i == 1 else larg
    if ws.max_row > 1:
        ws.auto_filter.ref = ws.dimensions
        ws.freeze_panes = "A2"
    for j, cel in enumerate(ws[1], start=1):
        nome = str(cel.value or "")
        fmt = "0.00%" if ("%" in nome and "MR$" not in nome) else "#,##0.00"
        for r in range(2, ws.max_row + 1):
            c = ws.cell(r, j)
            if isinstance(c.value, float):
                c.number_format = fmt


def grava_excel(arq, abas):
    arq.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(arq, engine="openpyxl") as w:
        for nome, df in abas.items():
            df.to_excel(w, sheet_name=nome, index=False)
    wb = openpyxl.load_workbook(arq)
    for ws in wb.worksheets:
        if ws.title == "Leia-me":
            formata(ws, 24, 90)
            ws.column_dimensions["C"].width = 50
        elif ws.title == "Resumo":
            formata(ws, 60, 18)
        else:
            formata(ws)
    wb.save(arq)
    print(f"gravado: {arq}")


CABECALHO = pd.DataFrame([("Distribuidora / mês", f"{UF} {REF}", ""),
                          ("Processos", " | ".join(PROCESSOS.values()), ""),
                          ("Gerado em", dt.datetime.now().strftime("%d/%m/%Y %H:%M"), ""), ("", "", "")],
                         columns=["Aba", "O que contém", "Onde é usada"])
leia_me = pd.concat([CABECALHO, pd.DataFrame(LEIA_ME, columns=CABECALHO.columns)], ignore_index=True)
grava_excel(DIR_PXQ / f"pxq_{UF}_{REF}.xlsx",
            {"Leia-me": leia_me, "Resumo": resumo, "Componentes": comp, "Componentes_BE": be, "Familias": fam,
             "Nao_tarifaveis_linha": nt, "Conferencia_Informe": conf_inf, "Controle": controle})
grava_excel(DIR_REG / f"PxQ_regulacao_{UF}_{REF}.xlsx", {"PxQ_regulacao": reg, "Regulacao_MR": reg_mr})

# %% [markdown]
# ### Layout Receita Faturada

# %%
OPCAO = {"Cliente Cativo": "CATIVO", "Cliente Livre": "LIVRE", "Cliente Livre Fonte Incentivada": "LIVRE",
         "Cliente Livre APE": "LIVRE", "Cliente Híbrido": "LIVRE", "GERAÇÃO": "GERAÇÃO", "SUPRIMENTO": "SUPRIMENTO",
         "DISTRIBUIÇÃO": "USO D", "USO DISTRIBUIÇÃO": "USO D"}
# GD class of the captive market type (Lei 14.300/2022) -> SCEE option of the model; GD0 stays in CATIVO
OPCAO_GD = {"GD I": "SCEE - GD1", "GD II": "SCEE - GD2", "GD III": "SCEE - GD2"}
CLASSE = {"Residencial": "Residencial", "Residencial Baixa Renda": "Residencial Baixa Renda",
          "Industrial": "Industrial", "Comercial": "Comercial", "Comercial, Serviços": "Comercial",
          "Rural": "Rural", "Poder Público": "Poderes Públicos", "Iluminação Pública": "Iluminação Pública",
          "Serviço Público": "Serviços Públicos", "Consumo Próprio": "Consumo Próprio"}
OPCOES_SD = {"GERAÇÃO", "SUPRIMENTO", "USO D"}                     # options whose class is the option itself
COL_ID = ["Responsável", "Competência", "TipoFaturamento", "OpcaoCompra", "Classe", "Unidade"]
TIPOS = ("FAT", "REFAT", "CNR")                                    # billing types, in the model order
COL_TIPO = "Tipo de faturamento"
COL_TM = "Tipo de mercado (MR)"
COL_UDER, COL_OUTROS = "UD/ER", "Outros"                          # new columns, before PIS/COFINS
COL_COVID = "Covid Migrantes"                                     # new column (SP), empty in the SAMP
COL_UD_MW = "DEMANDA ULTRAPASSAGEM"                                # new quantity column (MW), after CONSUMO
COL_CONS_NT = "Consumo TUSD (kWh)"                                 # energy of the non-tariff lines (CNR / TOI
                                                                   # and lines without tariff), SAMP captives
# SAMP non-tariff entry (Grp.estatists.mont.) -> layout column and unit rule
NT_COLUNA = {"ICMS": "ICMS", "ICMS_DEVEC": "ICMS", "PIS": "PIS/COFINS", "COFINS": "PIS/COFINS",
             "RECEITA_BANDEIRA": "BANDEIRA"}


def norm(texto):
    """Case- and accent-insensitive key for matching model labels."""
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return " ".join(t.upper().split())


def le_modelo():
    """Template workbook, header row (row 3) and component -> model column from 'Instruções'."""
    wb = openpyxl.load_workbook(ARQ_MODELO)
    ws = wb["Receita Faturada"]
    cab = {norm(ws.cell(3, c).value): ws.cell(3, c).value
           for c in range(2, ws.max_column + 1) if ws.cell(3, c).value}
    ins = wb["Instruções"]
    de_para, grupo = {}, None
    for r in range(12, ins.max_row + 1):
        rotulo, comp_ = ins.cell(r, 12).value, ins.cell(r, 14).value
        if rotulo:
            grupo = rotulo
        if comp_ and grupo and norm(grupo) in cab and "TOTAL" not in norm(comp_):
            de_para[str(comp_).strip()] = cab[norm(grupo)]
    grade = [tuple(ws.cell(r, c).value for c in range(4, 8))
             for r in range(4, ws.max_row + 1) if ws.cell(r, 4).value == "FAT"]
    return cab, de_para, grade


def opcao(flag, tipo_mercado):
    """Model option: purchase option of the flag; captive GD I / II / III go to the SCEE options."""
    o = OPCAO.get(flag)
    if o == "CATIVO":
        m = re.search(r"GD (III|II|I)\b", str(tipo_mercado))
        if m:
            o = OPCAO_GD["GD " + m.group(1)]
    return o


def tipo_fat(serie):
    """FAT / REFAT (re-billing reversal and new bill included) / CNR."""
    t = serie.fillna("FAT").astype(str).str.upper()
    return np.where(t.str.startswith("REFAT"), "REFAT", np.where(t.str.startswith("CNR"), "CNR", t))


cab, de_para, grade = le_modelo()
pre = "[2] "
receita_total = comp["RECEITA DE FORNECIMENTO"].sum()

# ------------------------------------------------ tariff groups, BE layer
tar = be[be["Tarifável?"] == "SIM"].copy()
tar_ta = comp.loc[tar.index]                                       # same row order in both tables
tar["OPCAO"] = [opcao(f, t) for f, t in zip(tar["Flag Cli.Liv./ Cat."], tar[COL_TM])]
tar["TIPO"] = tipo_fat(tar[COL_TIPO])
tar["CLASSE"] = [o if o in OPCOES_SD else CLASSE.get(c) for o, c in zip(tar["OPCAO"], tar["Classe principal"])]
tar["UNIDADE"] = np.where(tar["Chave"].astype(str).str.endswith("kW"), "D", "E")
tar["CONSUMO"] = np.where(tar["UNIDADE"] == "D", tar["TOTAL DEMANDA"], tar["TOTAL CONSUMO"]) / 1000
cols_comp = [c for c in be.columns if c.startswith(pre) and not c.startswith(pre + "Total")]
# keys valued only in the TA layer (SD own tariff sheet): TA components go to the economic columns
so_ta = (tar["[2] Total TA"].fillna(0.0) - tar[["[2] Total BE", "[2] Total CVA", "[2] Total FIN"]]
         .fillna(0.0).sum(axis=1)).abs() > 0.01
tar.loc[so_ta, cols_comp] = tar_ta.loc[so_ta, cols_comp].values
tar.loc[so_ta, pre + "Total BE"] = tar.loc[so_ta, pre + "Total TA"]
notas = [f"Tarifa própria do SD sem camadas (só TA), alocada na base econômica: "
         f"{r['Chave']} - R$ {r['[2] Total TA']:,.2f}" for _, r in tar[so_ta].iterrows()]
for c in cols_comp:
    destino = de_para.get(c[len(pre):])
    if destino:
        tar[destino] = tar.get(destino, 0.0) + tar[c].fillna(0.0)
sem_coluna = tar[[c for c in cols_comp if c[len(pre):] not in de_para]].fillna(0.0).sum(axis=1)
tar[cab["BASE FINANCEIRA"]] = tar[pre + "Total FIN"].fillna(0.0)
tar[cab["BASE CVA"]] = tar[pre + "Total CVA"].fillna(0.0)
tar["RESIDUO"] = tar["RECEITA DE FORNECIMENTO"] - tar["[2] Total TA"].fillna(0.0)
tusd = [c for c in comp.columns if c.startswith("[2] TUSD")]
tar["PESO_TUSD"] = tar_ta[tusd].fillna(0.0).sum(axis=1)
tar["PESO_TOTAL"] = tar_ta["[2] Total TA"].fillna(0.0)

valores = [c for c in cab.values() if c not in COL_ID]
pos = valores.index(cab["PIS/COFINS"])
valores[pos:pos] = [COL_UDER, COL_OUTROS]
valores.insert(valores.index(cab["BANDEIRA"]), COL_COVID)
valores.insert(valores.index(cab["CONSUMO"]) + 1, COL_UD_MW)
qtd = {cab["CONSUMO"], COL_UD_MW}                                  # quantity columns (not R$)
fora = []                                                          # (category, detail, R$)
ok_tar = tar["OPCAO"].notna() & tar["CLASSE"].notna()
for (o, cl), r in tar[~ok_tar].groupby(["Flag Cli.Liv./ Cat.", "Classe principal"], dropna=False):
    fora.append(("Classe/opção sem correspondência no modelo", f"{o} / {cl}", r["RECEITA DE FORNECIMENTO"].sum()))
for tp, r in tar[ok_tar & ~tar["TIPO"].isin(TIPOS)].groupby("TIPO"):
    fora.append(("Tipo de faturamento sem grade no modelo", tp, r["RECEITA DE FORNECIMENTO"].sum()))
t = tar[ok_tar & tar["TIPO"].isin(TIPOS)]
blocos = [c for c in valores if c in t.columns]
chave = ["TIPO", "OPCAO", "CLASSE", "UNIDADE"]
agg = t.groupby(chave)[blocos + ["PESO_TUSD", "PESO_TOTAL"]].sum()
residuo = t.groupby(chave)["RESIDUO"].sum()
peso_todos = agg.groupby(level=[1, 2, 3])[["PESO_TUSD", "PESO_TOTAL"]].sum()   # all billing types together

# ------------------------------------------------ non-tariff lines (SAMP entry names)
n = nt.copy()
n["OPCAO"] = [opcao(f, t_) for f, t_ in zip(n["Flag Cli.Liv./ Cat."],
                                             n[COL_TM] if COL_TM in n else [None] * len(n))]
n["TIPO"] = tipo_fat(n[COL_TIPO])
n["CLASSE"] = [o if o in OPCOES_SD else CLASSE.get(c) for o, c in zip(n["OPCAO"], n["Classe principal"])]
mont = n["Grp.estatísts.mont."].fillna("").astype(str).str.upper()
n["COLUNA"] = mont.map(lambda m: cab[NT_COLUNA[m]] if m in NT_COLUNA else None)
eh_ud = mont.str.startswith("RECEITA_ULT_DEM") | mont.eq("RECEITA_REATIVO")     # overrun and explicit reactive
n.loc[n["COLUNA"].isna() & eh_ud, "COLUNA"] = COL_UDER
n.loc[n["COLUNA"].isna(), "COLUNA"] = COL_OUTROS
# taxes: no TE / TUSD parcel in the SAMP -> split by the total of block 2; bandeira is TE (E row);
# UD/ER and Outros by the entry itself: demand entries in D, the rest in E
n["PARCELA"] = "GERAL"
n.loc[n["COLUNA"].eq(cab["BANDEIRA"]), "PARCELA"] = "TE"
novas = n["COLUNA"].isin([COL_UDER, COL_OUTROS])
n.loc[novas, "PARCELA"] = np.where(mont[novas].str.contains("DEM"), "UNID_D", "UNID_E")

usa = n["OPCAO"].notna() & n["CLASSE"].notna()
for g, r in n[~usa].groupby(["Flag Cli.Liv./ Cat.", "Classe principal"], dropna=False):
    fora.append(("Não tarifável com classe sem correspondência", " / ".join(map(str, g)),
                 r["RECEITA DE FORNECIMENTO"].sum()))
for tp, r in n[usa & ~n["TIPO"].isin(TIPOS)].groupby("TIPO"):
    fora.append(("Tipo de faturamento sem grade no modelo", tp, r["RECEITA DE FORNECIMENTO"].sum()))
usa &= n["TIPO"].isin(TIPOS)


def reparte(tp, o, cl, parc):
    """D/E shares of a non-tariff value of type tp, option o, class cl and parcel parc."""
    if parc in ("TE", "UNID_E"):
        return {"E": 1.0}
    if parc == "UNID_D":
        return {"D": 1.0}
    peso = "PESO_TUSD" if parc == "TUSD" else "PESO_TOTAL"
    w = {u: agg.loc[(tp, o, cl, u), peso] if (tp, o, cl, u) in agg.index else 0.0 for u in ("D", "E")}
    if not w["D"] + w["E"]:                                         # no tariff block in this billing type
        w = {u: peso_todos.loc[(o, cl, u), peso] if (o, cl, u) in peso_todos.index else 0.0 for u in ("D", "E")}
    tot = w["D"] + w["E"]
    return {u: w[u] / tot for u in w} if tot else {"E": 1.0}


extra = {}
for (tp, o, cl, col, parc), v in (n[usa].groupby(["TIPO", "OPCAO", "CLASSE", "COLUNA", "PARCELA"])
                                  ["RECEITA DE FORNECIMENTO"].sum().items()):
    for u, p in reparte(tp, o, cl, parc).items():
        extra[(tp, o, cl, u, col)] = extra.get((tp, o, cl, u, col), 0.0) + v * p
for k, v in residuo.items():
    if abs(v) > 0.005:
        extra[k + (COL_OUTROS,)] = extra.get(k + (COL_OUTROS,), 0.0) + v
# what goes into Outros, by SAMP entry (Conferencia sheet)
det_outros = []
for (m, sit), v in (n[usa & n["COLUNA"].eq(COL_OUTROS)].groupby(["Grp.estatísts.mont.", "Tarifável?"], dropna=False)
                    ["RECEITA DE FORNECIMENTO"].sum().items()):
    rot = "Linha tarifária sem tarifa na tabela" if sit == "SEM TARIFA" else "Outros lançamentos sem tarifa"
    det_outros.append((rot, str(m), v))
v_res = sum(v for v in residuo.values if abs(v) > 0.005)
if abs(v_res) > 0.005:
    det_outros.append(("Resíduo sem item tarifário do bloco 2", "receita - bloco 2 (TA) das linhas tarifáveis", v_res))
# demand overrun quantity (MW), D row of the option x class
ud = n[usa & mont.str.startswith("RECEITA_ULT_DEM")]
for (tp, o, cl), v in (ud.groupby(["TIPO", "OPCAO", "CLASSE"])["Demanda (kW)"].sum() / 1000).items():
    if abs(v) > 1e-9:
        extra[(tp, o, cl, "D", COL_UD_MW)] = extra.get((tp, o, cl, "D", COL_UD_MW), 0.0) + v
# billed energy of the non-tariff lines (CNR / TOI and lines without tariff): E row of the option x class (MWh).
# The revenue of these lines has no tariff item (it goes to Outros); the energy is reported in CONSUMO
if COL_CONS_NT in n:
    cons_nt = n[usa & n[COL_CONS_NT].fillna(0.0).ne(0.0)]
    for (tp, o, cl), v in (cons_nt.groupby(["TIPO", "OPCAO", "CLASSE"])[COL_CONS_NT].sum() / 1000).items():
        if abs(v) > 1e-9:
            extra[(tp, o, cl, "E", cab["CONSUMO"])] = extra.get((tp, o, cl, "E", cab["CONSUMO"]), 0.0) + v

# ------------------------------------------------ rows on the model grid
extra_df = (pd.Series(extra, dtype=float).rename_axis(chave + ["COLUNA"]).unstack("COLUNA")
            if extra else pd.DataFrame())
tabela = (pd.concat([agg[blocos], extra_df]).groupby(level=[0, 1, 2, 3]).sum()
          .reindex(columns=valores).fillna(0.0))
competencia = dt.datetime(int(REF[:4]), int(REF[5:7]), 1)
na_grade = {(op, cl, u) for _, op, cl, u in grade}
for k, r in list(tabela.iterrows()):
    tp, k3 = k[0], k[1:]
    if k3 in na_grade:
        continue
    valor = r.drop(list(qtd)).sum()
    alvo = (k3[0], k3[1], "D")
    if k3[2] == "E" and alvo in na_grade:
        # no E row in the model for this option: value goes to Outros of the D row; the MWh is only reported
        if (tp,) + alvo not in tabela.index:
            tabela.loc[(tp,) + alvo, :] = 0.0
        tabela.loc[(tp,) + alvo, COL_OUTROS] += valor
        det_outros.append(("Linha E sem correspondente no modelo", f"{tp} / {' / '.join(k3)}", valor))
        notas.append(f"{tp} / {' / '.join(k3)} sem linha E no modelo: R$ {valor:,.2f} gravados em Outros da linha D "
                     f"({r[cab['CONSUMO']]:,.3f} MWh não gravados)")
    else:
        fora.append(("Opção x classe x unidade fora da grade do modelo", " / ".join((tp,) + k3), valor))
linhas = []
for tp in TIPOS:
    for _, op, cl, u in grade:
        if (tp, op, cl, u) in tabela.index:
            r = tabela.loc[(tp, op, cl, u)]
            if r.abs().sum() > 0.005:
                linhas.append([f"Faturamento {UF}", competencia, tp, op, cl, u] + list(r.values))

# ------------------------------------------------ write the layout from the template
wb = openpyxl.load_workbook(ARQ_MODELO)
ws = wb["Receita Faturada"]


def insere_coluna(ws, c_ref, antes, nome, unidade=None, largura=12):
    """New column before (antes=True) or after the reference column, with its header style and widths."""
    larg = {c: ws.column_dimensions[get_column_letter(c)].width for c in range(1, ws.max_column + 1)}
    c_nova = c_ref if antes else c_ref + 1
    c_estilo = c_ref + 1 if antes else c_ref
    ws.insert_cols(c_nova, 1)
    for r in (2, 3, 4):
        ws.cell(r, c_nova)._style = copy.copy(ws.cell(r, c_estilo)._style)
    ws.cell(2, c_nova).value = unidade if unidade is not None else ws.cell(2, c_estilo).value
    ws.cell(3, c_nova).value = nome
    for c, w in larg.items():
        if w and c >= c_nova:
            ws.column_dimensions[get_column_letter(c + 1)].width = w
    ws.column_dimensions[get_column_letter(c_nova)].width = largura


col = lambda nome: next(c for c in range(2, ws.max_column + 1) if ws.cell(3, c).value == nome)
insere_coluna(ws, col(cab["PIS/COFINS"]), True, COL_OUTROS, largura=10)
insere_coluna(ws, col(COL_OUTROS), True, COL_UDER, largura=10)
insere_coluna(ws, col(cab["BANDEIRA"]), True, COL_COVID, largura=14)
insere_coluna(ws, col(cab["CONSUMO"]), False, COL_UD_MW, unidade="MW", largura=14)
estilos = [copy.copy(ws.cell(4, c)._style) for c in range(1, ws.max_column + 1)]
ws.delete_rows(4, ws.max_row)
col_de = {ws.cell(3, c).value: c for c in range(2, ws.max_column + 1)}
letra_i, letra_z = (get_column_letter(col_de[cab[k]]) for k in ("PARCELA B", "BASE CVA"))
for i, lin in enumerate(linhas, start=4):
    for nome, v in zip(COL_ID + valores, lin):
        if nome not in qtd and nome not in COL_ID:
            v = v / ESCALA_LAYOUT                                    # R$ -> R$ mil
        ws.cell(i, col_de[nome], v)
    ws.cell(i, col_de[cab["TOTAL"]], f"=SUM({letra_i}{i}:{letra_z}{i})")
    for c, st in enumerate(estilos, start=1):
        ws.cell(i, c)._style = copy.copy(st)
    ws.cell(i, col_de["Competência"]).number_format = "dd/mm/yyyy"

# ------------------------------------------------ reconciliation sheet (R$)
fora.append(("Componente BE sem coluna no modelo", "", sem_coluna.sum()))
df_fora = pd.DataFrame(fora, columns=["Categoria", "Detalhe", "R$"])
df_fora = df_fora[df_fora["R$"].abs() > 0.005]
i_valor = [6 + k for k, nome in enumerate(valores) if nome not in qtd]
gravado = sum(sum(lin[i] for i in i_valor) for lin in linhas)
dif = receita_total - gravado - df_fora["R$"].sum()
ws_c = wb.create_sheet("Conferencia")
ws_c.append(["Conciliação (R$)", None])
for item, v in [("Receita total do P x Q (livres + cativos)", receita_total),
                ("Gravado no layout (colunas de valor)", gravado),
                ("Fora do layout (detalhe abaixo)", df_fora["R$"].sum()),
                ("Diferença (deve ser zero)", dif)]:
    ws_c.append([item, v])
ws_c.append([])
ws_c.append(["Categoria fora do layout", "Detalhe", "R$"])
for r in df_fora.sort_values(["Categoria", "R$"]).itertuples(index=False):
    ws_c.append(list(r))
ws_c.append([])
i_out = 6 + valores.index(COL_OUTROS)
tot_outros = sum(lin[i_out] for lin in linhas)
df_out = pd.DataFrame(det_outros, columns=["Categoria", "Detalhe", "R$"])
df_out = df_out[df_out["R$"].abs() > 0.005]
ws_c.append(["Conteúdo da coluna Outros (natureza)", "Lançamento do SAMP (Grp.estatísts.mont.)", "R$"])
for r in df_out.assign(_a=df_out["R$"].abs()).sort_values(["Categoria", "_a"], ascending=[True, False]).itertuples(index=False):
    ws_c.append([r.Categoria, r.Detalhe, r[2]])
ws_c.append(["Total da coluna Outros no layout", None, tot_outros])
dif_out = tot_outros - df_out["R$"].sum()
ws_c.append(["Diferença (deve ser zero)", None, dif_out])
ws_c.append([])
ws_c.append(["Gravado por tipo de faturamento e opção (R$)", None, None])
for tp in TIPOS:
    for op in dict.fromkeys(g[1] for g in grade):
        v = sum(sum(lin[i] for i in i_valor) for lin in linhas if lin[2] == tp and lin[3] == op)
        if abs(v) > 0.005:
            ws_c.append([tp, op, v])
ws_c.append([])
for nota in notas + [
        "Opção de compra dos cativos pelo tipo de mercado: GD I em SCEE - GD1; GD II e GD III em SCEE - GD2; GD0 e "
        "regular em CATIVO. Os não tarifáveis dos cativos seguem o tipo de mercado do próprio grupo.",
        "Tributos (ICMS, PIS e COFINS): o SAMP não separa as parcelas TE e TUSD; o valor é repartido entre D e E pela "
        "proporção do bloco 2 total da mesma opção, classe e tipo de faturamento.",
        "Base SAMP sem lote de leitura: não há aba de lotes sem calendário; sem CNR na base.",
        f"Valores em R$ mil (padrão do modelo da área); CONSUMO em MWh (E) ou MW (D)."]:
    ws_c.append([nota])
for row in ws_c.iter_rows():
    for cel in row:
        if isinstance(cel.value, float):
            cel.number_format = "#,##0.00"
ws_c.column_dimensions["A"].width = 62
ws_c.column_dimensions["B"].width = 48
ws_c.column_dimensions["C"].width = 18

DIR_RF.mkdir(parents=True, exist_ok=True)
saida_rf = DIR_RF / f"receita_faturada_{UF}_{REF}.xlsx"
wb.save(saida_rf)
por_tipo = " | ".join(f"{tp} {sum(sum(lin[i] for i in i_valor) for lin in linhas if lin[2] == tp) / MR:,.2f}"
                     for tp in TIPOS)
print(f"gravado: {saida_rf}")
print(f"layout: {len(linhas)} linhas ({por_tipo} MR$) | gravado {gravado / MR:,.2f} MR$ | fora "
      f"{df_fora['R$'].sum() / MR:,.2f} MR$ | diferenca R$ {dif:,.2f} | Outros: diferenca R$ {dif_out:,.2f}")
if abs(dif) > 1.0 or abs(dif_out) > 1.0:
    raise SystemExit("ATENCAO: conciliacao do layout Receita Faturada nao fecha")
