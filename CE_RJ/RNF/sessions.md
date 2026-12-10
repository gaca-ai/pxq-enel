# Sessions — ata do projeto RNF (Enel CE e Enel RJ)

Registro das reuniões e conversas de trabalho da RNF de CE e RJ. Tem três partes:

1. **Pendências abertas.** Pontos que dependem de decisão ou de confirmação de alguma área.
2. **Informações a levantar.** Dados que, se obtidos, eliminariam uma aproximação do processo.
3. **Registro de decisões.** O que foi decidido, quando e por quê.

Quando uma pendência é resolvida, ela sai da parte 1 e entra na parte 3. A regra resultante passa a
constar no [README](README.md) ou no [procedimento](1-Entrega/procedimentos/PROCEDIMENTO_RNF.md), e
não volta a ser descrita aqui.

---

## 1. Pendências abertas

| # | Tema | O que falta | Com quem | Aberta em |
|---|---|---|---|---|
| P12 | Lista dos livres cliente a cliente | Energia e receita por cliente, para abrir os livres pela classe real (join pela conta contrato com o faturamento). Aguardando. | Faturamento | 01/12/2026 |

## 2. Informações a levantar

Em ordem de prioridade.

| # | Informação | O que melhora |
|---|---|---|
| I1 | Demanda em kW no arquivo do sistema | A demanda passa a ser valorizada pela quantidade, sem depender da composição do faturado |
| I2 | Energia por posto horário (ponta e fora ponta) | A energia de ponta passa ao bloco 1, sem depender do faturado do mês |
| I3 | Valor separado entre TE e TUSD | A divisão do valor deixa de depender da composição do faturado |

## 3. Registro de decisões

