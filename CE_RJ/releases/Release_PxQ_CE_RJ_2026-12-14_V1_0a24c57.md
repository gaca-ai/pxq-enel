# Release V1 – P × Q Enel CE e Enel RJ (Faturamento e RNF)

Guia de implementação da primeira versão do P × Q de CE e RJ no app de geração dos layouts. É a primeira
release de CE e RJ. Por isso não lista diferenças entre versões: descreve o processo completo (entradas, ordem
de execução, regras, saídas, conferências e valores de referência).

| Item | Conteúdo |
|---|---|
| Versão de origem | Nenhuma: primeira release de CE e RJ. As releases de SP seguem à parte (`SP/releases/`) |
| Versão de destino | Commit `0a24c57` (14/12/2026), branch `main` |
| Repositório | `C:\python_projects\claude\p_x_q` – pastas `CE_RJ/FAT`, `CE_RJ/RNF` e `common` |
| Unidades | MR$ nos resumos; layouts em R$ mil; tabelas em parquet em R$ e kWh; energia em MWh; demanda em MW |
| Escopo | Faturamento (livres, cativos e consolidação do mês) e RNF, de CE e RJ. As seções 3 a 7 são obrigatórias para o app reproduzir as entregas. A seção 8 lista os checks opcionais; a seção 10, as limitações conhecidas da V1 |
| Documentação de referência | `CE_RJ/FAT/README.md`, `CE_RJ/FAT/1-Entrega/procedimentos/PROCEDIMENTO_PXQ.md`, `CE_RJ/RNF/README.md`, `CE_RJ/RNF/1-Entrega/procedimentos/PROCEDIMENTO_RNF.md`, `common/README.md` e `common/contexto_regulatorio/CONTEXTO_REGULATORIO.md` |

---

## 1. Resumo da V1

| # | Entrega | Onde | Prioridade para o app |
|---|---|---|---|
| 1 | Tabela de tarifas comum (CE, RJ e SP; vigências de 2021 a 2026) | `common/3-Py/extrai_pcat.py` → `common/tbl/tarifas/tarifa_long.csv` | Obrigatória (a cada nova vigência) |
| 2 | Padronização da base SAMP LV (livres e geradoras) | `CE_RJ/FAT/3-Py/1-Entrega/01_prepara_base_livres.py` | Obrigatória |
| 3 | P × Q dos livres, geradoras, SD e TE das permissionárias | `CE_RJ/FAT/3-Py/1-Entrega/02_Abertura_PxQ_livres.ipynb` | Obrigatória |
| 4 | Preparação da base dos cativos (3 parquets) | `CE_RJ/FAT/3-Py/1-Entrega/03_prepara_base_cativo.py` | Obrigatória |
| 5 | P × Q dos cativos | `CE_RJ/FAT/3-Py/1-Entrega/04_pxq_cativo.py` | Obrigatória |
| 6 | Consolidação do mês: pxq, PxQ_regulacao e layout Receita Faturada | `CE_RJ/FAT/3-Py/1-Entrega/05_consolida_pxq.py` | Obrigatória |
| 7 | Base cliente a cliente (fonte única das saídas por grupo) | `livres_por_fatura.parquet` e `cativos_por_fatura.parquet` (itens 3 e 5) | Obrigatória |
| 8 | RNF: bases do sistema em parquet | `CE_RJ/RNF/3-Py/1-Entrega/prepara_base_rnf_sistema.py` (lote: `roda_prepara_base_lote.py`) | Obrigatória |
| 9 | RNF: replicação do relatório comercial, abertura por item e layout receita_nao_faturada | `CE_RJ/RNF/3-Py/1-Entrega/rnf_ce_rj.py` (lote: `roda_rnf_ce_rj_lote.py`) | Obrigatória |
| 10 | Listas de exceções do mês para o Faturamento (livres e cativos) | Itens 3 e 5 | Obrigatória |
| 11 | Quadro do mês, P × Q fatura a fatura em Excel e demais checks | `CE_RJ/FAT/3-Py/2-Checks/` | Check |

Fora da V1, ainda não feito para CE e RJ: comparação com o Mercado Receita do reajuste, check Bl1 × Bl2
(tarifa homologada × realizada), consolidado anual por família, Receitas Consolidadas, extrator para BI e
relatório de energia para BIP/FCT. Em SP esses relatórios existem e leem o pxq e o layout; quando forem
generalizados, entram numa release própria.

---

## 2. Estrutura, ambiente e dependências

### 2.1 Pastas

| Pasta | Conteúdo |
|---|---|
| `common/3-Py/` | `extrai_pcat.py` (tabela de tarifas), `le_aneel_componentes.py` (dados abertos da ANEEL), `rnf_saldo.py` (provisão, estorno e saldo da RNF; também usado por SP) |
| `common/tbl/` | `tarifas/tarifa_long.csv`; `modelo/De-Para_Modelo_PyC_sugerido.xlsx` (modelo do layout Receita Faturada, cópia do de SP com a linha GERAÇÃO / E) |
| `CE_RJ/FAT/3-Py/1-Entrega/` | Scripts 01 a 05, na ordem de execução |
| `CE_RJ/FAT/3-Py/lib/` | Módulos de apoio (não rodam sozinhos): `informe_gestao.py`, `inferencias.py`, `de_para_samp.py`, `base_por_fatura.py` |
| `CE_RJ/FAT/3-Py/2-Checks/` | Checks opcionais (seção 8) |
| `CE_RJ/FAT/tbl/` | `de_para_pxq_mr.csv` (item do P × Q → coluna do Mercado Receita) e `servicos_cobraveis.csv` (custo administrativo de inspeção das REH, identifica o CNR) |
| `CE_RJ/RNF/3-Py/1-Entrega/` | Scripts da RNF |
| `CE_RJ/RNF/docs/` | `CL_SUB_TAR.xlsx`: de-para subclasse → classe, usado pela RNF e pelo notebook dos livres |
| `CE_RJ/FAT/src/`, `CE_RJ/RNF/src/` | Arquivos de entrada (fora do Git, seção 3) |

