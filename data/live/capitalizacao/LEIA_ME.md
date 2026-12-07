# Regras da capitalização

As regras que `python -m marketdata atualizar capitalizacao` aplica (código em `marketdata/live/capitalizacao.py`; passo a passo em [ATUALIZACAO.md](../../../docs/operacao/ATUALIZACAO.md)). Elas reproduzem a capitalização única de 03/12/2026 (`data/research/ff3_capitalizacao_unica_20261203/corrigir.py`, que fica como registro histórico, sem mudança). A explicação das regras em português simples, com as decisões do pesquisador, está em [data/audits/capitalizacao_unica_20261203/LEIA_ME.md](../../audits/capitalizacao_unica_20261203/LEIA_ME.md).

## Os arquivos

- `regras.json`: as constantes que valem igual para todas as companhias. O leitor recusa o arquivo se ele citar uma companhia (identificador `BR_CVM_` ou código de seis dígitos).
  - Parte B: `ESCOPO_B` (os meses que a formação lê), `TIPOS_B` (ordem de desempate; autorizado nunca), `K_AUMENTO` 0,5 e `AUMENTO_OUTRA_POSICAO` (filtro de aumento), `TESOURARIA` T2 (zero, marca `sem_tes`), `EVENTOS` e `JANELA_EX_DIAS` 30 (eventos da B3), `TOL_PROVA` 0,5% (prova da janela ambígua) e `FATOR_SALTO` 2 (trava de continuidade de preço; escolha de implementação, não validada).
  - Parte C: `LIMITE_C` 1000 e `LIMITE_BUSCA_C` 100 (a busca de `casos_extremos.csv`).
  - Marca: `REGRA_MARCA` b (toda linha mensal cujo valor mudou entra no log da marca) e `TOLERANCIA_MARCA` 1e-12.
- `conferidos.json`: os casos por companhia, cada um com documento e motivo, no modelo de `data/live/quebras_excecoes.json`, que separa a exceção da regra.
  - `salto_conferido`: linha da parte B com salto de preço acima de `FATOR_SALTO` conferido um a um. Hoje só a 007544 em 2011-06 (FREs 9378 e 11631).
  - `fator_provado`: linha da parte C com documento que prova o fator de cotação. Nenhuma até hoje.
- `esperado/<safra>.json`: as contagens esperadas da execução (por parte e mudança, por causa de B, por evento e pela fonte do teste de C) e o sha256 de cada insumo. Contagem ou insumo diferente para a execução. `capunica_20261203.json` traz as de 03/12/2026: A 119/5/2, B 107/124, C 6.

## Como mudar

Uma regra nova é decisão do pesquisador: muda `regras.json` com a data e a decisão, e o esperado da safra. Um caso conferido novo entra em `conferidos.json` com o documento e o motivo. Os dois mudam a identidade da execução (o sha256 de cada arquivo vai para o `manifest.json` da saída). A próxima rodada deve incluir esta pasta no seu fecho vigiado.

Ainda não implementado (pendência 0o, etapas 4 e 5, que dependem de decisões pendentes): a emenda do mês novo, o mês 2026-10, as correções de estrutura e as fontes de C para meses novos.
