# Procedimento P × Q (Enel CE e Enel RJ): como o faturamento vira abertura por item tarifário

Manual gerencial do notebook `3-Py/1-Entrega/02_Abertura_PxQ_livres.ipynb`. Cada seção corresponde a um passo e explica o
que ele faz e por que faz. A ideia geral (bloco 1 = quantidade × tarifa homologada; bloco 2 = descontos
regulatórios + não explicado, fechando com a receita) está no [README comum](../../../../common/README.md), seção 2, e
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
| `DIR_SD`, `ABA_SD` | Pasta do SD e aba do mês (`<mmm><aa>`, ex.: `out26`), montada a partir de `REFERENCIA`; só os arquivos `SD <UF> *.xlsx` da distribuidora |
| `DEFASAGEM_SD_MESES` | O SD fatura em M o consumo de M−1: tarifa do mês de consumo (1) |
| `DIR_TE_PERM`, `PADRAO_TE_PERM` | Pasta e nome do arquivo da TE das permissionárias (`<AAAAMM>_TE_<UF>_permissionarias*.xlsx`) |

Os caminhos seguem o nome padrão de cada arquivo: base padronizada `src/LV/padronizado/LV_<UF>_<AAAA-MM>.parquet`
(Passo 1), Informe de
Gestão em `2-Checks/Informe_Gestao` (localizado por `3-Py/lib/informe_gestao.py`, que reconhece os nomes do CE e do
RJ), tarifas em `common/tbl/tarifas/tarifa_long.csv`.

## Passo 1 — Ler a base e conferir o recebimento

**Padronização das entregas (`3-Py/1-Entrega/01_prepara_base_livres.py`, antes do notebook).** A base SAMP LV chega
em formatos diferentes: um arquivo por mês (`<MM>.<AAAA>_SAMP_<UF> LV.XLSX`) ou vários meses num arquivo, uma aba
por mês (`<UF> LV jan26 a set26.xlsx`, abas `<mmm><aa>`). O script lê todos os arquivos de `src/LV` e grava uma
base por distribuidora e mês (`src/LV/padronizado/LV_<UF>_<AAAA-MM>.parquet`):

- distribuidora pelo nome do arquivo (`CE` ou `RJ`); mês pelo nome da aba ou, no arquivo de uma aba, pelo nome do
  arquivo;
- nomes das colunas no layout: sem o prefixo `ZISU_T_SAMP_M_LV-` e com os nomes técnicos do SAP trocados
  (`OPBEL` → `Nº doc.`, `VKONT` → `Cta.contrato`, `TARIFTYP` → `Ctg.tar.`, `TEMP_AREA` → `ZnTemp.` etc.; `[RJ]`
  jul/2026); colunas fora do layout descartadas e informadas (`[CE]` fev e ago/2026: colunas `Moeda`, uma com
  fórmula); falta de coluna do layout interrompe a aba;
- a aba só vale se o mês da maioria das datas dos documentos for o mês da aba (`[CE]` a aba `mar26` traz os
  documentos de fev/2026 e foi descartada, P29);
- o mesmo mês em duas entregas: vale o arquivo mais recente, com aviso. Resumo em
  `src/LV/padronizado/preparacao_resumo.csv`.

Na leitura (e já na padronização):

- Só entram as linhas com número de documento (`Nº doc.`); linhas de totalização ou de conferência
  escritas na planilha ficam de fora (`[CE]` out/2026: 8 linhas de notas e totais no fim do arquivo).
- `Nº doc.`, `Código Arquivo` e `Cta.contrato` podem vir como texto (`[RJ]`, `05`) ou como número (`[CE]`, `5`):
  são lidos como texto, e o `Código Arquivo` recebe o zero à esquerda.
- Cada linha guarda o número da linha no Excel e o arquivo / aba de origem, para rastrear qualquer valor.
- O tipo de faturamento vem do `Código Arquivo`: 05 = faturamento (FAT), 06 = refaturamento (REFAT).
  Código fora desse de-para interrompe o processamento.
- **TE das permissionárias.** Documentos de outras distribuidoras (subclasse `REVENDA`) com receita de energia e
  sem energia nem demanda são a TE da energia comprada pelas permissionárias (confirmado pelo faturamento em
  30/11/2026). O documento fica na base com a receita, os tributos, a bandeira e o `TOTAL_FAT`; a receita de
  energia passa para a coluna da TE de suprimento (`RECEITA_TE_SUPRIMENTO`). Do arquivo do mês
  (`src/TE_PERMISSIONARIAS`) vem só a energia de cada documento (`CONS_TE_SUPRIMENTO`, pelo número do documento)
  e o mês de consumo (coluna "Válido desde"), para valorizar a receita pela TE de suprimento. `[RJ]` A TE é
  faturada na conta pai e a TUSD nas contas filhas; a energia do pai é a dos filhos menos o volume do PROINFA
  definido mensalmente. Por isso, essa energia não é somada de novo (Passo 5). Sem o arquivo, a receita da TE
  fica sem energia e vai para o não explicado, com aviso. Até 14/12/2026 o documento do arquivo entrava como um
  documento novo, e o `TOTAL_FAT` da TE era contado duas vezes.
