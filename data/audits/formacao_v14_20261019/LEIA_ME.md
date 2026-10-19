# Formação v14 (19/10/2026)

A formação v14 é a [formação v13](../formacao_v13_20261018/LEIA_ME.md) sobre o painel contábil v14 ([LEIA_ME](../v14_20261019/LEIA_ME.md)), com as correções e as escolhas da [avaliação dos gaps](../avaliacao_gaps_v13_20261019/RELATORIO_GAPS_V13.md).

A configuração é [formacao_v14.json](formacao_v14.json), gerada por [preparar_formacao_v14.py](preparar_formacao_v14.py). As variantes de limiar de 3 pp e 10 pp ficam em `variantes/`. A v13 fica preservada.

## Correções necessárias

- **JSL pela série B3:** o Yahoo só tem barras de JSLG3.SA desde 10/09/2020. A JSL (CVM 022020) ficava sem cobertura de 2012 a 2020.
  - O intervalo de 03/01/2011 a 17/09/2020 passa à série de retorno total da B3 (JSLG3.B3, 4.046 barras), como os outros papéis sem série no provedor. Os 2.578 pregões entram também no volume da liquidez.
  - A identidade foi conferida: mesmo código CVM, CNPJ 52.548.435/0001-79 e ISIN BRJSLGACNOR2. A Simpar é outra companhia (CVM 025003, SIMH3 desde 18/09/2020).
  - Só o intervalo da JSL muda. NATU3 e MOVI3 continuam no Yahoo, para não mexer em retornos que já existem.
- **Censura à esquerda de 2011 (57 candidatos):** passam a censurados os papéis com primeiro pregão até 10/01/2011 que negociam na COTAHIST de 2010. O critério anterior exigia o primeiro pregão até 03/01/2011, e um papel que negociou só em 04 ou 05/01/2011 ficava com histórico incompleto.
- **Fim de cobertura de 2026 (29 papéis):** os candidatos fechados entre 01/11 e 30/12/2025 que negociam na COTAHIST de 2026 voltam a abertos. A regra vale só no último intervalo do papel e quando ele tem mais de um dia. Os intervalos de um dia são renomeações, como AXIA5.

## Escolha metodológica: liquidez em dois níveis

Decisão do pesquisador de 19/10/2026: afrouxar a liquidez da base principal para presença de 0,90 e 6 meses de listagem.

- **Como foi implementada:** a regra da v13 continua como nível principal (presença de 0,95 e um ano de histórico).
  - O nível flexível só vale numa data em que nenhum papel da companhia passa no principal: `instrument_policy.fallback_minimum_presence = 0,90` e `fallback_minimum_history_days = 182`. Com 6 meses de listagem, a presença é medida na janela que o papel tem.
  - A coluna `selection_tier` diz qual nível escolheu o papel: `main`, `fallback` ou nula, quando nada é selecionado.
- **Por que em dois níveis:** a leitura direta (presença de 0,90 para todos os papéis) foi testada e descartada.
  - Ela não só acrescentava linhas: com a prioridade ON > PN, trocava o papel de 134 linhas já selecionadas em 34 companhias, passando de uma PN muito negociada a uma ON menos negociada.
  - Dessas, 17 perdiam o retorno observado, porque a ON não tinha negócio na ponta da janela. Além disso, 5 correções de retorno auditadas (feitas para a PN) deixavam de valer.
  - A avaliação dos gaps tratava as linhas perdidas inteiras entre 0,90 e 0,95, não a troca de papel. O registro está em [selecao_sem_niveis_v14.csv](selecao_sem_niveis_v14.csv).
  - **Ponto para o pesquisador:** a leitura sem níveis continua possível. Basta trocar as chaves `fallback_*` por `minimum_presence = 0,90` e `minimum_history_days = 182`.
- Sem as chaves `fallback_*`, o código novo reproduz a formação v13: mesmas linhas e valores. Só mudam o caminho do arquivo nas colunas `*_snapshot` e a coluna `history_days` de `candidatos_liquidez`.

## Trava contra a v13 ([comparar_formacao_v14.py](comparar_formacao_v14.py), [trava_formacao_v14.json](trava_formacao_v14.json))

- **Linhas:** as mesmas 18.299. Coluna nova: `selection_tier`.
- **Causas por linha** ([mudancas_formacao_v14.csv](mudancas_formacao_v14.csv)):
  - liquidez_v14: 678;
  - candidato_corrigido: 1.860, quase todas só pelo rótulo `occurrence_start`/`occurrence_end` de linhas sem papel;
  - jsl_serie_b3: 37;
  - painel_contabil_v14: 409;
  - "outra": nenhuma.
- **Seleção:** 11.735 → 12.336 linhas selecionadas (+601).
  - Por causa: liquidez 459, candidatos corrigidos 105, JSL 37.
  - Nenhuma linha deixa de ser selecionada. Nenhuma linha selecionada nas duas versões troca de papel.
  - Toda linha nova pela liquidez vem do nível flexível (565 linhas no nível flexível ao todo).
- **Retornos:** 11.430 → 11.950 observados (520 das 601 novas linhas selecionadas). As linhas que só mudam pelo painel contábil não têm retorno alterado.

## Como rodar (da raiz)

```
python data/audits/formacao_v14_20261019/preparar_formacao_v14.py
cd data/audits/formacao_v14_20261019 && python -m marketdata formation formacao_v14.json && cd -
python data/audits/formacao_v14_20261019/comparar_formacao_v14.py
```

Para as variantes, rode `preparar_formacao_v14.py 3` e `preparar_formacao_v14.py 10`, depois a formação em `variantes/limiar_<n>pp`.
