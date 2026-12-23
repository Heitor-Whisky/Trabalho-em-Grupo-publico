# B10: as janelas que já estavam na B3 passam à fórmula decidida do dia-ex (23/12/2026)

Em 08/12/2026 o pesquisador decidiu a fórmula do dia em que a ação passa a ser negociada sem o provento (decisão B4): retorno = (P + D) / P anterior. A fórmula antiga, P / (P anterior − D), supõe o dinheiro reaplicado na ação já no fechamento desse dia. As duas quase não diferem num dividendo pequeno, mas se afastam quando o provento é grande ou a ação anda muito no dia.

A decisão valia para as janelas que vinham do Yahoo. As que já estavam na B3 seguiam na fórmula antiga: 116 corrigidas pela série da B3 e 2.402 com preço direto dela. O passo dos retornos novos (`marketdata/cadeia_base/retornos.py`) agora refaz toda janela dessas cujo retorno difere mais de 0,1 ponto percentual do que a série canônica dá. É a mesma regra para todas as companhias. A evidência guarda o retorno anterior e a correção que a janela já levava.

## Resultado sobre a v17

| | janelas |
|---|---:|
| refeitas | 106 |
| das quais já corrigidas pela série da B3 | 29 |
| das quais com preço direto da B3 | 77 |
| mudam mais de 0,5 ponto percentual | 21 |
| mudam mais de 1 ponto | 10 |
| mudam mais de 5 pontos | 2 |
| na base principal da v17 | 99 |

Em 49 o retorno sobe e em 57 cai. A formação aplica as 106 com o valor da série canônica (`apply_return_corrections`, conferido aqui).

**A causa de cada diferença foi separada.** Com os mesmos fechamentos e proventos da série canônica na fórmula antiga, o retorno tem de ser o da v17:

- **97 são só a fórmula.** A maior é a da BR Properties (formação 2023-06-30): provento de 82,49% do preço em 31/08/2023, retorno de 1,5% para −4,4%.
- **9 são um provento que a série da v17 contou menos vezes.** A B3 grava uma linha por parcela, e a série antiga juntava as linhas iguais. As nove têm documento em `versionado/live/parcelas_b3/parcelas_iguais.csv` e entram pela decisão de 23/12/2026 ("Somar só com confirmação"): TCNO4 2015-03, TIMP3 2014-03, IGTA3 2018-03 e 2019-03, PTNT4 2023-09, CRFB3 2019-06 e 2020-06, BRPR3 2021-03 e 2022-03. A maior é a Tecnosolo (TCNO4): oito parcelas iguais, retorno de 164,7% para 173,4%.

## O que não muda

- As janelas que diferem até 0,1 ponto ficam como estão.
- **Quatro janelas sem pregão no dia da saída** (SCLO4 2011-12, IGBR3 2014-06, TCNO4 2019-03 e 2019-06) não têm conta na série canônica, que não repete o último fechamento. O papel ficou sem negócio na B3 e o mesmo código voltou depois (em 02/2017, 10/2014 e 10/2019). O retorno da v17 nelas é o último fechamento sobre a entrada, sem provento no meio, e a fórmula não o muda. Nenhuma está na base principal da v17. Vão à `declaracao` da rodada como `sem_conta_sem_extremo_b3`.

## Uma saída da bolsa que a fila não tinha: JSL, formação 2020-06-30

A quinta janela sem pregão na saída não era papel parado. A JSL foi incorporada pela Simpar, e cada ação JSLG3 virou uma SIMH3 a partir de 18/09/2020 (fato relevante de 14/09/2020, RAD 793186). A v17 carregou o último fechamento da JSLG3, de 17/09/2020, até 30/09 e marcou a janela como sem volume na saída: retorno de 14,9%. O acionista tinha SIMH3, que fechou a R$ 25,41 em 30/09: retorno de −3,9%. A linha entra no registro da deslistagem pela regra da troca, já decidida (B1 e E1). O registro passa a 60 linhas.

A mesma leitura foi feita nas 6 janelas do Yahoo sem pregão numa ponta (TASA3, TASA4, MGEL4 duas vezes, FIEI3, AVLL3): em todas o papel voltou a negociar em até cinco semanas, e nenhuma é saída.

## Sinais

O preço mensal do momento e dos betas segue vindo da série antiga nos papéis de preço direto. A regra que já existe na formação (`event_corrections`) multiplica o momento pela razão entre os dois retornos e tira do beta os meses da janela quando essa razão passa de 1%. Seis janelas de preço direto passam desse limite (TCNO4 2015-03, BRPR3 2014-03 e 2023-06, TIMP3 2014-03, IGTA3 2019-03 e PTNT4 2023-09), e a revisão do PR 171 mediu 16 momentos que mudam. Quando a janela só cruza em parte o período do momento, a formação procura no texto da evidência o dia do evento; por isso a evidência traz os dias-ex. Sem eles, três momentos virariam NA sem motivo. Um vira NA de qualquer modo (BRPR3, formação 2014-06-30), porque tem um dia-ex de cada lado. Os betas perdem os três meses, e nenhum fica abaixo do mínimo. Na F4, leve ao relatório a lista dos momentos e betas que mudam.

O controle do passo só aceita a mudança em formação posterior da mesma companhia, ou de quem a sucede.

## Arquivos

- [refazer.py](refazer.py): a conta, com o código da cadeia e o da formação.
- [saidas/janelas_refeitas.csv](saidas/janelas_refeitas.csv): retorno na v17, no Yahoo, na fórmula antiga e refeito, com os dias-ex e a causa.
- [saidas/janelas_sem_conta.csv](saidas/janelas_sem_conta.csv): as quatro.
- [saidas/medicao_janelas_rodada.csv](saidas/medicao_janelas_rodada.csv): as 60 linhas do registro medidas com as séries canônicas.
- [saidas/resumo.json](saidas/resumo.json).

Limite: a base e os sinais refeitos só saem na F4, no PC. A contagem que vale é a de `configurar-retornos` com a safra da rodada.
