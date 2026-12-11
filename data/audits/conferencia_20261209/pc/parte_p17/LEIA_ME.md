# P17: giro mínimo com salvaguardas (PR 58), conferido no PC

Pedido: `pc/pedidos_008605/PEDIDO_P17.md` (privado 7c2f6eb4). Tudo foi só leitura, pelo `conferir --teto 4`, sem RAD e sem download.

**Código.** O PR 58 (público, `claude/giro-minimo-20261211`, cd71a74) em `motor_p17`, e o master 918c2e6 em `motor_p17m`. Os dois foram extraídos por `git archive`, sem checkout. A regra é `liquidez_classe_20261211`, com `GIRO_MINIMO` de 1e-05.

**COTAHIST inteira, de 2009 a 2026:**
- 2010 a 2026: o parquet `cotahist_vista_2010_2026.parquet` de `C:/motor_execucoes/cotahist_20261208`.
- 2009: o zip da mesma pasta (sha256 bb942105…, o mesmo de `indice.csv`), lido por `liquidez_classe.ler_cotahist` do PR, só o lote padrão (`p17_0_cotahist2009.py.txt`).
- O extrato de 2009 do repositório só tem as séries das formações, e o giro precisa de todas, inclusive units.
- Conferi o recorte em 2010 (`p17_0b`): o mesmo leitor dá exatamente o parquet da pasta, com 92.293 linhas e volume e preço iguais.

**Pico de memória:** 1,64 GB. O passo 1 levou 20 s e cada base inteira, 20 a 22 s.

## 1. `giro` sobre a linha-base, sem decididas (`p17_1_giro.py.txt`)

O mapa de séries é o de `medir`, como em `calcular_base_inteira`.

| | v15.3 | 2.24 bruta |
|---|---:|---:|
| linhas medidas | 57.827 | 57.983 |
| julgadas | 47.111 | 47.360 |
| não julgadas: classe sem preço | 8.461 | 8.545 |
| não julgadas: classe sem série na janela | 859 | 670 |
| não julgadas: unit negociada | 1.166 | 1.173 |
| não julgadas: outra série do emissor negociada | 230 | 235 |
| **abaixo do mínimo (NA)** | **68 linhas, 7 companhias** (5 de dezembro) | **70 linhas, 7 companhias** (5 de dezembro) |

As 7 companhias, iguais nas duas tabelas, estão em `giro_na_por_companhia_<tabela>.csv`:

| companhia | meses abaixo do mínimo |
|---|---|
| Neoenergia | 2019-06 |
| CEG | 2017-07 a 2026-03 |
| CASAN | 2011 a 2019, e até 2026 na 2.24 |
| Celgpar | 2024-10 a 2024-12 |
| MRS | 2018-03 a 2019-07 |
| JPSP | 2013-12 a 2014-02 |
| Capitalpart | 2015-05 a 2015-07 |

**Cruzamento com a P15** (`cruzamento_p15_<tabela>.csv`). Das linhas com giro abaixo de 0,001% na P15:

| destino | v15.3 (396 linhas) | 2.24 bruta (221 linhas) |
|---|---:|---:|
| continuam NA | 68 | 70 |
| classe sem preço | 137 | 137 |
| classe sem série na janela | 188 | 8 |
| outra série do emissor negociada | 2 | 5 |
| unit negociada | 1 | 1 |

- **Saem, como esperado:** Taesa, Alupar, Santos Brasil, Somos, Renova, CBD, Azul e Schulz.
  - Na v15.3, Taesa, Santos Brasil, Somos, Alupar e Azul saem quase todas por "classe sem série na janela", não por unit. A série da classe não casa nesses meses, e a salvaguarda pega antes.
  - A Schulz sai por outra série do emissor.
