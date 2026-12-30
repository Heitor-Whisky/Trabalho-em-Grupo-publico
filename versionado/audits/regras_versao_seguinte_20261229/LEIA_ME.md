# Quatro regras para a versão depois da Base 4.0 (29/12/2026)

O pesquisador escolheu as quatro em cartões de 29/12/2026 (três às 11:02 UTC, a do total da dívida às 16:14), e dois complementos às 16:27. Elas valem para todas as companhias e só entram depois da tag `base-4.0`, porque mudam valores do painel. A medição usa o painel publicado em 26/12/2026 (release rodada6) e os dados abertos da CVM, com a última versão de cada documento. Quem dá a contagem final é o ensaio do motor.

    python versionado/audits/regras_versao_seguinte_20261229/medir.py <painel_fundamentos.parquet> <painel_reapresentado.parquet> <pasta com os zips> --gravar

## 1. Parcelas da dívida: "Repartir pelo nome da conta"

Algumas companhias lançam empréstimos em "Outras obrigações", fora da conta de empréstimos do balanço. A Base 4.0 já soma esses valores na dívida total, mas não nas colunas de empréstimos e de debêntures.

- A conta somada que cita debêntures, ou instrumento de dívida conversível, vai para `debentures_short` ou `debentures_long`. As outras (empréstimo, cédula de crédito, certificado de recebíveis, nota promissória, bônus) vão para `loans_short` ou `loans_long`, como no plano de contas da CVM, que só separa as debêntures.
- A conta que cita as duas coisas não diz quanto é de cada uma. As duas parcelas daquele prazo ficam vazias, com a causa `debt_line_names_loans_and_debentures`.
- A dívida total não muda. O que entra na dívida só pela nota explicativa (`debt_by_note`) continua fora das parcelas.

**Medição** ([parcelas.csv](parcelas.csv)): 1.023 linhas de 36 companhias. Em 704 (27 companhias) o nome é claro; a soma das duas parcelas não fechava com a dívida em nenhuma e passa a fechar em 538. Em 178 linhas de 8 companhias o nome não diz de qual dívida é, e as parcelas ficam vazias; em 163 delas o painel traz debêntures no mesmo prazo. Em 19 as parcelas ficam vazias pela regra 4. Nas outras restam arrendamento, dívida lida na nota ou versão diferente do documento. Em 122 linhas de 3 companhias (021300, 022357 e 025895) a conta cita os dois. O cartão falava em 4 companhias.

**Azul (024112), "Instrumentos de dívida conversíveis":** vai para debêntures. O ITR 03/2024 traz ali o mesmo valor de 12/2023, 1.175.803 mil.

**"Encargos de dívidas" e "Títulos de dívida": "Parcelas vazias, com causa"** (cartão de 29/12/2026, 16:27 UTC). O nome não diz de qual dívida é. Empréstimos e debêntures daquele prazo ficam vazios, com a causa `debt_line_does_not_say_which_debt`. "Encargos de empréstimos" e "encargos de financiamentos" dizem o tipo e contam em empréstimos. "Instrumentos de dívida", sem a palavra "conversíveis", segue a mesma regra e hoje não tem caso.

**Prova da errata:** Pomifrutas (019658), empréstimos de 62.105 mil em 03/2018 e de 45.739 mil em 09/2018, os valores da nota explicativa.

Código: chave `debt_parts_by_name` do dicionário, em `marketdata/analytics/balance_evidence.py`.

## 2. `roic_proxy`: "Calcular sempre"

O motor já calcula a razão com o lucro operacional depois do imposto e o capital investido médio da linha. Depois, a configuração a trocava pelo valor de uma etapa antiga. A regra tira o `roic_proxy` da lista de valores preservados (`versionado/live/razoes_da_linha.json`), nas duas visões. O `roic` continua preservado.

| Visão | Vazias que se preenchem | Companhias | Já preenchidas que mudam | Mais de 1 ponto percentual |
|---|---|---|---|---|
| Época | 7.883 | 343 | 170 de 1.565 | 39 |
| Reapresentada | 8.041 | 354 | 193 de 1.612 | 41 |

## 3. Bases contábeis misturadas: "Vazio acima de 5%, marca abaixo"

Quando a companhia troca um critério no meio do ano, o ITR seguinte publica o acumulado no critério novo, e os trimestres já publicados ficam no antigo. A soma dos quatro trimestres junta os dois. O próprio documento denuncia: o acumulado dele difere da soma dos trimestres do exercício.