Arquivos de apoio fora do Git (o `.gitignore` exclui `*.xlsx` e as pastas `src/`), a enviar à TI junto com a
release:

| Arquivo | Uso |
|---|---|
| `CE_RJ/RNF/docs/CL_SUB_TAR.xlsx` | De-para subclasse → classe (notebook 02 e RNF) |
| `CE_RJ/RNF/docs/tarifas_baixa_renda_aneel.xlsx` | Regras dos benefícios da Baixa Renda (RNF) |
| `CE_RJ/FAT/src/de-para_samp/de_para_samp.xlsx` | Descrição dos códigos SAMP (listas de exceções) |
| `CE_RJ/FAT/src/PCAT/<UF>/` e `CE_RJ/docs/Tarifas/componentes-tarifarias-<ano>.parquet` | Entradas do `extrai_pcat.py` (PCATs de 2025 e 2026; dados abertos da ANEEL de 2021 a 2024). Só necessárias para regerar a `tarifa_long.csv`, que está no Git |

### 2.2 Ambiente

- Python com `pandas`, `numpy`, `pyarrow` (parquet), `openpyxl` e `pyxlsb` (Informe de Gestão e relatório da
  RNF em `.xlsb`). O notebook 02 roda no Jupyter; os demais, pela linha de comando.
- Raiz do repositório pela variável `PXQ_ROOT` (padrão `C:\python_projects\claude\p_x_q`), em todos os scripts.
- Distribuidora e mês por variáveis de ambiente ou argumentos (seção 4). No console do Windows, usar
  `PYTHONIOENCODING=utf-8`.
- Memória: o P × Q dos cativos valoriza em blocos de 100 mil documentos (`CHUNK_VALORIZA`); a base cliente a
  cliente dos cativos tem cerca de 4 milhões de linhas por mês (RJ out/26: 212 MB em parquet).

### 2.3 Dependências entre os processos

| Quem lê | O quê | Consequência |
|---|---|---|
| Notebook 02 e script 04 | `common/tbl/tarifas/tarifa_long.csv` | Nova vigência tarifária exige rodar `extrai_pcat.py` antes |
| Notebook 02 | `CE_RJ/RNF/docs/CL_SUB_TAR.xlsx` | Subclasse sem de-para fica "(sem de-para)" e é informada |
| Script 05 | Saídas dos itens 3 e 5 do mesmo mês | Bloqueia se faltar um processo (seção 6) |
| `rnf_ce_rj.py` | `CE_RJ/FAT/1-Entrega/parquet/<UF>_<ref>/{cativo,livres}_{componentes,componentes_be,familias}.parquet` | Sem o P × Q do faturamento do mês, a RNF para. A RNF roda depois do faturamento |
| `rnf_ce_rj.py` | `rnf_<UF>_<mês anterior>.xlsx` (aba `Layout_base`) | Estorno e saldo: meses em ordem cronológica |
| SP, `check_informe_gestao.py` | `CE_RJ/FAT/3-Py/lib/informe_gestao.py` | Leitor do Informe comum a SP, CE e RJ (release de SP de 09/12/2026) |

O código de SP não muda nesta release. A generalização do código de SP para CE e RJ ainda não foi feita (inventário
em `CE_RJ/FAT/3-Py/README_py.md`): o conversor do layout Receita Faturada de CE e RJ está no próprio
`05_consolida_pxq.py`, com as regras do conversor de SP (seção 5.4).

---

## 3. Entradas mensais

Todas em `CE_RJ/FAT/src/` ou `CE_RJ/RNF/src/`, localizadas pelo nome padrão.

| Entrada | Pasta e nome | CE | RJ | Obrigatória |
|---|---|:-:|:-:|---|
| Base SAMP LV (livres, geradoras, distribuidoras) | `FAT/src/LV/`: `<MM>.<AAAA>_SAMP_<UF> LV.XLSX` ou vários meses num arquivo, uma aba por mês (`<mmm><aa>`) | ✓ | ✓ | Sim |
| Base SAMP de documentos dos cativos (`zisu_t_samp_m_dt`) | `FAT/src/CAT/entrada/`: csv ou zip com um csv (`<UF>_FAT_Cativo_<AAAA>.<MM>.csv`, `<UF>_<AAAAMM>_SAMP_M_DT_*.zip` ou o zip mais recente da TI `bt_br<uf>_zisu_t_samp_m_dt_*.zip`) | ✓ | ✓ | Sim |
| Base de Subsídios (autoprodutor e fonte incentivada) | `FAT/src/subsidios/<UF>_autoprodutor_<ref>.csv` e `<UF>_fonte_incentivada_<ref>.csv`, nomeados pelo mês de aplicação (mês de emissão das faturas) | ✓ | ✓ | Sim (livres) |
| Informe de Gestão do mês | `FAT/2-Checks/Informe_Gestao/`: `[RJ]` `Informe_de_Gestão_<AAAAMM>_(Enel Distribuição RJ).xlsb`; `[CE]` `Informe de Gestão <AAAA> (Enel Distribuição CE)_<AAAAMM>.xlsb` | ✓ | ✓ | Sim (conferência) |
| SD (suprimento à Elektro) | `FAT/src/SD/SD <UF> *.xlsx`, aba `<mmm><aa>` | – | ✓ | Não: sem a aba, os livres seguem com aviso |
| TE das permissionárias | `FAT/src/TE_PERMISSIONARIAS/<AAAAMM>_TE_<UF>_permissionarias*.xlsx` | – | ✓ | Não: sem o arquivo, a receita da TE vai para o não explicado, com aviso |
| Cadastro de permissionárias e geradoras | `FAT/src/cadastro/SAMP_Arquivos_Cadastro_Permissionarias_e_Geradoras_<UF>_<AAMM>.csv` | – | ✓ | Não: só identifica clientes; sem o do mês, vale o mais recente |
| De-para dos códigos SAMP | `FAT/src/de-para_samp/de_para_samp.xlsx` | ✓ | ✓ | Sim (descrições nas listas de exceções) |
| RNF – arquivos do sistema (AT e BT) | `RNF/src/<UF>/<AAAAMM>/CLIENTES_ALTA_*.txt` e `CLIENTES_BAIXAT_*.txt` (BT com cerca de 1 GB) | ✓ | ✓ | Sim |
| RNF – relatório consolidado da área comercial | `RNF/src/<UF>/<AAAAMM>/Fast_<MMAAAA>*<UF>*.xlsb` (abas `• Renda Não Faturada •`, `Check`, `CLIENTES COMUNS`) | ✓ | ✓ | Sim |
| RNF – TOI, Pendentes e Livres | `RNF/src/<UF>/<AAAAMM>/`: `*<UF>*RNF_TOI_<MMAAAA>*.xlsx`, `*<UF>*RNFClientesPendentes_<MMAAAA>*.xlsx`, `*<UF>*RNF_Livres_<MMAAAA>*.xlsx` | ✓ | ✓ | Sim |
| PCAT da nova vigência | `FAT/src/PCAT/<UF>/` + configuração da vigência em `extrai_pcat.py` | ✓ | ✓ | A cada reajuste, revisão ou recálculo |