- **SD.** Cada aba do mês vira um documento (`Source` = SD), uma linha por item da fatura: TUSD ponta e fora
  ponta (kWh), demanda ponta e fora ponta (kW) e energia reativa excedente (só a receita, em
  `RECEITA_REATIVO`). Tipo de item fora do
  de-para interrompe o processamento. Sem a aba do mês, a Parte I segue só com a base SAMP LV, com aviso.

**Conferência com o Informe de Gestão.** A meta é fechar o total de energia e o de receita. A abertura por
classe é informada, mas não é meta: a origem da base do Informe não é conhecida, e a energia e a receita podem
ser fechadas em separado. Tolerância de 1%.

- Energia: SAMP LV + SD, ponta + fora ponta, contra "Consumo Faturado (Livres)" (aba `2.1_Consumo Faturado`,
  coluna Total). A energia da TE das permissionárias fica fora.
- Receita com tributos: total faturado (`TOTAL_FAT`) da base SAMP LV, sem o SD, contra a receita dos livres
  (aba 3.2). Os livres fecham no total faturado (Passo 7c). `[RJ]` menos o ICMS DEVEC da tabela do Informe
  (aba 4.1), que o Informe exclui.

| out/2026 | Energia (MWh) | Receita com tributos (MR$) |
|---|---|---|
| `[CE]` P × Q × Informe | 386.829 × 385.752 (+1.077, o Uso da Distribuição, que o Informe do CE não traz nos livres) | 91,28 × 86,74 (+4,54) |
| `[RJ]` P × Q × Informe | 361.719 × 361.861 (−142) | 135,53 × 143,09 (−7,56) |

Na receita, a diferença fica como diferença base × Informe. O Informe parece acompanhar o `TOTAL_FAT`, cuja
composição além das colunas da base só será conhecida com as faturas (P28).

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
- energia reativa excedente (`RECEITA_REATIVO`): só quando vem explícita, nos itens do SD. A base SAMP LV não
  traz energia reativa: nela, o UD/ER é só a ultrapassagem de demanda.

A Soma das Receitas é a soma dessas colunas. A soma das linhas a reproduz centavo a centavo.

`[Livres]` O P × Q fecha no **total faturado**, não na Soma das Receitas (decisão de 11/12/2026, implementada em
14/12/2026). As duas faturas recebidas mostraram que o total faturado é reconciliável item a item: ele é a Soma das
Receitas menos os subsídios creditados (que não estão nos campos de receita), mais o ICMS DEVEC, mais as cobranças
fora da tarifa e menos as retenções. Os créditos entram na receita das linhas e o ICMS DEVEC e `Outros` viram
linhas não tarifáveis no Passo 7c. `Outros` **pode ser negativo** — positivo é cobrança fora da tarifa (CIP,
consumo reativo excedente), negativo é retenção de tributos federais ou devolução ao cliente. A base não permite
separar as duas naturezas, por isso é uma linha só.

`[Cativos]` Segue a regra de 02/12/2026: a receita é a soma das colunas e o `total_fat` não entra (P16).

## Passo 3 — Montar a chave tarifária

A chave é a de SP: `SUBGRUPO + MODALIDADE + CLASSE + SUBCLASSE + DETALHE + ACESSANTE + POSTO + UNIDADE`, sem
separador.

| Atributo | Regra |
|---|---|
| Subgrupo | Parte da `Ctg.tar.` antes do `_` (`A3A` → A3a) |
| Modalidade | Sufixo da `Ctg.tar.`: `LVAZ` → Azul, `LVVD` → Verde, `GER` → Geração. `AZ` e `VD` (sem `LV`, categorias de cativo) → Azul e Verde: aparecem no uso da distribuição (`[CE]` out/2026: `A4_AZ`, 2 documentos `REVENDA`); fora da `REVENDA`, o notebook avisa |
| Classe, subclasse, detalhe | Não se aplica (o grupo A não diferencia) |
| Acessante | Não se aplica; geradoras A2 e distribuidoras recebem o acessante no Passo 4b |
| Posto | `E` (energia) ou `D` (demanda) + `P`, `FP`, `INT` ou vazio; geradoras têm demanda única (`D`) |
| Unidade | MWh (energia) ou kW (demanda) |

**Subclasse `REVENDA` = uso da distribuição.** São outras distribuidoras conectadas à rede. A categoria é
`A*_LVAZ` (`[CE]` também `A4_AZ`), mas a receita é a tarifa "Distribuição" do PCAT. Essas linhas recebem a modalidade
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

