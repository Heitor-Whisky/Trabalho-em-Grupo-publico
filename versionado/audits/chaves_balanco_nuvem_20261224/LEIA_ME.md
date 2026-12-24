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

@TABELA@

- **B, C e D mudam só o que deviam.** B: a dívida e o que se calcula dela. C: o caixa, a dívida líquida e o capital investido, só nos períodos de `notas_caixa.csv`; a soma "caixa mais aplicações" não muda. D: a dívida total, que nunca diminui, e as parcelas ficam como estavam. Nenhum controle muda.
- **D alcança nove companhias fora das 25 da medição** (001570, 011398, 014176, 014605, 019100, 019313, 019658, 021334 e 021393), porque a medição só olhou as datas da base. As linhas são todas de dívida pelo nome.
- **As três juntas são a soma de cada uma**, salvo na 020931, em que C e D mudam a mesma célula.
- **S achou o defeito.** Sozinha, ela mudava valores de arrendamento: as linhas a mais mostravam que o código antigo já dava nome a outra conta. É a soma repetida da chave L. Com a L ligada, S só acrescenta as duas colunas dela.
- **O corte das linhas não muda nada**: F contra E tinha 4 células de diferença, todas do mesmo defeito; com a L, FL contra EL não tem nenhuma.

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
