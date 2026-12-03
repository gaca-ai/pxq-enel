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
- Versão CONSFAT (consumo faturado) nos grupos A e B.
- O arquivo é gerado antes do fim do ciclo de leitura: os lotes ainda não lidos são estimados pela energia de
  mercado do lote × a tarifa média do mesmo lote no mês anterior, sem detalhe por cliente (out/26: `[RJ]` lotes
  17 a 20; `[CE]` lotes 17 a 20 e 38).
- Alguns clientes são movidos entre grupo A e grupo B no relatório (abas `Converter para GA` e
  `Converter para GB`).
- O total que vai para o fechamento (aba `Check` do relatório) deixa o Consumo Próprio de fora, embora a classe
  apareça nos quadros por classe.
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

## 4. Implementação

Script `3-Py/1-Entrega/rnf_ce_rj.py` (`python rnf_ce_rj.py <UF> <AAAA-MM>`), depois de
`3-Py/1-Entrega/prepara_base_rnf_sistema.py` (arquivos AT e BT do sistema em parquet) e do P × Q do faturamento
do mesmo mês (`CE_RJ/FAT`).

**Replicação do relatório comercial.** Cada fonte vira linhas RNF por classe, subgrupo e modalidade, com energia,
valor bruto, PIS/COFINS, valor líquido e bandeira, pelos mesmos critérios do relatório (seção 3):

| Fonte | Tipo de faturamento | De onde vem |
|---|---|---|
| Sistema grupo B | RNF | Arquivo BT, na versão (lida ou CONSFAT) que reproduz o relatório; classe pela subclasse |
| Lotes estimados | RNF_LOTES_ESTIMADOS | Total do relatório (aba `CLIENTES COMUNS`), na mistura do grupo B do arquivo |
| Sistema grupo A | RNF | Arquivo AT, mesma regra de versão: energia e demanda (R$) |
| Ajuste ao relatório | RNF_AJUSTE_RELATORIO | Relatório − arquivo (clientes movidos entre grupos, arredondamento), na mistura do próprio grupo |
| TOI e Pendentes | RNF_TOI, RNF_PENDENTES | Grupo × classe; fator de PIS/COFINS do próprio arquivo, igual em todas as classes (tolerância parametrizável) |
| Livres | RNF | Linha do mês do informe, por classe |

O total de cada fonte fecha com o relatório; o processo para se não fechar. O escopo do sistema segue o total
da aba `Check` (com ou sem Consumo Próprio); o dos manuais, o total "RNF (R$)" de cada informe. Nos Livres, a
linha do mês é a que soma o total do informe (célula D5): `[RJ]` mês de faturamento = mês da RNF; `[CE]` mês de
referência = mês da RNF.

**Abertura por item tarifário.** O valor líquido de cada linha é aberto pela composição do bloco 2 do P × Q do
faturamento do mesmo mês: mesmo processo (cativo ou livre), subgrupo, modalidade, classe e unidade (energia ou
demanda). Sem correspondência, o critério é relaxado (subgrupo e modalidade; subgrupo; grupo e classe; grupo) e o
nível usado fica registrado em cada linha. A energia da linha é distribuída na mesma composição; a demanda em MW é
estimada pela proporção do valor. Nos cativos, só o faturamento regular (sem GD e sem refaturamento) entra na
composição; nos livres, sem geração e suprimento.

**Saídas.**

| Arquivo | Conteúdo |
|---|---|
| `1-Entrega/rnf/rnf_<UF>_<ref>.xlsx` | Resumo por fonte (MWh e MR$), linhas RNF, conciliação por classe, famílias, componentes (TA e BE) e conferências |
| `1-Entrega/receita_nao_faturada/receita_nao_faturada_<UF>_<ref>.xlsx` | Provisão no layout Receita Faturada (modelo comum, R$ mil), com Total tarifável, Total geral e aba Conferencia |

Estorno, saldo e saldo YTD entram quando houver o mês anterior processado.

## 5. Resultados obtidos

Outubro de 2026, RJ e CE. Todas as conferências fecham com diferença zero; o total do sistema é o da aba `Check`
(RJ 266,19 MR$; CE 334,71 MR$).