Observação sobre a Base de Subsídios: os arquivos recebidos até agora vêm nomeados pelo mês de apuração (o
`_2026-09` traz a energia de ago/26 e é aplicado nas faturas de out/26). No repositório eles foram renomeados com
um mês a mais. Até o Faturamento mudar o nome na origem (pendência P37), o app precisa fazer o mesmo.

---

## 4. Ordem de execução mensal

Uma distribuidora e um mês por vez. Cada passo lê o que o anterior gravou.

| Passo | Script / notebook | Comando (pasta do script) | Saída |
|---|---|---|---|
| 0 | `common/3-Py/extrai_pcat.py` | `python extrai_pcat.py` (opções `--distribuidoras RJ CE SP`, `--saida`) | `common/tbl/tarifas/tarifa_long.csv` (só quando há nova vigência) |
| 1 | `01_prepara_base_livres.py` | `set PXQ_UFS=RJ&& set PXQ_REFS=2026-10&& python 01_prepara_base_livres.py` (vazio = todas as distribuidoras e meses) | `FAT/src/LV/padronizado/LV_<UF>_<ref>.parquet` e `preparacao_resumo.csv` |
| 2 | `02_Abertura_PxQ_livres.ipynb` | `DISTRIBUIDORA` e `REFERENCIA` no Passo 0; rodar todas as células | `FAT/1-Entrega/parquet/<UF>_<ref>/livres_*.parquet` e `excecoes_livres_<UF>_<ref>.xlsx` |
| 3 | `03_prepara_base_cativo.py` | `set PXQ_UF=RJ&& set PXQ_REF=2026-10&& python 03_prepara_base_cativo.py` | `FAT/src/CAT/parquet/<UF>_cativo_<ref>_{documento,demais_bt_agrupado,cnr}.parquet` e `src/CAT/outros/<UF>_cativo_<ref>_preparacao_resumo.csv` |
| 4 | `04_pxq_cativo.py` | `set PXQ_UF=RJ&& set PXQ_REF=2026-10&& python 04_pxq_cativo.py` | `FAT/1-Entrega/parquet/<UF>_<ref>/cativo_*.parquet`, `cativos_por_fatura.parquet`, `excecoes_cativo_<UF>_<ref>.xlsx` e `inferencias_cativo_<UF>_<ref>.parquet` |
| 5 | `05_consolida_pxq.py` | `python 05_consolida_pxq.py RJ 2026-10` | `pxq_<UF>_<ref>.xlsx`, `PxQ_regulacao_<UF>_<ref>.xlsx`, `receita_faturada_<UF>_<ref>.xlsx` |
| 6 | `CE_RJ/RNF/3-Py/1-Entrega/roda_prepara_base_lote.py` | `python roda_prepara_base_lote.py --uf All --de 2026-10 --ate 2026-10` (opções `--nivel`, `--forceall`) | `RNF/src/parquet/<UF>_RNF_SISTEMA_<AT|BT>_<AAAAMM>.parquet` |
| 7 | `CE_RJ/RNF/3-Py/1-Entrega/roda_rnf_ce_rj_lote.py` | `python roda_rnf_ce_rj_lote.py --uf All --de 2026-10 --ate 2026-10` (intervalo fechado, ordem cronológica; `--forceall` refaz meses já gravados) | `rnf_<UF>_<ref>.xlsx`, `receita_nao_faturada_<UF>_<ref>.xlsx` |

- Os passos 1 a 2 (livres) e 3 a 4 (cativos) são independentes entre si; o 5 exige os dois.
- O passo 7 roda um mês só por `rnf_ce_rj.py <UF> <AAAA-MM>`. Nos lotes, o erro num mês não interrompe os
  demais; relatório em `RNF/2-Checks/lote/relatorio_lote_<rnf|prepara>_<data_hora>.csv` (OK, OK COM ALERTA, ERRO,
  PULADO, NAO EXECUTADO) e log por mês em `RNF/2-Checks/lote/log_<data_hora>_<UF>_<ref>.txt`.
- Critério de sucesso: o notebook 02 e o script 04 terminam com "TODAS AS CONFERENCIAS OK"; o 05 grava os três
  Excel; a RNF grava as duas saídas (elas só recebem o nome final quando as conferências fecham).
