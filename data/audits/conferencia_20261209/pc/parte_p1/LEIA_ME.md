# Parte P1: a liquidez da classe com a COTAHIST de 2009

Data: 10/12/2026. Medição só de leitura. Nada foi aplicado ao motor, a `data/live` ou a `vivo_rodada4`. Autorização do pesquisador: "Pode rodar de 1 a 3" (chat do projeto, 10/12/2026 19:26 UTC).

## O que foi feito

- **Download.** `COTAHIST_A2009.ZIP` veio da B3 (`https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_A2009.ZIP`, a mesma URL do `config.py`). São 9.620.954 bytes, com sha256 `bb9421050bfd98a91b6023c1df540e43f421734c6fa0834ab2891c30af581adc`.
  - O arquivo foi guardado em `C:/motor_execucoes/cotahist_20261208`, com uma linha a mais no `indice.csv`. Nada no repositório cita o sha256 desse índice.
  - Foi lido só com `python -I`, pelo `ler_cotahist` do master.
- **Código.** É o do master público 9e804666, depois do PR 34, exportado em `motor_p1/`.
  - O script `p1_1_cotahist_2009.py` monta as cotações com e sem 2009 e mede as duas tabelas (v15.3 e FF3 2.24 bruta) com `medir`.
  - Depois roda `decisoes` com as 150 linhas conferidas do master.
  - Rodou por `python -m marketdata conferir --esperar`, com pico de 1,9 GB.
- **Controle.** As cotações sem 2009 são idênticas às da N3 (`cotahist_vista_especi.parquet`). 2009 acrescenta 89.210 pregões.

## Resultado (igual nas duas tabelas)

- **Linhas avaliadas.** De 2010-01 a 2010-11 há 117 linhas com duas classes ou mais (243 classes). Antes, todas ficavam como estavam, porque a janela de 11 meses anteriores começava antes das cotações (`janela_sem_cotacao`).
- **Como cada classe fica, com 2009:**

  | origem | classes |
  |---|---:|
  | é a mais líquida | 102 |
  | preço igual | 67 |
  | não medida | 47 |
  | passa ao preço da mais líquida | 25 |
  | passa a preço próprio | 2 |

- **18 linhas mudam pela regra.** Estão em `fix_2010_*.csv`.
  - 16 delas mudam mais de 1%; a mediana da variação é de 6,2%.
  - 004650, 2010-08 a 2010-11: −5,3% a −6,7%.
  - 006629, 2010-08 a 2010-10: −32% a −42%.
  - 010960, 2010-08 a 2010-11: −0,6% a +4,9%.
  - 011398, 2010-07 a 2010-10: −12% a −19%.
  - 012262, 2010-09: +1,5%.
  - 016497, 2010-10 e 2010-11: +13,5% e +3,4%.
- **6 linhas vão à trava** (`trava_2010_*.csv`), porque a mudança passa do limite:
  - liquidez da classe alta: 005207 em 2010-09, 2010-10 e 2010-11, e 012262 em 2010-10 e 2010-11;
  - queda: 006629 em 2010-11.
- **Trava total.**
  - v15.3: de 39 + 26 = 65 para 44 + 27 = 71 linhas.
  - FF3 2.24 bruta: de 39 + 28 = 67 para 44 + 29 = 73 linhas.
- **De 2010-12 em diante nada muda.** O fix, os casos e o mapa das séries são idênticos com e sem 2009.

## Para aplicar (decisão do pesquisador)

A regra só alcança essas linhas se o motor vivo ler a COTAHIST de 2009. Há duas formas:

1. **Pôr o zip de 2009 nas cotações do motor.** As 18 linhas mudam, e as 6 linhas da trava esperam documento como as outras.
2. **Deixar como está.** As linhas de 2010-01 a 2010-11 seguem sem medida, como hoje.

## Arquivos

- `p1_resultado.json`: os números.
- `fix_2010_*.csv` e `trava_2010_*.csv`.
- `classes_das_linhas_2010_*.csv`: as classes das 24 linhas.
- `classes_*_{com,sem}_2009.parquet` e `casos_*.parquet`.
- Os scripts estão em `../scripts/p1_*.py.txt`.
- O parquet das cotações de 2009 a 2026 (35 MB) ficou fora do repositório, em `C:/motor_execucoes/trava_provas_20261210/saida_p1/`. Ele é refeito a partir dos zips.
