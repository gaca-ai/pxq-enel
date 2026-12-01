# P × Q — Abertura do faturamento de energia por item tarifário (Enel CE e Enel RJ)

Ponto de entrada do P × Q do faturamento de Ceará (Enel CE) e Rio de Janeiro (Enel RJ). As duas
distribuidoras usam o mesmo sistema comercial e recebem o mesmo tratamento; diferenças entre elas, quando
houver, são indicadas no texto com `[CE]` ou `[RJ]`. O detalhamento de cada transformação está no
[procedimento](1-Entrega/procedimentos/PROCEDIMENTO_PXQ.md). Milestones, pendências e decisões ficam em
[`sessions.md`](sessions.md).

O contexto, o objetivo, o método, as conferências, as saídas padrão e as convenções, comuns a SP, CE e RJ, estão
no [README comum](../../common/README.md); o embasamento regulatório, em
[`CONTEXTO_REGULATORIO.md`](../../common/contexto_regulatorio/CONTEXTO_REGULATORIO.md). Esta documentação
registra só o que é de CE e RJ.

Valores monetários em milhões de reais (MR$), energia em MWh e demanda em MW.

---

## 0. Particularidades de CE e RJ (comparação com SP)

| Tema | SP | CE e RJ |
|---|---|---|
| Fontes do faturamento | Extração do SAP BW (csv por lançamento) + planilha do SD | Três bases do sistema comercial: **livres e geradoras** (SAMP LV, um registro por documento emitido); **cativos** (SAMP de documentos, tabela `zisu_t_samp_m_dt`, Parte II do notebook); **SD** (`[RJ]` um cliente, a Elektro, em planilha mensal; `[CE]` não há). `[RJ]` A TE da energia comprada pelas permissionárias vem num arquivo mensal próprio. SD e TE entram na Parte I como fontes opcionais |
| Granularidade | Lançamento do BW (código ZQC/ZQD), agregado | Documento (fatura); nos livres com a conta contrato, nos cativos só com o número do documento (`opbel`), sem identificador de cliente. Cada documento é desdobrado em uma linha por grandeza (energia por posto, demanda por posto) |
| Chave tarifária | Montada a partir de subgrupo, modalidade, classe, subclasse, detalhe e posto do BW | Montada a partir da categoria tarifária do documento (`Ctg.tar.`, ex.: `A4_LVVD`) e da coluna de cada grandeza (posto e unidade) |
| Acessantes com tarifa própria | Na planilha do SD | Na base de livres: geradoras A2 (TUSDg por usina) e outras distribuidoras (subclasse `REVENDA`, tarifa "Distribuição"); o acessante é identificado pela tarifa aplicada (na TE das permissionárias, pela TE). `[RJ]` Nas distribuidoras, pelo cadastro de clientes do faturamento, que serve só para identificação |
| Fonte incentivada | Desconto estimado (1ª passada) | Desconto aplicado na 1ª passada e conferido, documento a documento, contra o desconto informado na base (`SUBSCARFI`); percentual de cada cliente inferido pela tarifa de demanda |
| APE | Linhas de isenção do BW (regime APE) | Sem marcação na base; identificado pela tarifa aplicada na energia fora ponta, igual à tarifa APE do PCAT. Regime APE com a mesma regra de SP, com a isenção embutida na tarifa. `[RJ]` usina de Angra, confirmada pelo faturamento |
| Tarifa proporcional | Calendário de leitura por lote | Base sem data de leitura nem mês de referência: tarifa do mês contábil (vigências ponderadas pelos dias do mês). SD e TE das permissionárias: tarifa do mês de consumo |
| Vigências tarifárias | Reajuste anual (julho), uma vigência por ano | `[RJ]` reajuste em 15/03. `[CE]` reajuste em 22/04 e, em 2026, recálculo pelo UBP (Uso do Bem Público) a partir de 26/08/2026, tratado como nova vigência. Tabela de tarifas comum a RJ, CE e SP, de 2021 a 2026 (histórico pelos dados abertos da ANEEL, para o refaturamento) |
| Refaturamento | Tarifa do mês | Base sem data da fatura original: vigência identificada pela tarifa implícita; sem identificação, mês anterior e lista de exceções (paliativo, `sessions.md`) |
| Lista de exceções | — | Arquivo mensal com toda linha sem associação direta de tarifa e toda divergência de desconto, por conta contrato, para o faturamento indicar a tarifa correta; abas `Geradoras` (nome da usina) e `APE` (confirmação) |
| Saídas | `pxq_<ref>.xlsx` e `PxQ_regulacao_<ref>.xlsx` | Mesmas abas e colunas de SP, no arquivo `pxq_<UF>_<ref>.xlsx`; muda o conteúdo de três colunas (`Source` = SAMP ou SD; `Qtd. Cta.contrato` no lugar de `Linhas de origem`; `Flag Cli.Liv./ Cat.` com a classificação APE e fonte incentivada) e há uma aba a mais (`APE_Fonte_Incentivada`) |

