# Contexto regulatório do P × Q (SP, CE e RJ)

Resumo das normas que determinam como a receita faturada é aberta por item tarifário. É a fonte única do
embasamento regulatório do P × Q: os READMEs de SP (`SP/BW/README.md`) e de CE e RJ (`CE_RJ/FAT/README.md`)
apontam para cá. Vale para as três distribuidoras, salvo indicação (`[SP]`, `[CE]`, `[RJ]`).

Valores em milhões de reais (MR$), energia em MWh, demanda em MW.

Arquivos locais: `common/contexto_regulatorio/`, uma pasta por tema (`ren_1000/`, `proret/`, `prodist/`, `GD/`,
`fonte_incentivada/`, `ape/`, `ercap/`, `beneficios_sociais/`, `leis_gerais/`). Os pontos das leis gerais do
setor estão na seção 10; o inventário com links e a situação de cada arquivo, na seção 11.

Revisão de 29/11/2026: seções 3, 4 e 7 atualizadas pela Lei 15.269/2025 e pela regulação posterior; seção 10
incluída (Leis 9.427/1996, 9.074/1995 e 10.848/2004); seção 9 com o conteúdo do antigo `README_GD.md`.

---

## 1. Estrutura da tarifa: TUSD, TE, famílias e camadas

Norma: PRORET Submódulo 7.1 (estrutura tarifária), aplicado no PCAT de cada processo tarifário.

- TUSD (Tarifa de Uso do Sistema de Distribuição) remunera a rede; TE (Tarifa de Energia), a energia.
- Os itens de cada parcela são agrupados em famílias:

| Família | O que remunera |
|---|---|
| FIO A | Ativos de terceiros: Rede Básica, conexão, transporte de Itaipu, uso de outras distribuidoras |
| FIO B | Ativos da própria distribuidora (Parcela B) |
| ENCARGOS | CDE, PROINFA, P&D, TFSEE, ONS, ESS/ERR e outros |
| PERDAS | Perdas técnicas, não técnicas e da Rede Básica |
| ENERGIA | Compra de energia e Angra |
| RI | Receitas irrecuperáveis (zero em SP) |
| OUTROS | Subsídios e benefícios embutidos na tarifa |

- Cada item tem quatro camadas: TA (tarifa de aplicação) = BE (base econômica) + CVA (Conta de
  Compensação de Variação de Valores de Itens da Parcela A) + FIN (componentes financeiros).
- Impacto: a quantidade é multiplicada item a item e camada a camada; como tudo é linear, TA = BE + CVA +
  FIN se mantém do início ao fim. Nos dados abertos da ANEEL, que não trazem a FIN, ela é calculada como
  TA − BE − CVA.

## 2. Cliente cativo e cliente livre

- O cativo paga TUSD e TE à distribuidora; o livre paga só a TUSD (compra a energia no mercado).
- Hoje os livres são todos do grupo A. A Lei 15.269/2025 abre o mercado livre à baixa tensão até 2027-2028
  (seção 10.2); a partir daí haverá livres no grupo B.

## 3. Desconto de fonte incentivada

Normas vigentes:

- Lei 9.427/1996, art. 26: §§ 1º, 1º-A e 1º-B (percentuais de redução da TUSD/TUST na produção e no
  consumo); § 1º-C (Lei 14.120/2021: fim do desconto para novas outorgas, com regra de transição de prazo
  de outorga e de 48 meses para operação); § 14 (incluído pela Lei 15.269/2025, ver abaixo).
- REN ANEEL 1.031/2022, compilada até a REN 1.162/2026 (armazenamento colocalizado, art. 7º-A): percentuais
  por empreendimento (arts. 3º a 5º: 50%, 80% solar até 2017 nos 10 primeiros anos, 100%). Consolidou e
  revogou a REN 77/2004.
- REN 1.000/2021, art. 195: remete a aplicação na distribuição à regulação específica (REN 1.031).
- PRORET Submódulo 7.1 v2.9, § 38: o percentual incide sobre a função de custo TUSD TRANSPORTE (Fio A + Fio B,
  § 16, I). O texto ainda cita a REN 77/2004 "ou o que vier a sucedê-lo", isto é, a REN 1.031.

Regras para o P × Q:

