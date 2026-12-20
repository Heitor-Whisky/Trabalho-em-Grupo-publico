# E5s: FF3 2.25 com a posição mais recente e as conversões curadas, as duas ligadas

Código do master `d8533d7`, sobre uma cópia da `_e5p` (que já tem `TESOURARIA_POSICAO_MAIS_RECENTE` ligada). A configuração é a da E5p mais a chave `conversoes_curadas`. A cadeia começou no `e04_capitalizacao`, a última etapa e a única que lê o arquivo.

## Resultado

Das 86 tabelas, 84 são iguais às da `_e5p`. Mudam `capitalizacao_documental` (19 linhas) e `reconciliacao_quantidades` (6 linhas). Nenhuma linha ficou sem atribuição a uma das três conversões.

| companhia | conversão | meses com mudança de valor | variação | soma das diferenças (R$ milhões) |
|---|---|---|---|---|
| 017892 | PN->ON, comprovada em 16/08/2016 | 9 (08/2016 a 04/2017) | -0,74% | -114,1 |
| 014826 | PN->ON, 29/02/2020 | 2 (03 e 04/2020) | -0,09% | -30,9 |
| 002429 | PN->ON, 12/12/2020 | 2 (12/2020 e 01/2021) | -0,92% | -25,8 |

São 13 meses, os mesmos da simulação da E5o, com a mesma tesouraria e a mesma variação. Nenhuma linha passa de NA para valor, nem o contrário.

As outras 6 linhas são meses anteriores à conversão (002429 10 e 11/2020; 014826 02/2020; 017892 05 a 07/2016). Nelas muda só a etiqueta `recon_seguinte`.

Nas 13 linhas, a tesouraria ON sobe exatamente a quantidade de PN em tesouraria, e as emitidas ON não mudam.

**Dezembro de formação.** Nenhuma linha `dezembro_formacao` muda. A de 12/2016 do 017892 mudou na E5r porque a r3 usava a posição de 31/12/2015. A `_e5p` já usa a de 31/12/2016, posterior à conversão.

**Contra a E5r.** Nas 19 linhas, o valor final é o mesmo com e sem a regra da posição mais recente.

## Código

O conteúdo do `d8533d7` é idêntico ao do PR 118 (`35632c6d`). Em `marketdata/ff3`, a única diferença para o código da E5p (`2115ade1`) é o caminho de onde o e04 lê as conversões. Por isso não houve controle do código aqui; o da E5r saiu igual à r3.

Não foram medidos fatores e carteiras, que não fazem parte desta cadeia.

## Execução

- Cadeia: 36 s, pico de 2,21 GB, sob a trava pesada. Saída 0.
- Comparação: pelo `conferir`, pico de 2,23 GB (teto 4 GB).
- A cópia conferiu com a `_e5p` antes, e a `_e5p` ficou intacta depois (190 de 190 arquivos pelo sha256).
- 181 dos 190 arquivos são idênticos byte a byte. Os 9 diferentes são as duas tabelas e os registros da execução.
- Nada foi apagado. Ficam o pacote `ff3_pacote_v2_25_e5s` e o código em `ff3_fonte_20261213/repo_e5s_d853`.

## Arquivos

- `saidas/linhas_que_mudam.csv`: as 19 linhas, com valor antes e depois, variação, conversão e tipo.
- `saidas/linhas_sem_atribuicao.csv`: vazio, só o cabeçalho.
- `saidas/reconciliacao_quantidades_muda.csv`, `tabelas_comparadas.csv`, `comparacao.txt`, `simulacao.txt`, `tempo_memoria.json`.
- `scripts/`: rodada (`tudo.sh`, `sob_trava_e5s.py`, configuração) e comparação (`e5s_comparar.py`, `e5s_simulacao.py`, `rodar.sh`).
