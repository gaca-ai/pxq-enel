# Release de correção – P × Q Enel SP (BW)

Primeira release de correção, depois da última release de mudanças (23/11/2026). Guia de implementação para o app
de geração dos layouts.

| Item | Conteúdo |
|---|---|
| Versão de origem | Tag `envio-TI-2026-11-23` (commit `e8c8933`, 23/11/2026) |
| Versão de destino | Commit `PENDENTE` (09/12/2026), branch `main` |
| Repositório | `C:\python_projects\claude\p_x_q` – pasta `SP/BW` |
| Unidades | MR$ nos resumos; layouts em R$ mil; energia em MWh; demanda em MW |
| Escopo | Uma correção obrigatória (seção 2) e um check novo (seção 3). Nenhum valor em R$ muda. As mudanças do repositório em `CE_RJ/` e `common/` no período são do projeto de CE e RJ e não afetam SP. |

---

## 1. Resumo das mudanças

| # | Mudança | Onde | Prioridade para o app |
|---|---|---|---|
| 1 | Ceris: energia da TUSD = "Energia Total" (com Proinfa); a da TE continua "Energia s/ Proinfa" | `Abertura_PxQ.ipynb`, Passo 12 (`ABAS_SD`, aba CERIS) | Obrigatória |
| 2 | Check novo: layout Receita Faturada × Informe de Gestão | `3-Py/2-Checks/check_informe_gestao.py` | Check |

---

## 2. Correção obrigatória

### 2.1 Energia da Ceris (suprimento) – `Abertura_PxQ.ipynb`, Passo 12

- Na versão de origem, as duas pernas da energia da Ceris (TE e TUSD) liam a coluna "Energia s/ Proinfa" da aba
  CERIS da planilha do SD.
- A TUSD é cobrada sobre a energia total: a cota do Proinfa não é vendida pela Enel SP (chega à Ceris pela CCEE),
  mas passa pela rede. Conferido nas faturas: dez/25, TE R$ 555.129,56 ÷ 278,27 R$/MWh = 1.994,93 MWh (sem
  Proinfa); TUSD R$ 8.060,41 ÷ 3,96 R$/MWh = 2.035,46 MWh (total). Jan/26 repete o padrão.
- Correção: a linha de TUSD passa a ler a coluna 8 ("Energia Total - kWh"). A linha de TE não muda.

```python
# ABAS_SD, sheet "CERIS" (1-based columns: 8 = Energia Total, 10 = Energia s/ Proinfa)
# TE is billed on the energy without the Proinfa quota (the quota reaches Ceris directly);
# TUSD is billed on the total energy, which uses the network (checked against the bills)
_item(10, 8, "CONSUMO", "E", "MWh", 0.001, None, 1.0, 15, "TE",   "Energia sem Proinfa"),
_item( 8, 8, "CONSUMO", "E", "MWh", 0.001, None, 1.0, 16, "TUSD", "Energia total (com Proinfa)"),
```

Efeitos:

| Saída | Efeito |
|---|---|
| Valores em R$ (pxq, layout, PxQ_regulacao) | Nenhum: o SD entra pelo valor faturado (regime `direto`) |
| Layout Receita Faturada, SUPRIMENTO / E, CONSUMO | Sobe pelo Proinfa da Ceris (a energia é contada uma vez, na linha de TUSD) e passa a ser igual ao Informe de Gestão |
| PxQ_regulacao, coluna "Energia com TUSD (kWh)" da Ceris | Sobe pelo Proinfa da Ceris |
| Demais colunas e linhas | Sem mudança |

Proinfa da Ceris por mês (diferença de energia que desaparece), em MWh:

| jan | fev | mar | abr | mai | jun | jul | ago | set | out | nov |
|---|---|---|---|---|---|---|---|---|---|---|
| 33,461 | 32,342 | 25,141 | 18,297 | 25,500 | 208,257 | 160,813 | 209,286 | 235,859 | 34,093 | 335,084 |

---

## 3. Check novo (pasta `2-Checks`)

### 3.1 Layout Receita Faturada × Informe de Gestão (`check_informe_gestao.py`)

- `python 3-Py/2-Checks/check_informe_gestao.py [ini fim] [--informe <xlsb>] [--rf-dir <pasta>]` →
  `2-Checks/resultados/check_informe_gestao_<ini>_a_<fim>[_<pasta>].xlsx` (abas Resumo, Por classe, Leia-me).
- Informe padrão: `src/Informe_de_Gestão_<ano>_Enel_Distribuição_SP.xlsb` (abas 2.1, 2.2 e 3.2). `--rf-dir` confere
  layouts de outra pasta (por exemplo, os gerados pelo app).
- Receita com tributos (Parcela B a ICMS) × Receita de Fornecimento; energia (CONSUMO das linhas E) × Consumo
  Faturado; demanda (CONSUMO das linhas D + DEMANDA ULTRAPASSAGEM) × Demanda Faturada. Por mês, segmento (Cativo,
  Livres) e classe.
- Segmentos: Cativo = CATIVO + SUPRIMENTO (classe 09 do Informe); Livres = LIVRE + USO D (classe 09) + GERAÇÃO.
- Dependência: lê as tabelas do Informe pela função `le_tabela` de `CE_RJ/FAT/3-Py/lib/informe_gestao.py` (leitor
  do Informe usado também por CE e RJ). O app precisa desse módulo para rodar o check.

Diferenças esperadas (todas explicadas):

| Item | Diferença | Motivo |
|---|---|---|
| Receita, por segmento | Zero | — |
| Livres, por classe | Comercial abaixo e "Geradoras (P x Q)" acima (3,5 a 4,2 MR$ por mês) | O Informe soma as geradoras em Comercial |
| Demanda do Cativo, Suprimento | +0,5 a +1,3 MW | Ultrapassagem da Ceris: o layout a traz em DEMANDA ULTRAPASSAGEM; o Informe não a soma na Ceris |
| Energia do Cativo, Suprimento | Zero depois da correção 2.1 | — |
| Resíduos pequenos | −66 MWh (Residencial, fev); +19 MWh (Industrial livre, jul) | Em análise |

---

## 4. Valores de referência para validar a implementação (out/2026)

| Relatório | Valor esperado |
|---|---|
| receita_faturada_2026-10 – SUPRIMENTO / E | CONSUMO 2.026,215 MWh (antes 1.992,122); Informe 2.026,215 MWh |
| receita_faturada_2026-10 – total | 2.644,31 MR$, sem mudança; nenhuma outra célula muda |
| PxQ_regulacao_2026-10 – Ceris | "Energia com TUSD (kWh)" +34.093 kWh; nenhuma outra coluna muda |
| check_informe_gestao out/26 | Receita: diferença zero; energia do Cativo: diferença zero; demanda do Cativo: +0,469 MW no total, com +0,658 MW no Suprimento (ultrapassagem da Ceris) |

---

## 5. Arquivos alterados

| Arquivo | Tipo |
|---|---|
| `SP/BW/1-Entrega/Abertura_PxQ.ipynb` | Alterado (Passo 12, aba CERIS) |
| `SP/BW/3-Py/2-Checks/check_informe_gestao.py` | Novo |
| `SP/BW/README.md`, `SP/BW/1-Entrega/procedimentos/PROCEDIMENTO_PXQ.md` | Documentação |

Regra detalhada no `PROCEDIMENTO_PXQ.md`, Passo 13 ("Energia da Ceris: TE sem Proinfa, TUSD com Proinfa").