| Fonte (MR$, bruto) | RJ | CE |
|---|---:|---:|
| Sistema grupo B | 199,74 | 243,06 |
| Lotes estimados | 8,42 | 6,96 |
| Sistema grupo A, energia | 43,07 | 61,65 |
| Sistema grupo A, demanda | 14,96 | 23,05 |
| Ajuste ao relatório | 0,00 | 0,00 |
| TOI | 118,77 | 41,63 |
| Pendentes | 183,96 | 28,56 |
| Livres | 82,77 | 86,54 |
| Total bruto | 651,68 | 491,45 |
| PIS/COFINS | 19,09 | 23,87 |
| Líquido | 632,59 | 467,58 |
| Bandeira (Pendentes) | 3,48 | 0,00 |
| Energia (MWh) | 968.314 | 1.100.672 |

Abertura do líquido por família (bloco 2, TA, MR$):

| Família | RJ | CE |
|---|---:|---:|
| Fio A | 83,59 | 39,71 |
| Fio B | 203,48 | 171,07 |
| Encargos | 142,09 | 84,18 |
| Perdas | 81,35 | 52,71 |
| Energia | 147,33 | 147,33 |
| RI | 11,62 | 0,00 |
| Outros (descontos) | −36,86 | −27,43 |

Nível da composição: sistema e lotes por subgrupo, modalidade e classe (RJ 258,21 MR$; CE 317,72 MR$ do
líquido); TOI, Pendentes e Livres por grupo e classe, por falta de subgrupo nos informes.

Classe real × classe do relatório (sistema, MR$): Residencial com Baixa Renda RJ −1,75, CE −2,99 (a Baixa Renda,
zero no relatório, é 10,43 no RJ e 18,31 no CE); Comercial RJ +1,27, CE +1,02; Serviço Público CE +1,43. O total
não muda.

## 6. Sugestões de evolução do processo comercial

Diferenças de critério do relatório comercial, mantidas na replicação (o total fecha com o fechamento) e
registradas aqui como melhorias a propor à área.

| # | Tema | Situação atual | Sugestão | Ordem de grandeza (out/26) |
|---|---|---|---|---|
| E1 | Versão do consumo | Versão CONSFAT (consumo faturado) | A versão do consumo lido, que é a energia efetivamente não faturada | Grupo B: RJ 7,49 MR$; CE 1,59 MR$ |
| E2 | Lotes não lidos | Arquivo gerado antes do fim do ciclo; lotes estimados pela energia de mercado × tarifa do mês anterior, sem cliente | Gerar o arquivo depois do fim do ciclo de leitura ou trazer os lotes estimados cliente a cliente | RJ 9.276 MWh / 8,41 MR$; CE 14.143 MWh / 6,96 MR$ |
| E3 | Tarifa média dos livres | SAMP de uso do mês anterior; o de setembro tem 3.223 documentos, contra 4.922 em agosto | Conferir a completude do SAMP antes de calcular a tarifa; aplicar a tarifa por cliente, com a lista cliente a cliente | Tarifa de 0,3928 para 0,2160 R$/kWh; valor −58,5 MR$ contra setembro, com energia +6,5% |
| E4 | Classe dos livres | Percentuais fixos desde 2024 | Classe de cada cliente pela conta contrato | Distribuição por classe, sem efeito no total |
| E5 | Classe do sistema | Campo `CLASSE` do arquivo | Classe pela subclasse | Ver seção 5 |
| E6 | Consumo Próprio | Classe nos quadros, fora do total do fechamento (sistema, aba `Check`; `[RJ]` TOI e Pendentes) | Definir se entra ou não e deixar quadros e total coerentes | Sistema RJ 0,70 MR$, CE 1,01 MR$; TOI RJ 4,23 MR$ |
| E7 | Tributos | Sistema por dentro; TOI e Pendentes por fora; Livres sem convenção informada (o processo usa por fora, parâmetro `PIS_LIVRES`) | Uma convenção única, informada no relatório | Cerca de 0,1% do valor |
| E8 | Clientes movidos entre grupos | Ajuste manual no relatório (abas `Converter para GA/GB`) | Corrigir o grupo no cadastro do arquivo do sistema | RJ 0,02 MR$; CE 0,76 MR$ |
| E9 | Mês da linha dos Livres | `[RJ]` linha pelo mês de faturamento; `[CE]` pelo mês de referência | Um critério único entre as distribuidoras | — |
