# Procedimento P × Q (Enel CE e Enel RJ): como o faturamento vira abertura por item tarifário

Manual gerencial do notebook `1-Entrega/Abertura_PxQ.ipynb`. Cada seção corresponde a um passo e explica o
que ele faz e por que faz. A ideia geral (bloco 1 = quantidade × tarifa homologada; bloco 2 = descontos
regulatórios + 2ª passada, fechando com a receita) está no [README comum](../../../../common/README.md), seção 2, e
não é repetida.
Diferenças entre as duas distribuidoras, quando houver, vêm marcadas com `[CE]` ou `[RJ]`.

Valores monetários em milhões de reais (MR$), energia em MWh e demanda em MW.

---

## Fontes

| Base | Conteúdo | Parte do notebook |
|---|---|---|
| SAMP LV | Clientes livres, geradoras e outras distribuidoras: um registro por documento emitido, com a conta contrato | Parte I |
| SAMP de documentos (`zisu_t_samp_m_dt`) | Clientes cativos: um registro por documento emitido | Parte II |
| SD | `[RJ]` suprimento à Elektro (`src/SD`, uma aba por mês); `[CE]` não há | Parte I, fonte opcional |
| TE das permissionárias | `[RJ]` TE da energia comprada pelas permissionárias (`src/TE_PERMISSIONARIAS`, um arquivo por mês) | Parte I, fonte opcional |
| Cadastro de clientes | `[RJ]` permissionárias, distribuidoras e geradoras, por conta contrato (`src/cadastro`). Só identifica os clientes: não muda chave, tarifa nem desconto | Parte I, opcional |

As receitas das bases SAMP vêm sem tributos; ICMS, PIS e COFINS vêm em colunas próprias. O SD e o arquivo da
TE das permissionárias trazem só a receita, sem tributos.

---

# Parte I — Clientes livres e geradoras (base SAMP LV)

## Passo 0 — Parâmetros

| Parâmetro | O que define |
|---|---|
| `DISTRIBUIDORA`, `REFERENCIA` | Distribuidora (RJ ou CE) e mês contábil; os únicos que mudam todo mês |
| `APLICAR_2A_PASSADA` | Como em SP: `True` fecha o bloco 2 na receita |
| `TOL_DESCONTO_PCT` | Conferência do desconto (Passo 7b): diferença mínima, em proporção do desconto calculado (0,5%) |
| `TOL_DESCONTO_MIN_AT_BRL`, `TOL_DESCONTO_MIN_BT_BRL` | Diferença mínima em R$ por documento, no grupo A (R$ 10) e na baixa tensão (Parte II) |
| `DIR_SD`, `ABA_SD` | Pasta do SD e aba do mês (`<mmm><aa>`, ex.: `out26`), montada a partir de `REFERENCIA` |
| `DEFASAGEM_SD_MESES` | O SD fatura em M o consumo de M−1: tarifa do mês de consumo (1) |
| `DIR_TE_PERM`, `PADRAO_TE_PERM` | Pasta e nome do arquivo da TE das permissionárias (`<AAAAMM>_TE_<UF>_permissionarias*.xlsx`) |

Os caminhos seguem o nome padrão de cada arquivo: base `src/LV/<MM>.<AAAA>_SAMP_<UF> LV.XLSX`, Informe de
Gestão em `2-Checks/Informe_Gestao`, tarifas em `common/tbl/tarifas/tarifa_long.csv`.

## Passo 1 — Ler a base e conferir o recebimento

- Só entram as linhas com número de documento (`Nº doc.`); linhas de totalização ou de conferência
  escritas na planilha ficam de fora.
- Cada linha guarda o número da linha no Excel, para rastrear qualquer valor até a origem.
- O tipo de faturamento vem do `Código Arquivo`: 05 = faturamento (FAT), 06 = refaturamento (REFAT).
  Código fora desse de-para interrompe o processamento.
- **TE das permissionárias fora da base.** Documentos de outras distribuidoras (subclasse `REVENDA`) com
  receita de energia e sem energia nem demanda são a TE da energia comprada pelas permissionárias
  (confirmado pelo faturamento em 30/11/2026). Saem da base dos livres na leitura; a lista é impressa.