| Data | Decisão | Motivo | Onde está a regra |
|---|---|---|---|
| 24/11/2026 | CE e RJ são tratados no mesmo processo e na mesma pasta (`CE_RJ`), com a estrutura de SP. | As duas distribuidoras usam o mesmo sistema comercial. | README |
| 24/11/2026 | A fonte da RNF de sistema são os arquivos do sistema comercial, um por nível de tensão (AT e BT), uma linha por cliente, com a mesma estrutura nos dois níveis. | Arquivo de exemplo recebido. | Procedimento, seção 1 |
| 24/11/2026 | Os arquivos do sistema contêm só clientes cativos: energia em TE e TUSD na mesma quantidade. | Os livres virão em arquivo separado (P4). | README 4 |
| 24/11/2026 | Valores com PIS/COFINS e sem ICMS, como em SP; valor líquido = bruto / (1 + alíquota). | Confirmado; coerente com o arquivo (PIS/COFINS da demanda = 4,29% da base). | Procedimento, seção 2 |
| 24/11/2026 | O arquivo BT tem exatamente o mesmo layout do AT, com cerca de 1 GB por mês. A leitura será feita em blocos e o arquivo convertido para parquet antes do processamento. | Informado pela área. Fecha a antiga pendência de exemplo do BT. | Procedimento, seção 1 |
| 24/11/2026 | Combinações de classe e código de tarifa incoerentes (ex.: subclasse comercial com `B1_RESID`; `REPLN` com `A4_VD`) são tratadas como optante B. | Definido pelo usuário. | Procedimento, seção 4 |
| 24/11/2026 | Subclasses da Residencial Baixa Renda: `REBXR` geral (Tarifa Social), `REBRBPC` BPC, `REBRIND` indígena, `REBRQUI` quilombola (faixas estimadas como em SP) e `REBXDS` Desconto Social (chave própria). | Regras da ANEEL em `docs/tarifas_baixa_renda_aneel.xlsx`. | Procedimento, seção 4.2 |
| 24/11/2026 | A classe vem da `SUBCLASSE`, pelo de-para `docs/CL_SUB_TAR.xlsx` (45 subclasses, 9 classes). O campo `CLASSE` do arquivo não é usado. | O código numérico de `CLASSE` não corresponde à classe de consumo (a classe 10, por exemplo, mistura residencial, comercial, rural e serviço público). | Procedimento, seção 4 |
| 24/11/2026 | Posto horário da energia do grupo A, abertura da demanda por item tarifário e divisão do valor entre TE e TUSD pela composição do faturado do mês (mesmo subgrupo e modalidade). | O arquivo não traz posto, traz a demanda só em R$ e um preço médio único. Mesmo critério já usado em SP. | README 4; procedimento, seção 4 |
| 25/11/2026 | O arquivo de exemplo `CLIENTES_ALTA_AG_28092026_082440.txt` é do RJ. As bases recebidas até aqui são amostras; as definitivas virão por link do SharePoint. | Confirmado pelo usuário. Fecha a P1. | — |
| 25/11/2026 | Todo o valor da RNF (sistema, TOI, Pendentes e Livres) é aberto proporcionalmente a partir do valor do fechamento. | Nenhum informe traz posto horário nem separação entre energia e demanda: todos partem de energia por grupo e classe valorizada por tarifa média. | Procedimento |
| 25/11/2026 | TOI e Pendentes: energia por grupo (A/B) e classe × tarifa média da RNF de cativos do SAP do mês, com PIS/COFINS. A alíquota é obtida em cada arquivo, a cada mês, pelo quociente entre a tarifa aplicada e a tarifa "sem PIS e COFINS"; o quociente deve ser igual em todas as classes, dentro de uma tolerância parametrizável. Subgrupo, modalidade e subclasse vêm da mistura da RNF de sistema da mesma classe. | A alíquota muda a cada mês. Mesmo critério dos ajustes manuais de SP. | Procedimento |
| 25/11/2026 | Livres: energia medida do mês inteiro × tarifa média de TUSD (SAMP de uso do mês anterior), aberta por classe em percentuais fixos. O valor inclui PIS/COFINS, apesar do título "Sem Tributos". Posto, demanda e desconto de fonte incentivada vêm da aba `Tarifa Média` do próprio informe (SAMP cliente a cliente). | Confirmado pelo usuário. A aba `Tarifa Média` é o faturado dos livres no mesmo critério que gerou a tarifa média. | Procedimento |
| 01/12/2026 | Livres pela classe real de cada cliente (join pela conta contrato com o faturamento), com conciliação por classe contra o relatório. | A contabilidade não registra a RNF por classe; o critério do relatório é sintético (percentuais fixos desde 2024). | README 3 |
| 02/12/2026 | **Milestone: V1 da RNF do RJ (out/26).** Replicação do relatório comercial (total de cada fonte igual ao relatório) e abertura por item tarifário; saídas `rnf_RJ_2026-10.xlsx` e `receita_nao_faturada_RJ_2026-10.xlsx` (só provisão). | — | README 4 e 5 |
| 02/12/2026 | O processo replica os critérios do relatório comercial: grupo B pela versão CONSFAT + lotes estimados; grupo A pela versão lida; diferença arquivo × relatório em "Ajuste ao relatório"; Consumo Próprio fora quando o relatório o deixa fora do total. As diferenças de critério não entram na análise de diferenças: vão para as sugestões de evolução. | Definido pelo usuário. | README 3, 4 e 6 |
| 02/12/2026 | Abertura de todas as fontes pela composição do bloco 2 do P × Q do faturamento do mesmo mês (`CE_RJ/FAT`), por processo, subgrupo, modalidade, classe e unidade, com critério relaxado quando não há correspondência. Substitui, para TOI, Pendentes e Livres, as composições de 25/11 (mistura do sistema e aba `Tarifa Média`). | Definido pelo usuário. | README 4 |
| 02/12/2026 | PIS/COFINS do sistema por dentro (sem tributos = com tributos × (1 − alíquota)), como no relatório; TOI e Pendentes por fora; Livres por fora (parâmetro). Corrige a regra de 24/11 para o sistema. | Conferido no relatório de out/26. | README 3 |
| 02/12/2026 | A base cliente a cliente do sistema (AT e BT) continua como fonte, além do relatório consolidado em Excel. | O objetivo principal é a abertura por famílias: a base dá subgrupo, modalidade, classe real (subclasse), a abertura da Baixa Renda e os optantes B, que o relatório não traz. O relatório serve para o total e a conferência. | README 4 |
| 07/12/2026 | **Milestone: RNF de CE e RJ de ago/26 a out/26**, com execução em lote (intervalo de meses, erro sem interromper o lote, relatório consolidado). Dez/25 a jul/26 aguardam o P × Q do faturamento dos cativos. | — | README 4 |
| 07/12/2026 | Inconsistências dos relatórios comerciais são pontos de atenção à área responsável, listados no e-mail de retorno, e não pendências do projeto: quem define o valor da RNF é a área. Saem P2, P3, P10 e P11. | Definido pelo usuário. | README 3 |
| 07/12/2026 | P7 fechada: a iluminação pública da B4b vem com o código de tarifa `B4B_IP`. Incluídos também os códigos `A3A_AZ`, `A3_GER` e `A4_GER`. | Códigos encontrados nos arquivos. | Procedimento 1.1 |
| 07/12/2026 | De-para de subclasses: `CPCPEOPT` → Consumo Próprio; `REVENDA` → Revenda. | Aprovado pelo usuário. | Procedimento 4.1 |
| 07/12/2026 | Escopo do sistema pelo total da aba `Check`: as classes fora do fechamento são identificadas pela combinação que reproduz o total (Consumo Próprio; `[CE]` Revenda em dez/25). A bandeira do sistema é a da aba `Check`. | O total do fechamento é o da aba `Check`. | Procedimento 5.1 e 5.2 |
| 07/12/2026 | Versão do arquivo (lida ou CONSFAT) escolhida mês a mês; a linha de lotes estimados é líquida dos lotes que o arquivo já traz (bloco de expurgados do relatório). Substitui a versão fixa de 02/12. | `[CE]` Em ago e set/26 o arquivo já trazia clientes dos lotes estimados; somar a estimativa ao arquivo inteiro contava esses lotes duas vezes. | Procedimento 5.2 |
| 07/12/2026 | Estorno, saldo e saldo YTD com as regras de SP, em módulo comum (`common/3-Py/rnf_saldo.py`); o relatório detalhado guarda a provisão no layout (aba `Layout_base`). | Mesmo critério entre as distribuidoras, sem duplicar código. SP mantém a implementação própria. | Procedimento 6 |
| 10/12/2026 | Conciliação do PxQ RNF com a consolidação de out/26 (`<UF>_Consolidacao_Margem_2026.10.xlsx`, aba `Base RNF`), ago a out/26, valor bruto com bandeira: diferenças aceitas. Sistema, demanda e Livres batem nos seis meses, inclusive o PIS/COFINS. `[CE]` ago +0,685 MR$: bandeira dos Pendentes, fora da consolidação do CE (na do RJ ela entra). `[CE]` set +0,806 MR$: bandeira dos Pendentes (+0,840) e TOI (−0,034). `[CE]` out, `[RJ]` ago e set: zero. `[RJ]` out −0,504 MR$: TOI de 119,271 MR$ na consolidação e 118,767 MR$ no TOI (total "RNF (R$)", sem Consumo Próprio). | O check da aba `RNF` da consolidação (linha 73: RNF contabilizada − DMR contabilizada − variação da RNF bruta da `Base RNF`) confirma que o CE contabilizou o valor dos relatórios: set +0,122 MR$ e out −0,806 MR$ são a variação das diferenças acima. `[RJ]` out: check −0,833 MR$, dos quais 0,504 do TOI; 0,329 MR$ considerados irrelevantes. Também vão ao e-mail como pontos de atenção: a consolidação calcula o PIS/COFINS de TOI e Pendentes por dentro (o TOI e o Pendentes, por fora); `[RJ]` out lança toda a bandeira (3,478 MR$) como PIS/COFINS; `[CE]` o cabeçalho da `Base RNF` traz o ano 2025 de junho a dezembro. Valores aceitos pelo usuário. | — |