- **Defeito: a Americel (016195) não entra.** As 24 linhas ficam fora por `classe_sem_preco PNA+PNB`.
  - As PNA e PNB têm quantidade e entram no me pelo preço da ON, com a marca de estimada (`estimada_PNA` e `estimada_PNB`), mas não têm preço próprio na linha.
  - Por isso a salvaguarda "toda classe com preço" tira justamente o caso que motivou a regra.
  - O giro da ON sozinha é de cerca de 0,00001% do me da linha (P15).
  - Relato, não corrijo. Uma saída seria tratar a classe estimada pelo preço de outra classe como julgável, com o volume da série que dá o preço.

## 2. As companhias que continuam NA: alguma é líquida?

Para cada linha NA medi o volume do emissor inteiro na B3: toda série de ação e unit com o mesmo código de emissor, casada ou não. Os números estão em `giro_na_<tabela>.csv`:

| companhia | giro do emissor inteiro | presença máxima nos pregões | negócios em 12 meses |
|---|---:|---:|---:|
| Neoenergia | 0,0001% | 0,4% | 3 |
| CEG | 0,0010% | 5,7% | 19 |
| CASAN | 0,0010% | 4,0% | 19 |
| Celgpar | 0,0007% | 1,6% | 6 |
| MRS | 0,0010% | 1,6% | 25 |
| JPSP | 0,0010% | 1,6% | 5 |
| Capitalpart | 0,0007% | 0,4% | 1 |

**Nenhuma é líquida.** O giro do emissor inteiro é o mesmo da linha: não há volume escondido em unit ou série não casada.
- A Neoenergia de 2019-06 é o mês anterior à oferta de julho de 2019, com 3 negócios em 12 meses.
- Não há lista do Ibovespa no PC. Pela aproximação da P15 (95% de presença e 100 negócios por pregão), nenhuma passa nem perto.

## 3. A base inteira completa, PR 58 contra master 918c2e6

Usei a lista e o registro de cada código, a COTAHIST de 2009 a 2026, o FRE de capital de `fre_capital_20261207` e o patrimônio da `rodada4_base` (`p17_3_base_inteira.py.txt`).

**O comando oficial não completa,** nem no PR nem no master. Ele para na trava de tesouraria em escala trocada: 669 linhas na v15.3 e 676 na 2.24 bruta, como na P16.
- Por isso rodei `calcular_base_inteira` com as mesmas entradas, e as duas paradas de controle anteriores à liquidez ficaram registradas em vez de parar: a tesouraria, e a divergência do registro (3 e 4 linhas).
- O resto do código roda como está.
- **A parte C não parou** em nenhuma das quatro rodadas: PR e master, nas duas tabelas.

**Comparação** (`diferencas_pr58_master_<tabela>.csv`, `p17_4_comparar.py.txt`):

| | v15.3 | 2.24 bruta |
|---|---:|---:|
| linhas que mudam | 51 (46 mensais e 5 de dezembro, 6 companhias) | 51 (as mesmas) |
| todas com `liquidez_giro` e me vazio | sim | sim |
| correção do master nessas linhas | nenhuma | nenhuma |
| `liquidez_giro_linha_ja_decidida` | 17 | 19 |

- As linhas já decididas são todas de `liquidez_classe`, da MRS, CASAN e JPSP: a liquidez da classe as decidiu antes. Com elas, 51 + 17 = 68, os NA do passo 1.
- Todas as outras correções são iguais entre PR e master: A, B, C, estrutura e liquidez da classe.

## Arquivos

- `giro_p17.json`: contagens e cruzamento.
- `giro_na_<tabela>.csv`, `giro_na_por_companhia_<tabela>.csv`, `giro_nao_julgadas_<tabela>.csv`.
- `cruzamento_p15_<tabela>.csv`, `cruzamento_p15_por_companhia_<tabela>.csv`.
- `bi_motor_p17*_<tabela>.json`: a parada oficial, as paradas registradas e as contagens.
- `bi_giro_ja_decidida_*.csv`, `diferencas_pr58_master_*.csv`, `diferencas_pr58_master.json`.
- Scripts `p17_*.py.txt`.