- **Arquivo da TE das permissionárias.** Cada documento do arquivo do mês vira um documento no formato da base
  SAMP LV (`Source` = SD), com a conta contrato do documento retirado da base e a energia em
  `CONS_TE_SUPRIMENTO`. A tarifa é a do mês de consumo (coluna "Válido desde"). `[RJ]` A TE é faturada na conta
  pai e a TUSD nas contas filhas; a energia do pai é a dos filhos menos o volume do PROINFA definido
  mensalmente. Por isso, essa energia não é somada de novo (Passo 5). Sem o arquivo, a receita da TE fica fora
  do P × Q, com aviso.
- **SD.** Cada aba do mês vira um documento (`Source` = SD), uma linha por item da fatura: TUSD ponta e fora
  ponta (kWh), demanda ponta e fora ponta (kW) e reativo excedente (kvarh, só no total). Tipo de item fora do
  de-para interrompe o processamento. Sem a aba do mês, a Parte I segue só com a base SAMP LV, com aviso.

**Conferência.** A energia faturada (SAMP LV + SD, ponta + fora ponta) é comparada com a linha "Consumo
Faturado (Livres)" do Informe de Gestão do mês (aba `2.1_Consumo Faturado`, coluna Total). A energia da TE
das permissionárias fica fora. `[RJ]` out/2026: 361.719 × 361.861 MWh (142 MWh a identificar).

## Passo 2 — Separar o que é fornecimento (tarifável × não tarifável)

O documento traz as grandezas em colunas. Ele é desdobrado em uma linha por grandeza com quantidade ou
receita, o equivalente aos lançamentos do BW em SP:

| Quantidade | Receita | Grandeza | Posto |
|---|---|---|---|
| `CONS_PONTA_TUSD` | `RECEITA_PONTA` | energia (kWh) | ponta |
| `CONS_FPONTA_TUSD` | `RECEITA_FPONTA` | energia (kWh) | fora ponta |
| `CONS_INTERMED_TUSD`, `CONS_RESERVADO_TUSD`, `CONS_NSA_TUSD` | idem | energia (kWh) | intermediário, reservado, sem posto |
| `DEM_PONTA`, `DEM_FPONTA`, `DEM_NSA` | `RECEITA_DEM_*` | demanda (kW) | ponta, fora ponta, única |
| `CONS_TE_SUPRIMENTO` | `RECEITA_TE_SUPRIMENTO` | energia (kWh), TE das permissionárias | sem posto |

Têm tarifa por item só a energia e a demanda. Ficam como **não tarifáveis**, linha a linha:

- ultrapassagem de demanda (`RECEITA_ULT_DEM_*`): penalidade, não item tarifário;
- bandeira, ICMS, PIS e COFINS;
- **Outros** = `TOTAL_FAT` − todas as colunas acima, documento a documento.

A soma das linhas reproduz o `TOTAL_FAT` da base, centavo a centavo.

## Passo 3 — Montar a chave tarifária

A chave é a de SP: `SUBGRUPO + MODALIDADE + CLASSE + SUBCLASSE + DETALHE + ACESSANTE + POSTO + UNIDADE`, sem
separador.

| Atributo | Regra |
|---|---|
| Subgrupo | Parte da `Ctg.tar.` antes do `_` (`A3A` → A3a) |
| Modalidade | Sufixo da `Ctg.tar.`: `LVAZ` → Azul, `LVVD` → Verde, `GER` → Geração |
| Classe, subclasse, detalhe | Não se aplica (o grupo A não diferencia) |
| Acessante | Não se aplica; geradoras A2 e distribuidoras recebem o acessante no Passo 4b |
| Posto | `E` (energia) ou `D` (demanda) + `P`, `FP`, `INT` ou vazio; geradoras têm demanda única (`D`) |
| Unidade | MWh (energia) ou kW (demanda) |

**Subclasse `REVENDA` = uso da distribuição.** São outras distribuidoras conectadas à rede. A categoria é
`A*_LVAZ`, mas a receita é a tarifa "Distribuição" do PCAT. Essas linhas recebem a modalidade
Distribuição, a energia sem posto (o PCAT publica uma tarifa única de energia para a Distribuição) e a
classe "Uso da Distribuição" (classe 09 do Informe de Gestão). A TE das permissionárias usa a mesma chave,
valorizada só pela TE (Passo 6).

**Classe principal.** Vem da subclasse (`ZnTemp.`) pelo de-para `RNF/docs/CL_SUB_TAR.xlsx`, o mesmo da RNF de
CE e RJ. Subclasse sem de-para fica como "(sem de-para)" e é informada.

