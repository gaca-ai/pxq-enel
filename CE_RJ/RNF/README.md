# RNF — Abertura da Renda Não Faturada por item tarifário (Enel CE e Enel RJ)

Ponto de entrada da RNF de Ceará e Rio de Janeiro. As duas distribuidoras usam o mesmo sistema comercial e
recebem o mesmo tratamento; diferenças entre elas, quando houver, são indicadas no texto. O detalhamento
técnico está no [procedimento](1-Entrega/procedimentos/PROCEDIMENTO_RNF.md). Decisões e pendências com as
áreas ficam em [`sessions.md`](sessions.md). O contexto, o objetivo e o embasamento regulatório são os da
RNF de SP ([README de SP](../../SP/RNF/README.md), seções 0 a 3) e não são repetidos aqui.
A seção 3 descreve como a área comercial de CE e RJ calcula a RNF que chega ao fechamento.

Valores monetários em milhões de reais (MR$), energia em MWh e demanda em MW.

---

## 3. Como a área comercial calcula a RNF

Premissas dos relatórios que a área comercial entrega ao fechamento. Elas explicam por que o processo
aceita o valor do relatório como dado e não tenta recalculá-lo: só a abertura por item tarifário é nossa.

**Premissas comuns a todas as fontes**

- **Tarifa média.** O valor é sempre energia × uma tarifa média (R$/kWh). A tarifa média é a receita total
  dividida pela energia: mistura energia, demanda, descontos e demais itens da fatura. Não há como
  reproduzi-la item a item.
- **Sem demanda e sem posto.** Nenhum relatório traz a demanda em quantidade (kW), a energia separada entre
  ponta e fora ponta nem o valor separado entre TE e TUSD.
- **Tributos.** Os valores contêm PIS/COFINS e não contêm ICMS. A alíquota muda a cada mês.

**Sistema comercial (cativos, AT e BT)**

- Uma linha por cliente. Energia não faturada = consumo lido × dias estimados / dias faturados × fator de
  compra (compra diária do período estimado / compra diária do período faturado).
- Valor = energia × preço médio do cliente. A bandeira vem em campo próprio.
- Demanda (só AT): apenas em R$, pela demanda faturada do último ciclo × dias estimados / dias faturados.
- O campo `CLASSE` não corresponde à classe de consumo; a classe real sai da subclasse.
- A gratuidade da Tarifa Social aparece como energia com preço médio zero.
- Quadros por classe na versão CONSFAT (consumo faturado) nos grupos A e B.
- O arquivo é gerado antes do fim do ciclo de leitura: os lotes ainda não lidos são estimados pela energia de
  mercado do lote × a tarifa média do mesmo lote no mês anterior, sem detalhe por cliente (out/26: `[RJ]` lotes
  17 a 20; `[CE]` lotes 17 a 20, 38 e 51).
- Quando o arquivo já traz clientes dos lotes estimados, o relatório os retira do arquivo e soma a estimativa no
  lugar (bloco "Do arquivo ... Expurgados os lotes estimados" da aba `CLIENTES COMUNS`). `[CE]` ago/26 e set/26:
  lotes 15 a 20, 37, 38 e 51.
- Alguns clientes são movidos entre grupo A e grupo B no relatório (abas `Converter para GA` e
  `Converter para GB`).
- O total que vai para o fechamento (aba `Check` do relatório) deixa o Consumo Próprio de fora, embora a classe
  apareça nos quadros por classe; `[CE]` em dez/25, também a Revenda. A bandeira do fechamento é a da aba `Check`.
- PIS/COFINS por dentro: valor sem tributos = valor com tributos × (1 − alíquota do mês).

**TOI e Pendentes (manuais)**

- Energia por grupo (A ou B) e por classe (8 classes), sem subgrupo, modalidade nem subclasse.
- Tarifa média por grupo e classe tirada da RNF de cativos do SAP do mesmo mês: no grupo A, a demanda está
  embutida na tarifa da energia.
- No TOI, os casos em backlog entram por um ticket médio de energia. Nos Pendentes, a bandeira vem num total
  único, distribuído pelas classes na proporção da energia.
- PIS/COFINS por fora: tarifa aplicada = tarifa sem tributos × (1 + alíquota do mês).
- O total "RNF (R$)" pode deixar o Consumo Próprio de fora (`[RJ]` TOI e Pendentes de out/26), embora a classe
  apareça no quadro.

**Clientes livres**

