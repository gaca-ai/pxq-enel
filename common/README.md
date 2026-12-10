# P × Q — Abertura da receita de energia por item tarifário (Enel SP, CE e RJ)

Ponto de entrada comum dos projetos de P × Q. Este documento reúne o que vale para todas as distribuidoras: o
problema, o objetivo, o método, as peças compartilhadas e as convenções. Cada projeto tem um README curto com o
que é só dele: fontes de dados, estrutura de pastas, rotina mensal, particularidades e resultados.

Valores monetários em milhões de reais (MR$), energia em MWh e demanda em MW.

| Projeto | O que abre | README |
|---|---|---|
| SP — Faturamento | Receita faturada de SP (extração do SAP BW e planilha do SD) | [`SP/BW/README.md`](../SP/BW/README.md) |
| SP — RNF | Renda Não Faturada de SP | [`SP/RNF/README.md`](../SP/RNF/README.md) |
| CE e RJ — Faturamento | Receita faturada de CE e RJ (bases SAMP do sistema comercial) | [`CE_RJ/FAT/README.md`](../CE_RJ/FAT/README.md) |
| CE e RJ — RNF | Renda Não Faturada de CE e RJ | [`CE_RJ/RNF/README.md`](../CE_RJ/RNF/README.md) |

---

## 0. Contexto geral

A receita de fornecimento de energia é contabilizada no SAP pelo valor faturado. O valor total é conhecido, mas
não a sua composição: quanto remunera a rede da própria distribuidora (Parcela B), quanto repassa custos de
transmissão, quanto é encargo setorial, quanto é perda e quanto é compra de energia.

Essa composição é necessária para o controle da margem bruta e para os relatórios gerenciais e regulatórios.
Hoje ela é obtida pelo simulador tarifário (Sparta), que aplica as tarifas a um mercado simulado. O simulador
trabalha com tarifas arredondadas, não reproduz a tarifa proporcional dos meses de reajuste e não fecha com o
faturamento contabilizado.

O P × Q (preço × quantidade) parte do caminho inverso: começa pelo que foi efetivamente faturado e multiplica
cada quantidade faturada pela tarifa homologada pela ANEEL. O resultado é aberto nos 37 itens da tarifa. Sobre
ele são aplicados os descontos previstos na regulação e, por fim, o ajuste de fechamento (2ª passada), para que
o total feche exatamente com a receita contabilizada.

## 1. Objetivo

Produzir, todo mês, a **abertura da receita por item tarifário e por família**, com três características:

- **Fecha com a receita contabilizada.** O total aberto é igual, ao centavo, à receita da base de faturamento.
- **Respeita a regra tarifária.** Cada desconto é aplicado sobre os itens em que a regulação o faz incidir, e
  não espalhado de forma proporcional por todos os itens.
- **Separa as quatro camadas da tarifa.** Base econômica (BE), CVA (Conta de Compensação de Variação de Valores
  de Itens da Parcela A) e componentes financeiros (FIN), que somam a tarifa de aplicação (TA).

O método é o mesmo para todas as distribuidoras e fontes de receita (faturamento, RNF, CNR). O que muda de um
projeto para outro são os arquivos de entrada e a forma de montar a chave tarifária, não a lógica do cálculo.

## 2. O método

### 2.1 Os dois blocos

| Etapa | O que faz |
|---|---|
| Chave tarifária | Cada linha de faturamento recebe a combinação de subgrupo, modalidade, classe, subclasse, detalhe, posto e unidade que localiza sua tarifa na tabela de tarifas |
| Separação do que é tarifa | Só energia e demanda têm tarifa por item. Tributos, bandeiras, ultrapassagem, energia reativa e demais lançamentos ficam como não tarifáveis, linha a linha |
| Bloco 1 | Quantidade × tarifa homologada cheia, nos 37 itens e nas 4 camadas. Inclui a isenção de encargos dos benefícios sociais e a tarifa proporcional nos meses de reajuste |
| Bloco 2, Tarifa Social | A faixa gratuita até 80 kWh sai do bloco 1 das linhas da Tarifa Social, item a item |
| Bloco 2, regime APE | A isenção de encargos do autoprodutor por equiparação abate só os encargos da TUSD de energia |
| Bloco 2, 1ª passada | Fonte incentivada: a diferença restante dos livres com desconto é absorvida só por Fio A + Fio B, com desconto limitado a [0%, 100%] |
| Bloco 2, 2ª passada | O que ainda sobra é distribuído proporcionalmente entre todos os itens do grupo, até o total igualar a receita. É o único ajuste do processo e o indicador de qualidade: quanto menor, mais a tarifa explica sozinha o faturamento |

Como todas as operações são lineares, a identidade TA = BE + CVA + FIN se mantém do início ao fim.

### 2.2 A conta de chegada

Cada projeto apresenta o resultado do mês na mesma conta, que fecha exatamente:

```
(a) receita faturada = (b) bloco 1 + (d) Tarifa Social + (e) isenção APE + (f) fonte incentivada
                       + (g) 2ª passada + (h) resíduo
```