**Mercado (`Flag Cli.Liv./ Cat.`).** `LVAZ` e `LVVD` = Cliente Livre (detalhado no Passo 4c); `GER` =
GERAÇÃO; `REVENDA` = DISTRIBUIÇÃO; TE das permissionárias = SUPRIMENTO.

## Passo 4 — As tarifas homologadas

Fonte: `common/tbl/tarifas/tarifa_long.csv`, gerada por `common/3-Py/extrai_pcat.py` (uma linha por
distribuidora, vigência, camada e chave). O posto do PCAT, escrito por extenso, é convertido para o código da
chave (E/D + P, FP, INT).

**Tarifa do mês.** A base não traz data de leitura nem mês de referência de cada documento. Todas as linhas
usam a tarifa do mês contábil: as vigências que tocam o mês são ponderadas pelos dias do mês em cada uma.
Como a ponderação é linear, TA = BE + CVA + FIN continua exata. O SD e a TE das permissionárias usam a
mesma regra no mês de consumo: o SD pelo parâmetro `DEFASAGEM_SD_MESES` (`[RJ]` abr/2026 foi faturado com
54,8% da tarifa de 2026, o peso de mar/2026; com a defasagem, jan a out/2026 batem com a tarifa), a TE pela
data do próprio arquivo. Na tabela de tarifas do notebook, essas chaves levam o mês como prefixo
(`AAAA-MM|chave`); a coluna `Chave` da saída continua sem prefixo.

### A tabela de tarifas comum

O script `common/3-Py/extrai_pcat.py` é a versão comum do script de SP, com a mesma leitura (colunas pelo
nome, FIN = TA − BE − CVA, Desconto Social derivado da Residencial quando o PCAT não o publica). O que mudou:

- Os arquivos e as vigências são configurados por distribuidora, no próprio script.
- Cada vigência tem uma identificação própria (`VIGENCIA`). Isso permite duas vigências no mesmo ano, como no
  CE em 2026 (`2026_reajuste` e `2026_recalculo`).
- A saída ganhou as colunas `DISTRIBUIDORA` e `VIGENCIA`.
- TE de suprimento a outras distribuidoras (chaves A4 Distribuição com TE zero): a linha de suprimento das
  abas de TE é escolhida por distribuidora e acessante. `[RJ]` permissionárias (CERCI, Ceral Araruama,
  Ceres) pela linha de permissionária, faixa <500GWh; concessionárias (Energisa Minas Rio, Neoenergia
  Elektro) pela linha de concessionária, faixa "Não se aplica", a única publicada no PCAT 2026. `[CE]` o
  PCAT não tem linha de suprimento: o CE só presta uso da rede à Energisa PB e à Equatorial PI, e a TE dessas
  chaves fica zero.
- O item `TE_ANGRA`, novo em 2026, também é lido nas abas de TE de suprimento.

- Vigências históricas (para identificar a vigência do refaturamento) vêm dos dados abertos da ANEEL
  ("Componentes Tarifárias", `CE_RJ/docs/Tarifas/componentes-tarifarias-<ano>.parquet`, lidos por
  `common/3-Py/le_aneel_componentes.py`); a vigência é procurada em todos os arquivos anuais. Os dados abertos
  não têm a camada financeira: FIN = TA − BE − CVA. A TE de suprimento às distribuidoras fica como publicada
  (zero) nessas vigências.
- O histórico começa em 2021 (decisão de 30/11/2026). Em 2019 e 2020, os dados abertos publicam o total da TE
  acima da soma dos itens (até 28 R$/MWh): um item não é publicado, e a leitura é barrada. O ganho também é
  pequeno: com 2021, os refaturamentos sem vigência identificada `[RJ]` caíram de 4.851 para 4.405 documentos.
- SP entra na tabela comum desde 30/11/2026: 2021 a 2023 pelos dados abertos (agente "ELETROPAULO") e 2024 a
  2026 pelos PCATs de SP, só lidos.