**Tarifa do mês.** A base não traz data de leitura nem mês de referência de cada documento. O AT é lido nos
primeiros dias do mês: a conta do mês M é o consumo do mês civil M−1, e a tarifa pondera as vigências pelos dias
de M−1 (`DEFASAGEM_LV_MESES`; decisão de 03/12/2026, que substitui a tarifa do mês contábil). A regra foi
conferida pela tarifa aplicada na energia fora ponta, que não tem desconto de fonte incentivada: `[RJ]` abr/2026,
17/31 = 0,548 na tarifa nova em 98,7% dos documentos, qualquer que seja a data do documento (mar/2026: 0); `[CE]`
mai/2026, 9/30 = 0,30 em 100% dos documentos (abr/2026: 0). Comparada com a regra antiga e com duas alternativas
(régua por subgrupo, regra de SP de 01/10/2026; ciclo de 30 dias até a data do documento), é a que deixa a menor
não explicado nos meses de reajuste (`2-Checks/proporcional/comparacao_2a_passada.csv`; `[RJ]` abr/2026: 9,89 MR$ pela
regra antiga, 0,20 pela nova). Como a ponderação é linear, TA = BE + CVA + FIN continua exata. O SD usa a mesma
regra (`DEFASAGEM_SD_MESES`; `[RJ]` abr/2026 foi faturado com 54,8% da tarifa de 2026, o peso de mar/2026); a TE
das permissionárias, a data do próprio arquivo. A classificação APE / fonte incentivada (Passo 4c) compara a
tarifa cobrada com a tarifa do mês de consumo de cada conta; pela tarifa do mês contábil, no mês de reajuste,
quase todas as contas pareciam ter desconto. Na tabela de tarifas do notebook, essas chaves levam o mês como prefixo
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
faturamento em 30/11/2026). `[CE]` out/2026: nenhuma conta APE.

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

## Passo 7b — Associação direta da tarifa, inferências e lista de exceções

Uma linha tem **associação direta** quando a chave sai só da base (categoria tarifária + coluna) e a tarifa
aplicada é compatível com a tarifa dessa chave: receita ÷ quantidade entre a TUSD cheia e a TUSD com 100% de
desconto no fio (na TE das permissionárias, a TE da chave).