- **(a) Receita faturada (base tarifável).** Receita das linhas que têm tarifa homologada.
- **(b) Bloco 1.** O que a tarifa cheia explica sozinha.
- **(c) Diferença a explicar,** (b) − (a): existe porque a tabela traz a tarifa cheia e parte dos clientes paga
  com desconto.
- **(d) Tarifa Social.** A faixa gratuita até 80 kWh.
- **(e) Isenção APE.** Redução dos encargos da TUSD de energia dos autoprodutores por equiparação.
- **(f) Fonte incentivada (1ª passada).** Desconto na TUSD aplicado só sobre Fio A e Fio B.
- **(g) 2ª passada, líquida.** Arredondamentos, refaturamentos e acertos; não é desconto.
- **(h) Resíduo sem item tarifário.** Receita de grupos cujo bloco 1 é zero: sem item para escalar, fica fora
  da abertura e é informada à parte.
- **(i) 2ª passada, bruta.** Soma dos valores absolutos da 2ª passada de todos os grupos: mostra se um líquido
  pequeno esconde ajustes grandes de sinais opostos.

### 2.3 Conferências

O resultado só é usado se todas passarem:

| Conferência | O que garante |
|---|---|
| Bloco 2 = receita, grupo a grupo | A abertura fecha no faturado |
| TA = BE + CVA + FIN, no bloco 2 | As camadas continuam coerentes depois da 2ª passada |
| Tarifável + não tarifável = total da base | Nenhum real se perdeu no desdobramento |

Grupos com receita e bloco 1 zerado não têm item para receber a receita e ficam como resíduo não ajustável,
informado.

### 2.4 Validações externas

| Fonte | Quando existe | Para que serve |
|---|---|---|
| Informe de gestão | Mensal | Mesma base contábil. Confere receita e quantidades por segmento |
| Mercado Receita do Sparta (reajuste) | Uma vez por ano, após o reajuste | Mede o erro do processo e revela falhas graves. Diferenças são esperadas, principalmente nos meses mais recentes |
| SAMP (dados abertos da ANEEL) | Com meses de defasagem | Referência para conferência ao longo do ano |
| Simulador Sparta | Mensal | Não é referência: é o que o P × Q substitui |

### 2.5 Exceções e inferências

Toda linha cuja tarifa não pode ser associada diretamente pela base (chave sem tarifa, tarifa aplicada fora da
faixa da chave, receita sem quantidade, valor identificado só pela tarifa) vai para a lista de exceções do mês,
com o motivo, para a área de faturamento confirmar. Inferências só em último caso, e sempre listadas.

## 3. Embasamento regulatório

Comum a todos os projetos, em [`contexto_regulatorio/CONTEXTO_REGULATORIO.md`](contexto_regulatorio/CONTEXTO_REGULATORIO.md),
com as normas vigentes, o efeito de cada uma no cálculo e o inventário dos arquivos (PDFs na mesma pasta).
As referências "(3.x)" dos READMEs e procedimentos apontam para as seções daquele arquivo:

| Referência | Tema | Seção do contexto regulatório |
|---|---|---|
| 3.1 | Estrutura da tarifa: TUSD, TE, famílias e camadas | 1 |
| 3.2 | Cliente cativo e cliente livre | 2 |
| 3.3 | Desconto de fonte incentivada | 3 |
| 3.4 | Autoprodutor por equiparação (APE) | 4 |
| 3.5 | Benefícios sociais: Tarifa Social e Desconto Social | 5 |
| 3.6 | Vigência tarifária e tarifa proporcional | 6 |
| 3.7 | ERCAP | 7 |
| 3.8 | O que não é tarifa | 8 |
| — | Geração distribuída (SCEE) | 9 |

## 4. Peças comuns

```
common/
├── README.md                     este documento
├── 3-Py/
│   ├── extrai_pcat.py            tarifas homologadas -> tbl/tarifas/tarifa_long.csv (PCAT e dados abertos da ANEEL)
│   ├── le_aneel_componentes.py   leitura de uma vigência dos dados abertos da ANEEL (usado pelo extrai_pcat)
│   └── rnf_saldo.py              RNF no layout: provisão, estorno, saldo e saldo YTD (usado pela RNF de CE e RJ)
├── tbl/
│   └── tarifas/tarifa_long.csv   tarifas homologadas: distribuidora × vigência × camada × chave, 37 itens
└── contexto_regulatorio/         CONTEXTO_REGULATORIO.md, README_GD.md e as normas (PDF), uma pasta por tema
```