| Distribuidora | `VIGENCIA` | Fonte | Início | Fim |
|---|---|---|---|---|
| RJ | 2021 | Dados abertos | 15/03/2021 | 14/03/2022 |
| RJ | 2022 | Dados abertos | 15/03/2022 | 12/07/2022 |
| RJ | 2022_extraordinaria | Dados abertos | 13/07/2022 | 14/03/2023 |
| RJ | 2023 | Dados abertos | 15/03/2023 | 14/03/2024 |
| RJ | 2024 | Dados abertos | 15/03/2024 | 14/03/2025 |
| RJ | 2025 | PCAT | 15/03/2025 | 14/03/2026 |
| RJ | 2026 | PCAT | 15/03/2026 | 14/03/2027 |
| CE | 2021 | Dados abertos | 22/04/2021 | 21/04/2022 |
| CE | 2022 | Dados abertos | 22/04/2022 | 12/07/2022 |
| CE | 2022_extraordinaria | Dados abertos | 13/07/2022 | 21/04/2023 |
| CE | 2023 | Dados abertos | 22/04/2023 | 21/04/2024 |
| CE | 2024 | Dados abertos | 22/04/2024 | 21/04/2025 |
| CE | 2025 | PCAT | 22/04/2025 | 21/04/2026 |
| CE | 2026_reajuste | PCAT | 22/04/2026 | 25/08/2026 |
| CE | 2026_recalculo | PCAT | 26/08/2026 | 21/04/2027 |
| SP | 2021 a 2023 | Dados abertos | 04/07/2021 | 03/07/2024 |
| SP | 2024 a 2026 | PCAT | 04/07/2024 | 03/07/2027 |

Conferências do script: TA = BE + CVA + FIN em todas as vigências; total da TE e da TUSD = soma dos itens
(dados abertos); vigências contínuas, sem buraco nem sobreposição. As linhas já existentes não mudam quando
uma vigência é acrescentada.

**Desconto Social nas vigências de 2025.** Os PCATs de 2025 não publicam o Desconto Social, faturado desde
jan/2026. A tarifa é derivada da Residencial sem os itens isentos (CDE, CDE Covid, CDE GD), como em SP. A
regra reproduz a tarifa de aplicação do Mercado Receita do reajuste de 2026 (RJ, jan/2026: faixa 01
810,44 e faixa 02 925,39 R$/MWh; CE, jan e fev/2026: 645,10 e 710,07 R$/MWh). Nas vigências de 2026 vale a
tarifa publicada no PCAT.

## Passo 4b — Acessantes com tarifa própria

Algumas tarifas do PCAT são publicadas por acessante: a TUSDg de cada usina do A2 e a tarifa "Distribuição"
de cada distribuidora conectada. A base não traz o nome do acessante. A tarifa aplicada (receita ÷
quantidade) é comparada com a TUSD de cada acessante do mesmo subgrupo, posto e unidade, cheia ou com 50%
de desconto, e a linha recebe o acessante cuja tarifa coincide. Na TE das permissionárias, a comparação é
com a TE do acessante.

- Quando dois acessantes têm a mesma tarifa (caso comum na Distribuição), o valor da abertura é o mesmo com
  qualquer um deles; a linha recebe o primeiro em ordem alfabética.
- Linha sem quantidade recebe o acessante já identificado na mesma conta contrato.
- Linha sem coincidência fica sem tarifa.

**Cadastro de clientes.** `[RJ]` O cadastro do faturamento (`src/cadastro`, arquivo
`SAMP_Arquivos_Cadastro_Permissionarias_e_Geradoras_<UF>_<AAMM>.csv`) serve só para identificar os clientes.
Nas distribuidoras, o acessante vem do cadastro pela conta contrato (de-para do nome do cadastro para o nome
do PCAT), quando ele existe na tabela de tarifas do subgrupo; aí não é inferência. Nas geradoras, o cadastro
dá o nome da usina na lista de exceções; o acessante continua pela tarifa, porque o nome da usina no PCAT é
escrito de outro jeito. Sem o arquivo do mês, vale o mais recente da pasta (com aviso); sem nenhum, a
identificação é toda pela tarifa.

É uma inferência: toda linha identificada pela tarifa vai para a lista de exceções (Passo 7b). Ficam fora as
do SD e da TE das permissionárias, em que a distribuidora vem identificada na própria fonte, e as das
distribuidoras identificadas pelo cadastro.

## Passo 4c — Classificação dos livres: APE e fonte incentivada

A base não marca o APE (autoprodutor por equiparação) nem o cliente de fonte incentivada. O resultado do
faturamento mostra os dois, conta contrato a conta contrato:

