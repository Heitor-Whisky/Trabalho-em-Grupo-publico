# FF3 2.25: a causa de cada linha diferente da 2.24

Rodada provisória da 2.25 pelo pacote, com `VERSOES_RAD` desligada porque a coleta do RAD ainda não estava fechada. Ela rodou no PC em 14/12/2026, com a saída em `C:/motor_execucoes/ff3_pacote_v2_25_sem_rad`. O `conferir` contra a 2.24 deu 70 tabelas iguais, 13 diferentes e 1 nova (`acoes_docs_quantidade_impossivel`), com 458.747 linhas diferentes. A saída está no repositório privado, branch `claude/project-thread-nw6ypo`, em `data/audits/conferencia_20261209/pc/parte_ff3_v2_25_sem_rad` (commit 5b5b2a3).

## Como a causa é provada

- **v2_06 (camada).** `variantes_v2_06.py` roda a v2_06 com as regras da configuração e, em seguida, com cada regra desligada sozinha, além de ZERO_REGRA "atual" e de todas desligadas. Cada variante roda num processo próprio. As escritas vão para uma pasta própria, e nada na saída da rodada muda.
  - Duas checagens embutidas deram verdadeiro: a variante com todas as regras reproduz a `acoes_diarias` da rodada, e a variante com todas desligadas reproduz a da 2.24.
  - `atribuir_v2_06.py` marca, em cada linha diferente, as regras cuja ausência sozinha muda a linha.
  - O resultado está no privado, em `pc/parte_ff3_2_25_causas` (commit a0c4956).
- **e02.** As 295 linhas diferentes de `acoes_docs_emitidas` têm todas a regra QUANTIDADE_IMPOSSIVEL_CONTRA_FRE como origem. Em 48 delas, a coluna `evidencia_exclusao` passa a citar `interna_quantidade_impossivel_contra_fre` ou deixa de ser `posterior`. Isso dá 41 documentos descartados e 7 liberados. Nas outras 247, só muda a razão com o documento vizinho, porque o vizinho foi descartado.
  - Nenhuma outra tabela do e02 muda.
  - As regras REGRA_A_DUAS_PASSADAS, B2_REFERENCIA_ANTES_DA_APROVACAO e B2_VIZINHO_CONCORDANTE não mudam nada nesta base.
- **Tabelas seguintes.** `propagacao.py` confere que cada linha diferente das tabelas que vêm depois é explicada por uma das fontes abaixo. Resultado: `propagacao_sem_rad.csv`, com 0 linhas sem explicação.
  - uma linha de `acoes_diarias` com causa, na mesma data ou no mesmo mês;
  - um documento que o e02 mudou, na mesma companhia;
  - um dos dois eventos inferidos que trocam de lugar;
  - uma diferença só depois do 12º algarismo significativo: é o fator de ajuste da camada da 2.24, já aceito no `conferir`, em 5 tickers.
  - A ligação pelo e02 é por companhia, portanto grossa. A revisão olha os casos.

## Resultado da v2_06: 140.479 linhas de `acoes_diarias`, em 162 trechos

| causa | linhas | companhias |
|---|---|---|
| ZERO_E_PASSO (espécie extinta vai a zero) | 122.437 | 53 |
| FRE_TODA_HISTORIA (o FRE vale como âncora em toda a história) | 16.133 | 75 |
| FRE_TODA_HISTORIA + PORTAO_FRE_CONFIRMADO | 809 | 3 |
| ANCORA_NA_DATA_EX | 349 | 3 |
| FRE_TODA_HISTORIA + ZERO_E_PASSO | 227 | 1 |
| CAPITAL_EM_REAIS_IGNORADO + ZERO_REGRA i | 227 | 1 |
| CAPITAL_EM_REAIS_IGNORADO + FRE_TODA_HISTORIA | 227 | 1 |
| CAPITAL_EM_REAIS_IGNORADO | 63 | 1 |
| ANCORA_NA_DATA_EX + PORTAO_FRE_CONFIRMADO | 7 | 1 |

- Nenhuma linha fica sem causa: toda linha muda quando alguma regra é desligada sozinha.
- REINICIO_COM_TESTES, ITR_CONTRA_FRE_ZERO e EMPATE_ITR_ANTES_DO_FRE não mudam nenhuma linha de `acoes_diarias`. A ITR_CONTRA_FRE_ZERO muda só o tratamento de 15 âncoras.
- Os dois eventos inferidos que trocam de lugar vêm da FRE_TODA_HISTORIA: entra o de BR_CVM_016101 em 06/07/2026 e sai o de BR_CVM_025232 em 19/05/2025.
- O detalhe está nos arquivos da atribuição: `acoes_diarias_trechos.csv` traz cada trecho com a causa e o primeiro valor de cada lado, e `ancoras_mudadas.csv` traz 4.548 âncoras com o tratamento de cada lado e a regra responsável.

