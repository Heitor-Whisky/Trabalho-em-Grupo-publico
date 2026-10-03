# v10f: o ITR 2026 no painel (02/10/2026)

Esta pasta registra as rodadas que estendem o painel v10d com os ITR de 2026 (dados abertos da CVM baixados em 02/10/2026). A entrega fica em [../../exports/v10f_20261002](../../exports/v10f_20261002/LEIA_ME_V10F.md).

## 1. Preparação dos insumos ([preparar_2026.py](preparar_2026.py))

O método é o mesmo usado na v10b com o DFP 2010: os insumos congelados ganham anexos e nada é editado.
- **Arquivo da CVM:** `data/raw/cvm/itr/itr_cia_aberta_2026.zip`, com sha256 fixado (`8d055a5a…`).
- **Tratamento:** parser, identidade histórica e tratamento contábil do round5, aplicados só às 277 companhias. Resultado: 939.522 linhas de 234 companhias, nas referências 2026-03-31, 2026-05-31 e 2026-06-30.
- **Contas anexadas:**

  | Etapa | Contas originais | Anexadas de 2026 | Arquivo |
  |---|---:|---:|---|
  | basic | 432.818 | 14.090 | `basic_candidate_accounts_v10f.parquet` |
  | legacy | 1.076.785 | 37.918 | `legacy_candidate_accounts_v10f.parquet` |
  | current | 1.560.550 | 52.400 | `current_candidate_accounts_v10f.parquet` |

- **Documentos:** os da v10b mais 459 novos (`documents_v10f.parquet`). O último arquivamento é de 24/08/2026, que é o corte da variante reapresentada.
- **Controles contábeis:** foram anexados 38.494 controles automáticos (`account_controls_reviewed_v4.parquet`). Destes, 440 viraram `accounting_reconciliation_divergence`, pela mesma regra das demais referências.
- **ICPC 09:** [preparar_icpc09.py](preparar_icpc09.py) reescreve a configuração da etapa individual, que ainda lia os controles e os documentos da v10b.

Detalhes em [preparacao_2026.json](preparacao_2026.json).

## 2. Piloto (16 companhias)

O resultado está em [comparar.py](comparar.py) e [comparacao_pit_piloto.csv](comparacao_pit_piloto.csv).
- **Até 2025:** nenhuma diferença em nenhuma variável contra a rodada PIT da v10d.
- **2026:** os valores de 2026 entram para as 16 companhias.

## 3. Rodada completa interrompida e correção da integração

A primeira rodada PIT completa (`pit_completo/`, descartada e removida na [limpeza de 03/10/2026](../../maintenance/limpeza_20261003/LEIA_ME.md)) foi interrompida em 02/10/2026, às 17:03, pelo vigia de memória. As três etapas por companhia já tinham terminado.

**Causa: a integração** (`integrate_analytical`, que junta as etapas current e basic). A linhagem da etapa current tem 56,4 GB descomprimidos em 1.325.415 linhas, sobretudo `calculation_json` (medido nos metadados do Parquet de `pit_completo2/regeneracao/current/full_fundamentals.parquet`, que saiu na limpeza de 03/10/2026). A gravação em fluxo do Polars manteve boa parte disso na memória, e o passo de renomear variáveis com `replace_strict` piorava o quadro. Pelo registro do vigia ([../v10d_20261001/memoria.log](../v10d_20261001/memoria.log)), a memória livre caiu de 15,9 GB às 17:03:41 para 7,7 GB às 17:03:42; a mensagem de interrupção, com 3,9 GB às 17:03:43, está em [executar_pit_completo.log](executar_pit_completo.log). A rodada da v10d tinha passado por esse passo com mais memória livre.

**Diagnóstico:** feito passo a passo em [teste_integracao/](teste_integracao/), nos scripts `diagnosticar*.py`. Eles liam a rodada interrompida e não rodam mais depois da limpeza de 03/10/2026; os resultados estão descritos aqui.

**Correção** (`marketdata/services/analytical_export.py`):
- A integração grava uma companhia por vez, com o `ParquetWriter` do pyarrow. A ordem fica a mesma: companhias em ordem e, dentro de cada uma, a ordem original das linhas.
- **Medição:** [medir.py](teste_integracao/medir.py) refez a integração completa com os arquivos por etapa da rodada interrompida, às 17:51, antes da rodada `pit_completo2`. Esses arquivos saíram na limpeza de 03/10/2026; a medição fica gravada. O pico foi de 8,2 GB no processo, com no mínimo 14,9 GB livres ([medicao_integracao_completa.json](teste_integracao/medicao_integracao_completa.json)).

**Equivalência:** refazendo a integração do piloto com o código novo, [equivalencia_piloto.json](teste_integracao/equivalencia_piloto.json) mostra que são idênticos, linha a linha:
- `analytical_long`;
- as 16 partições de integração;
- as mudanças de receita do contrato;
- `analytical_wide`, comparado por chave.