| Classificação | Regra | Por que é seguro |
|---|---|---|
| APE | A tarifa aplicada na energia fora ponta da conta coincide com a tarifa APE da chave (e difere da do livre) | A tarifa APE é a TUSD sem os encargos, um valor que não coincide com nenhum outro do PCAT; na energia fora ponta não há fio, então o desconto de fonte incentivada não a altera |
| Fonte incentivada | A tarifa de demanda aplicada na conta fica abaixo da TUSD cheia da chave (desconto > 2%) | O desconto incide no fio, e a demanda é toda fio; o percentual sai direto (50%, 100%) |

- A conta é avaliada com valores absolutos: num refaturamento, o estorno e a conta nova se anulariam na
  soma com sinal.
- A classificação de fonte incentivada é comparada com a presença de `SUBSCARFI` na conta; divergência é
  informada.
- Desconto fora de 0%, 50% ou 100% vai para a lista de exceções.

A classificação vai para a coluna `Flag Cli.Liv./ Cat.` (`Cliente Livre`, `Cliente Livre APE`, `Cliente
Livre Fonte Incentivada` ou `Cliente Livre APE Fonte Incentivada`) e para a aba `APE_Fonte_Incentivada` da
saída (Nº doc., Cta.contrato, classificação e percentual de desconto). A valorização continua pela chave da
base, e a isenção dos encargos entra no regime APE do Passo 9. `[RJ]` As contas APE são da usina de Angra,
que a ANEEL manda faturar como autoprodutor, com os subsídios, mesmo com a chave do livre (confirmado pelo
faturamento em 30/11/2026). Elas seguem na lista de exceções, com motivo próprio.

## Passo 5 — A quantidade

Energia de kWh para MWh (a tarifa de energia é publicada em R$/MWh); demanda em kW (a tarifa de demanda é
publicada em R$/kW). No livre, a quantidade e a receita vêm na mesma linha.

A energia da TE das permissionárias fica só em `Consumo TE (kWh)` e `Energia com TE (kWh)`, fora do
`TOTAL CONSUMO`: é a mesma energia já faturada como TUSD nas contas filhas (Passo 1).

## Passo 6 — Quais parcelas incidem

| Mercado | Grandeza | TUSD | TE |
|---|---|:-:|:-:|
| Livre (todas as classificações) | energia e demanda | sim | não |
| Geração | demanda (TUSDg) | sim | não |
| Distribuição | energia e demanda | sim | não |
| Suprimento (TE das permissionárias) | energia | não | sim |

Famílias dos itens: as de SP (Fio A, Fio B, Encargos, Perdas, Energia, RI, Outros).

## Passo 7 — Multiplicar: o bloco 1

Para cada linha, cada um dos 37 itens e cada uma das 4 camadas: quantidade × tarifa do item, zero se a
parcela do item não incide. Linha cuja chave não existe na tabela de tarifas não é valorizada: vai para o
fim da saída como `SEM TARIFA`.

## Passo 7b — Associação direta da tarifa e lista de exceções

Uma linha tem **associação direta** quando a chave sai só da base (categoria tarifária + coluna) e a tarifa
aplicada é compatível com a tarifa dessa chave: receita ÷ quantidade entre a TUSD cheia e a TUSD com 100% de
desconto no fio (na TE das permissionárias, a TE da chave). Toda linha fora disso vai para a lista de exceções do mês,
`2-Checks/lista_excecoes/lista_excecoes_<UF>_<ref>.xlsx`:

| Motivo | O que aconteceu | O processo segue com |
|---|---|---|
| `CHAVE SEM TARIFA` | A chave montada não existe no PCAT | A linha fora da conta (`SEM TARIFA`) |
| `RECLASSIFICADA COMO DISTRIBUIÇÃO` | Subclasse `REVENDA` lida como uso da distribuição (exceto SD, TE das permissionárias e contas identificadas pelo cadastro) | Inferência |
| `ACESSANTE INFERIDO PELA TARIFA` | Geradora A2 ou distribuidora: acessante escolhido pela tarifa aplicada | Inferência |
| `TARIFA APLICADA FORA DA FAIXA DA CHAVE` | A receita não é explicada pela tarifa da chave | A chave da base; a diferença vai para a 2ª passada |
| `APE: ISENÇÃO DE ENCARGOS APLICADA (USINA DE ANGRA)` | Conta APE (Passo 4c), conferida contra a faixa da chave APE | A chave da base, com o regime APE do Passo 9 |
| `RECEITA SEM QUANTIDADE` | Não há como conferir a tarifa | Resíduo não ajustável |
| `DESCONTO FORA DE 0%, 50% OU 100%` | Desconto de fonte incentivada atípico na demanda (Passo 4c) | A chave da base |
| `DESCONTO DIFERENTE DO SUBSCARFI` | O desconto pela tarifa difere do informado na base, num documento da conta | A chave da base |

