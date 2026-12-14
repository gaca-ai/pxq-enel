"""Catalog of the inferences of the P x Q (free customers and captive), shared by the notebook of the livres
and 04_pxq_cativo.py. It feeds the "Leia-me" sheet of the exception lists; the procedure (PROCEDIMENTO_PXQ.md,
section "Inferências") carries the same text.

An inference explains the revenue of a bill with information the base does not carry. Two types:
- "Regra de faturamento": known billing rule, nothing in the base contradicts it (no confirmation needed);
- "A confirmar": the explanation contradicts the base or the registration, or is not unique (the billing team
  must say whether the base or the bill is wrong).
"""
import pandas as pd

REGRA = "Regra de faturamento"
CONFIRMAR = "A confirmar"

TIPOS = {
    REGRA: ("Falta uma informação na base, e o processo reconhece uma regra de cobrança conhecida e correta que "
            "explica o valor faturado. Nada na base contradiz a explicação: a base está certa, só incompleta. Não "
            "precisa de confirmação; aparece no Resumo e na coluna Inferência do P × Q."),
    CONFIRMAR: ("A explicação encontrada contradiz o que a base ou o cadastro informam, ou há mais de uma explicação "
                "possível. A receita fecha, mas supondo que alguma informação da base está errada; o Faturamento "
                "precisa dizer se o erro é da base (cadastro) ou da cobrança. Os documentos vão, fatura a fatura, "
                "para a aba Inferências."),
}

# inference text (as written in the column "Inferência") -> (process, type, meaning, how it is identified)
CATALOGO = {
    "Fonte incentivada reconhecida pela tarifa": (
        "Livres", REGRA,
        "Cliente livre de fonte incentivada, com desconto no fio (TUSD) de 50% ou 100%.",
        "Tarifa de demanda cobrada abaixo da TUSD cheia da chave (desconto acima de 2%); o percentual sai da própria "
        "tarifa. O desconto entra no cálculo do desconto de fonte incentivada."),
    "Desconto fora de 0%, 50% ou 100%": (
        "Livres", REGRA,
        "Fonte incentivada com percentual de desconto diferente dos usuais (ex.: 20%, 30%, 40%).",
        "Percentual calculado pela tarifa de demanda cobrada, confirmado pelo subsídio informado na base (SUBSCARFI)."),
    "APE reconhecido pela tarifa": (
        "Livres", REGRA,
        "Autoprodutor por equiparação (APE), isento de encargos.",
        "Tarifa da energia fora ponta cobrada igual à tarifa APE da chave no PCAT (e diferente da do livre)."),
    "Subclasse REVENDA lida como uso da distribuicao": (
        "Livres", REGRA,
        "Outra distribuidora conectada à rede (subclasse REVENDA), faturada pelo uso da distribuição.",
        "Tarifa cobrada igual à tarifa \"Distribuição\" do PCAT."),
    "Acessante identificado pela tarifa": (
        "Livres", CONFIRMAR,
        "Usina ou distribuidora acessante, cuja tarifa é publicada por acessante, identificada sem o cadastro.",
        "Tarifa cobrada comparada com a de cada acessante do mesmo subgrupo, posto e unidade. Mais de um acessante pode "
        "ter a mesma tarifa (vale o primeiro em ordem alfabética): o valor não muda, mas o nome pode estar errado."),
    "Desconto de fonte incentivada inferido pela tarifa, sem subsidio informado na base": (
        "Livres", CONFIRMAR,
        "Desconto de fonte incentivada cobrado sem o subsídio correspondente informado na base.",
        "Tarifa de demanda com desconto, mas sem SUBSCARFI na conta: ou falta o subsídio na base, ou o desconto foi "
        "concedido indevidamente. Detalhe: desconto pela tarifa em R$."),
    "Vigencia do refaturamento identificada pela tarifa": (
        "Cativos", REGRA,
        "Refaturamento de conta de mês anterior, cobrado pela tarifa da época da conta original.",
        "A base não traz a data da fatura original: vale a vigência cuja tarifa fica mais perto da receita, a 3%. Sem "
        "nenhuma, vigência do mês anterior e o documento vai para Docs não explicado."),
    "Tarifa Social sem faixa gratuita": (
        "Cativos", REGRA,
        "Conta da Tarifa Social cobrada sem a faixa gratuita (toda a energia na Baixa Renda).",
        "Entre os regimes possíveis da Tarifa Social, é o que explica a receita, a 3%."),
    "GD classificado pela receita": (
        "Cativos", REGRA,
        "Conta de GD (geração distribuída) na classe GD I, II ou III informada pelo tipo de arquivo.",
        "Valor da conta pelas regras do SCEE (Lei 14.300/2022) da classe bate com a receita, a 1%."),
    "Consumo minimo inferido": (
        "Cativos", REGRA,
        "Conta de GD cobrada pelo custo de disponibilidade (30, 50 ou 100 kWh), maior que a energia da base.",
        "Energia implícita pela receita igual a um dos mínimos, a 2%; a diferença é valorizada como consumo mínimo."),
    "Tarifa Social faturada como Desconto Social": (
        "Cativos", CONFIRMAR,
        "Conta cadastrada na Tarifa Social e cobrada pela regra do Desconto Social.",
        "Entre os regimes possíveis da Tarifa Social, o Desconto Social é o que explica a receita, a 3%."),
    "GD classificado pela receita em classe diferente da base": (
        "Cativos", CONFIRMAR,
        "Conta de GD cobrada pela regra de uma classe (GD I, II ou III) diferente da informada no tipo de arquivo, ou "
        "de arquivo de GD sem classe.",
        "Só a regra da outra classe explica a receita, a 1%."),
    "Energia compensada da GD II inferida pela receita (ate a energia injetada pela UC)": (
        "Cativos", REGRA,
        "Conta de GD II com a energia compensada (créditos da própria UC) fora da base: a receita traz o encargo da "
        "GD II sobre ela, a base só a energia consumida acima dos créditos.",
        "Nenhuma regra explica e a receita fica acima da energia da base; energia compensada = excesso ÷ encargo da "
        "GD II, até a energia injetada no mês pela própria UC. Regra conferida em 12 faturas do CE (out/2026)."),
    "Energia compensada da GD II inferida pela receita (creditos de outra UC)": (
        "Cativos", CONFIRMAR,
        "Conta de GD II com créditos de outra UC (ou do saldo) fora da base: a receita traz o encargo da GD II sobre a "
        "energia compensada, que a base não informa.",
        "Como a anterior, mas sem campo na base que limite a energia compensada; a receita é explicada por "
        "construção. Confirmar com a quantidade compensada da fatura."),
    "Demanda faturada pela tarifa de geracao (cadastro em outra chave)": (
        "Cativos", CONFIRMAR,
        "Cliente cadastrado numa chave de consumo (ex.: A4 Verde) com a demanda cobrada pela tarifa de geração (TUSDg) "
        "do mesmo subgrupo: erro de cadastro ou de cobrança.",
        "Tarifa de demanda cobrada (receita ÷ demanda) fora de 3% da tarifa da chave e a 1% da TUSDg do subgrupo; a "
        "demanda é valorizada pela chave de geração."),
    "TOI/CNR identificado pelo valor fixo da inspecao": (
        "Cativos", REGRA,
        "Fatura complementar de consumo não registrado (CNR), emitida após o Termo de Ocorrência e Inspeção (TOI; "
        "REN 1.000/2021, art. 595), que traz o custo administrativo da inspeção. Sai da valorização pela tarifa, do ajuste "
        "da Tarifa Social e do não explicado: a receita vai para a linha CNR do P × Q.",
        "Resíduo do total faturado (depois das receitas de energia e demanda, da bandeira e dos tributos) igual, a "
        "R$ 0,01, a um valor do custo administrativo de inspeção (item XVI da Tabela 5 das REH, tbl/servicos_cobraveis.csv) "
        "da distribuidora, em qualquer ligação. TOI de inspeção anterior a 2025 não é identificado."),
}


