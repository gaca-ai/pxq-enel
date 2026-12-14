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
| Fonte incentivada | Desconto estimado no Fio A e Fio B | Percentual de cada cliente vem da Base de Subsídios (`src/subsidios`, arquivo do mês de consumo) e incide sobre o fio (PRORET 7.1, §38). Em 2.392 contas do RJ o desconto já vem na receita (`SUBSCARFI` preenchido); em 22 não vem, e é concedido como crédito retroativo no mês seguinte (P32 e P33) |
| APE | Linhas de isenção do BW (regime APE) | Sem marcação na base e **ausente dos campos de receita**: a energia é cobrada pela tarifa cheia e a isenção vem como crédito retroativo na fatura do mês seguinte. A energia alocada vem da Base de Subsídios (`src/subsidios`), abatida primeiro na ponta e o resto na fora ponta. `[RJ]` a usina de Angra segue identificada pela tarifa, com o regime APE de SP |
| Tarifa proporcional | Calendário de leitura por lote | Base sem data de leitura nem mês de referência; vigências ponderadas pelos dias do ciclo de leitura, regra conferida pela tarifa aplicada (03/12/2026). Grupo A (livres e cativos AT): mês civil anterior ao mês contábil. Cativos BT: 30 dias até a data do documento. SD e TE das permissionárias: tarifa do mês de consumo |
| Vigências tarifárias | Reajuste anual (julho), uma vigência por ano | `[RJ]` reajuste em 15/03. `[CE]` reajuste em 22/04 e, em 2026, recálculo pelo UBP (Uso do Bem Público) a partir de 26/08/2026, tratado como nova vigência. Tabela de tarifas comum a RJ, CE e SP, de 2021 a 2026 (histórico pelos dados abertos da ANEEL, para o refaturamento) |
| Refaturamento | Tarifa do mês | Base sem data da fatura original: vigência identificada pela tarifa implícita; sem identificação, mês anterior e lista de exceções (paliativo, `sessions.md`) |
| Lista de exceções | — | Arquivo mensal por processo (`excecoes_livres_<UF>_<ref>.xlsx`, `excecoes_cativo_<UF>_<ref>.xlsx`), mesmo formato: aba `Leia-me` (abas, tipos de inferência e o catálogo das inferências do processo), aba `Resumo`, aba `Docs não explicado` (só o que gero não explicado) e aba `Inferências` (só as inferências a confirmar com o faturamento); códigos SAMP pela descrição do de-para. Inferências que explicam a receita ficam abertas no P × Q, na coluna `Inferência` |
| Não tarifáveis | Linhas do BW por código | Colunas da base: ultrapassagem e energia reativa explícita (só no SD) em UD/ER, bandeira, ICMS, PIS e COFINS; a base SAMP não traz energia reativa. `[Livres]` o P × Q fecha no **total faturado** (decisão de 11/12/2026, implementada em 14/12/2026): os créditos da Base de Subsídios entram na receita das linhas, o ICMS DEVEC vira linha não tarifável (coluna ICMS) e o que sobra de cada documento vai para `Outros`, que pode ser negativo: positivo é CIP e consumo reativo excedente, negativo é retenção de tributos federais ou devolução ao cliente (Passo 7c do procedimento). `[Cativos]` segue a soma das colunas, com o total faturado só informado (P16) |
| Saídas | `pxq_<ref>.xlsx` e `PxQ_regulacao_<ref>.xlsx` | Parquet por processo em `1-Entrega/parquet/<UF>_<ref>/` (`livres_<tabela>`, `cativo_<tabela>`), com as colunas de SP e as mesmas colunas nos dois processos: componentes, componentes_be, familias, nao_tarifaveis, regulacao, regulacao_mr (formato do Mercado Receita), conferencia_informe e controle. O Excel sai na consolidação (`05_consolida_pxq.py`), com livres e cativos do mês processados: `pxq_<UF>_<ref>.xlsx`, `PxQ_regulacao_<UF>_<ref>.xlsx` e `receita_faturada_<UF>_<ref>.xlsx` (layout Receita Faturada de SP) |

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
│   ├── tbl/modelo/               modelo do layout Receita Faturada (cópia do de SP)
│   └── contexto_regulatorio/     embasamento regulatório e normas (PDF)
└── CE_RJ/
    ├── docs/
    │   ├── especificacao/        especificação técnica enviada à TI (v1.0)
    │   └── Tarifas/              dados abertos da ANEEL (componentes-tarifarias-<ano>.parquet)
    ├── FAT/                      este projeto: faturamento
    │   ├── README.md             este documento
    │   ├── sessions.md           diário: milestones, pendências e decisões
    │   ├── 1-Entrega/
        │   │   ├── procedimentos/PROCEDIMENTO_PXQ.md
    │   │   ├── parquet/<UF>_<ref>/  saídas do mês (livres_<tabela>, cativo_<tabela>)
    │   │   ├── pxq/, pxq_regulacao/, receita_faturada/  Excel da consolidação do mês
    │   ├── 2-Checks/
    │   │   ├── Informe_Gestao/   Informe de Gestão do mês (conferência dos totais de energia e receita)
    │   │   ├── lista_excecoes/   listas de exceções do mês (livres e cativos)
    │   │   ├── pxq_cativo_documento/  P × Q dos cativos documento a documento (referência)
    │   │   └── gd/               GD: classificação pela receita, documentos de um motivo e amostra de faturas
    │   ├── 3-Py/
    │   │   ├── lib/              informe_gestao.py (Informe de Gestão), inferencias.py (catálogo), de_para_samp.py,
    │   │   │                     base_por_fatura.py (layout da base cliente a cliente)
    │   │   ├── README_py.md      inventário do código de SP reaproveitável
    │   │   ├── 1-Entrega/        geração do P × Q, na ordem de execução:
    │   │   │                     01_prepara_base_livres.py (entregas -> base por mês)
    │   │   │                     02_Abertura_PxQ_livres.ipynb (P × Q dos livres e geradoras)
    │   │   │                     03_prepara_base_cativo.py (base -> 3 parquets)
    │   │   │                     04_pxq_cativo.py (P × Q dos cativos)
    │   │   │                     05_consolida_pxq.py (parquet -> Excel do mês)
    │   │   └── 2-Checks/         quadro_mes.py, pxq_por_fatura_xlsx.py, pxq_cativo_documento.py, classifica_gd.py,
    │   │                         extrai_docs_excecao.py, resumo_livres_meses.py
    │   ├── tbl/                  tabelas do processo
    │   └── src/                  arquivos de origem (fora do Git)
    │       ├── LV/               base SAMP LV do mês (livres e geradoras)
    │       ├── CAT/              base SAMP dos cativos: entrada/ (csv e zip), parquet/ (3 preparados), outros/ (resumo)
    │       ├── de-para_samp/     de-para dos códigos SAMP
    │       ├── PCAT/CE, PCAT/RJ  PCATs e notas técnicas
    │       └── MR_Reajuste/      Mercado Receita dos reajustes
    └── RNF/                      Renda Não Faturada de CE e RJ (projeto próprio)