O que o processo infere e explica a receita fica aberto no P × Q, na coluna `Inferência` (por exemplo: fonte
incentivada reconhecida pela tarifa, desconto fora de 0%, 50% ou 100%, subclasse `REVENDA` lida como uso da
distribuição, acessante identificado pela tarifa ou pelo cadastro). Cada inferência é de um de dois tipos:
regra de faturamento (não precisa de confirmação) ou a confirmar com o faturamento. Os tipos e a lista completa,
de livres e cativos, estão na seção [Inferências](#inferências-livres-e-cativos).

A lista de exceções do mês, `2-Checks/lista_excecoes/excecoes_livres_<UF>_<ref>.xlsx`, tem o mesmo formato da dos
cativos:

| Aba | Conteúdo |
|---|---|
| `Leia-me` | As abas, os dois tipos de inferência e as inferências do processo (o que significa e como é identificada), pelo catálogo `3-Py/lib/inferencias.py` |
| `Resumo` | Por motivo de não explicado e por inferência: linhas, documentos, receita tarifável, diferença líquida e em módulo (MR$) |
| `Docs não explicado` | Só os documentos que geram não explicado, acima de R$ 1: `CHAVE SEM TARIFA`, `RECEITA SEM QUANTIDADE`, `TARIFA APLICADA FORA DA FAIXA DA CHAVE`; com a tarifa implícita, o valor pela tarifa e o detalhe da faixa da chave |
| `Inferências` | Só as inferências a confirmar: acessante identificado pela tarifa e desconto de fonte incentivada inferido pela tarifa sem subsídio informado na base (`Detalhe`: desconto pela tarifa em R$) |

`[CE]` out/2026: 76 documentos geram não explicado (0,43 MR$ em módulo, 0,03 MR$ líquido); 58 documentos a
confirmar (2 de acessante, 56 de desconto sem subsídio informado, 8,11 MR$ de receita tarifável).

## Passo 7c — Créditos da Base de Subsídios e fechamento no total faturado

Os **livres fecham no total faturado** (`TOTAL_FAT`): é o que o Informe de Gestão dos livres acompanha, e ele traz
receita que não está em coluna nenhuma da base (decisão de 11/12/2026, implementada em 14/12/2026). Os **cativos
seguem fechando na soma das colunas de receita**, que é a referência do Informe para eles.

Dois subsídios estão no total faturado e não nas colunas de receita: a energia foi cobrada pela tarifa cheia e o
subsídio veio como crédito na fatura do mês seguinte. É a regra: o crédito do mês se refere ao mês anterior e
entra nos grupos do mês corrente. A Base de Subsídios usada é a da referência (`src/subsidios`,
`<UF>_<tipo>_<referência>.csv`, nomeada pelo mês de aplicação, P37).

| Crédito | Regra | Onde aparece |
|---|---|---|
| Isenção APE | Energia alocada no arquivo de autoprodutor × (tarifa do livre − tarifa APE), item a item; primeiro na ponta, o resto na fora ponta; sem limite ao consumo do mês (conferido na fatura `702000811180`) | A receita da linha cai pelo valor sem tributos e o bloco 2 tira o mesmo valor dos itens (Passo 9). Os tributos do crédito viram linhas negativas de ICMS, PIS e COFINS |
| Fonte incentivada | Percentual do arquivo × fio (PRORET 7.1, §38), só nas contas sem `SUBSCARFI` e cobradas pela tarifa cheia; sem tributos | A receita da linha cai e o desconto de fonte incentivada absorve no Fio A e Fio B |

Os tributos do crédito de autoprodutor usam o fator tributos ÷ (receita + `SUBSCARFI`), mediana da categoria
tarifária (mediana dos livres quando a categoria tem menos de 20 contas): a receita da base vem sem o desconto de
fonte incentivada, mas os tributos são calculados antes dele.

Depois, o que está no total faturado sem coluna de receita vira linha não tarifável:

| Linha | O que é |
|---|---|
| ICMS DEVEC (`ICMS_DEVEC`) | Documentos só com `TOTAL_FAT`, sem quantidade, receita ou tributo (P7). Na consolidação, vai para a coluna ICMS |
| Outros (`OUTROS`) | O que sobra do `TOTAL_FAT` de cada documento: CIP e reativo excedente (positivo), retenção de tributos federais ou devolução ao cliente (negativo). Uma coluna só, pode ser negativa: a base não separa as naturezas |

Indicador: `Outros` em valor absoluto ÷ total faturado mede o que não está atribuído a nenhuma parcela nomeada;
o líquido pode ficar perto de zero com erros de sinais opostos. `[RJ]` out/2026: 2,38 MR$ líquido e 12,95 MR$ em
valor absoluto (7,8% do total faturado), com 10,23 MR$ de isenção APE sem tributos (3,81 MR$ de tributos do
crédito), 3,08 MR$ de crédito de fonte incentivada e 21,90 MR$ de ICMS DEVEC.

---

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

## Passo 9 — O cálculo: o bloco 2

O cálculo é feito **documento a documento** (decisão de 14/12/2026, base única cliente a cliente): o desconto de
fonte incentivada e o não explicado de cada fatura fecham na receita da própria fatura. Os grupos (Passo 8) somam
os seus documentos, de modo que todas as saídas por grupo são a soma da base cliente a cliente (Passo 11).

| Etapa | Regra |
|---|---|
| Isenção APE | Duas origens, na mesma coluna (`Isenção autoprodutor – APE`): `[RJ]` Angra, identificada pela tarifa APE aplicada (Passo 4c), com a isenção já na receita; e os autoprodutores da Base de Subsídios, cujo crédito entra na receita no Passo 7c. Nos dois casos sai do bloco 1, item a item e camada a camada, a quantidade × (tarifa do livre − tarifa APE): `TUSD Subsidio`, `TUSD_CDE`, `TUSD_CDE_COVID`, `TUSD_PROINFA` e `TUSD_PeD`. `[RJ]` vigência 2026: A2 e A3 87,96; A3a e A4 134,41; AS 165,38 R$/MWh, igual nos dois postos |
| Desconto de fonte incentivada | O que separa o bloco 1 da receita do documento é absorvido só pelo Fio A e Fio B (PRORET 7.1, §38). Inclui o desconto que já vem na receita (`SUBSCARFI`) e o crédito da Base de Subsídios das contas sem `SUBSCARFI`, que entra na receita no Passo 7c |
| Não explicado | O que sobra no documento é distribuído proporcionalmente entre todos os itens das suas linhas, até o total igualar a receita do documento. Documento sem valor pela tarifa fica com a receita como receita sem item tarifário. Distribuidoras e TE das permissionárias (regime `uniforme`) só têm esta etapa |

O tamanho do não explicado é o indicador de qualidade do processo (out/2026: `[CE]` 0,03 MR$ líquido, 0,11 MR$ bruto;
`[RJ]` 0,001 MR$ líquido). O desconto de fonte incentivada é comparado, por categoria tarifária, com o subsídio informado na base
(`SUBSCARFI` + `SUBSGERFI`), tolerância de 0,1 MR$:

| out/2026 (MR$) | desconto de fonte incentivada | Informado | Diferença |
|---|---|---|---|
| `[CE]` livres | 19,75 | 16,81 | 2,94 |
| `[CE]` geração | 2,90 | 0,00 | 2,90 |
| `[RJ]` livres | 31,52 | 31,47 | 0,05 |
| `[RJ]` geração | 0,59 | 0,00 | 0,59 |

A geração não tem subsídio informado na base.

## Passo 10 — Conferências

| Conferência | O que garante |
|---|---|
| Bloco 2 + receita sem item tarifário = receita, documento a documento (Passo 11) e no total | A abertura fecha no faturado |
| `[Livres]` Bloco 2 + `Outros` = total faturado | A fatura fecha de ponta a ponta |
| Abatimento ≤ receita do item | Nenhum desconto supera o que foi cobrado no item |
| TA = BE + CVA + FIN no bloco 2 | As camadas continuam coerentes depois do não explicado |
| Tarifável + não tarifável = receita da base (soma das colunas) | Nenhum real se perdeu no desdobramento |

Documentos com receita e bloco 1 zerado (receita sem quantidade) não têm item para receber a receita: ficam como
receita sem item tarifário, informada. Um documento pode ter linhas em mais de um grupo (por exemplo, faixas da
Tarifa Social nos cativos); por isso o fechamento vale por documento e no total, não grupo a grupo.

## Passo 11 — Base cliente a cliente (base única)

Decisão de 14/12/2026: uma única fonte cliente a cliente, da qual saem todos os demais relatórios. São dois
arquivos com o mesmo layout (`3-Py/lib/base_por_fatura.py`), que se empilham numa tabela só:
`1-Entrega/parquet/<UF>_<ref>/livres_por_fatura.parquet` (notebook, Passo 11) e `cativos_por_fatura.parquet`
(`04_pxq_cativo.py`, Passo 11). Uma linha por documento (fatura) × dimensões do Mercado Receita × tipo de linha.
Os cativos do demais BT entram agrupados (sem número de documento, com a quantidade de documentos).

| Bloco | Colunas |
|---|---|
| Identificação | `Processo` (Livres, Cativos), `Base` (1 Livres, 2 AT cativo, 3 GD, 4 Baixa renda, 5 Demais cativos), `Source`, `Distribuidora`, `Documento`, `Conta contrato` (só livres), `Origem` (DOCUMENTO ou AGRUPADO), `Qtd. documentos`, `Subconjunto` (cativos), `Tipo de linha` |
| Dimensões do Mercado Receita | `TipoMercado`, `Modalidade`, `Subgrupo`, `Classe`, `Subclasse`, `Detalhe`, `Agente`, `Posto`, `OPÇÃO`, `AnoMes`, `Inferência` |
| Quantidades | `D` (kW), `TUSD_E` e `TE_E` (MWh) |
| Receita | `RECEITA DE FORNECIMENTO` (R$) |
| Cálculo (linhas tarifáveis, R$) | `Valor à tarifa de aplicação`, `Valor tarifa homologada`, `Desconto Tarifa Social`, `Desconto irrigação e aquicultura`, `Isenção autoprodutor – APE`, `Desconto fonte incentivada`, `Não explicado`, `Receita sem item tarifário` |
| Itens | As colunas do Mercado Receita (BE, `CVA_*`, `FinCT_*`), pelo `tbl/de_para_pxq_mr.csv`, no valor à tarifa de aplicação |

Tipos de linha: `Tarifável` (com o cálculo e os itens) e, só com a receita, `ICMS`, `PIS`, `COFINS`, `ICMS DEVEC`,
`Bandeira`, `UD/ER`, `CNR`, `Sem tarifa` e `Outros`.

Em cada linha tarifável: valor tarifa homologada + descontos + isenção APE + não explicado + receita sem item
tarifário = valor à tarifa de aplicação + receita sem item tarifário; os itens somam o valor à tarifa de
aplicação. Em cada documento, o cálculo soma a receita das suas linhas tarifáveis.

Conferências (bloqueantes): a base inteira soma o total faturado (livres) ou a soma das receitas (cativos); as
linhas tarifáveis somam o `regulacao_mr` coluna a coluna, e o desconto de fonte incentivada, a isenção APE e o não
explicado somam os dos grupos. A consolidação (Passo 17) repete a conferência antes de gerar o Excel.

`[RJ]` out/2026: livres 20.247 linhas e 4.908 documentos (165,39 MR$ = total faturado); cativos 3.935.034 linhas
(726,62 MR$ = soma das receitas). O P × Q dos livres em Excel, fatura a fatura, sai do
`3-Py/2-Checks/pxq_por_fatura_xlsx.py`; os cativos passam do limite de linhas do Excel.

---

# Parte II — Clientes cativos (base SAMP de documentos)

Em desenvolvimento, em scripts próprios (README, seção 4.1). Base: `zisu_t_samp_m_dt`, um registro por
documento, com energia e receita por posto, demanda e ultrapassagem, SCEE, bandeira e tributos. O subgrupo
SAMP identifica as faixas da Tarifa Social (67: até 80 kWh; 68: acima de 80 kWh), classificando o documento
inteiro. Regras já definidas:

- Extração (29/11/2026): só os demais BT agrupados (tipo de arquivo, classe, modalidade, subgrupo e data do
  documento); GD, AT, refaturamento, baixa renda, consumo próprio e sem grandeza tarifável documento a
  documento.
- Não tarifáveis: UD/ER = ultrapassagem de demanda (a base não traz energia reativa), bandeira e tributos. A
  receita da base é a soma das colunas; o `total_fat` não entra (02/12/2026). O que ele traz além das colunas
  (CIP, parcelamentos, juros, multas, serviços?) só será conhecido com as faturas (P16).
- O não explicado fica como está até a área concluir os ajustes nas bases (30/11/2026).
- Preparação da base (`03_prepara_base_cativo.py`): localizada pela distribuidora e pelo mês no nome do arquivo, em
  qualquer padrão (`<UF>_FAT_Cativo_<AAAA>.<MM>.csv`, `<UF>_<AAAAMM>_SAMP_M_DT_*.zip`), ou o zip mais recente da TI;
  o separador decimal (vírgula ou ponto) é detectado no próprio arquivo; o mês é sempre conferido em `data_yyyymm`.
- Tarifa proporcional (03/12/2026): no faturamento, as vigências são ponderadas pelos dias do ciclo de leitura
  (REN 1.000, art. 173, § 2º). Grupo A: mês civil anterior ao mês contábil, como nos livres. BT: `DIAS_CICLO_BT` (30)
  dias até a data do documento. Um ciclo com duas vigências vira uma vigência própria
  (`2026_reajuste 24/30 + 2026_recalculo 6/30`), com as tarifas ponderadas pelos dias; no mês sem mudança de
  vigência nada muda. Conferido pela tarifa implícita no `[CE]` em ago e set/2026 (recálculo de 26/08, TE do B1
  cerca de −19%): A4 Verde fora ponta com o mesmo peso de agosto em todo documento de setembro; B1 com o peso da
  tarifa nova crescendo com a data do documento, como o ciclo prevê. não explicado líquido dos cativos, `[CE]` ago e
  set/2026: 9,81 e 23,85 MR$ pela vigência da data do documento (regra antiga); 5,97 e 9,24 pelo ciclo.
  Refaturamento sem mudança (vigência identificada pela tarifa).
- Chave pela tarifa (02/12/2026): demanda cadastrada numa chave de consumo (ex.: A4 Verde) e cobrada pela tarifa
  de demanda de geração (TUSDg) do mesmo subgrupo, a 1%, é valorizada pela chave de geração. A tarifa cobrada
  sai da receita ÷ demanda, documento a documento. É inferência a confirmar (erro de cadastro ou de cobrança):
  out/2026, CE 551 e RJ 266 documentos. Na energia o caso não ocorre (conferido no faturamento regular).
- CNR / TOI (10/12/2026): a fatura complementar de consumo não registrado (REN 1.000, art. 595), emitida depois
  do Termo de Ocorrência e Inspeção (TOI, art. 591), cobra o custo administrativo da inspeção (art. 597; item XVI
  da Tabela 5 das REH, em [`tbl/servicos_cobraveis.csv`](../../tbl/servicos_cobraveis.csv)), sem tributos. É por
  ele que o documento é identificado: no `total_fat` menos as receitas de energia e demanda, a bandeira e os
  tributos sobra exatamente esse valor (conferido a R$ 0,01, em qualquer ligação e vigência da tabela). Esses
  documentos formam o subconjunto 8, em parquet próprio (README, seção 4.1), e ficam fora da valorização pela
  tarifa do mês, do desconto da Tarifa Social e do não explicado: a energia recuperada é de vários meses, e a tarifa
  do mês não a explica. A receita vai para a linha `CNR` (tipo de faturamento CNR), com os não tarifáveis, e a
  energia faturada entra na coluna CONSUMO dessa linha e na conferência do Informe de Gestão. Inferência pela
  base, regra de faturamento. Documentos e receita por mês: `[CE]` 3.357, 2.657 e 2.708 (5,6, 7,2 e 6,6 MR$) em
  ago, set e out/2026; `[RJ]` 2.764, 5.507 e 3.301 (7,0, 7,3 e 7,5 MR$). TOI de inspeção anterior a 2025 não é
  identificado enquanto a tabela não tiver as REH anteriores.
- Nas listas de exceções, os códigos SAMP aparecem pela descrição do de-para (`src/de-para_samp/de_para_samp.xlsx`,
  lido por `3-Py/lib/de_para_samp.py`): tipo de arquivo, subgrupo tarifário e classe de consumo.
- Inferências dos cativos: seção [Inferências](#inferências-livres-e-cativos). A lista de exceções
  (`excecoes_cativo_<UF>_<ref>.xlsx`) tem as mesmas abas da dos livres, com a `Leia-me`; na aba `Inferências`, AT
  fatura a fatura e BT agrupado (documentos em `inferencias_cativo_<UF>_<ref>.parquet`).

---

## Passos 15 e 16 — Gravar as saídas

Parquet em `1-Entrega/parquet/<UF>_<ref>/`, um arquivo por tabela, com as colunas de SP e as mesmas colunas nos
livres (`livres_<tabela>`) e nos cativos (`cativo_<tabela>`):

| Tabela | Conteúdo |
|---|---|
| `componentes` | Os 37 itens na TA, blocos 1 e 2, totais do bloco 2 por camada, com `Tipo de mercado (MR)` e `Inferência` |
| `componentes_be` | Os itens na base econômica, com os totais por camada dos dois blocos |
| `familias` | As sete famílias, nas 4 camadas, blocos 1 e 2 |
| `nao_tarifaveis` | Não tarifáveis agrupados, com a linha `CNR` e a energia (kWh) das linhas que a têm (CNR e linhas sem tarifa) |
| `regulacao` | Entrega item a item nas camadas BE, CVA e FIN, no layout de SP |
| `regulacao_mr` | Entrega no formato do Mercado Receita (OPÇÃO LIVRE, LIVRE APE, GERAÇÃO, DISTRIBUIÇÃO; Detalhe APE ou fonte incentivada; Agente = acessante), colunas pelo `tbl/de_para_pxq_mr.csv` |
| `conferencia_informe` | Energia e receita por classe, P × Q × Informe de Gestão |
| `controle` | Uma linha: totais dos blocos, conferências, subsídio, Informe de Gestão (`CONFERENCIAS_OK`, `SUBSIDIO_OK`, `INFORME_OK`). Os nomes internos dos campos (`AJUSTE_1A_PASSADA_BRL`, `AJUSTE_2A_PASSADA_BRL`) foram mantidos: desconto de fonte incentivada e não explicado |
| `por_fatura` | A base cliente a cliente (Passo 11): `livres_por_fatura.parquet` e `cativos_por_fatura.parquet` |

O Excel sai só na consolidação (Passo 17), quando livres e cativos do mês estiverem processados.

## Passo 17 — Consolidação do mês (Excel)

`3-Py/1-Entrega/05_consolida_pxq.py <UF> <AAAA-MM>` junta livres e cativos (empilhados, coluna `Source`) e gera os
mesmos produtos de SP:

| Arquivo | Conteúdo |
|---|---|
| `1-Entrega/pxq/pxq_<UF>_<ref>.xlsx` | Leia-me, Resumo (quadro do README, seção 5.1, por processo e total), Componentes, Componentes_BE, Familias, Nao_tarifaveis_linha, Conferencia_Informe e Controle |
| `1-Entrega/pxq_regulacao/PxQ_regulacao_<UF>_<ref>.xlsx` | PxQ_regulacao (bloco 2 em BE, CVA e FIN) e Regulacao_MR (formato do Mercado Receita) |
| `1-Entrega/receita_faturada/receita_faturada_<UF>_<ref>.xlsx` | Layout Receita Faturada (modelo `common/tbl/modelo/De-Para_Modelo_PyC_sugerido.xlsx`, cópia do de SP), em R$ mil, com a aba Conferencia |

**Bloqueio.** Nenhum Excel é gerado, e o motivo é listado, se faltar alguma tabela de um dos dois processos, se a
tabela `controle` de algum deles não tiver `CONFERENCIAS_OK` ou se as tabelas de um processo forem de execuções
diferentes.

**Layout Receita Faturada.** Regras do conversor de SP, com as diferenças do SAMP:

- opção de compra: livres (fonte incentivada e APE inclusive) em LIVRE; `DISTRIBUIÇÃO` em USO D; cativos pelo tipo
  de mercado: GD I em SCEE - GD1, GD II e GD III em SCEE - GD2, GD0 e regular em CATIVO (tarifáveis e não
  tarifáveis);
- não tarifáveis pelo nome do SAMP: ICMS, PIS e COFINS; bandeira; ultrapassagem e energia reativa explícita (SD)
  em UD/ER;
- tributos sem parcela TE/TUSD no SAMP: repartidos entre D e E pela proporção do bloco 2 total da mesma opção,
  classe e tipo de faturamento;
- REFAT, REFAT estorno e REFAT conta nova na grade REFAT; CNR só nos cativos, pelas faturas complementares de TOI
  (receita em Outros, energia na coluna CONSUMO da linha E); sem calendário de leitura na base SAMP.

A aba Conferencia concilia o total gravado com a receita total do P × Q (diferença zero) e abre a coluna Outros
por lançamento. Outros recebe as linhas tarifárias sem tarifa, a receita do CNR e o resíduo sem item tarifário —
nenhum deles tem item tarifário. `[Livres]` Outros recebe também a linha `OUTROS` do Passo 7c (o que sobra do
`TOTAL_FAT`), e o ICMS DEVEC vai para a coluna ICMS. `[Cativos]` o `total_fat` não entra.

# Inferências (livres e cativos)

Uma inferência explica a receita de uma fatura com uma informação que a base não traz. Quando há inferência, a
tarifa explica a receita: não há não explicado. O que a tarifa não explica vai para a aba `Docs não explicado` da lista
de exceções. A inferência fica aberta no P × Q, na coluna `Inferência`, e cada uma é de um de dois tipos:

| Tipo | O que é | Onde aparece |
|---|---|---|
| Regra de faturamento | Falta uma informação na base, e o processo reconhece uma regra de cobrança conhecida e correta que explica o valor faturado. Nada na base contradiz a explicação: a base está certa, só incompleta. | Aba `Resumo` da lista de exceções e coluna `Inferência` do P × Q; não precisa de confirmação |
| A confirmar | A explicação encontrada contradiz o que a base ou o cadastro informam, ou há mais de uma explicação possível. A receita fecha, mas supondo que alguma informação da base está errada; o Faturamento precisa dizer se o erro é da base (cadastro) ou da cobrança. | Também na aba `Inferências`, fatura a fatura, para o Faturamento |

Exemplo: no refaturamento, a base não traz a data da fatura original, e a tarifa cobrada mostra a vigência (regra
de faturamento: a base está certa, só incompleta). Na demanda faturada pela tarifa de geração, o cadastro diz A4
Verde e a cobrança foi pela TUSDg (a confirmar: ou o cadastro ou a cobrança está errado).

As inferências, uma por linha (catálogo comum em `3-Py/lib/inferencias.py`, que também alimenta a aba `Leia-me`
das listas de exceções; texto igual ao da coluna `Inferência`):

| Processo | Inferência | Tipo | O que significa | Como é identificada |
|---|---|---|---|---|
| Livres | Fonte incentivada reconhecida pela tarifa | Regra de faturamento | Cliente livre de fonte incentivada, com desconto no fio (TUSD) de 50% ou 100%. | Tarifa de demanda cobrada abaixo da TUSD cheia da chave (desconto acima de 2%); o percentual sai da própria tarifa. O desconto entra no desconto de fonte incentivada. |
| Livres | Desconto fora de 0%, 50% ou 100% | Regra de faturamento | Fonte incentivada com percentual de desconto diferente dos usuais (ex.: 20%, 30%, 40%). | Percentual calculado pela tarifa de demanda cobrada, confirmado pelo subsídio informado na base (SUBSCARFI). |
| Livres | APE reconhecido pela tarifa | Regra de faturamento | Autoprodutor por equiparação (APE), isento de encargos. | Tarifa da energia fora ponta cobrada igual à tarifa APE da chave no PCAT (e diferente da do livre). |
| Livres | Subclasse REVENDA lida como uso da distribuicao | Regra de faturamento | Outra distribuidora conectada à rede (subclasse REVENDA), faturada pelo uso da distribuição. | Tarifa cobrada igual à tarifa "Distribuição" do PCAT. |
| Livres | Acessante identificado pela tarifa | A confirmar | Usina ou distribuidora acessante, cuja tarifa é publicada por acessante, identificada sem o cadastro. | Tarifa cobrada comparada com a de cada acessante do mesmo subgrupo, posto e unidade. Mais de um acessante pode ter a mesma tarifa (vale o primeiro em ordem alfabética): o valor não muda, mas o nome pode estar errado. |
| Livres | Desconto de fonte incentivada inferido pela tarifa, sem subsidio informado na base | A confirmar | Desconto de fonte incentivada cobrado sem o subsídio correspondente informado na base. | Tarifa de demanda com desconto, mas sem SUBSCARFI na conta: ou falta o subsídio na base, ou o desconto foi concedido indevidamente. Detalhe: desconto pela tarifa em R$. |
| Cativos | Vigencia do refaturamento identificada pela tarifa | Regra de faturamento | Refaturamento de conta de mês anterior, cobrado pela tarifa da época da conta original. | A base não traz a data da fatura original: vale a vigência cuja tarifa fica mais perto da receita, a 3%. Sem nenhuma, vigência do mês anterior e o documento vai para Docs não explicado. |
| Cativos | Tarifa Social sem faixa gratuita | Regra de faturamento | Conta da Tarifa Social cobrada sem a faixa gratuita (toda a energia na Baixa Renda). | Entre os regimes possíveis da Tarifa Social, é o que explica a receita, a 3%. |
| Cativos | GD classificado pela receita | Regra de faturamento | Conta de GD (geração distribuída) na classe GD I, II ou III informada pelo tipo de arquivo. | Valor da conta pelas regras do SCEE (Lei 14.300/2022) da classe bate com a receita, a 1%. |
| Cativos | Consumo minimo inferido | Regra de faturamento | Conta de GD cobrada pelo custo de disponibilidade (30, 50 ou 100 kWh), maior que a energia da base. | Energia implícita pela receita igual a um dos mínimos, a 2%; a diferença é valorizada como consumo mínimo. |
| Cativos | Tarifa Social faturada como Desconto Social | A confirmar | Conta cadastrada na Tarifa Social e cobrada pela regra do Desconto Social. | Entre os regimes possíveis da Tarifa Social, o Desconto Social é o que explica a receita, a 3%. |
| Cativos | GD classificado pela receita em classe diferente da base | A confirmar | Conta de GD cobrada pela regra de uma classe (GD I, II ou III) diferente da informada no tipo de arquivo, ou de arquivo de GD sem classe. | Só a regra da outra classe explica a receita, a 1%. |
| Cativos | Energia compensada da GD II inferida pela receita (ate a energia injetada pela UC) | Regra de faturamento | Conta de GD II com a energia compensada (créditos da própria UC) fora da base: a receita traz o encargo da GD II sobre ela, a base só a energia consumida acima dos créditos. | Nenhuma regra explica e a receita fica acima da energia da base; energia compensada = excesso ÷ encargo da GD II, até a energia injetada no mês pela própria UC. Regra conferida em 12 faturas do CE (out/2026). |
| Cativos | Energia compensada da GD II inferida pela receita (creditos de outra UC) | A confirmar | Conta de GD II com créditos de outra UC (ou do saldo) fora da base: a receita traz o encargo da GD II sobre a energia compensada, que a base não informa. | Como a anterior, mas sem campo na base que limite a energia compensada; a receita é explicada por construção. Confirmar com a quantidade compensada da fatura. |
| Cativos | Demanda faturada pela tarifa de geracao (cadastro em outra chave) | A confirmar | Cliente cadastrado numa chave de consumo (ex.: A4 Verde) com a demanda cobrada pela tarifa de geração (TUSDg) do mesmo subgrupo: erro de cadastro ou de cobrança. | Tarifa de demanda cobrada (receita ÷ demanda) fora de 3% da tarifa da chave e a 1% da TUSDg do subgrupo; a demanda é valorizada pela chave de geração. |
| Cativos | TOI/CNR identificado pelo valor fixo da inspecao | Regra de faturamento | Fatura complementar de consumo não registrado (CNR), emitida após o Termo de Ocorrência e Inspeção (TOI; REN 1.000/2021, art. 595), que traz o custo administrativo da inspeção. Sai da valorização pela tarifa, do desconto da Tarifa Social e do não explicado: a receita vai para a linha CNR do P × Q. | Resíduo do total faturado (depois das receitas de energia e demanda, da bandeira e dos tributos) igual, a R$ 0,01, a um valor do custo administrativo de inspeção (item XVI da Tabela 5 das REH, tbl/servicos_cobraveis.csv) da distribuidora, em qualquer ligação. TOI de inspeção anterior a 2025 não é identificado. |

Inferência nova entra primeiro no catálogo; o processo avisa quando escreve uma inferência fora dele ou quando a
lista de inferências a confirmar diverge do catálogo.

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
| TOI | Termo de Ocorrência e Inspeção, lavrado na inspeção que apura irregularidade na medição (REN 1.000, art. 591) |
| CNR | Consumo não registrado: a energia apurada no TOI, cobrada em fatura complementar de até 36 ciclos (REN 1.000, arts. 595 a 598) |
| Custo administrativo de inspeção | Valor fixo cobrado na fatura de CNR, homologado por distribuidora e tipo de ligação (item XVI da Tabela 5 das REH) |
