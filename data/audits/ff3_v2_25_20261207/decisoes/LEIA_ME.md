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
| 4 | PPLA, regra geral (cartão de 20:35 UTC): numa espécie em que todos os FREs da companhia dão zero e pelo menos metade das âncoras ITR/DFP dão positivo, vale o ITR; as âncoras FRE zero saem da série com o tratamento `itr_contra_fre_zero` | `ITR_CONTRA_FRE_ZERO` (`camada_dados/scripts/comum.py`, aplicada em `v2_06_acoes.py`) | **True** (nova) |
| 6 | Versões do RAD só na contemporânea | `RAD_NA_PRINCIPAL` (`scripts/comum.py`) | False (já era) |
| 7 | Quadro antigo do FRE (JBS): não codificar; remedir a variante com o valor em R$ quando o RAD terminar | — | nada no código |

O diff está em `diff_decisoes.txt`. Mudaram os dois `comum.py` e, para a decisão 4, `v2_06_acoes.py`. `e02_documentos_acoes.py` não mudou desde as medições 2. A lista das espécies atingidas pela decisão 4 fica no manifesto da v2_06 (`itr_contra_fre_zero`). A árvore com o sha256 dos 259 `.py` está em `arvore_py_sha256_v2_25_decisoes.csv`.

A chave de medição `REGRA_A_POTENCIA_BRUTA` (medições 2) continua desligada.

## Decisão 4 (PPLA, 080152)

**Primeira passagem (20:30 UTC).** A instrução era fixar como regra geral "quando os FREs dão zero nas duas espécies e o ITR traz quantidade positiva, vale o ITR". Medi antes de fixar e parei, porque ela atingia 24 companhias e 40 FREs (`testes/ppla_r1_como_pedida.csv`), e a PPLA não estava entre elas: os FREs da PPLA trazem PN positivo. Na forma "todos os FREs dão zero numa espécie e algum ITR dá positivo", a regra também atingia 11 companhias na PN, justamente as PN fantasmas que a 2.25 zera de propósito (`testes/ppla_r2_forma_da_ppla.csv`, `testes/ppla_regra_geral.txt`).

**Regra aprovada (cartão de 20:35 UTC) e fixada:** numa espécie em que todos os FREs da companhia dão zero e pelo menos metade das âncoras ITR/DFP dão positivo, vale o ITR. As âncoras FRE zero dessa espécie saem da série e ficam em `conferencia_ancoras` com o tratamento `itr_contra_fre_zero`.

O mecanismo, em português simples: a PPLA põe a quantidade inteira na espécie errada. O FRE diz que não há ON e que há 2.814.667 PN. Os ITRs dizem o contrário: 2.814.666 ON. A série segue o ITR.

**Efeito, conferido na rodada da camada:**

- Atinge só `BR_CVM_080152:ON`, como impresso na saída da v2_06 (`testes/camada_padrao.log`).
- A ON da PPLA, que era zero de 04/01/2010 a 29/06/2022, passa a 2.814.666 nesses 2.650 dias. Nada mais muda em `acoes_diarias` (`testes/camada_ppla_dias_x_antes.csv`).
- O ITR de 31/03/2022 passa de `ancora_isolada_ignorada` a `mudanca_de_capital_nao_datada`. Os 15 FREs zero passam a `itr_contra_fre_zero` (`testes/camada_ppla_tratamentos_x_antes.csv`).
- `classes_pn` e `conferencia_b3_atual` são iguais às de antes. A B3 só mostra PN para a PPLA, então a conferência da ON não muda.
- A parte "precificada pela classe negociada" é da formação do valor de mercado, e não da camada de quantidades. Ela fica para a rodada completa.

## Testes leves com os padrões novos (`testes/`)

Os testes rodaram duas vezes, antes e depois da regra da PPLA. A tabela é a da segunda rodada; as duas comparações estão em `testes/comparacoes.txt`. Sem nenhuma chave `FF3_*` no ambiente, com os mesmos insumos da revisão (`scripts/testes_decisoes.sh.txt`):

| teste | resultado |
|---|---|
| Camada v2_06 | igual à variante `zero_i` da revisão, salvo a PPLA ON (decisão 4). Contra a revisão, mudam a PPLA ON e a Cobrasma (004448). A ON da Cobrasma vai a 40.304.114 (= B3) de 02/01/2026 a 30/11/2026. A PN da Cobrasma passa de 0 a 1.000 de 02/01/2026 a 30/03/2026, um resíduo pequeno do ITR em milhares. B3 ON a 1%: 402 de 431 |
| e02 contemporânea | `emit` e impossíveis idênticos à variante `b2_concordante` da revisão: 41 impossíveis, 154 descartados pela triagem (156 antes do B2 ajustado). Só o FRE 144580 da Capitalpart (ON e PN) volta a usado |
| e02 principal | 38 impossíveis, iguais à revisão. Só 2 linhas mudam, as mesmas da Capitalpart (`testes/e02_principal_x_revisao.csv`) |
| Cortes da contemporânea | 39 cortes. Os estados (1.933 linhas) e os 32 pares medidos são idênticos aos da revisão (`testes/estados_pares_medidos.csv`). A Capitalpart não está nos cortes |

As comparações estão em `testes/comparacoes.txt`, e as saídas das rodadas em `testes/*.log`.

## Pendente

- Coleta do RAD; depois, a medição da variante com o valor em R$ (decisão 7), a alternância e a rodada completa.