- Energia medida do mês inteiro: o livre é faturado no mês seguinte, então todo o mês é não faturado.
- A divisão por classe é feita por percentuais fixos históricos, sem vínculo com os clientes do mês (no RJ,
  iguais desde 2024: Industrial 61,2%, Comercial 19,4%, Uso e Distribuição 12,0%, demais 7,4%).
- Tarifa média única = receita de uso (TUSD) do SAMP do mês anterior / energia, aplicada a todos os clientes.
  Inclui demanda, ultrapassagem e o efeito dos descontos de fonte incentivada.
- O título do relatório diz "Sem Tributos", mas o valor contém PIS/COFINS.

**Consequências para o processo**

- O total de cada fonte (energia e valor) fecha sempre com o relatório.
- A demanda e a energia de ponta, embutidas na tarifa média, são separadas pelo bloco 2, na composição do
  faturado do mês (seção 4).
- A abertura por classe é a real, pela subclasse de cada cliente, e por isso difere da do relatório
  comercial, sobretudo nos livres. A diferença por classe é mostrada em conciliação própria. A contabilidade
  não registra a RNF por classe; o total não muda.
- Inconsistências encontradas nos relatórios são pontos de atenção à área responsável, que define o valor da
  RNF; o processo não as corrige.

## 4. Implementação

Script `3-Py/1-Entrega/rnf_ce_rj.py` (`python rnf_ce_rj.py <UF> <AAAA-MM>`), depois de
`3-Py/1-Entrega/prepara_base_rnf_sistema.py` (arquivos AT e BT do sistema em parquet) e do P × Q do faturamento
do mesmo mês (`CE_RJ/FAT`). Sem o P × Q do faturamento dos cativos e dos livres do mês, o processo para.

**Replicação do relatório comercial.** Cada fonte vira linhas RNF por classe, subgrupo e modalidade, com energia,
valor bruto, PIS/COFINS, valor líquido e bandeira, pelos mesmos critérios do relatório (seção 3):

| Fonte | Tipo de faturamento | De onde vem |
|---|---|---|
| Sistema grupo B | RNF | Arquivo BT, classe pela subclasse. Versão (lida ou CONSFAT): com o bloco de expurgados no relatório, a mais próxima do arquivo usado pelo relatório; sem ele, a que reproduz o total do relatório |
| Lotes estimados | RNF_LOTES_ESTIMADOS | Estimativa do relatório (aba `CLIENTES COMUNS`) menos o que o arquivo já traz desses lotes (arquivo − total expurgado do relatório), na mistura do grupo B do arquivo |
| Sistema grupo A | RNF | Arquivo AT, na versão que reproduz o total do relatório: energia e demanda (R$) |
| Ajuste ao relatório | RNF_AJUSTE_RELATORIO | Relatório − arquivo (clientes movidos entre grupos, arredondamento), na mistura do próprio grupo |
| TOI e Pendentes | RNF_TOI, RNF_PENDENTES | Grupo × classe; fator de PIS/COFINS do próprio arquivo, igual em todas as classes (tolerância parametrizável) |
| Livres | RNF | Linha do mês do arquivo Livres, por classe |

O total de cada fonte fecha com o relatório; o processo para se não fechar. O escopo do sistema segue o total
da aba `Check`: as classes que ficam fora (Consumo Próprio, Revenda) são identificadas pela combinação que
reproduz o total, e as mesmas classes saem do arquivo. A bandeira do sistema é a da aba `Check`, distribuída
como no arquivo. O escopo dos manuais é o total "RNF (R$)" dos arquivos TOI e Pendentes. Nos Livres, a linha do mês é a que
soma o total do arquivo Livres (célula D5): `[RJ]` mês de faturamento = mês da RNF; `[CE]` mês de referência = mês da RNF.

**Abertura por item tarifário.** O valor líquido de cada linha é aberto pela composição do bloco 2 do P × Q do
faturamento do mesmo mês: mesmo processo (cativo ou livre), subgrupo, modalidade, classe e unidade (energia ou
demanda). Sem correspondência, o critério é relaxado (subgrupo e modalidade; subgrupo; grupo e classe; grupo) e o
nível usado fica registrado em cada linha. A energia da linha é distribuída na mesma composição; a demanda em MW é
estimada pela proporção do valor. Nos cativos, só o faturamento regular (sem GD e sem refaturamento) entra na
composição; nos livres, sem geração e suprimento.

**Saídas.**