## Rodada definitiva (15/12/2026, VERSOES_RAD ligada)

A rodada definitiva rodou no PC em 15/12/2026 com o código do PR 103 (59017ea6) e VERSOES_RAD ligada. A saída está no privado, em `pc/parte_ff3_v2_25_definitiva` (commits 89b78a0 e 4ab9195).

- A primeira tentativa não vale. A limpeza do PC de 14/12 tinha apagado a COTAHIST de 2010 e de 2023, e a declaração larga por pastas não acusou a falta. A rodada foi refeita com cópias de sha256 idêntico. Desde então, a declaração é arquivo a arquivo (`config/ff3/insumos_v2_25.csv`).
- O `conferir` contra a 2.24 deu 60 tabelas iguais, 23 diferentes e 2 novas (`acoes_docs_quantidade_impossivel` e `acoes_docs_versoes_rad`), com 842.828 linhas diferentes. Nenhum arquivo declarado ficou sem leitura.
- A camada final (`camada_dados/dados`, 29 arquivos, com `acoes_diarias` e `mktcap_mensal`) é idêntica byte a byte à da rodada sem RAD. Isso decorre da construção: a camada vem das etapas v2_*, que rodam antes do e02 e não leem o RAD. Por isso a atribuição da v2_06 é a mesma de cima: as duas checagens embutidas deram verdadeiro, e são as mesmas 140.479 linhas com causa.
- `propagacao.py` na definitiva: 0 linhas sem explicação em todas as tabelas (`causas/propagacao_definitiva.csv`).
- M1: 31 eventos inferidos contra 31, com a mesma troca. A tesouraria muda em 9.300 linhas de 10 companhias.
- Os arquivos lidos são os mesmos da rodada sem RAD, etapa por etapa, fora as leituras do RAD, o espelho da COTAHIST e a lista do RAD.

### Decisões do RAD no e02 (25.013 documentos da lista)

| decisão | documentos |
|---|---|
| incluídos | 24.475 |
| capital autorizado confirmado por outro documento | 156 |
| capital autorizado sem confirmação, fora | 294 |
| sem quadro, fora | 87 |
| quebrado no próprio RAD, fora | 1 |

## Código do PR 103 com VERSOES_RAD desligada

Entre a rodada sem RAD e a definitiva mudaram duas coisas: a chave VERSOES_RAD e o código do e02 do PR 103. Para separar as duas causas, o PC rodou o PR 103 (59017ea6) com VERSOES_RAD desligada, a partir de uma cópia do pacote definitivo, com `--desde e02_documentos_acoes`. Foi em 15/12/2026, e a saída está no privado, em `pc/parte_ff3_v2_25_definitiva/pr103_rad_desligado` (commit 22a5459).

O e02 não leu nenhuma versão do RAD. Comparada por conteúdo com a rodada sem RAD, a saída deu 55 de 56 tabelas de `dados/` iguais e 28 de 28 de `camada_dados/dados`. A única diferença é `acoes_docs_versoes_rad.parquet`, que sobrou da cópia e que o e02 nem grava nem lê com a chave desligada.

Portanto, o código novo sozinho não muda nada. As 16 tabelas de `dados/` que mudaram na definitiva se devem só a VERSOES_RAD, isto é, à inclusão das versões do RAD com a regra do capital autorizado.

## Revisão e rodadas _r2 e _r3 (19/12/2026)

A revisão independente pediu mudanças na regra do capital autorizado:
- um mesmo documento confirma todas as espécies;
- o registro grava o confirmador;
- um vizinho em escala de mil não conta como contrário.

O Heitor decidiu que um documento contrário no meio barra a confirmação (cartão de 15/12, 15:19 UTC). A rodada `_r2` mostrou que os vizinhos não incluíam os FRE coletados no ENET e que um FRE com duas linhas contava pela linha que batia. A conferência passou a usar os documentos que a cadeia usa, cada um pela linha escolhida.

A `_r3` (código 36764d6e) está no privado, em `pc/parte_ff3_v2_25_r3` (9477fb4). A propagação deixou 0 linhas sem explicação.

| decisão | documentos |
|---|---|
| incluídos | 24.628 |
| dos quais, capital autorizado confirmado | 153 (94 por documento posterior) |
| autorizado sem confirmação, fora | 296 |
| sem quadro, fora | 87 |
| contrário no meio, fora | 1 (014460, FRE 39490) |
| quebrado no RAD, fora | 1 |

Fica para antes de a 2.25 valer, cada item em PR próprio:
1. FRE desmentido pelo ITR/DFP seguinte (cartão ao Heitor).
2. Projeção para trás do e04 que desconta um aumento que o quadro antigo do FRE não inclui (020362 2019-12, 002437 2010-12; cartão ao Heitor).
3. A camada, que não lê o RAD.
4. As 33 linhas que viram NA.
5. 011258, com o autorizado 10.000 vezes a quantidade posterior (grupamento de 12/2010).