- A diferença se mede contra os doze meses, com piso de R$ 10 mil.
- Acima de 5%, EBIT, lucro líquido e caixa operacional ficam vazios, com a causa `accepted_quarters_mix_accounting_bases_within_fiscal_year`. O lucro dos controladores segue o lucro total. EBITDA, margens e retornos os acompanham.
- De 0,1% a 5%, o número fica, com o aviso `accepted_quarters_differ_from_own_year_to_date`.
- A receita só leva o aviso, em qualquer tamanho: a regra das quebras de 29/11/2026 a decide.
- A célula que um documento prova fica, com a prova, na lista `exceptions` de `versionado/live/bases_misturadas.json`.

**Medição** ([bases_misturadas.csv](bases_misturadas.csv)): 159 células de 87 companhias, todas na visão da época; 39 ficam vazias e 120 levam o aviso.

| Variável | Vazio | Aviso |
|---|---|---|
| EBIT | 32 | 62 |
| Lucro líquido | 7 | 16 |
| Caixa operacional | 0 | 0 |
| Receita | não se aplica | 42 |

**Por que não são as cerca de 80 vazias do cartão.** Refeita sem descontos, aquela conta dá 78 células (37 de EBIT, 12 de lucro e 29 de caixa), mais 2 de receita. Saem 39:

- **23 de caixa operacional**, de sete companhias com exercício que não acaba em dezembro. A conta somava trimestres de dois exercícios.
- **16 com trimestre que o motor já relê na versão corrigida do documento** (5 de EBIT, 5 de lucro e 6 de caixa). Com a releitura, a soma fecha com o acumulado; só a 020788, em 09/2013, fica com 3% no EBIT e leva o aviso.

**Receita:** a 021334 fica com 23% de diferença em 06/2012 e 18% em 09/2012, só com aviso. A regra das quebras não a alcança, porque a visão reapresentada repete a soma.

**Março e dezembro:** dezembro não tem caso, porque usa o ano publicado. Março tem um só aviso, de companhia com exercício fora do ano civil.

**Leitura das 39 vazias:** em nenhuma a visão reapresentada repete a soma nem o acumulado, com tolerância de 0,1%. Não há documento que prove o número publicado, e a lista `exceptions` começa vazia. A 014826 em 09/2016 depende de um trimestre relido que a medição não reconstitui; no ensaio do motor, a diferença é de 2,6%, e ela leva aviso.

**Casos que abriram a pendência:** 020028 em 09/2016 (EBIT, 1,5%) e 008575 em 09/2017 (receita, 1,1%, e EBIT, 0,3%) ficam com aviso.

**O que a regra não alcança:** a visão reapresentada não tem o acumulado do próprio documento, e os trimestres do ano anterior também podem estar em outro critério. As duas medições preliminares estão nas [pendências](../../../docs/pesquisa/pendencias/dre_acumulado_e_trimestres.md).

Código: `marketdata/services/mixed_basis.py`, chave `mixed_basis_guard` dos contratos.

## 4. Balanço que só traz o total da dívida: "Vazio, com causa"

A companhia preenche a conta-mãe da dívida (2.01.04 no curto prazo, 2.02.01 no longo) e deixa em zero as três linhas abaixo dela: empréstimos, debêntures e arrendamento. O painel mostrava dívida no total e zero nas duas parcelas. O zero não é saldo, é linha não preenchida.

- Empréstimos e debêntures daquele prazo ficam vazios, com a causa `debt_total_reported_without_parts`. A dívida total não muda.
- A regra só age quando todas as linhas abaixo da mãe estão em zero. Se uma está preenchida, ou se a dívida é zero, nada muda.
- Se a companhia lança outra dívida em "Outras obrigações", a parcela continua vazia: o nome diz o tipo daquela conta, e não o da conta-mãe. São 19 linhas de 2 companhias que a regra 1 preencheria em parte.

**Medição** ([so_o_total.csv](so_o_total.csv)): 2.868 linhas de 97 companhias, 1.380 de curto prazo e 1.488 de longo. Em 2.862, o painel traz as duas parcelas em zero. Nas outras seis, o painel lê outra versão do documento (014826) ou já traz os empréstimos vazios por outro motivo (025550, 12/2021). Nesse caso a parcela vazia mantém a causa dela, e só a debênture em zero passa a vazia.

**Arrendamento em zero nos mesmos balanços: "Vazio, com causa"** (cartão de 29/12/2026, 16:27 UTC). A linha de arrendamento dentro da dívida está tão em branco quanto as outras duas.