| Arquivo | Conteúdo |
|---|---|
| `1-Entrega/rnf/rnf_<UF>_<ref>.xlsx` | Resumo por fonte (MWh e MR$), linhas RNF, conciliação por classe, famílias, componentes (TA e BE), `Layout_base` (provisão no layout, em R$) e conferências |
| `1-Entrega/receita_nao_faturada/receita_nao_faturada_<UF>_<ref>.xlsx` | Layout Receita Faturada (modelo comum, R$ mil), com Total tarifável, Total geral e linha TOTAL: abas `Provisao`, `Estorno`, `Saldo`, `Saldo_YTD` e `Conferencia` |

As abas seguem as regras da RNF de SP, em módulo comum (`common/3-Py/rnf_saldo.py`):

| Aba | Conteúdo |
|---|---|
| `Provisao` | Provisão do mês |
| `Estorno` | Provisão do mês anterior com sinal trocado (aba `Layout_base` do relatório detalhado daquele mês) |
| `Saldo` | Provisão + estorno: efeito da RNF na receita do mês |
| `Saldo_YTD` | Provisão do mês − provisão de dezembro do ano anterior |

`Estorno` e `Saldo` só saem quando o mês anterior foi processado; `Saldo_YTD`, quando dezembro do ano anterior
foi processado. A aba `Conferencia` informa o total de cada aba e o motivo de uma aba ausente.

**Rotina mensal.**

| Passo | Comando | Observação |
|---|---|---|
| 1. Bases do sistema em parquet | `python 3-Py/1-Entrega/roda_prepara_base_lote.py --uf All --de AAAA-MM --ate AAAA-MM` | Arquivos `CLIENTES_ALTA_*` e `CLIENTES_BAIXAT_*` em `src/<UF>/<AAAAMM>`; opções `--nivel` e `--forceall` |
| 2. P × Q do faturamento do mês | `CE_RJ/FAT` | Pré-requisito da abertura |
| 3. RNF | `python 3-Py/1-Entrega/roda_rnf_ce_rj_lote.py --uf All --de AAAA-MM --ate AAAA-MM` | Intervalo fechado, em ordem cronológica (o estorno lê o mês anterior); pula o mês com as duas saídas já gravadas, salvo `--forceall` |

Nos dois lotes, o erro em um mês não interrompe os demais. O relatório do lote fica em
`2-Checks/lote/relatorio_lote_<rnf|prepara>_<data_hora>.csv` (OK, OK COM ALERTA, ERRO, PULADO, NAO EXECUTADO) e o
log de cada mês em `2-Checks/lote/log_<data_hora>_<UF>_<ref>.txt`. Na tela, cada mês mostra o avanço (%, tempo
decorrido e estimativa do restante). O log da RNF é dividido em blocos:

| Bloco | Conteúdo |
|---|---|
| Leitura do relatório e do sistema | Alíquotas, totais do relatório, versão escolhida, bandeira, lotes estimados e ajuste ao relatório |
| Relatórios manuais | TOI, Pendentes e Livres: arquivo lido e fator de PIS/COFINS |
| Conciliação com o relatório | Relatório × processo por fonte; a diferença deve ser zero |
| Base de composição | Linhas e total do bloco 2 do P × Q do faturamento (cativos e livres) |
| Conferência da abertura | Bloco 2 = líquido; TA = receita; TA = BE + CVA + FIN; energia aberta = energia da RNF |
| Abertura por nível de composição | Líquido (MR$) de cada fonte por nível de correspondência com o faturamento |
| Layout gravado | Linhas, total gravado, valor fora do layout, diferença e abas geradas |
| Resumo por fonte | Energia, bruto, PIS/COFINS, líquido e bandeira por fonte (aba `Resumo`) |

Meses processados: CE e RJ de ago/26 a out/26. De dez/25 a jul/26 falta o P × Q do faturamento dos cativos.

## 5. Resultados obtidos

Agosto a outubro de 2026, CE e RJ. Todas as conferências fecham com diferença zero: o total de cada fonte é o do
relatório comercial, do TOI, do Pendentes e do Livres; o do sistema, o da aba `Check`.

### 5.1 Totais por fonte