A ordem das linhas do `analytical_wide` da regeneração nunca foi determinística: vem de uma junção sem ordem mantida, antes e depois da mudança. A reintegração o regrava ordenado.

**Por que não retomar:** a rodada assina o código de todos os módulos de `marketdata/services` e `marketdata/analytics`. Como esse código mudou durante a execução, a retomada é recusada por desenho. As rodadas completas válidas são as `*_completo2`, com o código congelado.

## 4. Gravação das partições da reintegração

A reintegração reapresentada foi interrompida pelo vigia em 03/10/2026, às 01:04, ao gravar a partição da BR_CVM_014826. A memória livre chegou a 1,5 GB, abaixo do piso de 2 GB.

**Causa:** o gravador do Polars mantém cerca de três vezes o quadro em memória.

**Correção** (`marketdata/services/reintegrate_panel.py`): a partição é gravada em fatias de 2.048 linhas, com o `ParquetWriter` do pyarrow.

**Resultado** ([reintegracao_limitada.py](teste_integracao/reintegracao_limitada.py), [reintegracao_limitada.json](teste_integracao/reintegracao_limitada.json)):
- **Equivalência:** a reintegração do piloto PIT com o código novo é idêntica à anterior, linha a linha, nas 16 partições, no `analytical_long` e no `analytical_wide`.
- **Arquivos:** ficam 41% maiores (465 contra 331 MB no piloto).
- **Memória:** na partição que interrompeu a rodada, o pico do processo foi de 11,6 GB, com no mínimo 9,5 GB livres.

**Onde vale:** a reintegração PIT completa foi feita antes dessa mudança, e a reapresentada depois. O conteúdo é o mesmo pelos dois caminhos.

## 5. Rodadas completas

Todas com o vigia de memória ([../v10d_20261001/executar_limitado.py](../v10d_20261001/executar_limitado.py)), uma de cada vez, e reintegração com um processo. Scripts: [executar.sh](executar.sh) e [reintegrar_e_lacunas.sh](reintegrar_e_lacunas.sh). O campo `workers` dos arquivos `reintegrar_*.json` (4) não vale: o limite efetivo é o `--workers 1` do `executar_limitado.py`.

### `pit_completo2/` — PIT

A regeneração foi das 17:52 às 19:30 de 02/10, com 4 processos, e a reintegração terminou às 20:28.

**Igual à v10d até 2025.** Em todas as variáveis e nas 277 companhias, os valores até 2025 são idênticos aos da rodada PIT da v10d: zero diferenças ([comparar.py](comparar.py), `comparacao_pit_completo2.csv`). O ITR 2026 acrescenta 459 observações de 234 companhias.

**Lacunas.** São 23.468 lacunas internas (22.876 na v10d) e nenhuma sem causa mapeada.

**Trava contra a v10d.** A configuração está em [lacunas_pit_completo2_final.json](lacunas_pit_completo2_final.json). O resultado, com 8.856 linhas, está em `pit_completo2/lacunas_final/trava.parquet` e, classificado, em [trava_vs_v10d.csv](../../exports/v10f_20261002/trava_vs_v10d.csv). Só aparecem as falhas próprias de uma extensão, e nenhum valor disponível foi perdido:
- 8.298 células de chaves novas de 2026;
- 505 fins de série que viraram lacuna interna, porque a série volta em 2026;
- 53 aumentos de contagem por causa, explicados por esses dois casos.

### `restated_completo2/` — reapresentada, com corte em 24/08/2026

**Execução.** A rodada foi interrompida duas vezes pelo vigia:
- na regeneração, com 4 processos, às 22:03 de 02/10. Com outros programas abertos, a memória livre teve mediana de 11,4 GB durante a etapa (72% das leituras entre 9 e 14 GB, mínimo de 4,2 GB no [memoria.log](../v10d_20261001/memoria.log)); a interrupção, com 3,3 GB, está em [executar_restated_completo2.log](executar_restated_completo2.log). Foi retomada com 2 processos ([executar_restated_completo2_b.log](executar_restated_completo2_b.log));
- na gravação de partições da reintegração (ver a seção 4).

Terminou às 04:30 de 03/10.

**Diferenças em relação à v10d.** Todas estão em referências de 2025, em 80 companhias: 2.324 valores alterados, 128 ganhos e 354 perdidos. É a regra da variante: vence a publicação mais recente da janela, e para 2025 ela passa a ser a coluna comparativa do ITR 2026. Quando, com esse comparativo, o valor deixa de ser calculável, o valor reapresentado se perde. No EBITDA isso acontece porque o comparativo não traz o D&A (15 a 19 células nas variáveis principais de EBITDA). Nos crescimentos, porque a base contábil entre as janelas fica incompatível: é o caso dos 30 valores de `cfo_ttm_yoy`, todos com causa `basis_incompatible_overlap`. Os valores PIT não são afetados.

**Lacunas.** São 27.276 lacunas internas, nenhuma sem causa mapeada.

### `icpc09_completo2/` — lucro individual (ICPC 09)

Só a regeneração, como na v10c.
