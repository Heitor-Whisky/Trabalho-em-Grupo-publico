# Parte P1b: o extrato da COTAHIST de 2009 e a branch claude/cotahist-2009-20261210 (bcd2214)

Feita em 10/12/2026 no PC, num clone raso e limpo da branch pública (`C:/motor_execucoes/trava_provas_20261210/p1b/repo`). Tudo rodou por
`python -m marketdata conferir --esperar --teto 4`, uma conferência por vez, com a coleta dos FREs rodando ao lado. Nada foi apagado e nada foi
gravado em `data/live`.

## (a) O extrato de 2009

**O `extrair.py` de `data/research/cotahist_b3_2009_20261210` não está no commit bcd2214.** A pasta `data/` é ignorada pelo git e o arquivo não
foi adicionado com `-f`. Escrevi um extrator com o mesmo recorte de `cotahist_b3_20261002/extrair.py`: os tickers candidatos de
`formacao_v6_20261002`, o mercado 010 e os BDI permitidos pela política do round5. Ele está aqui como `extrair.py.txt`. A política
(`data/research/round5/research_policy_v1.json`) também não está no repositório público, então veio da cópia do PC e o sha256 dela vai no
manifest. O ZIP é dado baixado: o parser só fatia o texto.

| | |
|---|---|
| fonte | COTAHIST_A2009.ZIP, sha256 bb942105…581adc (baixado da B3 em 10/12/2026) |
| política | sha256 01155135…30db760 |
| tickers pedidos / achados | 465 / 264 |
| pregões (linhas) | 41.534, de 2009-01-02 a 2009-12-30, sem repetição de ticker no dia |
| `cotacoes.parquet` | 1.164.742 bytes, mesmo esquema do extrato de 2010-2026 |
| `anos/COTAHIST_2009.parquet` | 1.635.454 bytes (abaixo de 5 MB, então está publicado) |
| pico | 0,24 GB, 1,4 s |

Os dois parquets trazem `ingestion_timestamp`, então o sha256 muda a cada extração. O conteúdo não muda.

## (b) O teste `tests/test_live_liquidez_classe.py`

Rodaram 13 dos 29 testes, até o primeiro que falhou (pytest `-x`). Os 12 primeiros passaram, inclusive os novos de vários parquets e da cobertura
completa. Falhou `test_base_inteira_aplica_a_liquidez_depois_da_estrutura...`, porque ele ainda traz os números de antes de 2009. Os testes depois
dele não rodaram. Repeti o corpo desse teste com `cotahist=[extrato 2010-2026, extrato 2009]` (`scripts/p1b_2_numeros.py.txt`), e saíram estes
números:

| número do teste | antes (no teste) | com 2009 |
|---|---:|---:|
| classes_por_origem: janela_sem_cotacao | 243 | **0** (some) |
| classes_por_origem: passa_a_preco_da_mais_liquida | 3.307 | **3.328** |
| classes_por_origem: passa_a_preco_proprio | 325 | **326** |
| classes_por_origem: abaixo_do_limite_com_unit_mais_liquida / sem_preco_de_referencia / por ação da unit | 51 / 83 / 10 | 51 / 83 / 10 |
| classes_nao_medidas | 14.604 | 14.604 |
| classes_com_preco_carregado_sem_marca | 2.294 | 2.294 |
| linhas_mudadas / companhias_mudadas | 2.914 / 58 | **2.928** / 58 |
| casos: alta_acima_do_limite | 60 | **65** |
| casos: queda_acima_do_limite | 70 | **71** |
| casos: linha_ja_decidida / unit_e_o_papel_liquido | 4 / 51 | 4 / 51 |
| `difere.height` (linhas com me_documental diferente do "sem regra") | 2.914 | **2.928** |
| `difere["ano_mes"].min() >= "2010-12"` | passa | **falha: o primeiro mês é 2010-07** |
| `lista.height` (SAIDA_LIQUIDEZ) | 3.642 | **3.664** |
| casos alta / queda na lista de casos | 60 / 70 | **65 / 71** |

Os invariantes continuam valendo:
- só `me_documental` e o registro mudam;
- a correção é só a da regra;
- erro provado, estrutura e B dão o mesmo com e sem a regra;
- as 3 units continuam conferidas.

As 14 linhas de 2010 que mudam no teste estão em `b_linhas_2010_mudadas_no_teste.csv`. Elas são parte das 18 da P1; faltam as 4 da 004650
(2010-08 a 2010-11), porque o extrato do repositório só tem as séries das formações. Os 6 casos que vão à trava em 2010 são os mesmos da P1:
- 005207 2010-09, 10 e 11 (alta);
- 012262 2010-10 e 11 (alta);
- 006629 2010-11 (queda).

## (c) A regra com a COTAHIST inteira, pelo código da branch, contra a P1

Usei as cotações da P1 (2009 a 2026, lidas pelo `ler_cotahist` do master) partidas em dois arquivos, 2009 e 2010 em diante, e lidas pelo
`ler_cotacoes` da branch com uma lista. O resultado é igual ao arquivo único. Depois rodei `conferir_cobertura(completa=True)`, `medir` e
`decisoes` com as conferidas da branch. As duas tabelas deram o mesmo resultado:

| | v15.3 | 2.24 bruta |
|---|---|---|
| cobertura completa (nenhum mês sem janela) | sim | sim |
| classes e casos idênticos aos da P1, célula a célula | sim | sim |
| linhas que mudam até 2010-11 | 18 (as mesmas da P1) | 18 (as mesmas) |
| vão à trava até 2010-11 | as mesmas 6 | as mesmas 6 |
| trava total (alta + queda) | 44 + 27 = 71 | 44 + 29 = 73 |

Como as classes e os casos são idênticos aos da P1 em todos os meses, nada muda de 2010-12 em diante. Pico: 2,03 GB, 33 s.

## Arquivos

- `cotacoes.parquet`, `manifest.json`, `anos/COTAHIST_2009.parquet`: o extrato, para `data/research/cotahist_b3_2009_20261210`.
- `extrair.py.txt`: o extrator, que falta na branch.
- `p1b_resultado.json`: os números de (b) e (c).
- `b_linhas_2010_mudadas_no_teste.csv`: as 14 linhas de 2010 no teste.
- `scripts/p1b_1_pytest.py.txt`, `scripts/p1b_2_numeros.py.txt`.
