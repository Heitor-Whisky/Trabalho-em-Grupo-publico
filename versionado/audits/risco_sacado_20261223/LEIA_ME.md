# Risco sacado em coluna própria (23/12/2026)

No risco sacado, o banco paga o fornecedor à vista e a companhia paga o banco no vencimento, muitas vezes com prazo maior. O balanço mostra isso com nomes diferentes: risco sacado, forfait, confirming, convênio, cessão de crédito por fornecedores, reverse factoring e, nas concessionárias, floor plan. A conta fica em fornecedores (2.01.02) ou em "Outras obrigações".

**Decisão do pesquisador (23/12/2026 23:30 UTC): "Fora da dívida, em coluna própria".** A leitura está ligada no dicionário da rodada6. A v17 não muda.

```
python versionado/audits/risco_sacado_20261223/medir.py <pasta dos zips de DFP e ITR dos dados abertos da CVM>
python versionado/audits/risco_sacado_20261223/montar_chave.py --gravar
```

## O que a leitura faz

A chave `supplier_finance` do dicionário (marketdata/analytics/balance_evidence.py) cria `supplier_finance_short` e `supplier_finance_long`: a soma das contas do passivo de cada prazo com um dos nomes de `politica.json`. A dívida não muda.

- **Sem conta com esse nome, o valor é ausente, e não zero.** A companhia pode ter risco sacado e mostrá-lo só na nota, ou somado aos fornecedores. A causa fica em `supplier_finance_not_shown_in_balance`.
- **Conta que existe e só aparece zerada também fica ausente, com causa própria** (`supplier_finance_shown_as_zero`): 313 linhas de 37 companhias. O zero pode ser saldo quitado (Americanas em 09/2024), mas na Natura e na Marfrig de 2022 ele convive com a conta que mistura fornecedores e risco sacado.
- **Conta que mistura fornecedores e risco sacado fica fora** (Natura, Sequoia e Marfrig em 2022): o balanço não separa os dois.
- **O que a companhia já lançou em empréstimos fica na dívida** e não vai para a coluna.

## Medição na base da v17

`linhas.csv`: 1.110 linhas de 74 companhias, de 09/2012 a 03/2026. A mediana é 1,4% do ativo, e em 135 linhas passa de 5%. O maior caso é o da Americanas em 06/2024 (61% do ativo).

- As 275 linhas de 18 companhias contadas antes ([divida_outras_obrigacoes](../divida_outras_obrigacoes_20261223/LEIA_ME.md)) eram só as de "Outras obrigações". Aqui entram também as de fornecedores.
- **A série não é comparável no tempo sem cuidado.** O número de linhas passa de 90 em 2021 para 155 em 2023. Parte disso é divulgação: a regra contábil internacional que pede o detalhe desses acordos vale desde 2024, e muitas companhias só então abriram a conta. A ausência antes disso não prova que não havia.
- "Fornecedores - Convênios - Aquisição" do Assaí é a compra de lojas do Extra paga pelo banco. Entra pelo nome.
- As contas saem do nome no balanço. Para os nomes que não dizem "risco sacado", foi lida uma nota por companhia (abaixo).

## Notas lidas

`notas_lidas.csv` traz 16 documentos, com o número do RAD, a versão e o sha256 do arquivo da companhia.

- **Cessão de crédito por fornecedores, reverse factoring e fornecedores conveniados** (Hypera, Locamerica, Portobello, Saraiva, Viveo, Zamp, Localiza, Quero-Quero): o fornecedor passa ao banco o que tem a receber, e a companhia paga o banco. É risco sacado com outro nome.
- **"Floor plan"** (JSL, Simpar, Vamos, Automob): o banco financia o estoque de veículos da concessionária, com anuência da montadora. Há carência de até 180 dias e juros só depois dela. Entra pela mesma razão que "Risco sacado a pagar - montadoras". As notas lidas são a da JSL e a da Automob (DFP de 2024, nota 17: crédito rotativo de bancos, até 180 dias sem juros, 747 milhões).
- **"Cessão de Créditos no País" e "no Exterior"** (Hypera desde 12/2022, 14 linhas): são os fornecedores que cedem ao banco, sem direito de regresso. É a mesma operação que até 09/2022 se chama "Cessão de crédito por fornecedores". O nome foi acrescentado em 24/12/2026.
- **"Fornecedores - FIDC" (RD Saúde e Ecorodovias) e "Passivos com cotistas seniores - FIDC" (RD Saúde desde 12/2025):** o fornecedor cede o título a um fundo do grupo, e a companhia paga o fundo na data original. O fundo faz o papel do banco. As cotas de terceiros no fundo da RD rendem CDI + 1,66% a 1,88%, mas a decisão deste cartão é a mesma: fora da dívida, em coluna própria. São 19 linhas, até 0,9% do ativo. "Passivos com cotistas seniores" é nome comum, e só vale dentro de fornecedores (2.01.02; `supplier_words`): num fundo que comprou recebíveis de clientes, as cotas são dívida. Os nomes entraram em 24/12/2026.
- **Fora por ora, pela nota:** SLC (12/2021 a 06/2022, "Cessão de crédito", até 0,3% do ativo) e o fundo F500 Plus do Carrefour (06 a 12/2022, até 0,4%), que compra o que os fornecedores da BIG têm a receber. O nome dessas contas é comum demais para valer em todas as companhias.
- **O juro não é o critério aqui.** O que define a coluna é o banco pagar o fornecedor e a companhia pagar o banco, com ou sem custo. A decisão "Somar só o que paga juros" vale só para o banco do próprio grupo.
- **"Financiamento de fornecimento de produtos"** (Vibra): a nota chama de risco sacado. O banco paga a Petrobras e recebe em 90 dias.
- **"Operações com Forfait e Cartas de Crédito"** (Paranapanema): entra a conta inteira. A nota descreve as duas operações como dívida que o fornecedor passou ao banco. Em 03/2017 são 424 milhões de forfait e 132 milhões de cartas de crédito, as duas com juros. Quem quiser só o forfait precisa da nota de cada data.
- **Nota não lida:** Grazziotin ("Fornecedores Factoring"), Azul ("Acordos de financiamento de fornecedores") e Embraer ("Fornecedores - Acordos de financiamento") entram só pelo nome.
- **Fora:** "Obrigações com conveniadas" (Quero-Quero) é a rede de lojas do cartão, e não fornecedor pago pelo banco.

## Prova

A prova da chave sozinha foi feita na nuvem em 24/12/2026, antes dos nomes da Hypera, da RD Saúde e da Ecorodovias ([leitura](../chaves_balanco_nuvem_20261224/LEIA_ME.md)).