def a_confirmar(processo):
    """Inferences of the process that the billing team must confirm."""
    return {k for k, v in CATALOGO.items() if v[0] == processo and v[1] == CONFIRMAR}


def confere(processo, usadas, a_confirmar_do_processo):
    """Every inference written by the process must be in the catalog with the same type."""
    faltam = sorted(set(usadas) - set(CATALOGO))
    if faltam:
        print(f"ATENCAO: inferencia(s) fora do catalogo (3-Py/lib/inferencias.py): {faltam}")
    if set(a_confirmar_do_processo) != a_confirmar(processo):
        print("ATENCAO: lista de inferencias a confirmar do processo diferente do catalogo")


def leia_me(processo):
    """'Leia-me' sheet of the exception list: sheets, the two types of inference and the catalog of the process."""
    linhas = [
        ("Aba", "Resumo", "Por motivo de não explicado e por inferência: linhas, documentos, receita e diferença (MR$)."),
        ("Aba", "Docs não explicado", "Documentos que a tarifa não explica (geram não explicado), com o motivo."),
        ("Aba", "Inferências", "Só as inferências a confirmar, fatura a fatura" + (
            "." if processo == "Livres" else " na alta tensão; a baixa tensão comum vem agrupada, com os documentos "
                                             "no arquivo inferencias_cativo_<UF>_<ref>.parquet ao lado desta lista.")),
        ("", "", ""),
        ("Tipo de inferência", REGRA, TIPOS[REGRA]),
        ("Tipo de inferência", CONFIRMAR, TIPOS[CONFIRMAR]),
        ("", "", "Em nenhum dos dois tipos há não explicado: a inferência explica a receita. O que a tarifa não explica "
                 "está na aba Docs não explicado."),
        ("", "", ""),
    ]
    topo = pd.DataFrame(linhas, columns=["Item", "Nome", "Explicação"])
    cat = pd.DataFrame([(k, v[1], v[2], v[3]) for k, v in CATALOGO.items() if v[0] == processo],
                       columns=["Inferência", "Tipo", "O que significa", "Como é identificada"])
    return topo, cat


def grava_leia_me(xw, processo):
    """Write the 'Leia-me' sheet (first sheet) in an open pandas ExcelWriter."""
    topo, cat = leia_me(processo)
    topo.to_excel(xw, sheet_name="Leia-me", index=False)
    cat.to_excel(xw, sheet_name="Leia-me", index=False, startrow=len(topo) + 2)
    ws = xw.sheets["Leia-me"]
    if hasattr(ws, "column_dimensions"):                     # openpyxl engine: widths and wrapped text
        from openpyxl.styles import Alignment, Font
        for col, larg in zip("ABCD", (45, 22, 70, 70)):
            ws.column_dimensions[col].width = larg
        for row in ws.iter_rows():
            for cel in row:
                cel.alignment = Alignment(wrap_text=True, vertical="top")
        for r in (1, len(topo) + 3):
            for cel in ws[r]:
                cel.font = Font(bold=True)