- O arrendamento daquele prazo fica vazio, com a mesma causa. Ficam vazios também `lease_inside`, `lease_total`, a dívida sem arrendamento (bruta e líquida) e as razões dela.
- Se outra conta do passivo mostra arrendamento com valor, o zero fica. Vale a conta fora da dívida, com qualquer nome que cite arrendamento. O arrendamento dentro da dívida do outro prazo não segura o zero: ele mostra que a companhia lança o arrendamento dentro da dívida, e o prazo em branco pode ter um. São 6 datas de 3 companhias (015423, 020036 e 024171).
- O zero de `lease_outside` por hipótese (v10d) não é prova.
- A dívida total e a dívida com arrendamento (`gross_debt_with_leases`, `net_debt`) não mudam.

**Medição** ([arrendamento_em_zero.csv](arrendamento_em_zero.csv)): 1.001 datas de 82 companhias ficam vazias, 163 delas desde 2019 (29 companhias). Em 573, o zero fica. O cartão falava em 1.007 datas, contadas pelo painel: 14 delas têm conta de arrendamento com nome que o dicionário não lista (020354, 025070 e 026069) e mantêm o zero; entram as 6 do outro prazo e 2 em que o painel lê outra versão do documento (014826).

**Efeito na base:** a Base 4.0 mede a dívida sobre o ativo sem arrendamento, e essas datas perdem a medida. Na base principal da v17, a que está no repositório, elas são 544 de 11.768 linhas, de 44 companhias. A conta da base seguinte sai quando ela existir.

**O que a regra não alcança:** a debênture em zero quando a linha de empréstimos está preenchida com o total.

Código: chave `debt_parts_not_reported` do dicionário, em `marketdata/analytics/balance_evidence.py`.

## Ensaio do motor (29/12/2026)

Vale para as três primeiras regras, como estavam antes dos cartões das 16h. A quarta e os dois complementos estão no segundo ensaio, abaixo.

Rodou na nuvem, nas 145 companhias que as regras alcançam, com o motor e a reintegração inteiros. A montagem do painel e a safra de novembro (09/2026) ficaram fora, porque só existem no PC.

- **Dívida total:** só muda na 002577 e na 003204, em 06/2022, nas duas visões. Nenhuma linha conta dívida em dobro.
- **Parcelas:** na visão da época, 2.015 de 2.046 células iguais à medição; na reapresentada, 1.999. As outras são de 09/2026, de dezembros lidos do balanço republicado no ano seguinte, ou de 006173, 015253 e 020931, em que a medição contou a mais nas células conferidas.
- **`roic_proxy`:** 2.959 preenchidas na visão da época e 3.011 na reapresentada, só nessas companhias; 5 se perdem na época, porque o EBIT ficou vazio.
- **Bases misturadas:** 37 das 39 vazias, nenhuma a mais. A 013773 é de 09/2026, e a 014826 em 09/2016 leva aviso. São então 38 vazias esperadas na rodada inteira. Avisos novos: 014826, 003190 em 06/2014 (caixa operacional, 1,6%) e dois da 024783 em células já vazias. A visão reapresentada não muda, como previsto.
- **Causa em `nopat_research`:** nas oito linhas que ficam vazias por causa do EBIT, a causa gravada é `accounting_basis_unproven_after_restatement`, a restrição do cálculo próprio do motor, e o `roic_proxy` a herda. O número fica vazio como deve; a causa mais específica está no EBIT da mesma linha.

## Segundo ensaio do motor (29/12/2026)

Regra 4 e os dois complementos, nas duas visões, com 205 companhias, contra a versão do primeiro ensaio. Dívida total, dívida com arrendamento, arrendamento fora da dívida, capital investido e retornos não mudam em nenhuma célula. Nenhuma célula se preenche e nenhuma troca de valor: só há células que ficam vazias.

- **Época:** 14.767 células, todas nas três listas desta pasta. Não aparecem as 38 linhas sem data no painel da nuvem (37 de 09/2026) nem as exceções previstas da 014826 e da 025550. O arrendamento fica vazio em 999 das 1.001 datas; as outras duas são da 014826, com valor em outra versão do documento.
- **Reapresentada:** 15.136 células.
  - 63 linhas das listas seguem com valor, porque o documento seguinte abre as parcelas. Em 62 elas fecham com a dívida. Na 024171 em 12/2018 faltam R$ 304 milhões: são as letras das operações com cartão, que entram na dívida pela nota explicativa e, pela regra 1, ficam fora das parcelas.
  - Em 23 datas, a época tem as parcelas e a reapresentada fica vazia, porque o documento seguinte só publica o total. Em 50 células havia ali um zero falso.
  - Quando só um ITR posterior abre as parcelas, a visão reapresentada não o usa, e a célula fica vazia (60 células). Quando a abertura está na DFP seguinte, ela é usada.
