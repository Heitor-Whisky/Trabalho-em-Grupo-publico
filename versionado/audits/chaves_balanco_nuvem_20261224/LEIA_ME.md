# Cada chave nova do balanço, sozinha (24/12/2026)

O roteiro da fase F pedia, antes da rodada, a prova de que cada chave nova do dicionário muda só o que devia. Ela foi feita na nuvem, com cópias só de leitura dos arquivos da v17 que estão no PC. No PC ela não precisa se repetir.

## Como foi feito

O ponto de partida (estado A) é a v17 refeita aqui com o código de hoje e sem nenhuma chave. Nas 114 companhias, as variáveis de balanço saem iguais às da v17 nas 78.176 células comparadas; só `roic_research` (77) e `roic_proxy` (73) diferem, por mudanças de código posteriores à v17. Depois, cada chave entra sozinha, com as linhas que ela passa a ler, e a saída integrada é comparada com a do estado A, célula a célula: valor, estado, causa, data e documento.

| Estado | Chaves ligadas |
| --- | --- |
| B | `debt_from_children`: dívida pela soma das contas de baixo |
| C | `cash_from_cash_flow`: caixa pelo saldo final da DFC, com a nota que confirma |
| D | `debt_in_other_obligations`: empréstimo lançado em "Outras obrigações" |
| S | `supplier_finance`: risco sacado em coluna própria |
| E | B, C e D juntas |
| F | E, com as linhas de 2.01 e 2.02 inteiras, sem o corte por documento ao alcance |
| L | `latest_document_lines`: a linha que mudou de código conta uma vez ([medição](../linha_repetida_20261224/LEIA_ME.md)) |
| SL, EL, FL | S, E e F com a L |
| G | todas |

As 114 companhias são as da medição de cada chave e 30 de controle, em que nenhuma devia mudar nada.

## O que saiu

| Comparação | Visão | Companhias | Células que mudam | Companhias que mudam | Valor que fica vazio |
| --- | --- | --- | --- | --- | --- |
| B contra A | da época | 4 | 55 | 3 | 0 |
| C contra A | da época | 45 | 9.663 | 45 | 4 |
| D contra A | da época | 41 | 11.616 | 35 | 21 |
| E contra A | da época | 114 | 21.163 | 77 | 25 |
| S contra A | da época | 24 | 2.466 | 24 | 6 |
| S contra A | da época | 65 | 6.432 | 65 | 28 |
| L contra A | da época | 114 | 54 | 20 | 0 |
| L contra A | da época | 47 | 129 | 40 | 0 |
| L contra A | da época | 9 | 4 | 1 | 0 |
| G contra A | da época | 114 | 32.364 | 114 | 4 |
| F contra E | da época | 11 | 4 | 2 | 2 |
| FL contra EL | da época | 11 | 0 | 0 | 0 |
| SL contra L | da época | 24 | 2.460 | 24 | 0 |
| B contra A | reapresentada | 4 | 21 | 1 | 0 |
| C contra A | reapresentada | 45 | 9.267 | 42 | 2 |
| D contra A | reapresentada | 41 | 11.818 | 35 | 131 |
| E contra A | reapresentada | 114 | 20.897 | 74 | 133 |
| S contra A | reapresentada | 24 | 2.680 | 24 | 32 |
| S contra A | reapresentada | 65 | 7.077 | 65 | 156 |
| L contra A | reapresentada | 114 | 1.418 | 58 | 33 |
| L contra A | reapresentada | 47 | 1.463 | 43 | 21 |
| L contra A | reapresentada | 9 | 194 | 9 | 4 |
| L contra A | reapresentada | 15 | 586 | 13 | 26 |
| G contra A | reapresentada | 114 | 34.253 | 114 | 35 |
| F contra E | reapresentada | 11 | 24 | 2 | 14 |
| FL contra EL | reapresentada | 11 | 0 | 0 | 0 |
| SL contra L | reapresentada | 24 | 2.644 | 24 | 0 |

S e L aparecem em mais de uma linha por visão porque rodaram em grupos: as companhias das 114, outras 65 (S) e outras 47, 9 e 15 (L).

- **B, C e D mudam só o que deviam.** B: a dívida e o que se calcula dela. C: o caixa, a dívida líquida e o capital investido, só nos períodos de `notas_caixa.csv`; a soma "caixa mais aplicações" não muda. D: a dívida total, que nunca diminui, e as parcelas ficam como estavam. Nenhum controle muda.
- **Valor que fica vazio.** Em D e em E são quase todos o defeito da chave L: as linhas a mais mostravam que o código antigo já dava nome a outra conta, e o arrendamento ficava sem definição. Na visão da época, com todas as chaves (G), sobram 4 células, todas da 011258: o caixa maior deixa o capital investido negativo em 2014 e 2015, e a média fica vazia com essa causa. Na reapresentada sobram 35: 2 da mesma 011258 e as 33 da própria chave L, de D&A e EBITDA, explicadas na medição dela.
- **D alcança nove companhias fora das 25 da medição** (001570, 011398, 014176, 014605, 019100, 019313, 019658, 021334 e 021393), porque a medição só olhou as datas da base. As linhas são todas de dívida pelo nome.
- **As três juntas são a soma de cada uma**, salvo na 020931, em que C e D mudam a mesma célula.
- **S só acrescenta as duas colunas dela** quando a L está ligada. Sozinha, também esvaziava arrendamento, pelo mesmo defeito.
- **O corte das linhas não muda nada**: F contra E tinha 28 células de diferença nas duas visões, todas do mesmo defeito; com a L, FL contra EL não tem nenhuma.

## Limites

- As chaves do EBITDA divulgado ficaram desligadas, porque o catálogo só existe no PC.
- Nas companhias fora destas, o que garante que nada muda é a leitura da chave: sem linha nova no cache e sem período na lista, a entrada é a mesma. A saída não foi rodada.
- `roic` e `roic_proxy` vêm da etapa antiga (`preserve_variables`), que lê o próprio dicionário. Eles não seguem estas chaves; `roic_research` segue.

## Refazer

`WT` é a árvore do código, com as cópias da v17 em `data/`; `CHAVES`, uma pasta de trabalho com `companhias.json`.

```
python caches.py A B C D S E L SL EL G; python sem_corte.py
python rodar.py <estado> <pit|restated> <companhias> 4
python resumir.py
```

O estado A roda antes dos outros. Contagens por variável em `resumo.json`.