**Conferência do desconto, documento a documento.** Para os livres (exceto APE): desconto pela tarifa =
quantidade × TUSD cheia da chave − receita, somado no documento, contra o `SUBSCARFI` do documento. O
documento é listado quando a diferença, em valor absoluto, supera os dois limites: `TOL_DESCONTO_PCT` do
desconto calculado e `TOL_DESCONTO_MIN_AT_BRL`. Documento sem desconto pela tarifa e com desconto informado
entra se superar o valor mínimo.

Abas do arquivo:

| Aba | Conteúdo |
|---|---|
| `Por_conta` | Uma linha por conta contrato: valores usados pelo processo (`Ctg.tar.`, `ZnTemp.`, `Detalhe`, `Acessante`), o nome do cliente no cadastro, cada um seguido de uma coluna com o sufixo `correto` (fundo cinza claro) para o faturamento preencher; motivo, pista de chave compatível, documentos, receita e observação do faturamento. Coluna "correto" em branco = o valor usado está certo |
| `Detalhe_linhas` | Linha a linha: grandeza, quantidade, receita, tarifa aplicada, chave usada e faixa aceita |
| `Divergencia_desconto` | Contas com divergência de desconto: todos os documentos da conta (para ler o refaturamento com o estorno e a conta nova), com tipo de fatura, valor total, desconto pela tarifa, desconto informado e diferença. As três primeiras linhas descrevem a tolerância usada |

A coluna `Chave compatível (pista)` sugere outra chave do PCAT do mesmo subgrupo e posto cuja faixa explica
a tarifa aplicada (por exemplo, a tarifa APE). É uma pista para o faturamento: o processo não troca a chave
sozinho.

## Passo 8 — Agrupar

Uma linha da saída por grupo, com as chaves de grupo de SP: classe principal + categoria tarifária + operação
principal + mercado + classe/subclasse + chave + tipo de faturamento. Correspondência com a base:

| Coluna da saída | Origem na base SAMP LV |
|---|---|
| `Operação principal` | `Código Arquivo` |
| `Classe/Sub-classe` | `ZnTemp.` |
| `Grp.estatísts.quant.`, `Grp.estatísts.mont.` | Nomes das colunas de quantidade e de receita |
| `Qtd. Cta.contrato` | Contas contrato do grupo, contando todas as ocorrências (a soma bate com as listas da base) |
| `Flag Cli.Liv./ Cat.` | Mercado e classificação do Passo 4c |

Não há faixas de benefício social nos livres; as colunas da Tarifa Social ficam zeradas.

## Passo 9 — O bloco 2

| Etapa | Regra |
|---|---|
| APE | Contas APE do Passo 4c (`[RJ]` usina de Angra): sai do bloco 1 a quantidade × (tarifa do livre − tarifa APE), item a item e camada a camada, só nos itens da TUSD em que as duas diferem (encargos isentos: CDE, PROINFA e CDE CONTAS, PRORET 7.1, §18, III). Mesma regra de SP; aqui a isenção vem embutida na tarifa aplicada, não em linhas próprias. `[RJ]` out/2026: −0,33 MR$ |
| 1ª passada — desconto de fonte incentivada | Livres do grupo A e geradoras (regime `fio`): a diferença entre o bloco 1 e a receita é aplicada só no Fio A e no Fio B, com desconto limitado a [0%, 100%] |
| 2ª passada | O que sobra é distribuído proporcionalmente entre todos os itens do grupo, até o total igualar a receita. Distribuidoras e TE das permissionárias (regime `uniforme`) só têm esta etapa |

O tamanho da 2ª passada é o indicador de qualidade do processo (`[RJ]` out/2026: 0,004 MR$ líquida). A 1ª passada dos livres de fonte
incentivada é comparada, por categoria tarifária, com o `SUBSCARFI`.

## Passo 10 — Conferências

