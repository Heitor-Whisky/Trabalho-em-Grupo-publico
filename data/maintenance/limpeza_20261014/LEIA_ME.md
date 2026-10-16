# Limpeza de 14/10/2026: rodadas contábeis da v11 superadas pela v11.2

**Pedido do pesquisador:** "Realiza a limpeza dos arquivos obsoletos e desnecessários".

**Grupos propostos:** quatro. Só o grupo A foi aprovado; os grupos B, C e D ficaram.

**Resultado:** a remoção tirou **11,1 GB** (10,3 GiB) em 1.473 arquivos, sem erros. O disco C: passou de 72,5 para 83,9 GB livres.

| Grupo | Decisão | Tamanho | O que era |
|---|---|---:|---|
| A. Rodadas v11 | **removido** | 11,10 GB | Em `data/audits/v11_20261004`: `pit/regeneracao/integration_partitions`, `pit/reintegrado/partitions`, `restated/regeneracao/integration_partitions`, `restated/reintegrado/partitions` e `restated/reintegrado/analytical_long.parquet` |
| B. Caches e temporários | fica | 0,19 GB | `__pycache__`, `.pytest_cache`, pastas `*_export` do exportador na raiz, scripts de remendo em `AppData\Local\Temp` |
| C. Excel antigos v9 a v10g | fica | 0,11 GB | `PAINEL_FUNDAMENTOS_MESTRADO_v9`, `v10d`, `v10f` e `v10g.xlsx` |
| D. `.test_runs/round11_env` | fica (de novo) | 0,68 GB | Ambiente de teste antigo, com 212 junções |

## Por que o grupo A pôde sair

**Cópia idêntica na v11.2.** A rodada v11.2 refez as 369 companhias. As 368 da v11 saíram idênticas partição a partição nos cinco conjuntos: PIT e reapresentado (integração e reintegrado) e ICPC 09 ([conferencia_368.json](../../audits/v11_2_20261005/conferencia_368.json)). O painel, a formação e as bases v11.2 e v11.3 leem as rodadas da v11.2.

**Leitores das rodadas da v11.** A busca cobriu os arquivos de texto do projeto inteiro, inclusive `data/`, que o `.gitignore` esconde.
- Fora os manifestos e as configurações das próprias rodadas, só há leitores de dois itens, que **ficam**:
  - `pit/reintegrado/analytical_long.parquet`: lido pelas marcas das hipóteses da v11.1 (`revisao_v11_1_20261004/hipoteses/montar_marcas_hipoteses.py`) e pelo script da auditoria independente da v11.1;
  - `pit/lacunas_final`: base das lacunas da v11.2 (`entregar.py` e `lacunas_pit_v11_2_final.json`).
- As travas de regressão das bases v11 e v11.1 usam `documents_v11.parquet` e `metadados_v11.parquet`, que ficam.
- Os arquivos de `data/audits/desempenho_20261003/configs` que citam as rodadas da v11 são registros de execução, não leitores vigentes.

**O que fica em `data/audits/v11_20261004`:**
- o painel longo do PIT;
- as lacunas;
- o ICPC 09;
- os manifestos e as configurações;
- as contas candidatas;
- `documents_v11.parquet`.

## Execução

[executar_remocao.py](executar_remocao.py) segue o modelo da [limpeza de 05/10](../limpeza_20261005/executar_remocao.py), com as mesmas proteções:
- alvos explícitos;
- não segue junções nem links (nenhum foi encontrado);
- só remove dentro do projeto;
- recusa arquivos versionados no git.

A simulação (`--simular`) listou os mesmos 1.473 arquivos, sem erros.

**Arquivos e pastas que ficam:** o script conferiu antes e depois o sha256 de 13 arquivos e o número de arquivos de 6 pastas (`ficam_intactos = true` em [resumo_execucao.json](resumo_execucao.json)).
- **Arquivos:**
  - o painel longo do PIT da v11, as lacunas finais, `documents_v11`, os manifestos e `metadados_v11`;
  - os painéis v11 e v11.2;
  - a conferência das 368.
- **Pastas:** o ICPC 09 da v11, as rodadas PIT, reapresentada e ICPC 09 da v11.2, e as partições do PIT da v10g.

**Registros:**
- [removidos.parquet](removidos.parquet): grupo, caminho, bytes e sha256 de cada arquivo;
- `erros.csv`, vazio;
- `execucao.log`.

As pastas esvaziadas que o OneDrive não deixa remover continuam existindo, com 0 arquivos, e não ocupam espaço.

## Depois da remoção

- **Testes:** a suíte passa por inteiro, com 887 testes ([testes.log](testes.log)).
- **Travas de regressão** ([rodar_travas_pos_limpeza.py](rodar_travas_pos_limpeza.py), saídas em [travas/](travas)): o `rodar_travas_v11_2.py` da revisão v11.2, gravando aqui para não sobrescrever o registro oficial, mais as bases v11.2 e v11.3. O resultado está na seção abaixo.

## Resultado das travas

O [resultado.json](travas/resultado.json) é idêntico, tabela a tabela, ao [registro oficial da v11.2](../../audits/revisao_v11_2_20261005/travas/resultado.json) em todas as entradas comuns:
- as formações v5 a v9, v11-a, v11 e v11.1 (com e sem correções) reproduzem as saídas oficiais;
- as bases v4 a v9, v11-a, v11 e v11.1 também;
- as bases **v11.2 e v11.3**, acrescentadas nesta rodada, também reproduzem as saídas oficiais;
- a única exceção é a já conhecida: a formação intermediária v11-a sem correções, cuja saída oficial é anterior à entrada da Fictor nos insumos ([conferência](../../audits/revisao_v11_1_20261004/travas/conferencia_v11a_sem_correcoes.json)).

Como nas rodadas anteriores, a limpeza final do executor falhou com `PermissionError`, porque o OneDrive bloqueou a remoção de `saida_v11`. Isso aconteceu depois de o `resultado.json` ter sido gravado. As pastas `saida_*` foram removidas à mão e os manifestos ficaram em [manifestos](travas/manifestos).

Nenhuma saída dependia do que foi removido.
