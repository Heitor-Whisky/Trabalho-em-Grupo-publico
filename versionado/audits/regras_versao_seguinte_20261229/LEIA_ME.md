# Três regras para a versão depois da Base 4.0 (29/12/2026)

O pesquisador escolheu as três em cartões de 29/12/2026 (11:02 UTC). Elas valem para todas as companhias e só entram depois da tag `base-4.0`, porque mudam valores do painel. A medição usa o painel publicado em 26/12/2026 (release rodada6) e os dados abertos da CVM, com a última versão de cada documento. Quem dá a contagem final é o ensaio do motor.

    python versionado/audits/regras_versao_seguinte_20261229/medir.py <painel_fundamentos.parquet> <painel_reapresentado.parquet> <pasta com os zips> --gravar

## 1. Parcelas da dívida: "Repartir pelo nome da conta"

Algumas companhias lançam empréstimos em "Outras obrigações", fora da conta de empréstimos do balanço. A Base 4.0 já soma esses valores na dívida total, mas não nas colunas de empréstimos e de debêntures.

- A conta somada que cita debêntures, ou instrumento de dívida conversível, vai para `debentures_short` ou `debentures_long`. As outras (empréstimo, cédula de crédito, certificado de recebíveis, nota promissória, bônus) vão para `loans_short` ou `loans_long`, como no plano de contas da CVM, que só separa as debêntures.
- A conta que cita as duas coisas não diz quanto é de cada uma. As duas parcelas daquele prazo ficam vazias, com a causa `debt_line_names_loans_and_debentures`.
- A dívida total não muda. O que entra na dívida só pela nota explicativa (`debt_by_note`) continua fora das parcelas.

**Medição** ([parcelas.csv](parcelas.csv)): 1.023 linhas de 36 companhias. Em 901 (35 companhias) o nome é claro; a soma das duas parcelas não fechava com a dívida em nenhuma e passa a fechar em 707. Nas outras restam arrendamento, dívida lida na nota ou versão diferente do documento. Em 122 linhas de 3 companhias (021300, 022357 e 025895) a conta cita os dois. O cartão falava em 4 companhias.

**Azul (024112), "Instrumentos de dívida conversíveis":** vai para debêntures. O ITR 03/2024 traz ali o mesmo valor de 12/2023, 1.175.803 mil.

**Falta decidir:** "Encargos de dívidas" e "Títulos de dívida", até 177 linhas de 7 companhias. O nome não diz de qual dívida é, e hoje contam em empréstimos. A pergunta está com o pesquisador, num cartão de 29/12/2026.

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

**Leitura das 39 vazias:** em nenhuma a visão reapresentada repete a soma nem o acumulado, com tolerância de 0,1%. Não há documento que prove o número publicado, e a lista `exceptions` começa vazia. A 014826 em 09/2016 depende de um trimestre relido que a medição não reconstitui; o ensaio do motor decide.

**Casos que abriram a pendência:** 020028 em 09/2016 (EBIT, 1,5%) e 008575 em 09/2017 (receita, 1,1%, e EBIT, 0,3%) ficam com aviso.

**O que a regra não alcança:** a visão reapresentada não tem o acumulado do próprio documento, e os trimestres do ano anterior também podem estar em outro critério. As duas medições preliminares estão nas [pendências](../../../docs/pesquisa/pendencias/dre_acumulado_e_trimestres.md).

Código: `marketdata/services/mixed_basis.py`, chave `mixed_basis_guard` dos contratos.
