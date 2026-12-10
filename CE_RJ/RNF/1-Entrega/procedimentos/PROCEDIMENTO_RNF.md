# Procedimento RNF (Enel CE e Enel RJ): especificação técnica

Especificação dos arquivos de RNF do sistema comercial e das regras para abri-los por item tarifário. As
decisões estão em [`sessions.md`](../../sessions.md); a visão geral, no [README](../../README.md). Quando
uma regra é igual à de SP, a referência é o [procedimento de SP](../../../../SP/RNF/1-Entrega/procedimentos/PROCEDIMENTO_RNF.md).

Valores monetários em milhões de reais (MR$), energia em MWh e demanda em MW.

## 1. Arquivos do sistema

| Item | Especificação |
|---|---|
| Arquivos | Um por nível de tensão: AT (`CLIENTES_ALTA_*.txt`) e BT (`CLIENTES_BAIXAT_*.txt`), com exatamente o mesmo layout, em `src/<UF>/<AAAAMM>`. O BT tem cerca de 1 GB por mês: leitura em blocos e conversão para parquet (`prepara_base_rnf_sistema.py`, saída em `src/parquet/<UF>_RNF_SISTEMA_<AT|BT>_<AAAAMM>.parquet`) |
| Nível de detalhe | Uma linha por cliente (sem agregação) |
| Mercado | Somente cativos; livres no arquivo Livres |
| Formato | Texto UTF-8, separador `;`, decimal `.`, primeira linha com o nome dos campos |
| Nome (exemplo) | `CLIENTES_ALTA_AG_28092026_082440.txt`: AT, gerado em 28/09/2026 às 08:24:40 |
| Unidades | Energia em kWh; preço em R$/kWh; valores em R$ |

### 1.1 Campos

| Grupo | Campo | Conteúdo |
|---|---|---|
| Identificação | `NUMERO CLIENTE`, `CONTA CONTRATO` | Chave do cliente |
| | `CLIENTE NOVO` | SIM ou NÃO |
| | `CLASSE` | Código numérico (10, 20, 30...). Não corresponde à classe de consumo e não é usado |
| | `SUBCLASSE` | Subclasse (ex.: COMOS, PPMUN, COMBOPT); dela sai a classe (seção 4.1) |
| | `CODIGO DO MUNICIPIO` | Código do município |
| | `CODIGO TARIFA` | Subgrupo e modalidade: A2_AZ, A3_AZ, A3A_AZ, A3A_VD, A4_AZ, A4_VD, A3_GER, A4_GER, B1_RESID, B2_RUR, B3_OUTROS, B4A_IP, B4B_IP. Um código fora dessa lista interrompe o processo |
| Ciclo | `LOTE ANTERIOR`, `LEITURA ANTERIOR`, `ULTIMO LOTE`, `ULTIMA LEITURA` | Lote e data (AAAAMMDD) das duas últimas leituras. O código de lote não corresponde à numeração de lotes do relatório comercial |
| | `DIAS FATURADOS` | Dias do último ciclo faturado; separado em dias dentro do mês de referência e do mês anterior |
| | `DIAS ESTIMADOS` | Dias entre a última leitura e o fim do mês de referência |
| Energia | `CONSUMO LIDO` | Consumo do último ciclo (kWh) |
| | `COMPRAS PARA O PERIODO FATURADO`, `COMPRAS PARA O PERIODO ESTIMADO` | Energia comprada pela distribuidora em cada período |
| | `FATOR` | Ajuste pela compra de energia (seção 2) |
| | `RNF SEM FATOR`, `RNF COM FATOR` | Energia não faturada (kWh) |
| Valor da energia | `PREÇO PRO RATA TARIFA` | Zerado no exemplo |
| | `PREÇO MÉDIO` | R$/kWh, com PIS/COFINS, sem ICMS e sem bandeira |
| | `VALOR MONETÁRIO` | Valor da energia não faturada (R$) |
| Bandeira | `BANDEIRA TARIFÁRIA SEM TRIBUTO`, `BANDEIRA TARIFÁRIA COM TRIBUTO` | Adicional de bandeira (R$) |
| Demanda | `DEMANDA FATURADA` | Valor da demanda do último ciclo (R$; não vem em kW) |
| | `RENDA NÃO FATURADA DA DEMANDA FATURADA SEM ENCARGOS` | Demanda não faturada (R$) |
| | `PIS/COFINS REFERENTE A RENDA NÃO FATURADA DA DEMANDA FATURADA` | PIS/COFINS sobre a demanda não faturada (R$) |
| Versão CONSFAT | Campos com sufixo `(CONSFAT)` | Mesmo cálculo sobre `CONSUMO FATURADO` em vez de `CONSUMO LIDO` |

