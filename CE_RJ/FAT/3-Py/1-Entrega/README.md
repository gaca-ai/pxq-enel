# 3-Py/1-Entrega — geração do P × Q de CE e RJ

Rodar na ordem abaixo, um mês e uma distribuidora por vez. Cada passo lê o que o anterior gravou.

| Ordem | Arquivo | O que faz | Lê | Grava |
|---|---|---|---|---|
| 01 | `01_prepara_base_livres.py` | Padroniza a base SAMP LV recebida (um arquivo por mês ou uma aba por mês) | `src/LV/*.xlsx` | `src/LV/padronizado/LV_<UF>_<AAAA-MM>.parquet` |
| 02 | `02_Abertura_PxQ_livres.ipynb` | P × Q dos livres e geradoras (Parte I), por grupo e por fatura | Base padronizada do passo 01, tarifas, Informe de Gestão, SD e TE das permissionárias | `1-Entrega/parquet/<UF>_<AAAA-MM>/livres_*.parquet` e lista de exceções dos livres |
| 03 | `03_prepara_base_cativo.py` | Separa a base dos cativos do mês em 3 parquets (documento, demais BT agrupado e CNR) | `src/CAT/entrada/` | `src/CAT/parquet/` (documento, demais BT agrupado e CNR) |
| 04 | `04_pxq_cativo.py` | P × Q dos cativos, por grupo e por fatura | Parquets do passo 03, tarifas, Informe de Gestão | `1-Entrega/parquet/<UF>_<AAAA-MM>/cativo_*.parquet`, `cativos_por_fatura_mr.parquet` e lista de exceções dos cativos |
| 05 | `05_consolida_pxq.py` | Junta livres e cativos no Excel do mês; bloqueia se faltar um processo ou se uma conferência falhar | Saídas dos passos 02 e 04 | `1-Entrega/pxq/`, `1-Entrega/pxq_regulacao/`, `1-Entrega/receita_faturada/` |
| 06 | `06_relatorio_por_fatura.py` | P × Q fatura a fatura (livres e cativos) e conciliação com o consolidado | `livres_por_fatura_mr.parquet` e `cativos_por_fatura_mr.parquet` | `1-Entrega/pxq_por_fatura/` |

## Como rodar

| Ordem | Comando (prompt do Windows, na pasta `3-Py/1-Entrega`) |
|---|---|
| 01 | `set PXQ_UFS=RJ&& set PXQ_REFS=2026-10&& python 01_prepara_base_livres.py` (vazio = todas as distribuidoras e meses) |
| 02 | Abrir o notebook, ajustar `DISTRIBUIDORA` e `REFERENCIA` no Passo 0 e rodar todas as células |
| 03 | `set PXQ_UF=RJ&& set PXQ_REF=2026-10&& python 03_prepara_base_cativo.py` |
| 04 | `set PXQ_UF=RJ&& set PXQ_REF=2026-10&& python 04_pxq_cativo.py` |
| 05 | `python 05_consolida_pxq.py RJ 2026-10` |
| 06 | `python 06_relatorio_por_fatura.py RJ 2026-10 [--formato parquet\|csv] [--output 1\|5]` |

Se o console quebrar nos acentos, acrescentar `set PYTHONIOENCODING=utf-8&&` antes do comando.

## Outras pastas

- `3-Py/lib/`: código de apoio usado pelos passos acima (Informe de Gestão, catálogo de inferências, de-para do SAMP). Não roda sozinho.
- `3-Py/2-Checks/`: conferências e análises opcionais (quadro do mês `quadro_mes.py`, do Informe de Gestão à receita explicada pela tarifa; resumo dos livres mês a mês, GD, perguntas ao Faturamento).
- `1-Entrega/` (raiz do FAT): só saídas e o procedimento (`procedimentos/PROCEDIMENTO_PXQ.md`).
- `extrai_samp_cativo_agregado.sql`: consulta de extração agregada da base dos cativos, para a TI; não faz parte da execução mensal.
