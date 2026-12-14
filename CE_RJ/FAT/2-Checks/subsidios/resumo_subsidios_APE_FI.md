# Subsídios dos clientes livres: Fonte Incentivada e Autoprodutor (APE)

## 1) Fonte Incentivada

- Incide sobre o fio da TUSD: na demanda (modalidades Azul e Verde) e na energia de ponta da Verde. Não incide na energia fora ponta, que não tem fio.
- Aplicado nos itens do PCAT de Fio A (`TUSD_RB`, `TUSD_FR`, `TUSD_CCT`, `TUSD_CCD`, `TUSD_CUSD`) e Fio B (`TUSD_FioB`). Encargos e perdas não têm desconto.
- Corresponde a um % de desconto (50% ou 100%, ou percentual ponderado pela energia incentivada), informado na Base de Subsídios.
- Na Base dos Livres, o valor do desconto aparece no campo `SUBSCARFI`.
- Norma: PRORET Submódulo 7.1, § 38.

## 2) Autoprodutor (APE)

- Incide sobre a energia (TUSD de energia, ponta e fora ponta). Não incide na demanda.
- Aplicado nos itens em que a tarifa APE do PCAT difere da tarifa do livre: `TUSD Subsidio`, `TUSD_CDE`, `TUSD_CDE_COVID`, `TUSD_PROINFA` e `TUSD_PeD`. A isenção é a diferença entre as duas tarifas, item a item e camada a camada; não a soma de uma lista de encargos. `[RJ]` vigência 2026, energia (ponta e fora ponta, mesmo valor nos dois postos): A2 e A3 87,97; A3a e A4 134,41; AS 165,38 R$/MWh. Só `TUSD_CDE` + `TUSD_CDE_COVID` + `TUSD_PROINFA` somam 141,57 R$/MWh no A4, 7,16 R$/MWh acima da diferença real.
- Corresponde à energia alocada ao autoprodutor (MWh), informada na Base de Subsídios, sem limite ao consumo do mês (o crédito se refere ao mês anterior). Alocada primeiro na ponta e o resto na fora ponta; como a isenção por MWh é igual nos dois postos, a ordem não altera o valor total, só a abertura por posto.
- Na Base dos Livres, não aparece em nenhum campo de receita nem no `SUBSCARFI`: vem como crédito no total faturado da fatura do mês seguinte. O P × Q o inclui no Passo 7c.
- Norma: PRORET Submódulo 7.1, § 18, III; Lei 9.074/1995, art. 16-B.

## 3) Autoprodutor Incentivado (os dois subsídios no mesmo cliente)

- Os dois descontos são somados, cada um na sua base, sem sobreposição:
  - Fonte Incentivada: % de desconto sobre o fio da TUSD (demanda e, na Verde, energia de ponta);
  - Autoprodutor: isenção dos itens da seção 2 (`TUSD Subsidio`, `TUSD_CDE`, `TUSD_CDE_COVID`, `TUSD_PROINFA` e `TUSD_PeD`) sobre a energia alocada.
- O cliente aparece nos dois arquivos da Base de Subsídios: com % de desconto no de Fonte Incentivada e com energia alocada no de Autoprodutor.
- Na Base dos Livres, só a parte de Fonte Incentivada aparece (receita com desconto e valor no `SUBSCARFI`). A parte de Autoprodutor não aparece. RJ, out/2026: 170 clientes nesse caso.
