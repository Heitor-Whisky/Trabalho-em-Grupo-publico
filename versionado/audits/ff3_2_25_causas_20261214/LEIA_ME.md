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

## Falta

A 2.25 definitiva tem VERSOES_RAD ligada e só roda depois do fechamento da coleta do RAD. Esse fechamento está em `versionado/insumos/ff3/rad_conferencia`, com o cartão do capital autorizado. A atribuição será refeita com os mesmos scripts nessa rodada, e a revisão independente olha os trechos.