- Depois de rodar o faturamento de novo, a RNF do mesmo mês precisa ser refeita (`--forceall`): a abertura por item
  usa a composição do bloco 2 do faturamento.

---

## 5. Regras de cálculo

O método (bloco 1 = quantidade × tarifa homologada; bloco 2 = descontos regulatórios + não explicado, fechando
com a receita) é o de SP (`common/README.md`, seção 2). Abaixo, o que é próprio de CE e RJ, com a referência da
regra detalhada.

### 5.1 Regras comuns aos dois processos

| Tema | Regra | Referência |
|---|---|---|
| Tarifa proporcional | A base não traz data de leitura. Grupo A (livres e cativos AT): vigências ponderadas pelos dias do mês civil anterior ao mês contábil. Cativos BT: 30 dias até a data do documento (`DIAS_CICLO_BT`). SD: mês de consumo (`DEFASAGEM_SD_MESES = 1`). Um ciclo com duas vigências vira uma vigência própria, com tarifas ponderadas | Procedimento, Passo 4 e Parte II |
| Vigências | `[RJ]` reajuste em 15/03. `[CE]` reajuste em 22/04 e, em 2026, recálculo (UBP) a partir de 26/08/2026, tratado como nova vigência (`2026_reajuste`, `2026_recalculo`). Histórico desde 2021 pelos dados abertos da ANEEL (FIN = TA − BE − CVA) | Procedimento, Passo 4; FAT README, seção 3 |
| Refaturamento | Sem data da fatura original na base: vigência identificada pela tarifa implícita (a 3%); sem identificação, mês anterior e o documento vai para a lista de exceções | Procedimento, Inferências |
| Fonte incentivada | Desconto só sobre a TUSD Transporte (Fio A + Fio B; PRORET 7.1, § 38) | `CONTEXTO_REGULATORIO.md`, seção 3 |
| APE | Isento de CDE, PROINFA e CDE CONTAS (PRORET 7.1, § 18, III): sai do bloco 1 a quantidade × (tarifa do livre − tarifa APE), item a item | Procedimento, Passo 9 |
| Cálculo documento a documento | Desde 14/12/2026 o bloco 2 (fonte incentivada e não explicado) fecha na receita de cada fatura; os grupos são a soma dos documentos | Procedimento, Passos 9 e 11 |
| Inferências | Catálogo único em `3-Py/lib/inferencias.py`: "regra de faturamento" (sem confirmação) ou "a confirmar" (vai para o Faturamento). Inferência fora do catálogo gera aviso | Procedimento, Inferências |

### 5.2 Livres, geradoras, SD e TE das permissionárias (notebook 02)

| Passo | Regra |
|---|---|
| 1 | Lê a base padronizada; só linhas com `Nº doc.`; `Código Arquivo` 05 = FAT, 06 = REFAT (outro código interrompe). TE das permissionárias: do arquivo próprio vem só a energia de cada documento (`CONS_TE_SUPRIMENTO`), fora do `TOTAL CONSUMO`. SD: um documento por aba, uma linha por item da fatura |
| 2 | Uma linha por grandeza (energia por posto, demanda por posto). Não tarifáveis: ultrapassagem e reativo do SD (UD/ER), bandeira, ICMS, PIS, COFINS |
| 3 | Chave de SP montada pela `Ctg.tar.` (`LVAZ` Azul, `LVVD` Verde, `GER` Geração; `AZ`/`VD` lidos como Azul/Verde) e pela coluna da grandeza. Subclasse `REVENDA` = uso da distribuição (tarifa "Distribuição" do PCAT, energia sem posto). Classe pela subclasse (`CL_SUB_TAR.xlsx`) |
| 4b | Acessante (geradoras A2 e distribuidoras) pela tarifa aplicada; `[RJ]` distribuidoras pelo cadastro, quando houver |
| 4c | APE pela tarifa da energia fora ponta igual à tarifa APE; fonte incentivada pela tarifa de demanda abaixo da TUSD cheia (> 2%). `[RJ]` Angra = APE |
| 7c | Os livres fecham no total faturado (`TOTAL_FAT`). Créditos da Base de Subsídios na receita das linhas: isenção APE (energia alocada × (tarifa do livre − tarifa APE), primeiro na ponta) com os tributos do crédito em linhas negativas de ICMS, PIS e COFINS; fonte incentivada (percentual × fio) só nas contas sem `SUBSCARFI`. Depois, linhas não tarifáveis `ICMS_DEVEC` (documentos só com `TOTAL_FAT`) e `OUTROS` (sobra do `TOTAL_FAT` por documento; pode ser negativa) |
| 9 | Bloco 2 por documento: isenção APE, desconto de fonte incentivada (só Fio A e Fio B) e não explicado (proporcional a todos os itens). Distribuidoras e TE das permissionárias: só não explicado (regime `uniforme`) |
| 11 | Base cliente a cliente `livres_por_fatura.parquet` (seção 6.2) |

### 5.3 Cativos (scripts 03 e 04)

Subconjuntos da base (cada documento no primeiro em que se encaixa; o CNR é avaliado antes):

| # | Subconjunto | Critério | Tratamento |
|---|---|---|---|
| 8 | CNR (TOI) | Resíduo do `total_fat` (depois de receitas, bandeira e tributos) igual a um custo administrativo de inspeção de `tbl/servicos_cobraveis.csv`, a R$ 0,01 | Fora da valorização, da Tarifa Social e do não explicado: receita na linha `CNR`, energia na coluna CONSUMO dessa linha |
| 1 | GD (BT e AT) | `tipo_arquivo` 03, 04, 08 a 13 | Documento a documento |
| 2 | Refaturamento | `tipo_arquivo` 02 | Documento a documento |
| 3 | AT sem GD | `subgrupo_tarifa` do grupo A | Documento a documento |
| 4 | Baixa renda | `subgrupo_tarifa` 2 a 19, 41, 45 a 48, 51, 57, 60, 62 a 70 | Documento a documento |
| 5 | Consumo próprio | `classe_consumo` 8 | Documento a documento |
| 6 | Sem grandeza tarifável | Sem energia, demanda nem receita tarifável | Documento a documento |
| 7 | Demais BT | O restante | Agrupado por tipo de arquivo, classe, modalidade, subgrupo e data |

