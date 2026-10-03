# Séries de retorno total da B3 (02 e 03/10/2026)

São séries diárias de fechamento ajustado, montadas com pregões da COTAHIST ([../cotahist_b3_20261002](../cotahist_b3_20261002/LEIA_ME.md)) e proventos publicados pela B3 ([../eventos_b3_20261002](../eventos_b3_20261002/LEIA_ME.md)). Há uma série por papel candidato, com o símbolo `<ticker>.B3`: 412 séries e 916.449 pregões.

Para que serve: o Yahoo não tem série para 132 papéis (93 companhias), quase todos de empresas que saíram da bolsa ou mudaram de código. Esses papéis ficavam fora da base por falta de retorno, um viés de sobrevivência. Na base v8 eles usam a série da B3; os demais continuam no Yahoo.

## Regra

- **Retorno diário.** A convenção é a mesma do fechamento ajustado do Yahoo: `g = P × razão / (P_anterior − D)`.
  - P é o fechamento sem ajuste por ação.
  - D é o provento em dinheiro por ação antiga: dividendo, JCP bruto, rendimento ou restituição de capital.
  - "razão" é o número de ações novas por ação antiga: desdobramento e bonificação = 1 + fator/100; grupamento = fator. Eventos com a mesma data com se multiplicam.
- **Data de aplicação.** O evento vale no primeiro pregão depois da sua data com.
- **Provento depois de um evento em ações no mesmo pregão.** Se o papel ficou dias sem negociar e o pregão seguinte acumula um desdobramento e um provento com data com posterior, o provento foi declarado por ação nova e é convertido para ação antiga pela razão.
- **Ligação dos eventos ao papel.** Os proventos em dinheiro se ligam pela companhia (todos os códigos dos seus tickers) e pela espécie (ON, PN, PNA, UNT…). Os eventos em ações se ligam pelo ISIN dos pregões.
- **Linhagens.** Nas renomeações validadas, a série usa os pregões do ticker antigo até o primeiro pregão do novo.

## Quebras de série

Quando um evento não tem valor ou fator conhecido, a série é interrompida: a janela de retorno que atravessa a quebra fica sem retorno (`adjustment_break_in_window`). Não há imputação. São 718 quebras ([quebras.csv](quebras.csv)):

| Motivo | Quebras |
|---|---:|
| Subscrição ou cisão (marca ex S ou C na COTAHIST com mudança do número de distribuição) | 392 |
| Evento em ações não registrado pela B3: marca ex B ou G (no pregão ou no seguinte) sem evento registrado | 215 |
| Provento em dinheiro não registrado pela B3: marca ex D, J ou R sem nenhum provento ligado (o valor é desconhecido, não zero) | 81 |
| Evento registrado sem fator utilizável: cisão com redução de capital, restituição em ações, incorporação ou bonificação paga em outro papel | 27 |
| Troca de ações na junção de linhagem (\|log do retorno\| > 0,3; a maior renomeação pura tem 0,105) | 3 |

**Confirmação contra o Yahoo.** Nos pregões comparáveis com o Yahoo ([validacao.json](validacao.json), `unrecorded_event_breaks_vs_yahoo_daily_return`):
- **Evento em ações não registrado:** o retorno diário da B3, sem o evento, difere do retorno do Yahoo em mais de 2% em 141 de 152 casos. A mediana da diferença é de 0,18 em log, o que confirma que havia um evento a ajustar.
- **Provento não registrado:** a diferença passa de 2% em 8 de 51 casos (mediana de 0,8%). São proventos pequenos, mas o valor é desconhecido, por isso a série é interrompida em vez de tratar o provento como zero.

## Conferências feitas na construção

As conferências estão em [construir.py](construir.py) e [manifest.json](manifest.json).
- **Identidade do emissor.** Para cada código, o fechamento anterior à data ex informado pela B3 deve ser igual ao fechamento bruto da COTAHIST no mesmo dia e espécie. O script falha se, num código com pelo menos 5 registros com pregão correspondente, a igualdade for menor que 90%. Nos 7.933 registros com pregão correspondente, a igualdade é de 100%; os códigos com pelo menos 5 deles são 225 ([identidade_emissores.csv](identidade_emissores.csv)).
- **Proventos não registrados:** [proventos_sem_registro.csv](proventos_sem_registro.csv), por série.
  - Nos papéis com série da B3 escolhidos na formação v8, há 25 desses pregões em 5 séries: JBSS3 (11), FRAS4 (11), CAMB4, LCAM3 e ZAMP3 (1 cada). Nas séries que entram na base v8 são 13 (JBSS3, LCAM3 e ZAMP3).
  - Para a JBS S.A., a própria B3 registra só 10 proventos em dinheiro.
