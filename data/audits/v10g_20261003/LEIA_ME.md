# v10g: rodadas das 335 companhias (277 + 58 recuperadas na round14), 03/10/2026

Esta pasta registra a preparação dos insumos e as rodadas da v10g. A entrega fica em [../../exports/v10g_20261003](../../exports/v10g_20261003/LEIA_ME_V10G.md). É a etapa 7b do [plano da base v9](../../../docs/pesquisa/PLANO_BASE_V9_ADIADO.md).

## 1. Insumos ([preparar_v10g.py](preparar_v10g.py), recibo em [preparacao_v10g.json](preparacao_v10g.json))

O método é o mesmo da v10b (DFP 2010) e da v10f (ITR 2026), agora para todos os anos das 58 companhias. Nada da v10f é editado.

**Demonstrações das 58** em três pastas no formato do round5. Ficam separadas porque o `prepare()` concatena os arquivos sem relaxar o esquema: as de 2011 a 2025 têm 36 colunas e as de 2010 e 2026 têm 37.

| Pasta | Origem | Linhas | Companhias |
|---|---|---:|---:|
| `data/research/round14/contabil_2011_2025` | round5/canonical filtrado às 58, mesma regra de `research_preparation.py:146` | 6.140.978 | 58 |
| `data/research/round14/contabil_dfp_2010` | DFP 2010, com parser, identidade e tratamento do round5 | 94.814 | 54 |
| `data/research/round14/contabil_itr_2026` | ITR 2026, com parser, identidade e tratamento do round5 | 142.630 | 37 |

- **Conferências das fontes:** a fatia das 277 de cada fonte é idêntica ao que a v10f usou (`round5/accounting_released`, round12, round13).
- **Ordem das linhas:** o `AccountingTreatment` devolve as linhas numa ordem diferente a cada leitura. O conteúdo é o mesmo, conferido por `canonical_id`, e o arquivo gravado primeiro fica congelado.

**Conferência do código de projeção.** Com as configurações da v10f, o `prepare()` de hoje reproduz exatamente as linhas que a v10f congelou para as 277, em 9 conferências:

| Escopo | Etapa | Linhas idênticas |
|---|---|---:|
| 2011–2025 (amostra de 3 companhias) | basic | 5.828 |
| 2011–2025 (amostra de 3 companhias) | legacy | 14.020 |
| 2011–2025 (amostra de 3 companhias) | current | 19.812 |
| 2010 | basic | 4.804 |
| 2010 | legacy | 12.187 |
| 2010 | current | 18.751 |
| 2026 | basic | 14.090 |
| 2026 | legacy | 37.918 |
| 2026 | current | 52.400 |

**Anexos** (as linhas da v10f primeiro, intactas):

| Arquivo | Linhas novas das 58 |
|---|---:|
| `basic_candidate_accounts_v10g.parquet` | 100.730 |
| `legacy_candidate_accounts_v10g.parquet` | 246.710 |
| `current_candidate_accounts_v10g.parquet` | 357.542 |
| `documents_v10g.parquet` | 3.290 documentos |
| `account_controls_reviewed_v5.parquet` | 275.224 controles automáticos, 1.294 com divergência de conciliação |

Esses insumos grandes ficam só na máquina local, como os da v10f.

**Configurações:** as das etapas (`*_config_v10g.json`) mudam só os controles e os documentos. As das rodadas (`desempenho_20261003/configs/run_*_v10g.json` e `*_v10g_piloto.json`) partem da validação PIT completa: trilha por referência e 4 processos na integração, com o corte da variante reapresentada mantido em 24/08/2026.

## 2. Piloto (11 companhias: 3 das 277 e 8 recuperadas de perfis diferentes)

- **Duração:** PIT, reapresentado e ICPC 09 em 7 minutos, sem erro.
- **As 3 das 277:** idênticas à validação PIT completa e à v10f, por companhia e nas tabelas consolidadas filtradas ([comparar_filtrado.py](comparar_filtrado.py); `piloto_filtrado_*.json`).
- **Catálogo de variáveis da integração:** igual ao das 277, com 146 variáveis e as mesmas 6 renomeadas.

## 3. Rodada completa (335 companhias)

Executada com `executar_amostra.sh v10g atual 4 4`, como processo independente da ferramenta.
- **Primeira tentativa** ([execucao_v10g.log](execucao_v10g.log)): o vigia de memória a interrompeu na integração PIT, com 3,7 GB livres. O pool paginado do kernel do Windows chegou a 30 GB e voltou a 1,7 GB quando a rodada parou.
- **Segunda tentativa** ([execucao_v10g_b.log](execucao_v10g_b.log)): a mesma configuração, reaproveitando as etapas já gravadas.

  | Rodada | Etapa | Tempo |
  |---|---|---|
  | PIT | Integração | 12 min |
  | PIT | Reintegração | 8 min |
  | Reapresentada | Regeneração | 56 min |
  | Reapresentada | Reintegração | 9 min |
  | ICPC 09 | Regeneração | 2 min |

  Somadas as etapas da primeira tentativa, o cômputo foi de cerca de 2 h.

## 4. Verificação