Regras do P × Q dos cativos:

| Tema | Regra |
|---|---|
| Receita | Soma das colunas de receita, bandeira, UD/ER e tributos; o `total_fat` não entra (só informado) |
| Tarifa Social | Faixa pelo subgrupo SAMP (67 até 80 kWh; 68 acima); regimes testados a 3%: faixa gratuita, sem faixa gratuita, Desconto Social |
| GD | Classe GD I, II ou III inferida pela receita (regras do SCEE, Lei 14.300/2022, a 1%), encargo da classe sobre a energia compensada em linha SCEE; consumo mínimo (30, 50 ou 100 kWh, a 2%); energia compensada da GD II inferida pela receita; sem regra que explique, GD0 |
| Chave pela tarifa | Demanda cobrada pela TUSDg do subgrupo (a 1%) valorizada pela chave de geração (inferência a confirmar) |
| Irrigação e aquicultura | Desconto no horário reservado como ajuste próprio: `[CE]` A 90% / B 73%; `[RJ]` A 70% / B 60% |
| Lista de exceções | Só o que gera não explicado: P × Q fora de 3% / R$ 1 da receita ou chave sem tarifa |

### 5.4 Consolidação e layout Receita Faturada (script 05)

Livres e cativos empilhados (coluna `Source`). Layout pelas regras do conversor de SP, com as diferenças do SAMP:

| Tema | Regra |
|---|---|
| Opção de compra | Livres (APE e fonte incentivada inclusive) em LIVRE; distribuidoras em USO D; TE das permissionárias em SUPRIMENTO; geradoras em GERAÇÃO; cativos GD I em SCEE - GD1, GD II e GD III em SCEE - GD2, GD0 e regular em CATIVO |
| Não tarifáveis | ICMS (inclusive o ICMS DEVEC dos livres), PIS e COFINS; bandeira; ultrapassagem e reativo explícito em UD/ER |
| Tributos | O SAMP não separa TE e TUSD: repartidos entre D e E pela proporção do bloco 2 total da mesma opção, classe e tipo de faturamento |
| Grades | FAT; REFAT (REFAT, estorno e conta nova); CNR só nos cativos (receita em Outros, energia em CONSUMO da linha E) |
| Coluna Outros | Linhas sem tarifa, receita do CNR, linha `OUTROS` dos livres e resíduo sem item tarifário do bloco 2; aberta por natureza na aba `Conferencia` |
| Unidades | R$ mil; CONSUMO em MWh (linha E) ou MW (linha D) |

### 5.5 RNF (rnf_ce_rj.py)

| Etapa | Regra |
|---|---|
| Replicação do relatório comercial | Cada fonte vira linhas RNF por classe, subgrupo e modalidade (energia, bruto, PIS/COFINS, líquido, bandeira). Sistema grupo B e A pela versão (lida ou CONSFAT) que reproduz o relatório; lotes estimados líquidos dos já presentes no arquivo; ajuste ao relatório; TOI e Pendentes por grupo e classe; Livres pela linha do mês. O total de cada fonte fecha com o relatório, ou o processo para |
| Escopo do fechamento | Classes fora da aba `Check` (Consumo Próprio; `[CE]` dez/25 também Revenda) identificadas pela combinação que reproduz o total |
| PIS/COFINS | Sistema: por dentro (líquido = bruto × (1 − alíquota do mês)); TOI e Pendentes: fator do próprio arquivo (`TOL_FATOR` 1e-4); Livres: por fora (`PIS_LIVRES`) |
| Abertura por item | Líquido distribuído pelo bloco 2 do P × Q do faturamento do mês (mesmo processo, subgrupo, modalidade, classe e unidade); sem correspondência, critério relaxado (subgrupo e modalidade; subgrupo; grupo e classe; grupo) e o nível fica registrado. Cativos: só FAT regular tarifável; livres: sem geração e suprimento |
| Layout e saldo | Modelo comum; abas `Provisao`, `Estorno` (− `Layout_base` do mês anterior), `Saldo` e `Saldo_YTD` (− `Layout_base` de dezembro anterior), pelas regras de SP em `common/3-Py/rnf_saldo.py`. Coluna Covid Migrantes zerada |

---

## 6. Saídas

### 6.1 Faturamento

| Arquivo | Conteúdo |
|---|---|
| `FAT/1-Entrega/parquet/<UF>_<ref>/livres_<tabela>.parquet`, `cativo_<tabela>.parquet` | `componentes`, `componentes_be`, `familias`, `nao_tarifaveis`, `regulacao`, `regulacao_mr`, `conferencia_informe`, `controle`; mesmas colunas nos dois processos (colunas de SP + `Tipo de mercado (MR)` e `Inferência`) |
| `FAT/1-Entrega/parquet/<UF>_<ref>/livres_por_fatura.parquet`, `cativos_por_fatura.parquet` | Base cliente a cliente (6.2) |
| `FAT/1-Entrega/pxq/pxq_<UF>_<ref>.xlsx` | Leia-me, Resumo (quadro (a) a (i) por processo e total), Componentes, Componentes_BE, Familias, Nao_tarifaveis_linha, Conferencia_Informe, Controle |
| `FAT/1-Entrega/pxq_regulacao/PxQ_regulacao_<UF>_<ref>.xlsx` | PxQ_regulacao (bloco 2 em BE, CVA e FIN) e Regulacao_MR (formato do Mercado Receita) |
| `FAT/1-Entrega/receita_faturada/receita_faturada_<UF>_<ref>.xlsx` | Layout Receita Faturada (R$ mil) com a aba Conferencia |
| `FAT/2-Checks/lista_excecoes/excecoes_<livres|cativo>_<UF>_<ref>.xlsx` | Para o Faturamento: abas `Leia-me`, `Resumo`, `Docs não explicado` e `Inferências` (só as a confirmar) |

