# Correções documentadas de valor

Cada linha troca uma célula do painel pelo valor que o documento da própria companhia prova. A cadeia da base lê a tabela pela chave `correcoes_novas` da configuração, na etapa `configurar-base`.

- A correção só entra se o painel novo ainda traz `valor_original`. Se já traz o valor certo, ela é dispensada e o recibo registra. Se traz um terceiro valor, a cadeia para: o documento tem de ser lido de novo.
- A trava dá às células mudadas a causa `correcoes_novas`. A base seguinte herda a correção pela lista da base anterior; por isso a chave sai da configuração depois da rodada em que entrou.
- O painel do release não muda. Quem lê o painel direto continua vendo o valor do balanço.

## `correcoes_notas_20261223.csv` (66 linhas, 5 balanços)

Feita por `versionado/audits/causas_estresse_20261223/montar_correcoes_notas.py`. A evidência traz o id do RAD, a versão, a leitura e o sha256 do arquivo da companhia dentro do pacote (o do pacote muda a cada pedido). O número lido no documento é um por balanço; as outras linhas são somas do painel que levam a mesma diferença.

| Companhia | Balanço | O que houve | Dívida antes (R$ mil) | Dívida certa |
| --- | --- | --- | ---: | ---: |
| Blue Tech (012319) | 03/2020 | O consolidado veio sem a linha da dívida; a nota 10 a traz | 0 | 4.614 |
| Pomifrutas (019658) | 03/2018 | Empréstimos da recuperação judicial lançados em outras obrigações de curto prazo; a nota 17 os soma | 2.551 | 62.105 |
| Pomifrutas (019658) | 09/2018 | Empréstimos lançados em outras obrigações de longo prazo | 324 | 46.063 |
| Tecblu (011215) | 09/2013 | Mútuo de longo prazo lançado em partes relacionadas; a nota 7 o traz como empréstimo | 1 | 1.442 |
| Auren Participações (025640) | 12/2022 | A linha de empréstimos repete o total de longo prazo: 10.017.897, e o certo é 3.986.020 | 10.895.030 | igual |

Só a Blue Tech está na base da v17: na formação de 30/09/2020, a dívida sobre o ativo passa de 0 para 2,42%. As outras mudam só o painel da formação.

**Pomifrutas: securitizados e PESA ficam fora desta tabela.** São financiamentos bancários alongados, garantidos por títulos do Tesouro (CTN), que a companhia lança em outras obrigações pelo valor líquido do título (18.416 em 09/2018). Ela os mostra numa nota própria, a 18, e não os soma na nota 17, de empréstimos. A tabela traz só o total que a nota de empréstimos prova. A regra que soma à dívida os empréstimos de "Outras obrigações" (`debt_in_other_obligations`, 23/12/2026) também os deixa fora. Com ela, a dívida total dos dois balanços já sai certa do motor, e aqui só seguem agindo as parcelas (`loans_short` e `loans_long`).