| Fonte (MR$, bruto) | CE ago | CE set | CE out | RJ ago | RJ set | RJ out |
|---|---:|---:|---:|---:|---:|---:|
| Sistema grupo B | 230,16 | 221,13 | 243,06 | 186,32 | 208,12 | 199,74 |
| Lotes estimados | 16,20 | 3,28 | 6,13 | 23,87 | 1,46 | 8,33 |
| Ajuste ao relatório | 0,68 | 0,66 | 0,83 | 0,10 | 0,09 | 0,09 |
| Sistema grupo A, energia | 59,96 | 58,61 | 61,65 | 40,23 | 38,13 | 43,07 |
| Sistema grupo A, demanda | 22,34 | 21,56 | 23,05 | 14,21 | 13,79 | 14,96 |
| TOI | 45,98 | 41,26 | 41,63 | 124,83 | 124,29 | 118,77 |
| Pendentes | 24,87 | 28,27 | 28,56 | 153,63 | 168,81 | 183,95 |
| Livres | 85,95 | 68,12 | 86,54 | 149,13 | 141,29 | 82,77 |
| Total bruto | 486,14 | 442,90 | 491,44 | 692,32 | 695,97 | 651,68 |
| PIS/COFINS | 29,85 | 20,96 | 23,87 | 22,20 | 27,90 | 19,09 |
| Líquido | 456,28 | 421,94 | 467,58 | 670,12 | 668,07 | 632,59 |
| Bandeira | 10,01 | 10,24 | 0,00 | 7,27 | 8,35 | 3,48 |
| Energia (MWh) | 1.030.362 | 1.044.468 | 1.100.672 | 932.600 | 933.776 | 968.314 |

A bandeira é a da aba `Check` (sistema) mais a dos Pendentes.

### 5.2 Conciliação com a consolidação

Comparação com a consolidação de out/26 (`<UF>_Consolidacao_Margem_2026.10.xlsx`, aba `Base RNF`), valor bruto
com bandeira. Blocos: Consumo Cativo = Sistema grupo B + Lotes estimados + Ajuste ao relatório + Sistema grupo A,
energia; Demanda = Sistema grupo A, demanda; TOI, Pendentes e Total Livres = fontes de mesmo nome; Bandeira =
bandeira do sistema e do Pendentes.

| MR$ | Consolidação | PxQ RNF | Diferença | Origem |
|---|---:|---:|---:|---|
| CE ago | 495,461 | 496,146 | 0,685 | Bandeira do Pendentes, fora da consolidação do CE |
| CE set | 452,334 | 453,140 | 0,806 | Bandeira do Pendentes (+0,840); TOI (−0,034) |
| CE out | 491,445 | 491,445 | 0,000 | — |
| RJ ago | 699,586 | 699,586 | 0,000 | — |
| RJ set | 704,318 | 704,318 | 0,000 | — |
| RJ out | 655,663 | 655,158 | −0,505 | TOI: 119,271 na consolidação; 118,767 no TOI (total "RNF (R$)", sem Consumo Próprio) |

Sistema, demanda e Livres batem nos seis meses, inclusive o PIS/COFINS. O check da aba `RNF` da consolidação
(RNF contabilizada − DMR contabilizada − variação da RNF bruta da `Base RNF`) confirma que o CE contabilizou o
valor dos relatórios: set +0,122 MR$ e out −0,806 MR$ são a variação das diferenças acima. `[RJ]` out: check
−0,833 MR$, dos quais 0,504 do TOI; o restante (0,329 MR$) é irrelevante. Diferenças aceitas (`sessions.md`, 10/12/2026).

### 5.3 Abertura por família

| Família (líquido, bloco 2, TA, MR$) | CE ago | CE set | CE out | RJ ago | RJ set | RJ out |
|---|---:|---:|---:|---:|---:|---:|
| Fio A | 37,17 | 34,34 | 39,71 | 99,69 | 97,12 | 83,59 |
| Fio B | 157,81 | 151,26 | 171,07 | 207,19 | 207,62 | 203,48 |
| Encargos | 104,14 | 81,88 | 84,18 | 161,27 | 159,53 | 142,09 |
| Perdas | 48,98 | 46,11 | 52,71 | 88,30 | 88,14 | 81,35 |
| Energia | 133,52 | 132,40 | 147,33 | 140,07 | 141,92 | 147,33 |
| RI | 0,00 | 0,00 | 0,00 | 13,00 | 12,92 | 11,62 |
| Outros (descontos) | −25,34 | −24,05 | −27,43 | −39,39 | −39,17 | −36,86 |

### 5.4 Nível da composição e classe real