### 6.2 Base cliente a cliente (fonte única)

Mesmo layout nos dois processos (`3-Py/lib/base_por_fatura.py`); as demais saídas do mês são a soma dela. Uma
linha por fatura × dimensões do Mercado Receita × tipo de linha; os demais BT dos cativos entram agrupados (sem
número de documento, com `Qtd. documentos`).

| Bloco | Colunas |
|---|---|
| Identificação | `Processo`, `Base`, `Source`, `Distribuidora`, `Documento`, `Conta contrato` (só livres), `Origem` (DOCUMENTO ou AGRUPADO), `Qtd. documentos`, `Subconjunto`, `Tipo de linha` |
| Dimensões do MR | `TipoMercado`, `Modalidade`, `Subgrupo`, `Classe`, `Subclasse`, `Detalhe`, `Agente`, `Posto`, `OPÇÃO`, `AnoMes`, `Inferência` |
| Quantidades | `D` (kW), `TUSD_E` e `TE_E` (MWh) |
| Receita | `RECEITA DE FORNECIMENTO` (R$) |
| Cálculo (linhas tarifáveis, R$) | `Valor à tarifa de aplicação`, `Valor tarifa homologada`, `Desconto Tarifa Social`, `Desconto irrigação e aquicultura`, `Isenção autoprodutor – APE`, `Desconto fonte incentivada`, `Não explicado`, `Receita sem item tarifário` |
| Itens | Colunas do Mercado Receita (BE, `CVA_*`, `FinCT_*`) pelo `tbl/de_para_pxq_mr.csv` |

Tipos de linha: `Tarifável` e, só com a receita, `ICMS`, `PIS`, `COFINS`, `ICMS DEVEC`, `Bandeira`, `UD/ER`, `CNR`,
`Sem tarifa` e `Outros`.

### 6.3 RNF

| Arquivo | Conteúdo |
|---|---|
| `RNF/1-Entrega/rnf/rnf_<UF>_<ref>.xlsx` | `Leia-me`, `Resumo` (MWh e MR$ por fonte), `Linhas_RNF`, `Conciliacao_classe`, `Familias`, `Componentes`, `Componentes_BE`, `Layout_base` (fonte do estorno do mês seguinte), `Conferencia` |
| `RNF/1-Entrega/receita_nao_faturada/receita_nao_faturada_<UF>_<ref>.xlsx` | Layout (R$ mil): `Provisao`, `Estorno`, `Saldo`, `Saldo_YTD` (quando houver os meses de referência) e `Conferencia` |

---

## 7. Conferências bloqueantes

| Processo | Conferência | Efeito se falhar |
|---|---|---|
| Livres e cativos | Bloco 2 + receita sem item tarifário = receita, por documento e no total | `CONFERENCIAS_OK` falso; a consolidação não roda |
| Livres e cativos | TA = BE + CVA + FIN; abatimento ≤ receita do item; tarifável + não tarifável = receita da base | Idem |
| Livres | Bloco 2 + `Outros` = total faturado | Idem |
| Livres e cativos | Base cliente a cliente soma o total faturado (livres) ou a soma das receitas (cativos) e as saídas por grupo coluna a coluna | Idem; o script 05 repete a conferência |
| Consolidação | As duas tabelas `controle` com `CONFERENCIAS_OK`, todas as tabelas presentes e da mesma execução | Nenhum Excel é gerado; o motivo é listado |
| Layout | Gravado = receita total do P × Q; coluna Outros = soma das naturezas | Diferença na aba `Conferencia` |
| RNF | Total de cada fonte = relatório; bloco 2 aberto = líquido; TA = receita; TA = BE + CVA + FIN; energia aberta = energia da RNF; layout total − gravado − fora = 0 | Saídas não recebem o nome final |

Conferências informativas (não bloqueiam): Informe de Gestão (`INFORME_OK`, tolerância de 1% no total de energia e de
receita; a abertura por classe não é meta) e subsídio de fonte incentivada calculado × informado na base
(`SUBSIDIO_OK`, tolerância de 0,1 MR$ por categoria tarifária).

---

## 8. Checks opcionais (`CE_RJ/FAT/3-Py/2-Checks`)

| Script | Saída | Uso |
|---|---|---|
| `quadro_mes.py` | `2-Checks/quadro_mes/quadro_<UF>_<primeiro mês>[_a_<último mês>].xlsx`; com `--separado`, `quadro_<UF>_<mês>_livres_cativos.xlsx` | Do Informe de Gestão à receita explicada pela tarifa |
| `pxq_por_fatura_xlsx.py` | `2-Checks/pxq_por_fatura/pxq_livres_por_fatura_<UF>_<ref>.xlsx` | P × Q dos livres fatura a fatura (os cativos passam do limite de linhas do Excel) |
| `resumo_livres_meses.py` | `2-Checks/proporcional/resumo_livres.csv` | Quadro (a) a (i) dos livres mês a mês |
| `gera_perguntas_cativo.py`, `extrai_docs_excecao.py`, `classifica_gd.py` | `2-Checks/lista_excecoes/`, `2-Checks/gd/` | Material para o Faturamento |
| `pxq_cativo_documento.py` | `2-Checks/pxq_cativo_documento/` | Referência de desenvolvimento; não usar (ainda com a vigência da data do documento, P30) |