## 2. Regras de cálculo do arquivo

Verificadas linha a linha no exemplo.

| Campo | Regra |
|---|---|
| `RNF SEM FATOR` | `CONSUMO LIDO` × `DIAS ESTIMADOS` / `DIAS FATURADOS` |
| `FATOR` | (compras do período estimado / dias estimados) / (compras do período faturado / dias faturados) |
| `RNF COM FATOR` | `RNF SEM FATOR` × `FATOR` |
| `VALOR MONETÁRIO` | `RNF COM FATOR` × `PREÇO MÉDIO` |
| Demanda não faturada | `DEMANDA FATURADA` × `DIAS ESTIMADOS` / `DIAS FATURADOS` |
| PIS/COFINS da demanda | 4,29% da demanda não faturada |

PIS/COFINS: os valores de energia e demanda contêm PIS/COFINS e não contêm ICMS. Como no relatório comercial, o
PIS/COFINS é por dentro: valor sem tributos = valor com tributos × (1 − alíquota do mês), com a alíquota
(PIS + COFINS) lida do relatório do mês. A bandeira vem em campo próprio, com e sem tributo. A escolha entre a
versão do consumo lido e a CONSFAT está na seção 5.2.

## 3. Totais do exemplo (AT, referência set/2026)

5.323 clientes; últimas leituras em 01/09 na maioria (29 dias estimados).

| Tarifa | Energia (MWh) | Valor da energia (MR$) |
|---|---:|---:|
| A4 Verde | 36.922 | 27,06 |
| A4 Azul | 4.320 | 2,48 |
| A2, A3 e A3a | 165 | 0,09 |
| B (optantes) | 7.874 | 8,70 |
| Total | 49.281 | 38,32 |

| Outros componentes | MR$ |
|---|---:|
| Demanda não faturada (sem encargos) | 13,39 |
| PIS/COFINS da demanda | 0,57 |
| Bandeira (com tributo) | 1,01 |

## 4. Abertura por item tarifário

| Etapa | Regra |
|---|---|
| Chave | `CODIGO TARIFA` → subgrupo e modalidade (a tarifa segue sempre o código, mesmo quando difere da classe); `SUBCLASSE` → classe pelo de-para `docs/CL_SUB_TAR.xlsx` (seção 4.1) |
| Linhas RNF | Uma linha por fonte, classe, subgrupo, modalidade e unidade (E = energia, D = demanda), com energia, bruto, PIS/COFINS, líquido e bandeira (seção 5) |
| Composição | Bloco 2 (`[2] Total TA`) do P × Q do faturamento do mesmo mês (`CE_RJ/FAT/1-Entrega/parquet/<UF>_<ref>/{cativo,livres}_{componentes,componentes_be,familias}.parquet`). Cativos: só faturamento regular tarifável (sem GD e sem refaturamento); livres: sem geração e suprimento |
| Correspondência | Mesmo processo, subgrupo, modalidade, classe e unidade. Sem correspondência, o critério é relaxado: subgrupo e modalidade; subgrupo; grupo e classe; grupo. O nível usado fica registrado na linha |
| Abertura | O líquido da linha é distribuído pelos pesos do bloco 2 das linhas correspondentes, nos 37 itens e nas camadas (TA, BE, CVA, FIN); a energia, na mesma proporção; a demanda em MW, pela proporção do valor |
| Posto, demanda e TE/TUSD | Vêm da própria composição do faturado: o arquivo não traz posto, traz a demanda só em R$ e um preço médio único |
| PIS/COFINS e bandeira | Fora da abertura, em colunas próprias do layout, distribuídos pelo bloco 2 da linha (a bandeira só na energia) |
| Conferências | Bloco 2 aberto = líquido da RNF; TA = receita; TA = BE + CVA + FIN; energia aberta = energia da RNF |

### 4.1 De-para de subclasse para classe

Arquivo `docs/CL_SUB_TAR.xlsx`, aba `classe_subclasse_tarifa`: colunas `Subclasse` e `Classe`. As colunas à
esquerda (`CLASSE`, `SUBCLASSE`, `CODIGO TARIFA`, `Contagem`, `Tensão`) listam as combinações encontradas nos
arquivos AT e BT, com a quantidade de clientes, e servem só de referência. Uma subclasse nova, fora do de-para,
interrompe o processo.