- Desconto de 50% a 100% na TUSD para quem compra energia de fonte incentivada. Nunca incide sobre a TE.
- Incide só sobre a TUSD Transporte (Fio A + Fio B); encargos e perdas não recebem desconto.
- Lei 15.269/2025 (art. 26, § 14, da Lei 9.427): a partir de 25/11/2025, é vedado o desconto na parcela
  consumo para o consumidor que migrar para o mercado livre ou, se já livre, sobre o montante de uso que
  ampliar. Quem já tinha o desconto mantém sobre o montante contratado naquela data. Efeito esperado: o
  desconto deixa de crescer com novas migrações.
- ECR a partir de 2027 (REN 1.000, art. 310-A, I): o encargo também reduz o desconto de fonte incentivada
  (seção 9.3).
- Impacto: a diferença entre a conta pela tarifa cheia e o faturado é absorvida só por Fio A e Fio B
  (1ª passada). A regra de cálculo não muda.

## 4. Autoprodutor por equiparação (APE)

Normas vigentes:

- Lei 9.074/1995, art. 16-B (incluído pela Lei 15.269/2025): define o autoprodutor e o equiparado. Para nova
  equiparação: demanda contratada agregada de pelo menos 30.000 kW, com unidades de pelo menos 3.000 kW, e
  participação societária na titular da outorga (ou mesmo grupo econômico). A equiparação se limita à energia
  de consumo próprio ou à participação no empreendimento, o que for menor (§ 2º).
- Lei 9.074/1995, art. 16-B, § 5º: preserva os direitos adquiridos sob o art. 26 da Lei 11.488/2007, até o
  fim das outorgas, para quem já tinha contratos de equiparação na CCEE antes de 25/11/2025.
- Despacho ANEEL 2.414, de 30/06/2026: diretrizes à CCEE para aplicar o art. 16-B. A ANEEL considerou o
  artigo autoaplicável, sem resolução normativa específica.
- PRORET Submódulo 7.1 v2.9, § 18, III: na parcela do consumo atendida por empreendimento próprio de
  autoprodução ou de produção independente, não se aplicam as alíneas d, e e f do § 16, II: CDE, PROINFA e
  CDE CONTAS (CDE dos empréstimos da Conta COVID e da Conta Escassez Hídrica).

Normas revogadas:

- Lei 11.488/2007, art. 26 (equiparação para fins de CDE, PROINFA e CCC): revogado pela MP 1.300/2025 e
  pela Lei 15.269/2025 (art. 23, II).
- REN 166/2005: resolução consolidada de cálculo da TUSD e da TE, que separava a TUSD de encargos e o
  quadro do autoprodutor. Revogada; a regra hoje está no PRORET 7.1. A fatura mantém o rótulo antigo
  ("TAR.REDUZIDA RES.ANEEL 166/05").

Regras para o P × Q:

- `[SP]`: o BW não identifica o APE; a isenção aparece em linhas próprias, sem quantidade ("TUSD - Desconto
  Consumo" e o estorno "Complemento Res. 166/05").
- `[CE]` `[RJ]`: sem marcação na base; o APE é identificado pela tarifa aplicada na energia fora ponta, igual à
  tarifa APE do PCAT.
- Impacto: abate somente os encargos da TUSD de energia dos livres do grupo A: CDE, PROINFA e CDE CONTAS
  (`TUSD_CDE_COVID`). Conferido em 29/11/2026: o notebook abate a diferença entre a tarifa do livre e a tarifa
  APE do PCAT, e a tarifa APE de SP zera exatamente `TUSD_CDE`, `TUSD_CDE_COVID` e `TUSD_PROINFA` (o `TUSD_PeD`
  difere só por ser calculado sobre a base menor).

## 5. Benefícios sociais: Tarifa Social e Desconto Social

Normas: Lei 12.212/2010 e Lei 15.235/2025 (Tarifa Social e Desconto Social); REN 1.000/2021, art. 179,
§ 1º e § 4º, na redação da REN 1.147/2025; PRORET 7.1, §18 e §23 (itens isentos); PRORET 5.2, §81, §91,
§129 e §130 (reembolso pela CDE).

| Benefício | Regra |
|---|---|
| Tarifa Social (Baixa Renda) | Até 80 kWh/mês, isenção total. Acima, tarifa B1 Baixa Renda. Isenção de CDE, PROINFA, CDE COVID e CDE GD |
| Desconto Social | Até 120 kWh/mês, tarifa residencial sem CDE, CDE COVID e CDE GD. Acima, tarifa residencial comum |

- Só a Tarifa Social é reembolsada pela CDE: diferença entre a receita pela tarifa B1 Baixa Renda e a
  receita com a redução, sem tributos e sem bandeiras. A isenção de encargos não é reembolsada.
- Os PCATs anteriores à lei não trazem o Desconto Social; a tarifa é derivada da residencial sem os itens
  isentos (comprovado contra o Mercado Receita).
- A régua do reembolso é a tarifa da própria subclasse Baixa Renda, e não a residencial comum. A isenção de
  encargos sai do mercado de rateio da cota da CDE, e o custo vai para os demais consumidores pela tarifa.
- Impacto: os itens isentos são zerados para essas subclasses. No bloco 1, a Tarifa Social fica pela tarifa
  Baixa Renda sem a redução; a faixa gratuita é a primeira etapa do bloco 2 e é a estimativa do valor
  reembolsado. O Desconto Social mantém as faixas no bloco 1.
- `[SP]`: o BW não informa quanto do consumo de cada cliente cai em cada faixa; a participação de cada faixa é
  estimada pela própria receita faturada.
- `[CE]` `[RJ]`: na base SAMP dos cativos, os subgrupos 69 e 70 (Desconto Social) ainda não são usados; o
  Desconto Social vem classificado nos subgrupos 67 e 68 (P21).

## 6. Vigência tarifária e tarifa proporcional

Norma: REN 1.000/2021, art. 173, § 2º. Quando a tarifa muda no ciclo, aplica-se TP = Σ (Ti × Pi) / D, com
Ti a tarifa de cada período, Pi seus dias e D os dias entre duas leituras.

- Datas de reajuste: SP 4/07; RJ 15/03; CE 22/04 (em 2026, recálculo do CE a partir de 26/08).
- `[SP]`: o peso de cada vigência vem do ciclo de leitura do lote. O BW traz o lote do cliente (`Conjunto de
  Contrato`); o calendário de leitura dá a data de leitura e os dias de consumo de cada lote
  (`SP/BW/tbl/calendario/`). Só os ciclos que contêm a data do reajuste misturam as duas vigências. Em 2026,
  isso afeta as leituras de julho e agosto: a Média Tensão, lida no dia 1º, fatura julho inteiro pela tarifa
  antiga; a Baixa Tensão de julho tem de 1 a 29 dias na tarifa antiga, conforme o lote. Refaturamento (REFAT)
  e faturamento manual (CNR) ficam com a tarifa do mês: o REFAT exigiria o calendário e a tarifa do mês
  original, para um efeito pequeno; o CNR não tem ciclo de leitura.
- `[CE]` `[RJ]`: sem data da fatura original na base, a vigência do refaturamento é identificada pela tarifa
  implícita (vigências de 2022 a 2026); sem identificação, regra default (mês anterior) e lista de exceções.

## 7. ERCAP: Encargo de Potência para Reserva de Capacidade

Normas vigentes:

- Lei 10.848/2004, art. 3º-A, na redação da Lei 15.269/2025: o custo da reserva de capacidade é rateado
  entre todos os usuários finais do SIN, inclusive livres e autoprodutores (estes só na parcela da
  interligação ao SIN); § 5º permite critério de rateio pelo perfil de carga; § 6º atribui só aos geradores o
  custo das baterias (ERCAP-SAE, em regulação na Consulta Pública ANEEL 37/2026).
- Decreto 10.707/2021, art. 8º, compilado até o Decreto 13.097/2026: § 1º cobrança mensal na liquidação da
  CCEE; § 3º proporcional ao consumo medido pela CCEE; § 4º o ERCAP pago pela distribuidora é repassado às
  tarifas dos seus consumidores.
- REN ANEEL 1.009/2022, compilada: disposições da contratação de reserva de capacidade e metodologia de
  rateio do ERCAP (art. 196-E), incluídas pela REN 1.103/2024 e detalhadas pela REN 1.131/2025 (Regras de
  Comercialização). O rateio usa o consumo líquido máximo horário do agente no mês (`ercap/`, compilada até a
  REN 1.162/2026).
- PRORET Submódulo 5.4 (ESS, EER e ERCAP), versão 2.0 aprovada pela REN 1.103/2024: tratamento do ERCAP na
  tarifa.
- Em discussão: Consulta Pública MME 229/2026, que propõe trocar o pico individual pelo consumo nos
  horários críticos do SIN.

Regras para o P × Q:

- No cativo, o ERCAP já está na tarifa homologada (item `TE_ESSERR`) e entra no P × Q.
- O ERCAP não tem preço nem quantidade próprios na fatura do cativo: é o rateio, feito pela CCEE, do custo da
  reserva de capacidade.
- A cobrança direta aos livres do grupo A é feita pela CCEE e fica fora do P × Q. `[SP]`: esse valor é obtido
  do Mercado Receita do Sparta.

## 8. O que não é tarifa

Tributos (ICMS, PIS/COFINS), bandeiras, energia reativa, ultrapassagem de demanda e substituição
tributária não têm tarifa homologada por item e ficam fora do P × Q. Tributos e bandeiras voltam no layout
Receita Faturada, nas colunas próprias. Em CE e RJ, a diferença entre o
total faturado e as colunas de receita, bandeira e tributos é tratada como UD/ER, por ora.

## 9. Geração distribuída (SCEE)

Normas: Lei 14.300/2022 (Marco Legal da GD, `GD/`); REN 1.000/2021, Título II-A (arts. 655-A a 655-Z,
inseridos pela REN 1.059/2023) e art. 310-A (ECR); PRORET 7.1 a 7.3 (componentes); PRODIST Módulos 3, 5 e 11.

### 9.1 Normas da ANEEL sobre GD (2012 a 2026)

Datas das RENs 1.059, 1.098 e 1.176 conferidas na REN 1.000 compilada.

| Norma | Data | Escopo | Situação |
|---|---|---|---|
| REN 482/2012 | 17/04/2012 | Criou o SCEE e definiu micro e minigeração | Revogada pela REN 1.000 |
| REN 517/2012 | 11/12/2012 | Primeiro ajuste da REN 482 (faturamento mínimo, PRODIST) | Revogada pela REN 1.000 |
| REN 687/2015 | 24/11/2015 | Revisão da REN 482: modalidades remotas e compartilhadas, novos limites e prazos | Revogada pela REN 1.000 |
| REN 786/2017 | 17/10/2017 | Teto da minigeração em 5 MW para todas as fontes renováveis | Revogada pela REN 1.000 |
| REN 1.000/2021 | 07/12/2021 | Regra-mãe da distribuição; absorveu a REN 482 a partir de jan/2022 | Vigente |
| REN 1.059/2023 | 07/02/2023 | Regulamenta a Lei 14.300 (Título II-A da REN 1.000) | Vigente (coberta pela REN 1.000 compilada) |
| REN 1.098/2024 | 23/07/2024 | Estudos de inversão de fluxo de potência; dispensa para microgeração em autoconsumo local até 7,5 kW | Vigente (coberta pela REN 1.000 compilada) |
| REN 1.176/2026 | 17/11/2026 | Regulamenta o ECR (arts. 310-A e 310-B da REN 1.000) | Vigente (coberta pela REN 1.000 compilada) |

Em instrução na ANEEL (não conferido): minuta para coibir comercialização irregular e "unidades bateria" na
geração compartilhada (Nota Técnica 184/2026-STD).

### 9.2 Evolução por fases

| Fase | Período | Normas | Marcos |
|---|---|---|---|
| 1. Criação | abr/2012 a fev/2016 | REN 482 e 517 | Compensação 1:1 em kWh (net metering), só autoconsumo local; micro até 100 kW, mini de 100 kW a 1 MW; créditos de 36 meses; compensação integral de TUSD e TE |
| 2. Expansão | mar/2016 a dez/2021 | REN 687 e 786 | Autoconsumo remoto, geração compartilhada e EMUC (empreendimento com múltiplas unidades consumidoras); micro até 75 kW, mini até 5 MW; créditos de 60 meses |
| 3. Consolidação | jan/2022 a fev/2023 | Lei 14.300 e REN 1.000 | Lei 14.300 de 06/01/2022; GD I para quem já existia ou protocolou acesso até 06/01/2023, com compensação integral até 31/12/2045 |
| 4. Marco legal | fev/2023 a jul/2024 | REN 1.059 | GD II e GD III; mini até 3 MW (não despachável) ou 5 MW (despachável); TUSDg no grupo B quando a injeção supera o consumo; garantia de fiel cumprimento acima de 500 kW |
| 5. Rede e subsídios | ago/2024 em diante | REN 1.098 e REN 1.176 | Inversão de fluxo (dispensas: sem injeção, microgeração compatível com o consumo, autoconsumo local até 7,5 kW); ECR a partir de 2027 |

### 9.3 Regimes vigentes

| | GD I | GD II | GD III |
|---|---|---|---|
| Enquadramento | Existente na publicação da Lei 14.300 ou acesso solicitado até 06/01/2023 (art. 26) | Acesso a partir de 07/01/2023, exceto GD III | Minigeração acima de 500 kW, não despachável, em autoconsumo remoto ou compartilhada com titular de 25% ou mais (art. 27, § 1º) |
| Sobre a energia compensada | Compensação integral (TUSD e TE) até 31/12/2045 | Fio B sobre toda a energia compensada (art. 27): 15% (2023), 30% (2024), 45% (2025), 60% (2026), 75% (2027), 90% (2028) | 100% do Fio B + 40% do Fio A + P&D/EE e TFSEE, até 2028 |
| Depois da transição | — | Regra do art. 17 (valoração de custos e benefícios) a partir de 2029; a partir de 2031 para acesso solicitado entre 07/01/2023 e 07/07/2023 (art. 27, § 2º) | Regra do art. 17 a partir de 2029 (mesma exceção do § 2º) |
| Faturamento mínimo (grupo B) | Maior entre o consumo não compensado e o custo de disponibilidade | Consumo da rede + Fio B; o custo de disponibilidade só quando for maior (sem dupla cobrança) | Conforme o grupo |
| ECR (a partir de 2027) | Só em distribuidoras com mercado inferior a 700 GWh/ano (não é o caso de SP, RJ e CE) | Sim | Sim |

- SCEE: a energia injetada compensa o consumo do ciclo; a sobra vira crédito em kWh, válido por 60 meses,
  usável em outras unidades do titular.
- Custo de disponibilidade (grupo B): 30, 50 ou 100 kWh (mono, bi ou trifásico).
- ECR (Encargo Complementar de Recursos): criado pela Lei 15.269/2025 (Lei 10.438, art. 13, §§ 18 a 20). A
  partir do orçamento da CDE de 2027, o que passar do teto de cada despesa é descontado do próprio benefício.
  REN 1.000, art. 310-A: aplica-se aos beneficiários da fonte incentivada (art. 195), da GD II, da GD III e, só
  em distribuidoras com mercado inferior a 700 GWh/ano, da GD I; com mudança de fator no ciclo, usa-se fator
  proporcional aos dias (§ 1º).

### 9.4 Onde está cada regra

| Instrumento | Papel no faturamento da GD |
|---|---|
| REN 1.000, Título II-A | Regra de cálculo: ordem de compensação, Fio B da GD II, encargos da GD III, faturamento mínimo, TUSDg no grupo B, créditos expirados |
| REN 1.000, art. 310-A | Aplicação do ECR |
| PRORET Módulo 7 (7.1 a 7.3) | Componentes da TUSD (Fio A, Fio B, encargos, perdas) e da TE usadas na valoração da energia compensada |
| PRODIST Módulo 11 | O que a fatura mostra do SCEE (injetada, compensada, saldo, créditos a expirar); não define cálculo |
| PRODIST Módulo 5 | Medição bidirecional (canais de consumo e de injeção) |
| PRODIST Módulo 3 | Conexão e estudo de inversão de fluxo (REN 1.098) |

Até a REN 1.000, os procedimentos de acesso da GD estavam na seção 3.7 do Módulo 3 do PRODIST; hoje os ritos
comerciais estão na REN 1.000, e o PRODIST trata da engenharia da rede e da fatura.

### 9.5 O que as bases mostram

- `[CE]` `[RJ]`, base SAMP em out/2026 (RJ):
  - `cons_*` é a energia líquida faturada, sem o mínimo; com crédito, o abatimento para no mínimo;
  - a parcela de Fio B da GD II fecha com a energia injetada (`enelativainjnaoseaplica`), e não com a
    compensada (`energia_scee_fp`), embora a Lei 14.300 (art. 27) fale em energia compensada. Ponto aberto;
  - a separação GD I, II e III no `tipo_arquivo` não está correta (P3); há uma classificação suspeita pela
    receita em `CE_RJ/FAT/2-Checks/gd/`.
- `[SP]`: o BW não identifica a instalação no SCEE nem a modalidade; o movimento de GD fica em CATIVO
  (README de SP, seção 6.1).

## 10. Leis gerais do setor: pontos que afetam o P × Q

Fonte: as alterações da Lei 15.269/2025 foram conferidas no texto da lei (`leis_gerais/`). Os dispositivos
anteriores a ela (marcados "a conferir") vêm da REN 1.031 e da Lei 11.488 compiladas e devem ser conferidos no
texto compilado de cada lei, se for baixado.

### 10.1 Lei 9.427/1996 (cria a ANEEL e disciplina as concessões)

Só o art. 26 interessa ao P × Q; o restante trata da ANEEL, das concessões e da fiscalização.

| Dispositivo | O que diz | Efeito no P × Q |
|---|---|---|
| Art. 26, §§ 1º, 1º-A e 1º-B | Desconto de no mínimo 50% na TUSD e na TUST para PCH e fontes solar, eólica, biomassa e cogeração qualificada, na produção e no consumo; os percentuais por tipo de usina estão na REN 1.031 (a conferir) | Base legal da 1ª passada (seção 3) |
| Art. 26, § 1º-C | Fim do desconto para novas outorgas, incluído pela Lei 14.120/2021 (a conferir) | O desconto não cresce com novas usinas |
| Art. 26, § 1º-O | O desconto vale desde a emissão da outorga, inclusive das emitidas a partir da MP 998/2020, e cai se a usina não entrar em operação em teste em 48 meses | Nenhum |
| Art. 26, §§ 1º-U a 1º-X | Revogação de outorgas sem penalidade e ajuste do início dos CUST | Nenhum |
| Art. 26, § 5º | Consumidor especial: carga a partir de 500 kW, pode comprar energia de fonte incentivada (a conferir) | É o cliente que recebe o desconto na parcela consumo |
| Art. 26, § 14 | Vedado o desconto na parcela consumo para quem migrar ao mercado livre a partir de 25/11/2025, ou sobre o montante de uso ampliado; o montante contratado naquela data mantém o desconto | O valor da 1ª passada tende a cair; a regra não muda |
| Art. 12 | A TFSEE passa a incidir também sobre a comercialização (0,40% da energia vendida ao consumidor final) | Nenhum: não altera o item `TUSD_TFSEE` da distribuidora |

### 10.2 Lei 9.074/1995 (concessões, consumidor livre e autoprodutor)

| Dispositivo | O que diz | Efeito no P × Q |
|---|---|---|
| Arts. 15 e 16 | Opção do consumidor livre de comprar energia de outro fornecedor (a conferir) | Define o cliente livre (seção 2) |
| Art. 15, § 7º | O livre deve contratar a totalidade da carga | Nenhum |
| Art. 15, § 17 | Abertura do mercado livre para consumidores abaixo de 2,3 kV: até 24 meses (25/11/2027) para industriais e comerciais e até 36 meses (25/11/2028) para os demais. Antes, é preciso definir tarifas separadas para os ambientes livre e regulado, o suprimento de última instância, um produto padrão e o encargo de sobrecontratação | Futuro: haverá livres no grupo B. As regras da 1ª passada e do APE estão escritas para livres do grupo A e terão de ser revistas. Tarifas separadas por ambiente podem mudar a tabela de tarifas |
| Art. 15-C | Supridor de Última Instância (SUI); o déficit involuntário é rateado só entre os consumidores do mercado livre | Nenhum enquanto não houver item tarifário |
| Art. 15-D | Encargo de sobrecontratação ou exposição involuntária da distribuidora, causada pelas migrações, rateado entre todos os consumidores (regulados e livres) pelo consumo | Futuro: se vier como item da tarifa homologada, entra como nova coluna na tabela de tarifas (`extrai_pcat.py`) |
| Art. 16-B | Autoprodutor e autoprodutor por equiparação; direitos adquiridos sob a Lei 11.488 preservados | Base legal do APE (seção 4); a lógica não muda |
| Art. 8º-A | Geradores que pedirem acesso após 25/11/2025 custeiam a reserva de capacidade enquanto não cumprirem requisitos técnicos | Nenhum |

### 10.3 Lei 10.848/2004 (comercialização de energia)

| Dispositivo | O que diz | Efeito no P × Q |
|---|---|---|
| Art. 3º | O poder concedente homologa a reserva de capacidade a contratar, na forma de potência ou de flexibilidade | Nenhum |
| Art. 3º-A | Custo da reserva de capacidade rateado entre todos os usuários finais do SIN, inclusive livres e autoprodutores, pelo consumo (§ 3º); § 5º permite critério pelo perfil de carga; § 6º baterias só entre geradores | Base legal do ERCAP (seção 7). No cativo, entra pelo `TE_ESSERR` do PCAT |
| Art. 3º-D | Contratação de térmicas a carvão nacional como reserva de capacidade até 31/12/2040 | Pode aumentar o ERCAP; chega ao P × Q pela tarifa |
| Art. 3º-E | Mecanismo competitivo de resposta da demanda nos horários de pico, custeado pelo ERCAP | Idem |
| Art. 1º, §§ 10 e 11 | Encargo de serviços do sistema (ESS): cobre restrições operativas, mas não os cortes de geração por confiabilidade prevista no acesso nem por sobreoferta | ESS também está no `TE_ESSERR`; nenhum efeito na lógica |
| Art. 4º-D | A CCEE passa a se chamar Câmara de Comercialização de Energia (mesma sigla) | Nenhum |

Resumo: nenhuma das três leis altera hoje a lógica do P × Q. Os pontos a acompanhar são a abertura do mercado
livre na baixa tensão (livres no grupo B), o encargo de sobrecontratação (possível item tarifário novo) e o ECR
a partir de 2027 (seção 9.3), que reduz o desconto de fonte incentivada e o benefício da GD II e III.

## 11. Inventário de normas

Links de RENs no padrão do acervo da ANEEL (CEDOC) e de leis no Planalto. Situação: "baixada" = arquivo em
`common/contexto_regulatorio/<pasta>`; "faltando" = baixar; "coberta pela ... compilada" = o texto vigente já
está na versão compilada local ou a baixar (a norma avulsa só serve para a motivação).

| Norma | Tema no P × Q | Link | Situação |
|---|---|---|---|
| REN 1.000/2021 | Regra-mãe da distribuição: faturamento, tarifa proporcional, benefícios sociais, SCEE (Título II-A) | [ren20211000](https://www2.aneel.gov.br/cedoc/ren20211000.pdf) | Baixada (`ren_1000/`, compilada até a REN 1.176/2026) |
| PRORET Submódulo 7.1 | Estrutura tarifária, itens isentos, fonte incentivada (§ 38), autoprodução (§ 18, III) | [PRORET](https://www.gov.br/aneel/pt-br/centrais-de-conteudos/procedimentos-regulatorios/proret) | Baixada (`proret/`, v2.9) |
| PRORET Submódulo 7.2 | Tarifas de referência | [PRORET](https://www.gov.br/aneel/pt-br/centrais-de-conteudos/procedimentos-regulatorios/proret) | Baixada (`proret/`, v2.5) |
| PRORET Submódulo 7.3 | Tarifas de aplicação | [PRORET](https://www.gov.br/aneel/pt-br/centrais-de-conteudos/procedimentos-regulatorios/proret) | Baixada (`proret/`, v2.6) |
| PRORET Submódulo 5.2 | Reembolso da Tarifa Social pela CDE | [PRORET](https://www.gov.br/aneel/pt-br/centrais-de-conteudos/procedimentos-regulatorios/proret) | Faltando |
| PRORET Submódulo 5.4 | ESS, EER e ERCAP na tarifa | [PRORET](https://www.gov.br/aneel/pt-br/centrais-de-conteudos/procedimentos-regulatorios/proret) | Faltando |
| REN 1.147/2025 | Desconto Social e nova redação do art. 179 | [ren20251147](https://www2.aneel.gov.br/cedoc/ren20251147.pdf) | Coberta pela REN 1.000 compilada |
| Lei 12.212/2010 | Tarifa Social | [L12212](https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2010/lei/l12212.htm) | Baixada (`beneficios_sociais/`) |
| Lei 15.235/2025 | Tarifa Social (80 kWh gratuitos) e Desconto Social | [L15235](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15235.htm) | Baixada (`beneficios_sociais/`) |
| Lei 9.427/1996, art. 26 | Base legal do desconto de fonte incentivada (§§ 1º a 1º-C e § 14) | [L9427 compilada](https://www.planalto.gov.br/ccivil_03/leis/l9427compilada.htm) (padrão, não testado) | Opcional (pontos na seção 10.1) |
| Lei 14.120/2021 | Fim do desconto para novas outorgas (§ 1º-C do art. 26 da Lei 9.427) | [L14120](https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2021/lei/l14120.htm) | Coberta pela Lei 9.427 compilada |
| REN 1.031/2022 | Desconto de fonte incentivada | [ren20221031](https://www2.aneel.gov.br/cedoc/ren20221031.pdf) | Baixada (`fonte_incentivada/`, compilada até a REN 1.162/2026) |
| REN 1.162/2026 | Desconto com armazenamento colocalizado (art. 7º-A da REN 1.031) | [ren20261162](https://www2.aneel.gov.br/cedoc/ren20261162.pdf) (padrão, não testado) | Coberta pela REN 1.031 compilada |
| REN 77/2004 | Fonte incentivada (consolidada na REN 1.031) | [ren2004077](https://www2.aneel.gov.br/cedoc/ren2004077.pdf) | Opcional (revogada) |
| Lei 9.074/1995, art. 16-B | Autoprodutor e APE (incluído pela Lei 15.269/2025) | [L9074 compilada](https://www.planalto.gov.br/ccivil_03/leis/l9074compilada.htm) (padrão, não testado) | Opcional (pontos na seção 10.2) |
| Despacho ANEEL 2.414/2026 | Aplicação do art. 16-B pela CCEE | Acervo ANEEL (link a confirmar) | Faltando |
| Lei 11.488/2007 | APE, art. 26 (revogado pela Lei 15.269/2025) | [L11488](https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2007/lei/l11488.htm) | Baixada (`ape/`, compilada; só histórico) |
| REN 166/2005 | Cálculo da TUSD e da TE; origem do rótulo do APE na fatura | [ren2005166](https://www2.aneel.gov.br/cedoc/ren2005166.pdf) | Opcional (revogada) |
| Lei 10.848/2004, art. 3º-A | Rateio da reserva de capacidade (redação da Lei 15.269/2025) | [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2004/lei/l10.848.htm) (padrão, não testado; usar a compilada) | Opcional (pontos na seção 10.3) |
| Decreto 10.707/2021 | ERCAP, art. 8º | [D10707](https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2021/decreto/D10707.htm) | Baixada (`ercap/`, compilado até o Decreto 13.097/2026) |
| REN 1.009/2022 | Contratação de reserva de capacidade e rateio do ERCAP (art. 196-E) | [ren20221009](https://www2.aneel.gov.br/cedoc/ren20221009.pdf) | Baixada (`ercap/`, compilada até a REN 1.162/2026) |
| REN 1.103/2024 | Inclui o ERCAP na REN 1.009 e aprova o PRORET 5.4 v2.0 | [ren20241103](https://www2.aneel.gov.br/cedoc/ren20241103.pdf) | Coberta pela REN 1.009 compilada e pelo PRORET 5.4 |
| REN 1.131/2025 | Regras de Comercialização da reserva de capacidade | [ren20251131](https://www2.aneel.gov.br/cedoc/ren20251131.pdf) (padrão, não testado) | Coberta pela REN 1.009 compilada |
| Lei 14.300/2022 | Marco Legal da GD | [L14300](https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2022/lei/l14300.htm) | Baixada (`GD/`) |
| REN 1.059/2023 | Regulamenta a Lei 14.300 (Título II-A da REN 1.000) | [ren20231059](https://www2.aneel.gov.br/cedoc/ren20231059.pdf) | Coberta pela REN 1.000 compilada |
| REN 1.098/2024 | Inversão de fluxo; altera a REN 1.000 | [ren20241098](https://www2.aneel.gov.br/cedoc/ren20241098.pdf) | Coberta pela REN 1.000 compilada |
| Lei 15.269/2025 | Reforma do setor: ECR (teto da CDE), APE (art. 16-B), fonte incentivada (§ 14), ERCAP (art. 3º-A) | [L15269](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/L15269.htm) | Baixada (`leis_gerais/`) |
| REN 1.176/2026 | Regulamenta o ECR (art. 310-A da REN 1.000) | [ren20261176](https://www2.aneel.gov.br/cedoc/ren20261176.pdf) (padrão, não testado) | Coberta pela REN 1.000 compilada |
| REN 482/2012 | Criação do SCEE (revogada) | [ren2012482](https://www2.aneel.gov.br/cedoc/ren2012482.pdf) | Opcional (revogada) |
| REN 517/2012 | Ajuste da REN 482 (revogada) | [ren2012517](https://www2.aneel.gov.br/cedoc/ren2012517.pdf) | Opcional (revogada) |
| REN 687/2015 | Revisão da REN 482: modalidades remotas (revogada) | [ren2015687](https://www2.aneel.gov.br/cedoc/ren2015687.pdf) | Opcional (revogada) |
| REN 786/2017 | Teto de 5 MW (revogada) | [ren2017786](https://www2.aneel.gov.br/cedoc/ren2017786.pdf) | Opcional (revogada) |
| PRODIST Módulo 11 | O que a fatura mostra do SCEE | [PRODIST](https://www.gov.br/aneel/pt-br/centrais-de-conteudos/procedimentos-regulatorios/prodist) | Baixada (`prodist/`) |
| PRODIST Módulos 3 e 5 | Conexão e medição da GD | [PRODIST](https://www.gov.br/aneel/pt-br/centrais-de-conteudos/procedimentos-regulatorios/prodist) | Opcional |