| Rodada | Comparação | Resultado |
|---|---|---|
| PIT | Validação PIT completa das 277 (`pit_completa`) | 1.385 arquivos por companhia idênticos. As tabelas consolidadas filtradas às 277 também são idênticas: painel de 14.565 linhas, 2.184.750 linhas do painel longo, contas das três etapas e lacunas ([comparacao_filtrada_pit.json](comparacao_filtrada_pit.json)). |
| Reapresentada | `restated_completo2` da v10f, sem as colunas da trilha (a v10f tinha trilha embutida) | Partições de integração e de reintegração das 277 idênticas; consolidados filtrados idênticos (painel de 15.653 linhas, 2.347.950 do painel longo, lacunas). As tabelas intermediárias da regeneração não foram guardadas na v10f. É a primeira rodada reapresentada completa com o código novo, e ela reproduz a v10f. |
| ICPC 09 | `icpc09_completo2` da v10f | Valores idênticos, inclusive o painel largo. Só a trilha (`calculation_json`) difere em 55 companhias, na lista diagnóstica `precision_comparisons`. |

**Desde 04/10/2026** o painel longo e as partições das rodadas `pit_completo2` e `restated_completo2` da v10f saíram na [limpeza de 04/10/2026 (b)](../../maintenance/limpeza_20261004b/LEIA_ME.md). As provas das linhas PIT e Reapresentada ficam só em registro:
- **Reapresentada:** [comparacao_filtrada_restated.json](comparacao_filtrada_restated.json) e `desempenho_20261003/comparacao_v10f_v10g_restated.json`.
- **PIT:** dois saltos, ambos registrados: v10g contra a validação `pit_completa` (`desempenho_20261003/comparacao_pit_completa_v10g.json`) e `pit_completa` contra a v10f (`desempenho_20261003/comparacao_v10f_pit_completa.json`). A `pit_completa` saiu na limpeza de 04/10/2026.

`comparar_filtrado.py` passou a falhar com mensagem quando não há partições num dos lados, em vez de comparar zero linhas. A comparação ICPC 09 continua refazível.

**Desde 05/10/2026** saíram também, na [limpeza de 05/10/2026](../../maintenance/limpeza_20261005/LEIA_ME.md), o painel longo e as partições de integração das rodadas `pit` e `restated` desta pasta (painel da base v9, duas versões atrás). Ficam:
- as lacunas;
- os manifestos, as configurações e o painel largo;
- `pit/reintegrado/partitions`, lido pelos scripts 01 e 03 do E07 da revisão v11;
- `icpc09` inteira;
- os insumos da raiz.

A entrega v10g (`data/exports/v10g_20261003/entregar.py`), `didatico_v9_20261003/preparar_metadados.py` e as comparações PIT e Reapresentada de `comparar_filtrado.py` deixam de rodar. As saídas ficam guardadas, e a base v9 lê o `metadados_v10g.parquet` já gerado.

Sobre a diferença do ICPC 09:
- **Causa provável:** a ordem de conjuntos em Python. A rodada da v10f foi lançada sem `PYTHONHASHSEED` fixo, e as rodadas com a semente fixa reproduzem a trilha célula a célula. Isso é inferido, não reproduzido.
- **Impacto:** nenhum leitor do repositório usa essa lista.

**Referências da trilha:** `verificar_referencias.py v10g --rodadas pit restated` (resultado em `desempenho_20261003/referencias_v10g.json`).

**Código e retomada.** As rodadas registram em `execution_identity` o hash de `marketdata/` do commit 3ed6df3. Depois delas, o código dos pontos 1 a 7 da v9 mudou `formation_panel.py` e `estimation_preparation.py`, que a regeneração não usa: os valores não são afetados. Mas uma retomada destas rodadas seria recusada ("choose a new output directory"); para refazer, use uma pasta nova.

**Onde ficam as saídas.** As rodadas gravaram em `C:\motor_execucoes\v10g_20261003`, uma pasta temporária fora do OneDrive. Em 04/10/2026, as saídas finais vieram para esta pasta (`pit/`, `restated/`, `icpc09/` e `memoria.log`), com o recorte da v10f:
- **Copiado:** lacunas; partições da integração e arquivos de topo da regeneração; painel reintegrado inteiro; regeneração do ICPC 09 inteira.
- **Deixado de fora:** as saídas por etapa (`basic`, `legacy`, `current`) e o painel longo intermediário da regeneração.
- **Conferência:** 1.731 arquivos e 12,7 GB, todos com o mesmo sha256 da origem ([conferir_copia.py](conferir_copia.py), [copia_para_o_projeto.json](copia_para_o_projeto.json)).
- **Prova de uso:** a entrega v10g, refeita a partir desta cópia, saiu com painéis idênticos.
- **Pasta temporária:** foi apagada depois disso ([limpeza de 04/10/2026](../../maintenance/limpeza_20261004/LEIA_ME.md)).
[lacunas_pit_v10g_final.json](lacunas_pit_v10g_final.json) aponta para as partições desta pasta. As configurações das rodadas em `desempenho_20261003/configs/` registram onde cada rodada gravou.

**Lacunas com trava contra a v10f:** [lacunas_pit_v10g_final.json](lacunas_pit_v10g_final.json). As falhas esperadas estão descritas na entrega.