## 1. Objetivo

O do [README comum](../../common/README.md), seção 1, com as saídas padrão da seção 5 daquele documento.

## 2. Estrutura do projeto

```
p_x_q/
├── common/                       método, código e tabelas comuns (README comum)
│   ├── README.md                 contexto, objetivo, método, convenções e pontos a revisar
│   ├── 3-Py/extrai_pcat.py       PCATs e dados abertos da ANEEL -> tabela de tarifas
│   ├── 3-Py/le_aneel_componentes.py  leitura dos dados abertos da ANEEL (componentes tarifárias)
│   ├── tbl/tarifas/tarifa_long.csv
│   └── contexto_regulatorio/     embasamento regulatório e normas (PDF)
└── CE_RJ/
    ├── docs/
    │   ├── especificacao/        especificação técnica enviada à TI (v1.0)
    │   └── Tarifas/              dados abertos da ANEEL (componentes-tarifarias-<ano>.parquet)
    ├── FAT/                      este projeto: faturamento
    │   ├── README.md             este documento
    │   ├── sessions.md           diário: milestones, pendências e decisões
    │   ├── 1-Entrega/
    │   │   ├── Abertura_PxQ.ipynb
    │   │   ├── procedimentos/PROCEDIMENTO_PXQ.md
    │   │   ├── pxq/              saída principal (pxq_<UF>_<ref>.xlsx)
    │   │   └── pxq_regulacao/    saída para a Regulação (PxQ_regulacao_<UF>_<ref>.xlsx)
    │   ├── 2-Checks/
    │   │   ├── Informe_Gestao/   Informe de Gestão do mês (conferência da energia)
    │   │   ├── lista_excecoes/   listas de exceções do mês (livres e cativos)
    │   │   ├── pxq_cativo_documento/  P × Q dos cativos documento a documento (referência)
    │   │   └── gd/               classificação suspeita da GD pela receita
    │   ├── 3-Py/
    │   │   ├── README_py.md      inventário do código de SP reaproveitável
    │   │   ├── 1-Entrega/        prepara_base_cativo.py (base -> 2 parquets), pxq_cativo.py (P × Q dos cativos)
    │   │   └── 2-Checks/         pxq_cativo_documento.py, classifica_gd.py
    │   ├── tbl/                  tabelas do processo
    │   └── src/                  arquivos de origem (fora do Git)
    │       ├── LV/               base SAMP LV do mês (livres e geradoras)
    │       ├── CAT/              base SAMP de documentos dos cativos e os 2 parquets preparados
    │       ├── de-para_samp/     de-para dos códigos SAMP
    │       ├── PCAT/CE, PCAT/RJ  PCATs e notas técnicas
    │       └── MR_Reajuste/      Mercado Receita dos reajustes
    └── RNF/                      Renda Não Faturada de CE e RJ (projeto próprio)
```

