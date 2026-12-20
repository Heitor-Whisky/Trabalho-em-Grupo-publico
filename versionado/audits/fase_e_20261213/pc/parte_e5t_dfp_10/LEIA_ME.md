# E5t: as 10 DFP de 31/12 das linhas NA

Baixei do RAD só as 10 DFP autorizadas pelo Heitor em 20/12/2026, listadas na E5q. Somam 63,6 MB e estão em `C:/motor_execucoes/dfp_rad_e5t_20261220`, fora do git, sem nada executado. A leitura usou o leitor do e02, sem alteração, com `python -I`. A cadeia não foi rodada.

O RAD ficou fora do ar de cerca de 11h às 15h56 do dia 20. Um teste a cada 5 minutos baixou os 10 quando ele voltou, sem nenhuma falha (`saidas/esperar_rad.log`).

## O que as DFP dizem

| companhia | DFP (versão) | emitidas ON | tesouraria ON | emitidas PN | tesouraria PN | contra os vizinhos |
|---|---|---|---|---|---|---|
| 006173 | 35957 (v3) | 47.137.539 | 2.827.206 | 94.275.078 | 9.608.901 | iguais aos FRE de 11/2013 e 02/2014 |
| 011312 | 34636 (v1, em milhares) | 599.009.000 | 84.251.000 | 1.198.078.000 | 72.808.000 | até 0,0001% |
| 014460 | 25161 (v1, em milhares) | 416.659.000 | 4.552.000 | 0 | 0 | igual ao ITR de 09/2012; o FRE de 01/2013 tem 1,5% a mais |
| 020265 | 5891 (v1) | 438.140.215 | 3.945.472 | 0 | 0 | iguais aos FRE de 12/2010 e 01/2011 |
| 020842 | 53954 (v1) | 267.161.334 | 1.300.000 | 0 | 0 | ver abaixo |
| 020931 | 5365, 6769, 8800 (v3, v4, v8) | 105.793.418 | 1.980.800 | 0 | 0 | 0,05% acima dos FRE; as três versões dizem o mesmo |
| 021393 | 8617, 9688 (v2, v3, em milhares) | 32.774.000 | 0 | 0 | 0 | 0,0008% abaixo dos FRE |

As quantidades são possíveis em todas: tesouraria entre zero e as emitidas, e emitidas dentro de 0,5% de um documento vizinho.

A única exceção aparente é a 020842. O FRE de 11/2015 tem 283.270.134 ações, e a DFP mostra o capital já depois do cancelamento de cerca de 16,1 milhões de ações em tesouraria. O FRE seguinte, de 02/2016, depois do grupamento de 5 para 1, tem 53.432.265 × 5 = 267.161.325 ações: a mesma quantidade da DFP, com 9 ações de diferença.

## Linhas NA que cada DFP resolveria

A regra é a do e04 com `TESOURARIA_POSICAO_MAIS_RECENTE`. Quando a posição do FRE vai para leitura, vale a tesouraria do ITR ou da DFP da mesma data, já entregue na data da linha e sem dúvida própria. Hoje essa DFP não está na entrada.

O valor é estimado sem rodar a cadeia: preço e emitidas da linha na r3, que tem valor nesses meses, com a tesouraria da DFP. A tesouraria leva o mesmo fator de eventos que a r3 aplicou depois de 31/12.

Uma linha é uma companhia em um mês (ON e PN juntas). São as 159 linhas NA da E5p ligadas a esses documentos:

| grupo | linhas | resolvidas | continuam NA |
|---|---|---|---|
| novas na E5p | 22 | 22 | 0 |
| já NA na E5o, meses | 126 | 93 | 33 (Celgpar) |
| já NA na E5o, dezembros | 11 | 8 | 3 (Celgpar) |

Sem a Celgpar, todas as linhas se resolvem: as 22 novas, 18 meses e 2 dezembros.

Variação contra o valor da r3:

| companhia | linhas | variação | o que muda |
|---|---|---|---|
| 006173 | 12 | 0 | a DFP confirma a tesouraria que a r3 usava |
| 011312 | 4 | 0 | idem |
| 014460 | 4 | +0,22% | tesouraria de 4,55 milhões, não 5,45 |
| 020265 | 16 | +0,11% a +2,77% | 3,95 milhões, não 4,46 ou 15,8 |
| 020842 | 3 | +5,3% a +5,8% | 1,3 milhão, não 15,5 (ver abaixo) |
| 020931 | 3 | -1,60% | 1,98 milhão, não 0,29 |

**020842, dezembro de 2015.** A linha usa as emitidas do FRE de 26/11/2015, anteriores ao cancelamento, com a tesouraria da DFP, posterior a ele. A estimativa de +5,3% mistura as duas datas. Só com a DFP o valor seria -0,71% (`valor_so_com_a_dfp`). O resultado depende de a cadeia tomar ou não a DFP como âncora das emitidas nessa linha (referência 31/12, depois de d = 29/12). Só a rodada mostra.

**Celgpar (021393).** A DFP diz tesouraria zero. Os FRE dizem que todas as 32.774.246 ações estão em tesouraria, e por isso a E5p manda essas posições para leitura. Pela regra, a DFP vale, e a linha passa de 0 (r3) para o valor das ações. Em 36 linhas o valor ficaria NA de qualquer forma, por falta de preço. Antes de aplicar, vale ler os dois documentos. O "tudo em tesouraria" dos FRE pode ser erro de preenchimento ou um fato real da companhia.

## O que não foi medido

- A rodada da cadeia com essas DFP na entrada.
- O efeito das DFP em outras linhas das mesmas companhias, que hoje têm valor.
- A escolha das emitidas nas linhas em que a DFP é mais recente que a âncora.

## Arquivos

- `saidas/composicao_dfp.csv`: composição de cada DFP e espécie, com sha256, escala e conferência.
- `saidas/vizinhos.csv`: emitidas dos documentos anterior e posterior.
- `saidas/linhas_na_resolvidas.csv`: as 159 linhas, com valor da r3, valor estimado, variação e motivo quando não resolve.
- `saidas/indice_download.csv`, `saidas/esperar_rad.log`, `saidas/resultado.txt`.
- `saidas/apagado.csv`: o que apaguei com autorização do Heitor.
- `scripts/`: `e5t_dfp.py` (leitura e medição, pelo `conferir`, pico 0,7 GB), `baixar.py` (o coletor da conferência Q1, sem alteração), `esperar_rad.sh`, `lista.csv`, `rodar.sh`.