```

| Pasta / arquivo | Para que serve |
|---|---|
| `common/3-Py/extrai_pcat.py` | Lê os PCATs e os dados abertos da ANEEL de RJ, CE e SP e grava a tabela única de tarifas, uma linha por distribuidora, vigência, camada e chave |
| `common/tbl/tarifas/tarifa_long.csv` | Tabela de tarifas usada pelo notebook (e pela RNF de CE e RJ) |
| `3-Py/1-Entrega/02_Abertura_PxQ_livres.ipynb` | Abertura do faturamento: leitura, chave, tarifa, blocos 1 e 2, conferências e saídas |
| `1-Entrega/parquet/<UF>_<ref>/livres_<tabela>.parquet` | Saídas dos livres: componentes, componentes_be, familias, nao_tarifaveis, regulacao, regulacao_mr, conferencia_informe, controle |
| `1-Entrega/parquet/<UF>_<ref>/cativo_<tabela>.parquet` | Saídas dos cativos, mesmas tabelas e colunas |
| `1-Entrega/parquet/<UF>_<ref>/livres_por_fatura.parquet`, `cativos_por_fatura.parquet` | Base cliente a cliente (fonte única, 14/12/2026): uma linha por fatura × dimensões do Mercado Receita × tipo de linha, mesmo layout nos dois processos (`3-Py/lib/base_por_fatura.py`); as demais saídas são a soma dela (procedimento, Passo 11) |
| `3-Py/2-Checks/quadro_mes.py` | Quadro do mês: do Informe de Gestão à receita explicada pela tarifa, livres, cativos e total (`2-Checks/quadro_mes/quadro_<UF>_<ref>.csv`) |
| `3-Py/2-Checks/pxq_por_fatura_xlsx.py` | P × Q dos livres fatura a fatura em Excel, a partir da base cliente a cliente (`2-Checks/pxq_por_fatura/pxq_livres_por_fatura_<UF>_<ref>.xlsx`) |
| `3-Py/lib/informe_gestao.py` | Localiza o Informe de Gestão do mês (nomes diferentes no CE e no RJ), lê as tabelas pelo título e confere energia e receita |
| `3-Py/lib/inferencias.py` | Catálogo das inferências (tipo, significado, como é identificada); alimenta a aba `Leia-me` das listas de exceções e confere as inferências de cada execução |
| `3-Py/lib/de_para_samp.py` | Descrição dos códigos SAMP (`src/de-para_samp/de_para_samp.xlsx`) para as listas de exceções |
| `3-Py/1-Entrega/05_consolida_pxq.py` | Consolidação do mês: `pxq_<UF>_<ref>.xlsx`, `PxQ_regulacao_<UF>_<ref>.xlsx` e `receita_faturada_<UF>_<ref>.xlsx`; bloqueia o mês incompleto ou com conferência falhando |
| `common/tbl/modelo/De-Para_Modelo_PyC_sugerido.xlsx` | Modelo do layout Receita Faturada (cópia do de SP, com a linha GERAÇÃO / E); o original ao lado |
| `3-Py/2-Checks/extrai_docs_excecao.py` | Documentos de um motivo da lista de exceções dos cativos com todas as colunas da base, a descrição dos códigos e o resultado do P × Q (`2-Checks/gd/docs_<motivo>_<UF>_<ref>.xlsx`) |
| `tbl/de_para_pxq_mr.csv` | De-para item do P × Q -> colunas do Mercado Receita (copiado de SP) |
| `tbl/servicos_cobraveis.csv` | Serviços cobráveis das REH (Tabela 5) de 2025 e 2026 de CE e RJ, por item, ligação e vigência; o item XVI (custo administrativo de inspeção) identifica as faturas de CNR / TOI |
| `3-Py/readme/tabelas_readme.ipynb` | Gera as tabelas da seção 5 do README (`2-Checks/tabelas_readme/tabelas_readme_<UF>.md` e `.xlsx`) |
| `2-Checks/lista_excecoes/excecoes_<livres|cativo>_<UF>_<ref>.xlsx` | Documentos que geram não explicado e inferências a confirmar, para o faturamento |
| `src/LV/*.xlsx` | Base SAMP LV de livres e geradoras, em qualquer formato de entrega: um arquivo por mês (`<MM>.<AAAA>_SAMP_<UF> LV.XLSX`) ou vários meses num arquivo, uma aba por mês (`<UF> LV jan26 a set26.xlsx`, abas `<mmm><aa>`) |
| `3-Py/1-Entrega/01_prepara_base_livres.py` | Padroniza as entregas da base SAMP LV numa base por distribuidora e mês (`src/LV/padronizado/LV_<UF>_<ref>.parquet`), lida pelo notebook: nomes das colunas (prefixo e nomes técnicos do SAP), colunas fora do layout descartadas, aba cujo mês não bate com as datas dos documentos bloqueada; resumo em `src/LV/padronizado/preparacao_resumo.csv` |
| `3-Py/2-Checks/resumo_livres_meses.py` | Quadro (a) a (i) dos livres mês a mês (`2-Checks/proporcional/resumo_livres.csv`) |
| `2-Checks/proporcional/` | Teste das regras da tarifa proporcional dos livres (03/12/2026): `comparacao_2a_passada.csv` (calendário, mês civil anterior, régua por subgrupo e ciclo pela data do documento) e o resumo anual pela regra antiga |
| `src/SD/SD <UF> *.xlsx` | `[RJ]` SD da Elektro, uma aba por mês (`<mmm><aa>`); o arquivo é procurado pela distribuidora no nome. `[CE]` não há |
| `src/TE_PERMISSIONARIAS/<AAAAMM>_TE_<UF>_permissionarias*.xlsx` | `[RJ]` TE da energia comprada pelas permissionárias, do mês |
| `src/cadastro/SAMP_Arquivos_Cadastro_Permissionarias_e_Geradoras_<UF>_<AAMM>.csv` | `[RJ]` Cadastro de permissionárias, distribuidoras e geradoras por conta contrato; só identifica os clientes (opcional) |
| `src/CAT/entrada/*.csv`, `src/CAT/entrada/*.zip` | Base SAMP de documentos dos cativos do mês, csv ou zip com um csv; localizada pela distribuidora e pelo mês no nome, em qualquer padrão (`<UF>_FAT_Cativo_<AAAA>.<MM>.csv`, `<UF>_<AAAAMM>_SAMP_M_DT_*.zip`), ou o zip mais recente da TI (`bt_br<uf>_zisu_t_samp_m_dt_*.zip`); decimal com vírgula ou ponto, detectado |
| `src/CAT/parquet/<UF>_cativo_<ref>_documento.parquet` | Cativos dos subconjuntos 1 a 6, documento a documento, todas as colunas (seção 4.1) |
| `src/CAT/parquet/<UF>_cativo_<ref>_demais_bt_agrupado.parquet` | Demais cativos BT (subconjunto 7), somados por tipo de arquivo, classe, modalidade, subgrupo e data (seção 4.1) |
| `src/CAT/parquet/<UF>_cativo_<ref>_cnr.parquet` | CNR (consumo não registrado, TOI; subconjunto 8), documento a documento, identificado pelo custo administrativo de inspeção (`tbl/servicos_cobraveis.csv`) |
| `src/CAT/outros/<UF>_cativo_<ref>_preparacao_resumo.csv` | Contagem de documentos e `total_fat` por subconjunto da última preparação |
| `3-Py/1-Entrega/03_prepara_base_cativo.py` | Separa a base dos cativos do mês nos 3 parquets acima |
| `3-Py/1-Entrega/04_pxq_cativo.py` | P × Q dos cativos; saídas em parquet no layout dos livres (`1-Entrega/parquet/<UF>_<ref>/`) e exceções em Excel |
| `3-Py/2-Checks/pxq_cativo_documento.py` | P × Q dos cativos documento a documento e simulação da extração agrupada (referência de desenvolvimento, não entregável) |
| `3-Py/2-Checks/classifica_gd.py` | Classificação suspeita da GD (GD I, II e III) pela receita, para a área de faturamento |
| `3-Py/2-Checks/gera_perguntas_cativo.py` | Gera `2-Checks/lista_excecoes/perguntas_cativo_<UF>_<ref>.xlsx`: os documentos de cada pergunta sobre o não explicado dos cativos, uma aba por pergunta |
| `2-Checks/Informe_Gestao/*.xlsb` | Informe de Gestão do mês (`[RJ]` `Informe_de_Gestão_<AAAAMM>_(Enel Distribuição RJ).xlsb`; `[CE]` `Informe de Gestão <AAAA> (Enel Distribuição CE)_<AAAAMM>.xlsb`) |

**Rotina mensal:**

1. Gravar a base SAMP LV do mês em `src/LV`, o Informe de Gestão em `2-Checks/Informe_Gestao` e, no RJ, a aba do
   mês no SD (`src/SD`), o arquivo da TE das permissionárias (`src/TE_PERMISSIONARIAS`) e, quando vier, o
   cadastro de clientes (`src/cadastro`), com o nome padrão.
2. Rodar `3-Py/1-Entrega/01_prepara_base_livres.py` (padroniza a base SAMP LV do mês) e, no notebook, ajustar
   `DISTRIBUIDORA` e `REFERENCIA` (Passo 0).
3. Rodar o notebook inteiro e verificar que o Passo 10 termina com "TODAS AS CONFERENCIAS OK" e o total do
   Informe de Gestão fecha (energia e receita).
4. Cativos: rodar `3-Py/1-Entrega/03_prepara_base_cativo.py` e `04_pxq_cativo.py` (`PXQ_UF`, `PXQ_REF`) e verificar
   "TODAS AS CONFERENCIAS OK".
5. Rodar `3-Py/1-Entrega/05_consolida_pxq.py <UF> <AAAA-MM>` (Excel do mês; bloqueia se faltar algum processo ou se a
   base cliente a cliente não somar as saídas por grupo).
6. Enviar as listas de exceções do mês ao faturamento.
7. A cada nova vigência tarifária: incluir o PCAT em `src/PCAT`, a vigência em `common/3-Py/extrai_pcat.py`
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

O notebook `02_Abertura_PxQ_livres.ipynb` segue os passos de SP, com três passos novos (4b, 4c e 7b):

| Passo | O que faz |
|---|---|
| 0 | Parâmetros: distribuidora, mês, tolerâncias da conferência de desconto |
| 1 | Lê a base SAMP LV padronizada (`01_prepara_base_livres.py`), traz do arquivo da TE das permissionárias só a energia dos seus documentos, lê o SD (opcional) e confere a energia com o Informe de Gestão |
| 2 | Desdobra cada documento em linhas por grandeza; separa tarifável (energia e demanda) de não tarifável (ultrapassagem, energia reativa do SD, bandeira, ICMS, PIS, COFINS); receita da base = soma das colunas, sem o `TOTAL_FAT` |
| 3 | Monta a chave tarifária a partir da categoria tarifária e da coluna; classe pela subclasse |
| 4 | Tarifa do mês de consumo (mês civil anterior ao mês contábil), da tabela comum de tarifas |
| 4b | Acessantes com tarifa própria: geradoras A2 pela tarifa aplicada; distribuidoras pelo cadastro de clientes (`[RJ]`) ou, sem ele, pela tarifa |
| 4c | Classificação dos livres: APE e fonte incentivada, pela Base de Subsídios (`src/subsidios`, arquivo da referência) e pela tarifa |
| 5 a 7 | Quantidade, parcelas que incidem (no livre, só TUSD; na TE das permissionárias, só TE) e bloco 1 |
| 7b | Associação direta da tarifa e inferências: grava a lista de exceções |
| 7c | Créditos da Base de Subsídios (isenção APE e fonte incentivada) na receita das linhas; ICMS DEVEC e `Outros` como não tarifáveis: os livres fecham no total faturado |
| 8 | Agrupa as linhas, com as chaves de grupo de SP |
| 9 | Bloco 2, documento a documento: isenção APE (encargos), desconto de fonte incentivada (Fio A e Fio B) e não explicado; os grupos somam os documentos |
| 10 | Conferências, subsídio (desconto calculado × `SUBSCARFI` + `SUBSGERFI`) e Informe de Gestão (totais de energia e receita) |
| 11 | Base cliente a cliente (`livres_por_fatura.parquet`): fatura × dimensões do Mercado Receita × tipo de linha; soma o total faturado |
| 15 e 16 | Gravam as saídas em parquet, com as colunas de SP, e a tabela de controle |

### 4.1 Cativos (em desenvolvimento)

Os cativos (base SAMP de documentos) têm scripts próprios, separados do notebook dos livres (decisão de
29/11/2026). A base é dividida em subconjuntos, cada um tratado com uma meta própria; cada documento cai no
primeiro em que se encaixa (`3-Py/1-Entrega/03_prepara_base_cativo.py`; o CNR é avaliado antes dos demais;
subconjuntos 1 a 6 e 8 documento a documento, 7 agrupado):

| # | Subconjunto | Critério |
|---|---|---|
| 1 | GD (BT e AT) | `tipo_arquivo` 03, 04, 08 a 13 |
| 2 | Refaturamento (não GD) | `tipo_arquivo` 02 |
| 3 | Cativos AT (sem GD) | `subgrupo_tarifa` do grupo A |
| 4 | Baixa renda | `subgrupo_tarifa` 2 a 19, 41, 45 a 48, 51, 57, 60, 62 a 70 |
| 5 | Consumo próprio | `classe_consumo` 8 |
| 6 | Sem grandeza tarifável | sem energia, demanda nem receita tarifável |
| 7 | Demais cativos BT | o restante |
| 8 | CNR (consumo não registrado, TOI) | resíduo do `total_fat` igual ao custo administrativo de inspeção (avaliado primeiro) |

O P × Q documento a documento (`3-Py/2-Checks/pxq_cativo_documento.py`) é a referência para validar o desenho
da extração agrupada que a TI vai construir; não é etapa do procedimento mensal.

- Extração (29/11/2026): só os demais BT agrupados, por tipo de arquivo, classe, modalidade, subgrupo e data do
  documento; o resto documento a documento (cerca de 840 mil linhas por mês no RJ). Simulado em out/2026, o
  resultado é igual ao documento a documento.
- Não tarifáveis: UD/ER = ultrapassagem de demanda (a base não traz energia reativa), bandeira e tributos. A
  receita da base é a soma das colunas; o `total_fat` não entra (02/12/2026, livres e cativos).
- Chave pela tarifa (02/12/2026): demanda cadastrada como consumo e cobrada pela TUSDg do subgrupo é valorizada
  pela chave de geração (inferência a confirmar; out/2026: CE 551 e RJ 266 documentos).
- CNR / TOI (10/12/2026): a fatura complementar de consumo não registrado (REN 1.000, art. 595) é identificada
  pelo custo administrativo de inspeção (art. 597; item XVI da Tabela 5 das REH, em `tbl/servicos_cobraveis.csv`),
  que sobra no `total_fat` depois das receitas, da bandeira e dos tributos. Fica fora da valorização pela tarifa
  do mês, do desconto da Tarifa Social e do não explicado (a energia recuperada é de vários meses): a receita vai para
  a linha `CNR` e a energia faturada entra na coluna CONSUMO dessa linha e na conferência do Informe de Gestão.
  Por mês: `[CE]` 3.357, 2.657 e 2.708 documentos (5,6, 7,2 e 6,6 MR$; 7.118, 8.071 e 7.291 MWh) em ago, set e
  out/2026; `[RJ]` 2.764, 5.507 e 3.301 (7,0, 7,3 e 7,5 MR$; 5.363, 7.760 e 7.556 MWh). Detalhe no procedimento,
  Parte II.
- Tarifa proporcional (03/12/2026): no faturamento, as vigências são ponderadas pelos dias do ciclo de leitura.
  Grupo A: mês civil anterior ao mês contábil (como nos livres). BT: 30 dias até a data do documento
  (`DIAS_CICLO_BT`). Conferido pela tarifa implícita no CE, ago e set/2026 (recálculo de 26/08, TE do B1 cerca de
  −19%): A4 Verde fora ponta com o mesmo peso de agosto em todo documento de setembro; B1 com o peso crescendo com a
  data do documento, como o ciclo prevê. Refaturamento sem mudança (vigência identificada pela tarifa).

Números da execução de 10 e 11/12/2026 (CNR identificado, energia do CNR na linha `CNR`; não explicado ainda por
grupo). Com o cálculo documento a documento (14/12/2026), `[RJ]` out/2026: não explicado dos cativos −1,38 MR$ e
receita sem item tarifário 0,32 MR$ (6.553 documentos, 98% GD, a investigar); antes −1,06 MR$ líquido dos dois.

- `[RJ]` ago e set/2026: não explicado dos cativos −1,03 e −0,95 MR$ (em módulo 1,90 e 1,71 por grupo); sem reajuste no
  período. `[CE]` ago e set/2026: −0,48 e +0,97 MR$ (em módulo 2,02 e 2,82).
- `[RJ]` out/2026: receita tarifável 531,83 MR$; bloco 1 565,50; Tarifa Social −32,62; não explicado −1,06 MR$
  (em módulo 2,10 por grupo); CNR 7,49. Informe de Gestão: energia +0,00%, receita +0,27%.
- `[CE]` out/2026: receita tarifável 470,24 MR$; bloco 1 536,99; Tarifa Social −60,15; irrigação e aquicultura
  −6,62; não explicado +0,01 MR$ (em módulo 2,24 por grupo); CNR 6,64. O não explicado era +8,20 MR$ enquanto as contas de
  GD com energia zero na base e receita de energia iam para o não explicado (88.996 documentos, motivo "GD0: receita
  acima da energia"): a base traz a energia líquida da compensação, sem a energia compensada sobre a qual incide o
  Fio B. Com a energia compensada da GD II inferida pela receita (04/12/2026), confirmada pela amostra de 12 faturas
  do faturamento (`2-Checks/gd/amostra_faturas_gd0_CE_2026-10_v2.xlsx`), sobraram 474 documentos e 0,18 MR$ nesse
  motivo. Informe de Gestão: energia +0,00%, receita +0,87% (Comercial +5,69 MR$, a investigar).

Decisões e pendências em [`sessions.md`](sessions.md).

## 5. Resultados obtidos

### 5.1 Do valor pela tarifa ao valor faturado

Livres, geradoras, SD, TE das permissionárias e cativos juntos, uma tabela por distribuidora e uma coluna por mês.
Gerado por `3-Py/1-Entrega/05_consolida_pxq.py` (aba `Resumo` do `pxq_<UF>_<ref>.xlsx`, que também abre livres e
cativos). (d') é o desconto de irrigação e aquicultura no horário reservado (cativos). Nos cativos, (i) soma o
módulo do não explicado por grupo do P × Q, não por documento: é um piso do não explicado bruto. Desde 14/12/2026 o
não explicado é calculado documento a documento e (i) passa a somar o módulo por documento; os números abaixo são
anteriores.

`[CE]` Valores absolutos (MR$) e em relação à receita faturada (% de (a)):

| Item | ago/26 (MR$) | set/26 (MR$) | out/26 (MR$) | ago/26 (% de (a)) | set/26 (% de (a)) | out/26 (% de (a)) |
|---|---|---|---|---|---|---|
| (a) Receita faturada (base tarifável) | 559,83 | 560,44 | 540,07 | 100,00 | 100,00 | 100,00 |
| (b) Bloco 1 (tarifa cheia) | 648,75 | 642,66 | 621,30 | 115,88 | 114,67 | 115,04 |
| (c) Diferença a explicar, (b) − (a) | 88,92 | 82,22 | 81,23 | 15,88 | 14,67 | 15,04 |
| (d) Tarifa Social (faixa gratuita) | −65,38 | −62,04 | −60,20 | −11,68 | −11,07 | −11,15 |
| (d') Irrigação e aquicultura | −6,60 | −6,97 | −6,62 | −1,18 | −1,24 | −1,23 |
| (e) Isenção APE | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 |
| (f) Fonte incentivada | −22,97 | −22,48 | −22,64 | −4,10 | −4,01 | −4,19 |
| (g) Não explicado, líquido | 6,03 | 9,27 | 8,24 | 1,08 | 1,65 | 1,52 |
| (h) Resíduo sem item tarifário | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 |
| (i) Não explicado, bruto | 9,20 | 11,02 | 10,10 | 1,64 | 1,97 | 1,87 |
| Não tarifáveis (ICMS, PIS, COFINS, bandeira, ultrapassagem, energia reativa) | 216,95 | 210,46 | 196,64 | | | |
| Receita da base (soma das colunas) | 776,78 | 770,91 | 736,72 | | | |

`[RJ]` Valores absolutos (MR$) e em relação à receita faturada (% de (a)):

| Item | ago/26 (MR$) | set/26 (MR$) | out/26 (MR$) | ago/26 (% de (a)) | set/26 (% de (a)) | out/26 (% de (a)) |
|---|---|---|---|---|---|---|
| (a) Receita faturada (base tarifável) | 612,05 | 595,56 | 643,83 | 100,00 | 100,00 | 100,00 |
| (b) Bloco 1 (tarifa cheia) | 677,54 | 662,52 | 709,22 | 110,70 | 111,24 | 110,16 |
| (c) Diferença a explicar, (b) − (a) | 65,50 | 66,96 | 65,39 | 10,70 | 11,24 | 10,16 |
| (d) Tarifa Social (faixa gratuita) | −32,84 | −32,78 | −32,80 | −5,37 | −5,50 | −5,09 |
| (d') Irrigação e aquicultura | −0,00 | −0,00 | −0,00 | −0,00 | −0,00 | −0,00 |
| (e) Isenção APE | −0,35 | −0,37 | −0,33 | −0,06 | −0,06 | −0,05 |
| (f) Fonte incentivada | −33,69 | −33,15 | −32,11 | −5,51 | −5,57 | −4,99 |
| (g) Não explicado, líquido | 1,40 | −0,67 | −0,15 | 0,23 | −0,11 | −0,02 |
| (h) Resíduo sem item tarifário | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 |
| (i) Não explicado, bruto | 5,32 | 6,65 | 7,71 | 0,87 | 1,12 | 1,20 |
| Não tarifáveis (ICMS, PIS, COFINS, bandeira, ultrapassagem, energia reativa) | 244,79 | 233,50 | 240,58 | | | |
| Receita da base (soma das colunas) | 856,84 | 829,06 | 884,41 | | | |

`[CE]` ago e set/2026 com a tarifa proporcional pelo ciclo de leitura (decisão de 03/12/2026). Pela regra antiga
(vigência da data do documento), o não explicado líquida dos cativos era 9,81 MR$ em agosto e 23,85 MR$ em setembro:
o recálculo de 26/08 reduziu a TE do B1 em cerca de 19%, e a regra antiga aplicava a tarifa nova a todo documento
datado depois de 26/08. O que resta é quase todo GD0 com receita acima da energia (P27): +7,25 MR$ em agosto e
+8,53 MR$ em setembro.

Livres, jan a out/2026 (`2-Checks/proporcional/resumo_livres.csv`, gerado por `3-Py/2-Checks/resumo_livres_meses.py`):
não explicado bruto abaixo de 0,6 MR$ em todos os meses das duas distribuidoras, inclusive nos meses de reajuste
(`[RJ]` mar e abr; `[CE]` abr, mai, ago e set). `[CE]` mar/2026 fora: a aba `mar26` da base é cópia de fev (P29).

APE: só no RJ (usina de Angra, −0,33 MR$). No CE nenhuma conta tem a tarifa APE na energia fora ponta.

`[RJ]` Em relação à primeira rodada (27/11), o não explicado dos livres caiu de 1,5 para 0,0 MR$, com as respostas
do faturamento: a receita sem quantidade das distribuidoras (+1,78 MR$) é a TE das permissionárias, agora
valorizada pela TE de suprimento do PCAT, e as contas APE recebem o regime APE. Não há resíduo não ajustável: o
refaturamento é separado em estorno e conta nova (Passo 2), e cada parte recebe o próprio desconto.

### 5.2 Validações

Outubro de 2026:

| Validação | CE | RJ |
|---|---|---|
| Bloco 2 + receita sem item tarifário = receita (por documento desde 14/12/2026) | Diferença zero | Diferença zero |
| TA = BE + CVA + FIN | Diferença zero | Diferença zero |
| Tarifável + não tarifável = receita da base (soma das colunas) | Diferença zero | Diferença zero |
| Desconto de fonte incentivada calculado × informado na base (`SUBSCARFI` + `SUBSGERFI`), MR$ | 22,64 × 16,81 (livres 19,75 × 16,81; geração 2,90 × 0,00) | 32,11 × 31,47 (livres 31,52 × 31,47; geração 0,59 × 0,00) |

Informe de Gestão. A meta é fechar o total de energia e o de receita; a abertura por classe não é meta, porque a
origem da base do Informe não é conhecida e a energia e a receita podem ser fechadas em separado. P × Q − Informe:

| Grandeza | CE | RJ |
|---|---|---|
| Energia (MWh) | 386.829 × 385.752: +1.077 (+0,28%) | 361.719 × 361.861: −142 (−0,04%) |
| Receita com tributos (MR$) | 91,28 × 86,74: +4,54 (+5,24%) | 135,53 × 143,09: −7,56 (−5,28%) |

Cativos: a receita da base é a soma das colunas (receita + tributos + UD/ER + bandeira). Livres: desde 14/12/2026 é o
total faturado, que o Informe acompanha; os créditos da Base de Subsídios, o ICMS DEVEC e `Outros` entram no P × Q
(Passo 7c). Os números desta seção são anteriores a essa mudança. Cativos (soma das colunas, sem Consumo Próprio):
`[CE]` 643,79 × 638,22: +5,57 MR$; `[RJ]` 723,53 × 721,61: +1,92 MR$. `[RJ]` No quadro enviado aos gestores em
02/12/2026, a diferença dos livres foi −7,35 MR$: os 3 documentos da TE das permissionárias entravam pelo total
faturado (2,41 MR$); pela soma das colunas, entram com 2,20 MR$.

`[CE]` A diferença de energia é o Uso da Distribuição (1.077 MWh), que o Informe do CE não traz nos livres.
`[RJ]` A receita da base exclui o ICMS DEVEC, como o Informe; o Informe não tem o SD, e a energia da TE das
permissionárias (5.183 MWh) fica fora (é a mesma já faturada na TUSD das contas filhas).

Ago e set/2026, P × Q − Informe: livres, receita `[CE]` +2,47 MR$ (+2,79%) e +3,20 MR$ (+3,54%), `[RJ]` −9,13 MR$
(−5,98%) e −9,56 MR$ (−6,64%); energia `[CE]` +0,25% e +0,27% (Uso da Distribuição), `[RJ]` 0,00%. Cativos: receita
`[CE]` +0,40% e +0,64%, `[RJ]` +0,24% e +0,25%; energia +0,01% nos quatro casos. As demais conferências fecham com
diferença zero nos meses processados.

### 5.3 Comparação com o Mercado Receita do reajuste

Ainda não realizada.

### 5.4 Tarifa homologada × tarifa realizada

Ainda não realizada.

## 6. Pendências

Ver [`sessions.md`](sessions.md).

## 7. Pontos a revisar em breve

Comuns a SP, CE e RJ: [README comum](../../common/README.md), seção 7 (mercado livre na baixa tensão, encargo de
sobrecontratação e ECR), com o que revisar em CE e RJ marcado `[CE]` `[RJ]`.