| Pasta / arquivo | Para que serve |
|---|---|
| `common/3-Py/extrai_pcat.py` | Lê os PCATs e os dados abertos da ANEEL de RJ, CE e SP e grava a tabela única de tarifas, uma linha por distribuidora, vigência, camada e chave |
| `common/tbl/tarifas/tarifa_long.csv` | Tabela de tarifas usada pelo notebook (e pela RNF de CE e RJ) |
| `1-Entrega/Abertura_PxQ.ipynb` | Abertura do faturamento: leitura, chave, tarifa, blocos 1 e 2, conferências e saídas |
| `1-Entrega/pxq/pxq_<UF>_<ref>.xlsx` | Saída principal, no layout de SP |
| `1-Entrega/pxq_regulacao/PxQ_regulacao_<UF>_<ref>.xlsx` | Entrega item a item nas camadas BE, CVA e FIN, no layout de SP |
| `3-Py/readme/tabelas_readme.ipynb` | Gera as tabelas da seção 5 do README (`2-Checks/tabelas_readme/tabelas_readme_<UF>.md` e `.xlsx`) |
| `2-Checks/lista_excecoes/lista_excecoes_<UF>_<ref>.xlsx` | Contas contrato sem associação direta de tarifa ou com divergência de desconto, e as geradoras e os APE a identificar, para o faturamento |
| `src/LV/<MM>.<AAAA>_SAMP_<UF> LV.XLSX` | Base de livres e geradoras do mês |
| `src/SD/*.xlsx` | `[RJ]` SD da Elektro, uma aba por mês (`<mmm><aa>`) |
| `src/TE_PERMISSIONARIAS/<AAAAMM>_TE_<UF>_permissionarias*.xlsx` | `[RJ]` TE da energia comprada pelas permissionárias, do mês |
| `src/cadastro/SAMP_Arquivos_Cadastro_Permissionarias_e_Geradoras_<UF>_<AAMM>.csv` | `[RJ]` Cadastro de permissionárias, distribuidoras e geradoras por conta contrato; só identifica os clientes (opcional) |
| `src/CAT/<UF>_FAT_Cativo_<AAAA>.<MM>.csv` | Base SAMP de documentos dos cativos do mês (e cache em parquet) |
| `src/CAT/<UF>_cativo_<ref>_documento.parquet` | Cativos dos subconjuntos 1 a 6, documento a documento, todas as colunas (seção 4.1) |
| `src/CAT/<UF>_cativo_<ref>_demais_bt_agrupado.parquet` | Demais cativos BT (subconjunto 7), somados por tipo de arquivo, classe, modalidade, subgrupo e data (seção 4.1) |
| `3-Py/1-Entrega/prepara_base_cativo.py` | Separa a base dos cativos do mês nos 2 parquets acima |
| `3-Py/1-Entrega/pxq_cativo.py` | P × Q dos cativos; saídas em parquet no layout dos livres (`1-Entrega/parquet/<UF>_<ref>/`) e exceções em Excel |
| `3-Py/2-Checks/pxq_cativo_documento.py` | P × Q dos cativos documento a documento e simulação da extração agrupada (referência de desenvolvimento, não entregável) |
| `3-Py/2-Checks/classifica_gd.py` | Classificação suspeita da GD (GD I, II e III) pela receita, para a área de faturamento |
| `3-Py/2-Checks/gera_perguntas_cativo.py` | Gera `2-Checks/lista_excecoes/perguntas_cativo_<UF>_<ref>.xlsx`: os documentos de cada pergunta sobre o não explicado dos cativos, uma aba por pergunta |
| `2-Checks/Informe_Gestao/Informe_de_Gestão_<AAAAMM>_(Enel Distribuição <UF>).xlsb` | Informe de Gestão do mês |

**Rotina mensal:**

1. Gravar a base SAMP LV do mês em `src/LV`, o Informe de Gestão em `2-Checks/Informe_Gestao` e, no RJ, a aba do
   mês no SD (`src/SD`), o arquivo da TE das permissionárias (`src/TE_PERMISSIONARIAS`) e, quando vier, o
   cadastro de clientes (`src/cadastro`), com o nome padrão.
