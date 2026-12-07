# FF3 2.25: decisões do pesquisador de 07/12/2026 no código

Os cartões foram respondidos entre 20:16 e 20:26 UTC. Cada decisão virou o valor padrão de uma chave com nome, e as chaves ficam registradas no manifesto (`chaves_v2_25` no e02 e na camada v2_06). As variáveis de ambiente `FF3_*` servem só para medir a outra opção.

Não houve rodada completa: a coleta do RAD continua. A 2.24 e as versões anteriores não foram tocadas.

## O que ficou fixado

| # | decisão | chave (arquivo) | padrão |
|---|---|---|---|
| 1 | Portão do FRE na camada: um FRE que muda a quantidade depois do 1º ITR só vale se a âncora seguinte ficar mais perto dele | `PORTAO_FRE_CONFIRMADO` (`camada_dados/scripts/comum.py`) | True (já era) |
| 2 | Regra (a) em duas passadas: o ITR só é comparado com FRE não descartado e entregue até a entrega do ITR | `REGRA_A_DUAS_PASSADAS` (`scripts/comum.py`) | True (já era) |
| 3 | Zero na camada, opção (i): o zero só é passo quando o mesmo documento traz a outra espécie positiva | `ZERO_REGRA` (`camada_dados/scripts/comum.py`) | **"i"** (era "atual") |
| 5 | B2 ajustado: o vizinho seguinte não derruba o FRE, e se concordar com ele (até 2×) o FRE fica | `B2_VIZINHO_CONCORDANTE` (`scripts/comum.py`) | **True** (era False) |
| 6 | Versões do RAD só na contemporânea | `RAD_NA_PRINCIPAL` (`scripts/comum.py`) | False (já era) |
| 7 | Quadro antigo do FRE (JBS): não codificar; remedir a variante com o valor em R$ quando o RAD terminar | — | nada no código |

O diff está em `diff_decisoes.txt`. Mudaram só os dois `comum.py`. `e02_documentos_acoes.py` e `v2_06_acoes.py` não mudaram desde as medições 2. A árvore com o sha256 dos 259 `.py` está em `arvore_py_sha256_v2_25_decisoes.csv`.

A chave de medição `REGRA_A_POTENCIA_BRUTA` (medições 2) continua desligada.

## Decisão 4 (PPLA, 080152): parada antes de fixar

A instrução era implementar a decisão como regra geral ("quando os FREs dão zero nas duas espécies e o ITR traz quantidade positiva, vale o ITR, com marca") e parar se ela atingisse mais que a PPLA. **Ela atinge mais**, por isso não fixei nada (`testes/ppla_regra_geral.txt`):

- **Regra como pedida** (FRE com ON = PN = 0 e ITR/DFP positivo a até 400 dias): atinge 24 companhias e 40 FREs (`testes/ppla_r1_como_pedida.csv`). Esses FREs são, na maior parte, quadros não preenchidos, que a camada já ignora como zero isolado. **A PPLA não está entre elas**, porque os FREs dela trazem PN positivo (2.814.667), não zero nas duas espécies.
- **O que a PPLA tem de fato:** os 15 FREs trazem ON = 0 e os ITRs trazem ON positivo (2.814.666) em 25 de 26 documentos. O número do ITR na ON é o do FRE na PN, ou seja, o ITR e o FRE põem a mesma quantidade em espécies diferentes.
- **Regra na forma da PPLA** ("numa espécie, todos os FREs da companhia dão zero e os ITR/DFP dão positivo"):
  - na ON, atinge só a PPLA;
  - na PN, atinge 11 companhias. São as PN fantasmas que a 2.25 zera de propósito (por exemplo, 025119, com um único ITR com 5,78 milhões). A regra as traria de volta.
  - Exigindo o ITR positivo em pelo menos metade dos ITR/DFP, sobra só a PPLA (`testes/ppla_r2_forma_da_ppla.csv`).

**Como a camada trata a PPLA hoje, com os padrões novos:** a série ON já usa o ITR (2.814.666) desde 31/03/2020. O efeito prático da decisão seria:

- tirar a ON de zero antes de 2020, quando só há FREs com zero;
- tirar a ON de zero entre o FRE de 11/01/2022 e o ITR de 30/06/2022.

A opção (i) mantém esse segundo zero, porque o FRE de 11/01/2022 traz a PN positiva. A parte "precificada pela classe negociada" fica fora da camada de quantidades: é a formação do valor de mercado.

Proposta de regra igual para todas, que só atinge a PPLA: **numa espécie em que todos os FREs da companhia dão zero e pelo menos metade dos ITR/DFP dão positivo, vale o ITR, com a marca `itr_contra_fre_zero`.** O pesquisador ou o coordenador decide antes de eu fixar.

## Testes leves com os padrões novos (`testes/`)

Sem nenhuma chave `FF3_*` no ambiente, com os mesmos insumos da revisão (`scripts/testes_decisoes.sh.txt`):

| teste | resultado |
|---|---|
| Camada v2_06 | idêntica à variante `zero_i` da revisão em `acoes_diarias`, `conferencia_ancoras`, `classes_pn` e `conferencia_b3_atual`. Contra a revisão, só a Cobrasma (004448) muda. A ON vai a 40.304.114 (= B3) de 02/01/2026 a 30/11/2026. A PN passa de 0 a 1.000 de 02/01/2026 a 30/03/2026, um resíduo pequeno do ITR em milhares. B3 ON a 1%: 402 de 431 |
| e02 contemporânea | `emit` e impossíveis idênticos à variante `b2_concordante` da revisão: 41 impossíveis, 154 descartados pela triagem (156 antes do B2 ajustado). Só o FRE 144580 da Capitalpart (ON e PN) volta a usado |
| e02 principal | 38 impossíveis, iguais à revisão. Só 2 linhas mudam, as mesmas da Capitalpart (`testes/e02_principal_x_revisao.csv`) |
| Cortes da contemporânea | 39 cortes. Os estados (1.933 linhas) e os 32 pares medidos são idênticos aos da revisão (`testes/estados_pares_medidos.csv`). A Capitalpart não está nos cortes |

As comparações estão em `testes/comparacoes.txt`, e as saídas das rodadas em `testes/*.log`.

## Pendente

- Decisão 4 (PPLA): confirmar a regra proposta acima, ou outra formulação.
- Coleta do RAD; depois, a medição da variante com o valor em R$ (decisão 7), a alternância e a rodada completa.
