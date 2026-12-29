# Ensaio da coleta de mercado de janeiro (24/12/2026)

O dia 05/01/2027 rodado na nuvem com respostas **simuladas**, para achar antes o que quebraria. A sequência do dia está em [COLETA_MERCADO_JANEIRO.md](../../../docs/operacao/COLETA_MERCADO_JANEIRO.md).

## O que foi e o que não foi provado

- Os dados são os reais até 25/11/2026. Os pregões de 26/11/2026 a 04/01/2027 são inventados (`mundo.py`): nenhum número deste ensaio pode entrar numa rodada.
- A nuvem não alcança B3, Yahoo, Banco Central nem NEFIN (a rede do ambiente recusa os quatro). Nada foi contornado: as respostas foram imitadas no formato das coletas guardadas. **O acesso real, o formato que cada site devolve em janeiro e os horários só se conhecem no dia, no PC.**
- Provado: os coletores, a retomada, a montagem do mercado e as séries da B3, do ZIP até o último pregão. Um dividendo simulado da PETR4 atravessou tudo e chegou à série sem quebra.
- Não provado: a formação e a cadeia depois da montagem.

## O que quebrou, com o conserto

| # | O que acontecia no master | Conserto |
|---|---|---|
| 1 | `fontes b3` procurava em `versionado/` séries que ficaram em `data/` na mudança de 13/12, e parava depois de gravar o COTAHIST | Usa `localizar` |
| 2 | Queda no meio dos eventos: a segunda tentativa no mesmo dia parava em "a safra já existe" | Mantém o COTAHIST do dia e retoma os eventos |
| 3 | O Yahoo publicava a safra com símbolos recusados, sem aviso, e não deixava refazer | Para com a lista, e a nova rodada pede só esses |
| 4 | Uma ação que negociou e veio do Yahoo sem o último pregão passava despercebida | Confere contra o COTAHIST |
| 5 | Queda no CDI deixava a pasta final pela metade e travava a nova tentativa | Trabalha em `.parcial` |
| 6 | Sem nenhuma taxa de 2027, a API responde 404 e a coleta caía | No ano aberto, 404 é "sem dado"; em ano fechado continua parando |
| 7 | Um CDI atrasado virava safra e só seria recusado na cadeia | Para se terminar antes do último pregão |
| 8 | A B3 lista os proventos só depois que o mês fecha, e nada avisava | Para se o mês anterior não estiver listado |

Também entraram: o COTAHIST a partir de ZIPs baixados por uma pessoa (`fontes cotahist --zips`), a parada quando um ano vem cortado e a exigência de `--licenca` em `b3` e `yahoo`, retirada em 29/12/2026, quando o pesquisador liberou as duas fontes.

## Só a B3 autoriza: o que se perde

Medido na última janela fechada da v17, a de 30/06/2026, com 223 janelas do Yahoo, porque a base viva não está na nuvem:

- a série da B3 é completa em 217 das 223; as outras 6 têm quebra;
- nas 217, o retorno difere do Yahoo mais de 0,1 ponto percentual em 8 e mais de 1 ponto em 2.

Mesmo assim, com as regras de hoje a janela de 30/09/2026 ficaria toda sem retorno: o calendário da formação conta pregões nos preços do Yahoo (`market_calendar`), e `b3_window_corrections` só lê janela que já tem retorno do Yahoo. Se a regra mudasse, ainda faltaria o Ibovespa de 04/01/2027, de que depende o retorno em excesso ao índice.

## Fila que o ensaio produziu

Mercado: 2 códigos trocados antes do corte (RIAA3 e SAUD3, já conhecidos), 93 sem barra nova, 5 sem barra comum no Yahoo e 1 sem captura. Boa parte das 93 é do simulador, que só dá pregões aos papéis negociados nos dez últimos dias reais. Séries: 156 proventos repetidos sem prova, 35 saltos sem evento e 4 dias sem causa (MWET3 em 2018, PRIO3 em 2014, TASA3 e TASA4 em 2013), todos do passado e fora do que a coleta muda.

## Repetir

`ensaiar.py <raiz nova> <COTAHIST guardada> <séries fora do git> <cad_cia_aberta.csv> <resultado.json>`, cerca de 2 minutos. `resultado.json` é o da última execução.