2. No notebook, ajustar `DISTRIBUIDORA` e `REFERENCIA` (Passo 0).
3. Rodar o notebook inteiro e verificar que o Passo 10 termina com "TODAS AS CONFERENCIAS OK".
4. Enviar a lista de exceções do mês ao faturamento.
5. A cada nova vigência tarifária: incluir o PCAT em `src/PCAT`, a vigência em `common/3-Py/extrai_pcat.py`
   e rodar o script.

Requisitos do ambiente, além dos pacotes de SP: `pyxlsb` (leitura do Informe de Gestão) e `pyarrow` (parquet).

### Versões

Nenhuma versão publicada.

## 3. Embasamento regulatório

Comum a SP, CE e RJ, em [`CONTEXTO_REGULATORIO.md`](../../common/contexto_regulatorio/CONTEXTO_REGULATORIO.md)
(normas vigentes, efeito de cada uma no cálculo e inventário dos arquivos). Abaixo, o que é específico de CE e
RJ: os atos de cada vigência.

| Distribuidora | Vigência | PCAT | REH | Período |
|---|---|---|---|---|
| CE | 2021 | Dados abertos da ANEEL | REH 2.859/2021 | 22/04/2021 a 21/04/2022 |
| CE | 2022 | Dados abertos da ANEEL | REH 3.026/2022 | 22/04/2022 a 12/07/2022 |
| CE | 2022 extraordinária (PIS/COFINS) | Dados abertos da ANEEL | REH 3.061/2022 | 13/07/2022 a 21/04/2023 |
| CE | 2023 (revisão periódica) | Dados abertos da ANEEL | REH 3.185/2023 | 22/04/2023 a 21/04/2024 |
| CE | 2024 | Dados abertos da ANEEL | REH 3.319/2024 | 22/04/2024 a 21/04/2025 |
| CE | 2025 | `39 PCAT Enel CE 2025 V02.xlsx` | REH 3.445/2025 | 22/04/2025 a 21/04/2026 |
| CE | 2026 reajuste | `39 PCAT Enel CE 2026 V02_reajuste.xlsx` | REH 3.574/2026 | 22/04/2026 a 25/08/2026 |
| CE | 2026 recálculo (UBP) | `39 PCAT Enel CE 2026 V02_recalculo.xlsx` | Despacho 3.324/2026 | 26/08/2026 a 21/04/2027 |
| RJ | 2021 | Dados abertos da ANEEL | REH 2.836/2021 | 15/03/2021 a 14/03/2022 |
| RJ | 2022 | Dados abertos da ANEEL | REH 3.015/2022 | 15/03/2022 a 12/07/2022 |
| RJ | 2022 extraordinária (PIS/COFINS) | Dados abertos da ANEEL | REH 3.064/2022 | 13/07/2022 a 14/03/2023 |
| RJ | 2023 (revisão periódica) | Dados abertos da ANEEL | REH 3.177/2023 | 15/03/2023 a 14/03/2024 |
| RJ | 2024 | Dados abertos da ANEEL | REH 3.312/2024 | 15/03/2024 a 14/03/2025 |
| RJ | 2025 | `383 PCAT Enel RJ 2025 V02.xlsx` | REH 3.435/2025 | 15/03/2025 a 14/03/2026 |
| RJ | 2026 | `383 PCAT Enel RJ 2026 V02.xlsx` | REH 3.570/2026 (Nota Técnica 33/2026) | 15/03/2026 a 14/03/2027 |

O histórico começa em 2021: em 2019 e 2020, os dados abertos publicam o total da TE acima da soma dos itens
(um item não é publicado), e o ganho seria pequeno (procedimento, Passo 4).

O desconto de fonte incentivada incide só sobre a TUSD Transporte (Fio A e Fio B), como em SP (PRORET
Submódulo 7.1, §38); por isso não há desconto na energia fora ponta, onde a tarifa não tem fio. A tarifa APE
é a TUSD sem os encargos setoriais; o APE é isento de CDE, PROINFA e CDE CONTAS (PRORET Submódulo 7.1, §18,
III).

## 4. Implementação