---

## 9. Valores de referência para validar a implementação (RJ, out/2026)

Execução de 14/12/2026 no código desta release (livres, cativos e consolidação). O CE fica para uma atualização
desta release: os cativos de out/26 já foram rodados no código atual, mas os livres não.

### 9.1 Faturamento – quadro do mês (`pxq_RJ_2026-10.xlsx`, aba Resumo), MR$

| Item | Livres | Cativos | Total |
|---|---:|---:|---:|
| (a) Receita faturada (base tarifável) | 94,34 | 531,83 | 626,17 |
| (b) Bloco 1 (tarifa cheia) | 140,08 | 565,50 | 705,58 |
| (c) Diferença a explicar, (b) − (a) | 45,74 | 33,67 | 79,41 |
| (d) Tarifa Social | 0,00 | −32,62 | −32,62 |
| (d') Irrigação e aquicultura | 0,00 | −0,002 | −0,002 |
| (e) Isenção APE | −10,56 | 0,00 | −10,56 |
| (f) Fonte incentivada | −35,18 | 0,00 | −35,18 |
| (g) Não explicado, líquido | 0,001 | −1,38 | −1,38 |
| (h) Resíduo sem item tarifário | 0,00 | 0,32 | 0,32 |
| (i) Não explicado, bruto | 0,002 | 1,71 | 1,71 |
| Não tarifáveis | 71,05 | 194,79 | 265,84 |
| Receita da base (livres: total faturado; cativos: soma das colunas) | 165,39 | 726,62 | 892,01 |

### 9.2 Faturamento – controle, base cliente a cliente e Informe de Gestão

| Relatório | Valor esperado |
|---|---|
| Controle, livres | 4.917 documentos; ICMS DEVEC 21,90 MR$; `Outros` 2,38 MR$ líquido e 12,95 MR$ em módulo; crédito de isenção APE 10,23 MR$ (tributos do crédito 3,81); crédito de fonte incentivada 3,08 MR$; `CONFERENCIAS_OK` verdadeiro |
| Controle, livres – subsídio | Desconto de fonte incentivada 35,18 × informado na base 34,55 MR$ (diferença 0,63; `SUBSIDIO_OK` falso, informativo) |
| Controle, cativos | 2.777.034 documentos; CNR 3.301 documentos e 7,49 MR$; `total_fat` 813,13 MR$ (só informado); `CONFERENCIAS_OK` verdadeiro |
| `livres_por_fatura.parquet` | 20.247 linhas, 4.908 documentos; soma 165,39 MR$ = total faturado (tarifável 94,34; ICMS 39,70; ICMS DEVEC 21,90; COFINS 4,61; PIS 1,01; UD/ER 1,45; Outros 2,38) |
| `cativos_por_fatura.parquet` | 3.935.034 linhas; soma 726,62 MR$ = soma das receitas (tarifável 531,83; ICMS 167,51; COFINS 13,94; PIS 3,06; bandeira 4,74; CNR 4,36; UD/ER 1,17) |
| Informe de Gestão, livres | Energia 361.719 × 361.861 MWh (−142; −0,04%); receita com tributos 142,69 × 143,09 MR$ (−0,39; −0,27%) |
| Informe de Gestão, cativos | Energia 566.780 × 566.757 MWh (+23; 0,00%); receita com tributos 723,53 × 721,61 MR$ (+1,92; +0,27%) |

### 9.3 Layout Receita Faturada (`receita_faturada_RJ_2026-10.xlsx`, aba Conferencia), MR$

| Grade / opção | Valor |
|---|---:|
| FAT / CATIVO | 642,54 |
| FAT / LIVRE | 152,20 |
| FAT / SCEE - GD1 | 59,09 |
| FAT / SCEE - GD2 | 23,52 |
| FAT / USO D | 8,69 |
| FAT / GERAÇÃO | 2,61 |
| FAT / SUPRIMENTO | 1,98 |
| REFAT / CATIVO | −6,02 |
| REFAT / LIVRE | −0,38 |
| REFAT / GERAÇÃO | 0,26 |
| REFAT / USO D | 0,02 |
| CNR / CATIVO | 7,49 |
| Total gravado | 892,01 (= receita do P × Q; diferença zero; nada fora do layout) |
| Coluna Outros | 7,07 (CNR 4,36; `OUTROS` dos livres 2,38; resíduo sem item tarifário 0,32; linhas sem tarifa 0,003) |

### 9.4 RNF (`rnf_RJ_2026-10.xlsx` e `receita_nao_faturada_RJ_2026-10.xlsx`)

| Fonte | Energia (MWh) | Bruto (MR$) | PIS/COFINS (MR$) | Líquido (MR$) | Bandeira (MR$) |
|---|---:|---:|---:|---:|---:|
| Sistema grupo B | 209.544 | 199,74 | 5,95 | 193,79 | 0,00 |
| Lotes estimados | 9.194 | 8,33 | 0,25 | 8,08 | 0,00 |
| Ajuste ao relatório | 78 | 0,09 | 0,00 | 0,08 | 0,00 |
| Sistema grupo A, energia | 55.647 | 43,07 | 1,28 | 41,79 | 0,00 |
| Sistema grupo A, demanda | – | 14,96 | 0,45 | 14,51 | 0,00 |
| TOI | 128.837 | 118,77 | 3,44 | 115,33 | 0,00 |
| Pendentes | 181.739 | 183,95 | 5,32 | 178,63 | 3,48 |
| Livres | 383.275 | 82,77 | 2,40 | 80,38 | 0,00 |
| Total | 968.314 | 651,68 | 19,09 | 632,59 | 3,48 |

- Todas as conferências da aba `Conferencia` com diferença zero (layout: R$ 0,001 de arredondamento).
- Layout: `Provisao` 655,16 MR$ (líquido + PIS/COFINS + bandeira); `Estorno` −704,32 MR$ (provisão de set/26);
  `Saldo` −49,16 MR$. Sem `Saldo_YTD` (dez/25 do RJ não processado).
- Os totais por fonte não dependem do faturamento. A abertura por família (aba `Familias`) depende: as saídas de
  referência são de 07/12/2026, anteriores ao cálculo documento a documento do faturamento, e serão refeitas
  junto com a atualização do CE.

---

## 10. Limitações conhecidas da V1

Pendências com as áreas, detalhadas em `CE_RJ/FAT/sessions.md` (parte 2) e `CE_RJ/RNF/sessions.md`. Nenhuma
impede a execução; elas afetam a classificação ou o não explicado.

| Tema | Efeito na V1 | Pendência |
|---|---|---|
| Classificação GD I, II e III no `tipo_arquivo` da base | Classe inferida pela receita; o total do GD está certo | P3 (Faturamento) |
| Composição do `TOTAL_FAT` (livres) e do `total_fat` (cativos): CIP, reativo excedente, retenções | Livres: vai para `Outros`, que pode ser negativo; cativos: fora da receita, só informado | P8, P16, P28, P34, P35 |
| Energia compensada e consumo bruto da GD na base | Energia compensada da GD II inferida pela receita; `[CE]` não explicado concentrado na GD | P18, P27 |
| Desconto Social nos subgrupos da Tarifa Social | Inferido pela receita (a confirmar) | P21, P23 |
| Base de Subsídios nomeada pelo mês de apuração; arquivos de FI do CE de set e out/26 idênticos | O app precisa renomear (seção 3) | P37 |
| Base de cálculo do desconto de fonte incentivada (tarifa de aplicação × fio) | O P × Q aplica a regra da ANEEL (fio); a diferença contra o faturado vai para `Outros` | P33, P36 |
| `[CE]` subsídio de fonte incentivada calculado acima do informado na base | Diferença informada no controle (`SUBSIDIO_OK`) | P24 |
| `[CE]` base SAMP LV de mar/26 | Aba descartada; mar/26 fora dos livres do CE | P29 |
| Data da fatura original do refaturamento, lote de leitura e identificador de CNR | Vigência pela tarifa implícita; CNR pelo custo de inspeção (TOI anterior a 2025 não identificado) | P20 (TI) |
| RNF: relatórios por tarifa média, sem demanda em kW nem posto | Demanda e posto pela composição do faturamento | RNF README, seção 3 |
| RNF: diferenças com a consolidação | `[CE]` ago e set/26: bandeira do Pendentes fora da consolidação do CE; `[RJ]` out/26: TOI −0,50 MR$ (Consumo Próprio). Aceitas em 10/12/2026 | RNF README, seção 5.2 |

---

## 11. Ponto em aberto: acoplamento ao app

A estrutura de acoplamento ao app (pacote comum a SP, CE e RJ, configuração por distribuidora e o que fica
específico de cada uma) ainda não foi definida: depende do código do app, que ainda não recebemos. Até lá, a V1
segue a estrutura do repositório descrita na seção 2. Pontos a decidir com a TI:

- reaproveitamento do código de SP (inventário em `CE_RJ/FAT/3-Py/README_py.md`), em especial o conversor do layout
  Receita Faturada, hoje duplicado entre `SP/BW/3-Py/1-Entrega/gera_receita_faturada.py` e `05_consolida_pxq.py`;
- notebook 02: no app, sugiro executá-lo como script (`jupytext`, como já é feito com os cativos) ou pelo
  executor de notebooks;
- leitura das entradas por nome padrão (seção 3) ou por configuração do app.

---

## 12. Arquivos da V1

| Arquivo | Tipo |
|---|---|
| `common/3-Py/extrai_pcat.py`, `common/3-Py/le_aneel_componentes.py` | Tabela de tarifas |
| `common/3-Py/rnf_saldo.py` | Provisão, estorno e saldo da RNF (comum com SP) |
| `common/tbl/tarifas/tarifa_long.csv`, `common/tbl/modelo/De-Para_Modelo_PyC_sugerido.xlsx` | Tabelas comuns |
| `CE_RJ/FAT/3-Py/1-Entrega/01_prepara_base_livres.py` a `05_consolida_pxq.py` | Execução mensal do faturamento |
| `CE_RJ/FAT/3-Py/lib/informe_gestao.py`, `inferencias.py`, `de_para_samp.py`, `base_por_fatura.py` | Módulos de apoio |
| `CE_RJ/FAT/tbl/de_para_pxq_mr.csv`, `CE_RJ/FAT/tbl/servicos_cobraveis.csv` | Tabelas do processo |
| `CE_RJ/FAT/3-Py/2-Checks/*.py` | Checks opcionais |
| `CE_RJ/RNF/3-Py/1-Entrega/prepara_base_rnf_sistema.py`, `rnf_ce_rj.py`, `roda_prepara_base_lote.py`, `roda_rnf_ce_rj_lote.py` | Execução mensal da RNF |
| `CE_RJ/RNF/docs/CL_SUB_TAR.xlsx`, `tarifas_baixa_renda_aneel.xlsx`, `CE_RJ/FAT/src/de-para_samp/de_para_samp.xlsx` | Apoio, fora do Git (seção 2.1) |
| `CE_RJ/FAT/3-Py/1-Entrega/extrai_samp_cativo_agregado.sql` | Consulta de extração agregada dos cativos, para a TI (fora da execução mensal) |
| READMEs, procedimentos e sessions de `CE_RJ/FAT`, `CE_RJ/RNF` e `common` | Documentação |

As regras detalhadas estão no `PROCEDIMENTO_PXQ.md` (Partes I e II, Passos 15 a 17 e Inferências) e no
`PROCEDIMENTO_RNF.md` (seções 4 a 7).