| Conferência | O que garante |
|---|---|
| Bloco 2 = receita, grupo a grupo | A abertura fecha no faturado |
| TA = BE + CVA + FIN no bloco 2 | As camadas continuam coerentes depois da 2ª passada |
| Tarifável + não tarifável = `TOTAL_FAT` da base | Nenhum real se perdeu no desdobramento |

Grupos com receita e bloco 1 zerado (receita sem quantidade) não têm item para receber a receita: ficam como
resíduo não ajustável, informado.

---

# Parte II — Clientes cativos (base SAMP de documentos)

Em desenvolvimento, em scripts próprios (README, seção 4.1). Base: `zisu_t_samp_m_dt`, um registro por
documento, com energia e receita por posto, demanda e ultrapassagem, SCEE, bandeira e tributos. O subgrupo
SAMP identifica as faixas da Tarifa Social (67: até 80 kWh; 68: acima de 80 kWh), classificando o documento
inteiro. Regras já definidas:

- Extração (29/11/2026): só os demais BT agrupados (tipo de arquivo, classe, modalidade, subgrupo e data do
  documento); GD, AT, refaturamento, baixa renda, consumo próprio e sem grandeza tarifável documento a
  documento.
- Não tarifáveis (30/11/2026): UD/ER = ultrapassagem de demanda (a base não traz energia reativa); Outros =
  `total_fat` − todas as colunas (CIP, parcelamentos, juros, multas, serviços), até a área explicar a
  composição.
- O não explicado fica como está até a área concluir os ajustes nas bases (30/11/2026).

---

## Passo 15 — Gerar a planilha

`1-Entrega/pxq/pxq_<UF>_<ref>.xlsx`, com as abas e colunas de SP:

| Aba | Conteúdo |
|---|---|
| `Leia-me` | O que cada aba contém e onde é usada |
| `Componentes` | Os 37 itens na TA, blocos 1 e 2, totais do bloco 2 por camada |
| `Familias` | As sete famílias, nas 4 camadas, blocos 1 e 2 |
| `Componentes_BE` | Os itens na base econômica, com os totais por camada dos dois blocos |
| `Nao_tarifaveis_linha` | Cada linha não tarifável da base |
| `Lotes_sem_calendario` | Mantida pelo layout de SP; vazia enquanto a base não trouxer o lote |
| `APE_Fonte_Incentivada` | Documentos dos livres classificados como APE e/ou fonte incentivada (Passo 4c) |

Diferenças de conteúdo em relação a SP: `Source` = SAMP (base SAMP LV) ou SD (SD e TE das permissionárias),
como em SP (BW ou SD); `Qtd. Cta.contrato` no lugar de
`Linhas de origem`; `Flag Cli.Liv./ Cat.` com a classificação do Passo 4c, além de GERAÇÃO, DISTRIBUIÇÃO e SUPRIMENTO.

## Passo 16 — Saída para a Regulação

`1-Entrega/pxq_regulacao/PxQ_regulacao_<UF>_<ref>.xlsx`, uma aba, com as linhas e colunas de SP: identificação,
quantidades (energia com TUSD, energia com TE, demanda), receita e a entrega (bloco 2) item a item nas camadas
BE, CVA e FIN. A coluna `Covid Migrantes` é mantida pelo layout.

## Vocabulário

O de SP vale aqui. Termos de CE e RJ:

| Termo | Significado |
|---|---|
| SAMP LV | Extração do sistema comercial com os clientes livres, geradoras e distribuidoras, um registro por documento |
| `Ctg.tar.` | Categoria tarifária do documento (ex.: `A4_LVVD` = A4 livre Verde; `A3_GER` = geradora A3) |
| `ZnTemp.` | Subclasse do cliente no sistema comercial |
| `SUBSCARFI` | Desconto de fonte incentivada concedido no documento (carga) |
| `REVENDA` | Subclasse das outras distribuidoras conectadas à rede (uso da distribuição) |
| SD | Planilha do suprimento a outras distribuidoras faturado fora da base SAMP LV (`[RJ]` Elektro) |
| TE das permissionárias | TE da energia comprada pelas permissionárias, faturada na conta pai; a TUSD é faturada nas contas filhas |
| Associação direta | Tarifa obtida só pelos campos da base e compatível com a receita faturada |
| Lista de exceções | Arquivo mensal com as contas sem associação direta ou com divergência de desconto |