| Peça | Para que serve |
|---|---|
| `tbl/tarifas/tarifa_long.csv` | Tabela única de tarifas de CE e RJ (e da RNF de CE e RJ): uma linha por distribuidora, vigência, camada (TA, BE, CVA, FIN) e chave, com as datas de início e fim de cada vigência e a origem da linha (`PCAT`, `ANEEL_DADOS_ABERTOS`, `DERIVADA_RESIDENCIAL`, `TE_SUPRIMENTO`). SP mantém a sua em `SP/BW/tbl/tarifas/` |
| `3-Py/extrai_pcat.py` | Gera a tabela. Vigências recentes pelo PCAT; históricas pelos dados abertos da ANEEL (componentes tarifárias), com FIN = TA − BE − CVA. Deriva o Desconto Social nas vigências em vigor a partir de 01/01/2026 cujo PCAT não o traz. Roda a cada nova vigência |
| `3-Py/le_aneel_componentes.py` | Lê uma vigência do parquet de dados abertos da ANEEL: descarta as linhas duplicadas, aplica o de-para de componentes e confere os totais |
| `3-Py/rnf_saldo.py` | Abas da RNF no layout Receita Faturada: `Provisao`, `Estorno` (provisão do mês anterior com sinal trocado), `Saldo` e `Saldo_YTD` (provisão − provisão de dezembro do ano anterior), a partir da aba `Layout_base` do relatório detalhado de cada mês. Mesmas regras da RNF de SP, que mantém a implementação própria no notebook |
| `contexto_regulatorio/` | Embasamento regulatório (seção 3) e as normas em PDF |

## 5. Saídas padrão

Todos os projetos de faturamento gravam as mesmas abas e colunas, para que os scripts de conversão (layout Receita
Faturada, Regulação, BIP/FCT) sirvam a todos:

| Arquivo | Conteúdo |
|---|---|
| `pxq_<ref>.xlsx` (em CE e RJ, `pxq_<UF>_<ref>.xlsx`) | `Leia-me`; `Componentes` (37 itens na TA, blocos 1 e 2, colunas de ajuste e totais por camada); `Familias` (7 famílias nas 4 camadas); `Componentes_BE`; `Nao_tarifaveis_linha`; `Lotes_sem_calendario` |
| `PxQ_regulacao_<ref>.xlsx` | Para a Regulação: identificação, quantidades (energia com TUSD, energia com TE, demanda), receita e a entrega (bloco 2) item a item na BE, CVA e FIN |
| Lista de exceções do mês | Linhas sem associação direta de tarifa e divergências de desconto, por conta ou documento, com o motivo |

## 6. Convenções

- Valores em MR$, energia em MWh, demanda em MW, em toda saída e documento.
- Cada projeto tem um `sessions.md`: diário scrum com milestones, pendências com as áreas, informações a levantar
  e o registro de decisões. Não registra cada conversa; a regra resultante de uma decisão vai para o README ou o
  procedimento.
- Código Python comentado em inglês; sem estimativas escondidas: toda aproximação é documentada e mensurada.
- Código e tabelas usados por mais de um projeto ficam em `common/`.
- Dados da Enel (bases, saídas, planilhas) ficam fora do Git (`.gitignore`); as normas em PDF de
  `common/contexto_regulatorio/` são versionadas.

## 7. Pontos a revisar em breve

Mudanças da Lei 15.269/2025 que ainda não afetam o cálculo, mas vão exigir revisão nos dois projetos. Detalhe no
[contexto regulatório](contexto_regulatorio/CONTEXTO_REGULATORIO.md), seção 10.

| Ponto | Quando | O que revisar |
|---|---|---|
| Mercado livre na baixa tensão (Lei 9.074/1995, art. 15, § 17) | Industriais e comerciais até 25/11/2027; demais consumidores até 25/11/2028, depois de cumpridos os requisitos da lei | Hoje todos os livres são do grupo A, e a 1ª passada (fonte incentivada) e o regime APE estão escritos para livres do grupo A. Com livres no grupo B, rever a seleção de grupos dessas etapas, a separação TUSD/TE (o livre paga só a TUSD) e as conferências. `[SP]` seleção de grupos do regime APE e da 1ª passada. `[CE]` `[RJ]` classificação dos livres (APE e fonte incentivada pela tarifa aplicada) e conferência do desconto contra o `SUBSCARFI`. Acompanhar também as tarifas separadas para os ambientes livre e regulado, que a lei exige antes da abertura e podem mudar a tabela de tarifas |
| Encargo de sobrecontratação ou exposição involuntária (Lei 9.074/1995, art. 15-D) | Depende de regulamentação da ANEEL | Se vier como item da tarifa homologada: incluir a coluna no `extrai_pcat.py` (`SP/BW/3-Py/1-Entrega/` e `common/3-Py/`) e na tabela de tarifas, definir a família do item e o grupo no de-para do layout Receita Faturada |
| ECR: Encargo Complementar de Recursos (REN 1.000/2021, art. 310-A, incluído pela REN 1.176/2026) | A partir de 2027 | O ECR reduz o desconto de fonte incentivada e o benefício da GD II e III. Verificar como aparece na base (`[SP]` lançamento próprio ou dentro da TUSD no BW; `[CE]` `[RJ]` coluna própria ou dentro do `SUBSCARFI` na base SAMP) e se a 1ª passada continua fechando só com Fio A + Fio B |