- **Saltos sem explicação:** [saltos_nao_explicados.csv](saltos_nao_explicados.csv). São os |log do retorno| > 0,4 sem evento de fator nem quebra no pregão: 1.161, dos quais 681 em ações abaixo de R$ 1 (variação de tique).
- **Proventos repetidos:** a B3 às vezes lista o mesmo provento duas vezes, com valor, data com e aprovação idênticos. A série conta cada um uma vez.
  - Pode ser repetição da fonte ou parcelas com datas de pagamento diferentes (caso da Cemig, em que o Yahoo soma as duas). A consulta não informa a data de pagamento, então não é possível distinguir.
  - Na base v8, 21 linhas com retorno da série B3 (7 papéis) têm um provento repetido na janela ([proventos_repetidos.csv](proventos_repetidos.csv)); se forem parcelas, o retorno dessas janelas está subestimado.

## Validação contra o Yahoo

A validação usa os papéis com as duas fontes, nas mesmas datas de entrada e saída ([validar.py](validar.py), [validacao.json](validacao.json)).

| Conjunto | Janelas | Papéis | \|dif.\| ≤ 0,1 pp | ≤ 1 pp | ≤ 5 pp | Correlação |
|---|---:|---:|---:|---:|---:|---:|
| Janelas da base v7 | 7.344 | 215 | 93,0% | 97,2% | 99,5% | 0,9987 |
| Todas as janelas trimestrais dos 280 pares testados | 10.430 | 263 com janela nas duas fontes | 91,0% | 96,0% | 99,4% | — |

- **Janelas perdidas.** 267 janelas da v7 (3,5%) ficam sem retorno B3 por quebra.
- **Maiores diferenças** ([maiores_diferencas.csv](maiores_diferencas.csv)). Na maioria vêm do Yahoo:
  - a bonificação da Natura em 2019: o Yahoo dá −41% no trimestre e a B3, +17%;
  - restituições de capital em dinheiro (SYNE3, CASH3), que o Yahoo não ajusta;
  - a bonificação de 30% da BLAU3 (data com 05/01/2026), que o Yahoo ajusta só em parte: divide os fechamentos anteriores, mas não o de 02/01/2026.
- **Liquidez.** A decisão de liquidez de 95% coincide em 98,2% das 13.983 datas calculáveis. O volume financeiro médio tem razão mediana de 1,000. A presença pela B3 é, em média, 1,2 pp maior, porque o Yahoo às vezes registra volume zero em dia negociado.

## Revisão de 03/10/2026

Uma revisão independente do código e dos dados levou a estas mudanças, todas incluídas nos números acima.
- **Nomes de pregão com "S/A".** A consulta de proventos com "S/A" não devolvia nada. Faltavam todos os proventos de Ambev, Klabin, TIM Participações, Embpar, Cury, IMC e Ourofino.
- **Códigos reaproveitados por outro emissor.** EMBR (Embraer), JBSS (JBS S.A.) e TRPL (Transmissão Paulista) eram consultados pelo cadastro atual da B3, que pertence a outro emissor.
- **Marca B ou G no pregão seguinte.** Ela agora também quebra a série. Corrige, por exemplo, a bonificação da Mundial (MNDL3/MNDL4) em maio de 2011.
- **Novas quebras:** provento em dinheiro não registrado; bonificação paga em outro papel.
- **Outros ajustes:** marcas ex com asterisco ("*ES") são reconhecidas; o provento depois de um desdobramento no mesmo pregão é convertido para ação antiga; a ordem das linhas é garantida depois das junções.

## Arquivos

- `series_b3.parquet`: fechamento, fechamento ajustado, volume em ações e em R$, negócios, eventos aplicados, motivo da quebra e segmento de ajuste.
- `eventos_vinculados.parquet`: cada evento ligado a cada pregão, com o valor por ação antiga.
- `quebras.csv`, `juncoes_linhagem.csv`, `identidade_emissores.csv`, `proventos_sem_registro.csv`, `saltos_nao_explicados.csv` e `proventos_repetidos.csv`.
- Scripts: [construir.py](construir.py) e [validar.py](validar.py). As regras estão em `marketdata/services/b3_total_return.py`, com testes em `tests/test_b3_total_return.py`.
