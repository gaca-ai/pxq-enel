"""Layout of the single customer-by-customer base (decision of 14/12/2026).

One file per process, the same columns in both, so that they stack into one table:
`1-Entrega/parquet/<UF>_<ref>/livres_por_fatura.parquet` (02_Abertura_PxQ_livres.ipynb, Passo 11) and
`cativos_por_fatura.parquet` (04_pxq_cativo.py, Passo 11). One row per invoice (document) x Mercado Receita
dimensions x kind of line. The sum of the rows of a process is the reference of the Informe de Gestao: the total
faturado in the free customers, the sum of the revenue columns (Soma das Receitas) in the captives. All the other
outputs of the month (componentes, regulacao, regulacao_mr, quadro do mes) are sums of this base.

Kinds of line (`Tipo de linha`): `Tarifável` (valued by the tariff, with the calculation and the items of the
Mercado Receita) and the lines out of the tariff valuation, with revenue only: `ICMS`, `PIS`, `COFINS`,
`ICMS DEVEC`, `Bandeira`, `UD/ER`, `CNR`, `Sem tarifa` and `Outros`.
"""
import numpy as np
import pandas as pd

ARQUIVO = {"Livres": "livres_por_fatura.parquet", "Cativos": "cativos_por_fatura.parquet"}

TARIFAVEL = "Tarifável"
TIPOS_LINHA = [TARIFAVEL, "ICMS", "PIS", "COFINS", "ICMS DEVEC", "Bandeira", "UD/ER", "CNR", "Sem tarifa", "Outros"]

# customer groups (column Base): free customers, then the captive subsets of 03_prepara_base_cativo.py
BASES = {1: "1 Livres", 2: "2 AT cativo", 3: "3 GD", 4: "4 Baixa renda", 5: "5 Demais cativos"}
BASE_DO_SUBCONJUNTO = {"3_at": BASES[2], "1_gd": BASES[3], "4_baixa_renda": BASES[4]}

IDENTIFICACAO = ["Processo", "Base", "Source", "Distribuidora", "Documento", "Conta contrato", "Origem",
                 "Qtd. documentos", "Subconjunto", "Tipo de linha"]
DIMENSOES = ["TipoMercado", "Modalidade", "Subgrupo", "Classe", "Subclasse", "Detalhe", "Agente", "Posto", "OPÇÃO",
             "AnoMes", "Inferência"]
QUANTIDADES = ["D", "TUSD_E", "TE_E"]                      # demand in kW, energy in MWh (Mercado Receita units)
RECEITA = "RECEITA DE FORNECIMENTO"
VALOR_APLICACAO = "Valor à tarifa de aplicação (R$)"

# calculation of the tariff lines, in R$ (14/12/2026: calculation, not adjustment). On each row:
# homologated tariff + discounts + APE exemption + unexplained + revenue without tariff item = application tariff;
# on each document the sum is the revenue of its tariff lines
HOMOLOGADA = "Valor tarifa homologada (R$)"
TARIFA_SOCIAL = "Desconto Tarifa Social (R$)"
IRRIGACAO = "Desconto irrigação e aquicultura (R$)"
APE = "Isenção autoprodutor – APE (R$)"
FONTE_INCENTIVADA = "Desconto fonte incentivada (R$)"
NAO_EXPLICADO = "Não explicado (R$)"
SEM_ITEM = "Receita sem item tarifário (R$)"
CALCULO = [HOMOLOGADA, TARIFA_SOCIAL, IRRIGACAO, APE, FONTE_INCENTIVADA, NAO_EXPLICADO, SEM_ITEM]

TEXTO = [c for c in IDENTIFICACAO + DIMENSOES if c not in ("Qtd. documentos", "AnoMes")]


def colunas(ordem_mr):
    """Column order of the base, given the Mercado Receita item columns."""
    return IDENTIFICACAO + DIMENSOES + QUANTIDADES + [RECEITA, VALOR_APLICACAO] + CALCULO + list(ordem_mr)


def padroniza(df, ordem_mr):
    """Same columns, order and types in both processes (a column that does not apply enters as zero or empty)."""
    faltam = [c for c in colunas(ordem_mr) if c not in df]
    df = pd.concat([df.reset_index(drop=True),
                    pd.DataFrame({c: (None if c in TEXTO else 0.0) for c in faltam}, index=range(len(df)))], axis=1)
    for c in TEXTO:
        df[c] = df[c].astype(object).where(df[c].notna(), None).astype("string")
    df["Qtd. documentos"] = df["Qtd. documentos"].astype("int64")
    df["AnoMes"] = pd.to_datetime(df["AnoMes"]).astype("datetime64[ms]")
    numericas = QUANTIDADES + [RECEITA, VALOR_APLICACAO] + CALCULO + list(ordem_mr)
    df[numericas] = df[numericas].astype("float64").fillna(0.0)
    return df[colunas(ordem_mr)]


def confere_linhas(df, tol=0.01):
    """Tariff rows: calculation = application-tariff value = sum of the Mercado Receita items + revenue without
    item; other rows: no calculation. Returns the largest difference in R$."""
    tar = df["Tipo de linha"] == TARIFAVEL
    itens = [c for c in df.columns if c not in colunas([])]
    d1 = (df.loc[tar, CALCULO].sum(axis=1) - df.loc[tar, VALOR_APLICACAO] - df.loc[tar, SEM_ITEM]).abs().max()
    d2 = (df.loc[tar, itens].sum(axis=1) - df.loc[tar, VALOR_APLICACAO]).abs().max()
    d3 = df.loc[~tar, CALCULO + [VALOR_APLICACAO] + itens].abs().to_numpy().sum() if (~tar).any() else 0.0
    return float(np.nanmax([d1 if tar.any() else 0.0, d2 if tar.any() else 0.0, d3]))