O notebook `Abertura_PxQ.ipynb` segue os passos de SP, com três passos novos (4b, 4c e 7b):

| Passo | O que faz |
|---|---|
| 0 | Parâmetros: distribuidora, mês, tolerâncias da conferência de desconto |
| 1 | Lê a base SAMP LV (só linhas com número de documento), retira a TE das permissionárias, lê o arquivo da TE e o SD (opcionais) e confere a energia com o Informe de Gestão |
| 2 | Desdobra cada documento em linhas por grandeza; separa tarifável (energia e demanda) de não tarifável (ultrapassagem, bandeira, ICMS, PIS, COFINS, Outros) |
| 3 | Monta a chave tarifária a partir da categoria tarifária e da coluna; classe pela subclasse |
| 4 | Tarifa do mês, da tabela comum de tarifas |
| 4b | Acessantes com tarifa própria: geradoras A2 pela tarifa aplicada; distribuidoras pelo cadastro de clientes (`[RJ]`) ou, sem ele, pela tarifa |
| 4c | Classificação dos livres: APE e fonte incentivada (com o percentual) |
| 5 a 7 | Quantidade, parcelas que incidem (no livre, só TUSD; na TE das permissionárias, só TE) e bloco 1 |
| 7b | Associação direta da tarifa e conferência do desconto contra o `SUBSCARFI`: grava a lista de exceções |
| 8 | Agrupa as linhas, com as chaves de grupo de SP |
| 9 | Bloco 2: regime APE (isenção dos encargos), 1ª passada (desconto de fonte incentivada no Fio A e Fio B) e 2ª passada |
| 10 | Conferências |
| 15 e 16 | Gravam as saídas no layout de SP |

### 4.1 Cativos (em desenvolvimento)

Os cativos (base SAMP de documentos) têm scripts próprios, separados do notebook dos livres (decisão de
29/11/2026). A base é dividida em subconjuntos, cada um tratado com uma meta própria; cada documento cai no
primeiro em que se encaixa (`3-Py/1-Entrega/prepara_base_cativo.py`; subconjuntos 1 a 6 documento a documento,
7 agrupado):

| # | Subconjunto | Critério |
|---|---|---|
| 1 | GD (BT e AT) | `tipo_arquivo` 03, 04, 08 a 13 |
| 2 | Refaturamento (não GD) | `tipo_arquivo` 02 |
| 3 | Cativos AT (sem GD) | `subgrupo_tarifa` do grupo A |
| 4 | Baixa renda | `subgrupo_tarifa` 2 a 19, 41, 45 a 48, 51, 57, 60, 62 a 70 |
| 5 | Consumo próprio | `classe_consumo` 8 |
| 6 | Sem grandeza tarifável | sem energia, demanda nem receita tarifável |
| 7 | Demais cativos BT | o restante |

O P × Q documento a documento (`3-Py/2-Checks/pxq_cativo_documento.py`) é a referência para validar o desenho
da extração agrupada que a TI vai construir; não é etapa do procedimento mensal.

- Extração (29/11/2026): só os demais BT agrupados, por tipo de arquivo, classe, modalidade, subgrupo e data do
  documento; o resto documento a documento (cerca de 840 mil linhas por mês no RJ). Simulado em out/2026, o
  resultado é igual ao documento a documento.
- Não tarifáveis (30/11/2026): UD/ER = ultrapassagem de demanda (a base não traz energia reativa); Outros =
  `total_fat` − todas as colunas.
- `[RJ]` out/2026: receita tarifável 536,19 MR$; não explicado líquido −0,88 MR$ e absoluto 11,11 MR$ (2,1%),
  concentrado na GD e na baixa renda de consumo alto. Fica como está até a área concluir os ajustes nas bases
  (30/11/2026); as perguntas estão em `perguntas_cativo_<UF>_<ref>.xlsx`.

Decisões e pendências em [`sessions.md`](sessions.md).

## 5. Resultados obtidos

### 5.1 Do valor pela tarifa ao valor faturado