| Classe | Subclasses |
|---|---|
| Residencial | `REPLN`, `RESBOPT` |
| Residencial Baixa Renda | `REBRBPC`, `REBRIND`, `REBRQUI`, `REBXDS`, `REBXR` |
| Comercial | `COMBOPT`, `COMCON`, `COMCT`, `COMER`, `COMFIL`, `COMOS`, `COMREL`, `COMROD`, `COMSEM`, `COMTP` |
| Industrial | `INDBOPT`, `INDUST` |
| Rural | `RUAGU`, `RUAQC`, `RUAQCOPT`, `RUCES`, `RURAG`, `RURBOPT`, `RURCR`, `RUREA`, `RURIR`, `RURRR`, `RURSP` |
| Poder Público | `PPEBOPT`, `PPEST`, `PPFBOPT`, `PPFED`, `PPMBOPT`, `PPMUN` |
| Iluminação Pública | `ILPUBL` |
| Serviço Público | `SPAES`, `SPAESBOT`, `SPERVBOT`, `SPTER` |
| Consumo Próprio | `CPCPE`, `CPCPEOPT`, `CPCPO`, `CPCPSE`, `CPCPU` |
| Revenda | `REVENDA` |

Subclasses terminadas em `BOPT`/`BOT`/`OPT` são optantes pela tarifa B (clientes do grupo A faturados pela
tarifa do grupo B). Combinações de classe e código de tarifa incoerentes (ex.: subclasse comercial com
`B1_RESID`; `REPLN` com `A4_VD`) também são tratadas como optante B.

### 4.2 Residencial Baixa Renda

Regras de cada benefício em `docs/tarifas_baixa_renda_aneel.xlsx`.

| Subclasse | Benefício | Tratamento |
|---|---|---|
| `REBXR` | Baixa Renda geral (Tarifa Social) | Faixa de consumo estimada pelo valor, como em SP |
| `REBRBPC` | BPC | Idem |
| `REBRIND` | Indígena | Idem |
| `REBRQUI` | Quilombola | Idem |
| `REBXDS` | Desconto Social (DSEE) | Chave própria, como em SP |

## 5. Replicação do relatório comercial

### 5.1 Relatório consolidado

Arquivo `src/<UF>/<AAAAMM>/Fast_<MMAAAA>*<UF>*.xlsb`.

| Aba | O que é lido |
|---|---|
| `• Renda Não Faturada •` | Alíquotas de PIS e COFINS do mês; quadros por classe do grupo B (energia, valor com e sem PIS/COFINS) e do grupo A (energia e demanda) |
| `Check` | Total do fechamento do mês (coluna do mês corrente): Importe (energia), Demanda não faturada e Bandeira |
| `CLIENTES COMUNS` | Bloco "Lotes Estimados" (Consumo e Importe, localizados pelo rótulo: a ordem das colunas difere entre CE e RJ) e bloco "Do arquivo ... Expurgados os lotes estimados" (colunas `SomaDeVALOR MONETÁRIO (CONSFAT)` e `SomaDeRNF COM FATOR (CONSFAT)`, somadas nas linhas de classe) |

Escopo do fechamento: a aba `Check` pode deixar classes de fora dos quadros (até aqui, Consumo Próprio; `[CE]`
dez/25, também Revenda). O processo testa as combinações dessas classes e usa a que reproduz, ao mesmo tempo,
a energia e a demanda da aba `Check` (tolerância `TOL_RS`); as mesmas classes saem das linhas do arquivo. Sem
combinação que feche, o processo para.

### 5.2 Versão do arquivo e lotes estimados

| Regra | Especificação |
|---|---|
| Lotes já presentes no arquivo | Valor do arquivo desses lotes = total do arquivo (todas as classes) na versão − total expurgado do relatório. Sem o bloco de expurgados, zero |
| Linha "Lotes estimados" | Estimativa do relatório − lotes já presentes no arquivo (energia e valor; pode ser negativa), distribuída pela mistura do grupo B do arquivo |
| Versão do grupo B | Com o bloco de expurgados: a versão (lida ou CONSFAT) cujo total do arquivo é o mais próximo do total expurgado, isto é, a que exige a menor substituição. Sem o bloco: a versão cujo total, somado aos lotes estimados, é o mais próximo do total do relatório |
| Versão do grupo A | A versão cujo total é o mais próximo do total do relatório |
| Bandeira | Total da aba `Check`, distribuído como a bandeira do arquivo (pela energia quando o arquivo não tem bandeira) |
| Ajuste ao relatório | Relatório − (arquivo + lotes estimados) por grupo e unidade, na mistura do próprio grupo. Cobre os clientes movidos entre grupos (abas `Converter para GA/GB`) e arredondamentos |

### 5.3 TOI e Pendentes