| Líquido por nível (MR$) | CE ago | CE set | CE out | RJ ago | RJ set | RJ out |
|---|---:|---:|---:|---:|---:|---:|
| Subgrupo, modalidade e classe | 308,25 | 290,14 | 317,72 | 256,03 | 250,79 | 258,21 |
| Subgrupo e modalidade | 0,01 | 0,01 | 0,01 | 0,00 | 0,00 | 0,00 |
| Subgrupo | 0,47 | 0,45 | 0,48 | 0,00 | 0,00 | 0,00 |
| Grupo e classe | 147,56 | 131,34 | 149,37 | 414,09 | 417,28 | 374,38 |

Sistema e lotes saem por subgrupo, modalidade e classe; TOI, Pendentes e Livres, por grupo e classe, por falta
de subgrupo nos arquivos TOI, Pendentes e Livres.

| Classe real − classe do relatório (sistema, MR$) | CE ago | CE set | CE out | RJ ago | RJ set | RJ out |
|---|---:|---:|---:|---:|---:|---:|
| Residencial (com Baixa Renda) | −6,05 | −4,17 | −2,99 | −5,35 | −0,28 | −1,75 |
| Residencial Baixa Renda | 17,43 | 14,43 | 18,31 | 9,75 | 9,40 | 10,43 |
| Comercial | 2,49 | 1,74 | 1,02 | 3,83 | 0,22 | 1,27 |
| Serviço Público | 1,55 | 1,34 | 1,43 | 0,27 | 0,04 | 0,10 |
| Iluminação Pública | 1,29 | 0,33 | 0,42 | 0,04 | 0,00 | 0,00 |

A Baixa Renda, zero no relatório comercial, sai pela subclasse. O total não muda.

## 6. Sugestões de evolução do processo comercial

Diferenças de critério do relatório comercial, mantidas na replicação (o total fecha com o fechamento) e
registradas aqui como melhorias a propor à área.

| # | Tema | Situação atual | Sugestão | Ordem de grandeza (out/26) |
|---|---|---|---|---|
| E1 | Versão do consumo | Versão CONSFAT (consumo faturado) | A versão do consumo lido, que é a energia efetivamente não faturada | Grupo B: RJ 7,49 MR$; CE 1,59 MR$ |
| E2 | Lotes não lidos | Arquivo gerado antes do fim do ciclo; lotes estimados pela energia de mercado × tarifa do mês anterior, sem cliente. `[CE]` Em ago e set/26 o arquivo já trazia clientes desses lotes, expurgados no relatório; o código de lote do arquivo (`ULTIMO LOTE`) não corresponde à numeração de lotes do relatório | Gerar o arquivo depois do fim do ciclo de leitura ou trazer os lotes estimados cliente a cliente; identificar no arquivo os clientes dos lotes estimados | RJ 9.276 MWh / 8,41 MR$; CE 14.143 MWh / 6,96 MR$ |
| E3 | Tarifa média dos livres | SAMP de uso do mês anterior; o de setembro tem 3.223 documentos, contra 4.922 em agosto | Conferir a completude do SAMP antes de calcular a tarifa; aplicar a tarifa por cliente, com a lista cliente a cliente | Tarifa de 0,3928 para 0,2160 R$/kWh; valor −58,5 MR$ contra setembro, com energia +6,5% |
| E4 | Classe dos livres | Percentuais fixos desde 2024 | Classe de cada cliente pela conta contrato | Distribuição por classe, sem efeito no total |
| E5 | Classe do sistema | Campo `CLASSE` do arquivo | Classe pela subclasse | Ver seção 5 |
| E6 | Escopo do fechamento | Consumo Próprio (e `[CE]` Revenda em dez/25) nos quadros por classe, fora do total do fechamento (sistema, aba `Check`; `[RJ]` TOI e Pendentes) | Definir se entram ou não e deixar quadros e total coerentes | Sistema RJ 0,70 MR$, CE 1,01 MR$; TOI RJ 4,23 MR$ |
| E7 | Tributos | Sistema por dentro; TOI e Pendentes por fora; Livres sem convenção informada (o processo usa por fora, parâmetro `PIS_LIVRES`) | Uma convenção única, informada no relatório | Cerca de 0,1% do valor |
| E8 | Clientes movidos entre grupos | Ajuste manual no relatório (abas `Converter para GA/GB`) | Corrigir o grupo no cadastro do arquivo do sistema | RJ 0,02 MR$; CE 0,76 MR$ |
| E9 | Mês da linha dos Livres | `[RJ]` linha pelo mês de faturamento; `[CE]` pelo mês de referência | Um critério único entre as distribuidoras | — |
