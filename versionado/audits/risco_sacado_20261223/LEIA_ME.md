# Risco sacado em coluna própria (23/12/2026)

No risco sacado, o banco paga o fornecedor à vista e a companhia paga o banco no vencimento, muitas vezes com prazo maior. O balanço mostra isso com nomes diferentes: risco sacado, forfait, confirming e convênio. A conta fica em fornecedores (2.01.02) ou em "Outras obrigações".

**Decisão do pesquisador (23/12/2026 23:30 UTC): "Fora da dívida, em coluna própria".** A leitura está ligada no dicionário da rodada6. A v17 não muda.

```
python versionado/audits/risco_sacado_20261223/medir.py <pasta dos zips de DFP e ITR dos dados abertos da CVM>
python versionado/audits/risco_sacado_20261223/montar_chave.py --gravar
```

## O que a leitura faz

A chave `supplier_finance` do dicionário (marketdata/analytics/balance_evidence.py) cria `supplier_finance_short` e `supplier_finance_long`: a soma das contas do passivo de cada prazo com um dos nomes de `politica.json`. A dívida não muda.

- **Sem conta com esse nome, o valor é ausente, e não zero.** A companhia pode ter risco sacado e mostrá-lo só na nota, ou somado aos fornecedores. A causa fica em `supplier_finance_not_shown_in_balance`.
- **Conta que mistura fornecedores e risco sacado fica fora** (Natura, Sequoia e Marfrig em 2022): o balanço não separa os dois.
- **O que a companhia já lançou em empréstimos fica na dívida** e não vai para a coluna.

## Medição na base da v17

`linhas.csv`: 915 linhas de 64 companhias, de 12/2014 a 03/2026. A mediana é 1,3% do ativo, e em 110 linhas passa de 5%. O maior caso é o da Americanas em 06/2024 (61% do ativo).

- As 275 linhas de 18 companhias contadas antes ([divida_outras_obrigacoes](../divida_outras_obrigacoes_20261223/LEIA_ME.md)) eram só as de "Outras obrigações". Aqui entram também as de fornecedores.
- **A série não é comparável no tempo sem cuidado.** O número de linhas dobra de 2021 para 2023. Parte disso é divulgação: a regra contábil internacional que pede o detalhe desses acordos vale desde 2024, e muitas companhias só então abriram a conta. A ausência antes disso não prova que não havia.
- "Fornecedores - Convênios - Aquisição" do Assaí é a compra de lojas do Extra paga pelo banco. Entra pelo nome.
- O nome foi lido no balanço. As notas dessas companhias não foram lidas.

## O que falta

Provar no PC, com a chave sozinha, que só aparecem as duas colunas novas e nada mais muda ([roteiro da fase F](../../../docs/pesquisa/FASE_F_RODADA_INTEIRA.md)).