Arquivos `*<UF>*RNF_TOI_<MMAAAA>*.xlsx` e `*<UF>*RNFClientesPendentes_<MMAAAA>*.xlsx`: energia e valor por grupo e
classe. O fator de PIS/COFINS (tarifa aplicada / tarifa sem PIS e COFINS) é calculado em cada arquivo e deve ser
igual em todas as classes, dentro de `TOL_FATOR` (1e-4); valor líquido = bruto / fator. Quando o total
"RNF (R$)" do arquivo deixa o Consumo Próprio de fora, a classe sai das linhas.

### 5.4 Livres

Arquivo `*<UF>*RNF_Livres_<MMAAAA>*.xlsx`. A linha do mês é a que soma o total da célula D5; a data da linha só
confirma a escolha (`[RJ]` mês de faturamento; `[CE]` mês de referência). A largura do bloco de cada classe vem
dos cabeçalhos. PIS/COFINS pelo parâmetro `PIS_LIVRES` (`fora`: líquido = bruto / (1 + alíquota)).

## 6. Saídas

| Arquivo | Abas |
|---|---|
| `1-Entrega/rnf/rnf_<UF>_<ref>.xlsx` | `Leia-me`; `Resumo` (MWh e MR$ por fonte); `Linhas_RNF` (R$, com o nível da composição); `Conciliacao_classe`; `Familias`; `Componentes`; `Componentes_BE`; `Layout_base` (provisão no layout, em R$; fonte do estorno do mês seguinte e do saldo YTD); `Conferencia` |
| `1-Entrega/receita_nao_faturada/receita_nao_faturada_<UF>_<ref>.xlsx` | Modelo `common/tbl/modelo/De-Para_Modelo_PyC_sugerido.xlsx` em R$ mil (quantidade em MWh ou MW), com as colunas UD/ER, Outros, Covid Migrantes (zerada), Demanda Ultrapassagem, Total tarifável e Total geral e a linha TOTAL. Abas `Provisao`, `Estorno`, `Saldo`, `Saldo_YTD` e `Conferencia` |

Provisão, estorno, saldo e saldo YTD seguem as regras da RNF de SP, em `common/3-Py/rnf_saldo.py`:

| Aba | Regra | Quando sai |
|---|---|---|
| `Provisao` | Provisão do mês | Sempre |
| `Estorno` | − `Layout_base` do mês anterior | Quando o mês anterior foi processado com a aba `Layout_base` |
| `Saldo` | `Provisao` + `Estorno` | Idem |
| `Saldo_YTD` | `Provisao` − `Layout_base` de dezembro do ano anterior | Quando dezembro do ano anterior foi processado |

A aba `Conferencia` do layout traz: total da RNF (líquido + PIS/COFINS + bandeira) = gravado + fora do layout;
o detalhe do valor fora do layout; o gravado por tipo de faturamento; o total de cada aba; e o motivo de uma aba
ausente. As duas saídas são gravadas em arquivo temporário e só recebem o nome final quando as conferências fecham.

## 7. Execução em lote

| Script | Parâmetros | O que faz |
|---|---|---|
| `roda_prepara_base_lote.py` | `--uf All\|CE\|RJ`, `--de`, `--ate` (AAAA-MM, intervalo fechado), `--nivel`, `--forceall` | Converte para parquet os arquivos do sistema dos meses do intervalo |
| `roda_rnf_ce_rj_lote.py` | `--uf All\|CE\|RJ`, `--de`, `--ate` (AAAA-MM, intervalo fechado), `--forceall` | Roda `rnf_ce_rj.py` mês a mês, em ordem cronológica por distribuidora; pula o mês com as duas saídas já gravadas, salvo `--forceall` |

O erro em um mês não interrompe o lote. Ao final, o relatório consolidado
`2-Checks/lote/relatorio_lote_<rnf|prepara>_<data_hora>.csv` lista cada mês com o status (OK, OK COM ALERTA, ERRO,
PULADO, NAO EXECUTADO); o log de cada mês fica em `2-Checks/lote/log_<data_hora>_<UF>_<ref>.txt`. A tela mostra
o avanço (item, %, tempo decorrido e estimativa do restante) e a saída do script em tempo real. O log da RNF é
dividido em blocos, cada um com uma linha separadora e um título (sem acentos, pelo console do Windows): leitura
do relatório e do sistema; relatórios manuais; conciliação com o relatório; base de composição; conferência da
abertura; abertura por nível de composição; layout gravado; resumo por fonte.

## 8. Pontos em aberto

Ver [`sessions.md`](../../sessions.md), parte 1.