`[RJ]` Livres, geradoras, SD e TE das permissionárias, outubro de 2026 (4.917 documentos, 2.540 contas
contrato):

Tabelas geradas por `3-Py/readme/tabelas_readme.ipynb` (mesmo formato de SP, só com as linhas válidas para RJ e CE).

Valores absolutos:

| Item | Unidade | out |
|---|---|---|
| (a) Receita faturada (base tarifável) | R$ milhões | 107,6 |
| (b) Bloco 1 (tarifa cheia) | R$ milhões | 140,1 |
| (c) Diferença a explicar, (b) − (a) | R$ milhões | 32,4 |
| (d) Tarifa Social (faixa gratuita) | R$ milhões | 0,0 |
| (e) Isenção APE | R$ milhões | −0,3 |
| (f) Fonte incentivada (1ª passada) | R$ milhões | −32,1 |
| (g) 2ª passada, líquida | R$ milhões | 0,0 |
| (h) Resíduo sem item tarifário | R$ milhões | 0,0 |
| (i) 2ª passada, bruta | R$ milhões | 0,0 |

Em relação à receita faturada:

| Item | Unidade | out |
|---|---|---|
| (c) Diferença a explicar, (b) − (a) | % de (a) | 30,13 |
| (d) Tarifa Social (faixa gratuita) | % de (a) | 0,00 |
| (e) Isenção APE | % de (a) | −0,31 |
| (f) Fonte incentivada (1ª passada) | % de (a) | −29,83 |
| (g) 2ª passada, líquida | % de (a) | 0,00 |
| (h) Resíduo sem item tarifário | % de (a) | 0,00 |
| (i) 2ª passada, bruta | % de (a) | 0,01 |

Além da receita tarifável, há 57,11 MR$ não tarifáveis (ICMS, PIS, COFINS, ultrapassagem e Outros), num total
faturado de 164,75 MR$: 162,41 MR$ da base SAMP LV e 2,35 MR$ do SD (Elektro, 0,57) e da TE das
permissionárias (1,78). Nos livres não há Tarifa Social; a linha (d) passa a ter valor com os cativos (Parte II).

Em relação à primeira rodada (27/11), o não explicado dos livres caiu de 1,5 para 0,0 MR$ (2ª passada líquida de
0,004 MR$), com as respostas do faturamento: a receita sem quantidade das distribuidoras (+1,78 MR$) é a TE das
permissionárias, agora valorizada pela TE de suprimento do PCAT, e as contas APE (usina de Angra, −0,32 MR$)
recebem o regime APE. Não há resíduo não ajustável: o refaturamento é separado em estorno e conta nova
(Passo 2), e cada parte recebe o próprio desconto.

### 5.2 Validações

`[RJ]` outubro de 2026:

| Validação | Resultado |
|---|---|
| Bloco 2 = receita, grupo a grupo | Diferença zero |
| TA = BE + CVA + FIN | Diferença zero |
| Tarifável + não tarifável = total faturado da base | Diferença zero |
| Energia da base × Informe de Gestão (livres) | 361.719 (SAMP LV + SD) × 361.861 MWh; 142 MWh a identificar. A energia da TE das permissionárias (5.183 MWh) fica fora: é a mesma já faturada na TUSD das contas filhas |
| Desconto calculado × desconto informado (`SUBSCARFI`) | 31,518 × 31,475 MR$; a diferença está localizada em 41 contas contrato, listadas na lista de exceções |
| Fonte incentivada pela tarifa × `SUBSCARFI` | As duas classificações coincidem em todas as contas |

### 5.3 Comparação com o Mercado Receita do reajuste

Ainda não realizada.

### 5.4 Tarifa homologada × tarifa realizada

Ainda não realizada.

## 6. Pendências

Ver [`sessions.md`](sessions.md).

## 7. Pontos a revisar em breve

Comuns a SP, CE e RJ: [README comum](../../common/README.md), seção 7 (mercado livre na baixa tensão, encargo de
sobrecontratação e ECR), com o que revisar em CE e RJ marcado `[CE]` `[RJ]`.
