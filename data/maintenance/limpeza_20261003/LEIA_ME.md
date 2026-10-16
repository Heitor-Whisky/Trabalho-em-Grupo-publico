# Limpeza de 03/10/2026

Aprovada pelo pesquisador depois da entrega v10f e da base didática v8 (commit `cf23ae8`), com todos os grupos propostos (A a F). Foram removidos **48,9 GB** (45,6 GiB) em 3.931 arquivos, e o disco C: passou de 51 GB para 97 GB livres.

| Grupo | Arquivos | Tamanho | O que era | Por que pôde sair |
|---|---:|---:|---|---|
| A. Rodada PIT descartada da v10f | 842 | 2,9 GB | `v10f_20261002/pit_completo` | Rodada interrompida na integração em 02/10 e substituída por `pit_completo2`; o código mudou, então ela nunca seria retomada. |
| B. Linhagem duplicada da v10f | 2 | 8,1 GB | `regeneracao/analytical_long.parquet` de `pit_completo2` e `restated_completo2` | Mesmo conteúdo de `integration_partitions`, que fica. |
| C. Etapas intermediárias da v10f | 1.674 | 5,7 GB | `regeneracao/basic`, `current` e `legacy` das duas rodadas | Só serviriam para refazer a integração do zero. |
| D. Rodadas da v10d | 1.110 | 30,5 GB | `v10d_20261001/{pit,restated}_completo`: `reintegrado/analytical_long.parquet`, `reintegrado/partitions` e `regeneracao/integration_partitions` | Rodadas superadas pela v10f, que tem os mesmos valores PIT até 2025. |
| E. Piloto da v10f | 106 | 1,4 GB | `v10f_20261002/pit_piloto` (16 companhias) | Os resultados dos testes que o usavam estão gravados. |
| F. Temporários | 197 | 0,4 GB | pastas de trabalho do exportador do Excel (v10d e v10f) e rascunhos das sessões do Claude | Temporários de trabalho. |

## Como foi feito

**Execução:** [executar_remocao.py](executar_remocao.py), com alvos explícitos e as mesmas proteções da limpeza anterior:
- não segue junções nem links (nenhum foi encontrado);
- só remove dentro do projeto ou dos temporários do Claude;
- recusa arquivos versionados no git.

**Simulação:** antes, `--simular` listou 3.929 arquivos, sem erros. A execução removeu 2 a mais: arquivos que os agentes de verificação gravaram na pasta de rascunhos depois da simulação. Nenhum erro.

**Registros:** a lista por arquivo está em `removidos.parquet` e o resumo em `resumo_execucao.json`. Algumas pastas da v10d ficaram vazias (por exemplo `reintegrado/partitions` e `regeneracao/integration_partitions`), porque o Windows negou o `rmdir` (atributo de ponto de reanálise do OneDrive). Elas não ocupam espaço.

**Verificação prévia de leitores.** Antes da remoção, um agente por grupo procurou leitores de cada alvo no repositório (código, configurações, scripts, testes e documentos), e um sexto agente procurou o que os outros não acharam. Resultado: nenhum leitor da entrega v10f, da base v8, das travas de regressão ou dos testes. Os efeitos encontrados estão listados abaixo.

**Ajustes feitos antes da remoção:**
- **Geradores de configuração.** `gerar_config_v5.py`, `gerar_config_v6.py` e `gerar_config_v7.py`, que só existiam nos rascunhos, foram copiados para `data/audits/didatico_v{5,6,7}_20261002/`. Eles geram a versão inicial de cada configuração; os três ajustes feitos depois estão descritos no cabeçalho de cada um.
- **Falha silenciosa.** `data/audits/contrato_por_observacao_20261002/comparar.py` passou a falhar com mensagem quando não há partições. Sem elas, terminaria sem erro e sem comparar nada.

## O que ficou

> **Atualização (04/10/2026):** a [limpeza de 04/10/2026 (b)](../limpeza_20261004b/LEIA_ME.md) removeu também, da v10f, `reintegrado/analytical_long.parquet`, `reintegrado/partitions` e `regeneracao/integration_partitions` de `pit_completo2` e `restated_completo2`. Por isso deixam de rodar a entrega v10f (`entregar.py`), o passo de metadados da base v8 (`preparar_metadados.py`) e uma nova reintegração das rodadas v10f, listados abaixo como reproduzíveis. As saídas guardadas não mudam: o Excel v10f continua refazível, e a base v8 continua refazível a partir do `metadados_v10f.parquet` guardado. Ficam as lacunas, os manifestos, os painéis largos e `icpc09_completo2`.

- **v10f:**
  - `pit_completo2` e `restated_completo2`: `regeneracao/integration_partitions` (origem da reintegração), configurações, manifestos e o painel largo da regeneração; `reintegrado` completo; lacunas;
  - `icpc09_completo2` completo;
  - insumos anexados (contas, documentos, controles), configurações, scripts e logs.
- **v10d:**
  - `pit_completo/lacunas_final` (base da trava de lacunas da v10f) e `restated_completo/lacunas`;
  - `reintegrado/analytical_wide.parquet`, `manifest.json` e `checkpoints.json` das duas rodadas;
  - `regeneracao`: configurações, manifestos e painel largo;
  - contrato `dependency_contract_v10d.json` e `executar_limitado.py`, ainda usados pela v10f.
- **Entregas e bases:** todas as pastas de `data/exports`, inclusive o painel v10d e as bases v4 a v8, e os Excel v9, v10d e v10f na raiz. Os metadados de linhagem `didatico_v4/metadados_v10d.parquet` e `didatico_v5/metadados_v10d.parquet`, lidos pelas configurações v4 a v7 e pelas travas, ficam.

## Efeitos

**Continuam reproduzíveis:**
- a entrega v10f (`data/exports/v10f_20261002/entregar.py`) e o Excel v10f;
- a base v8 inteira (eventos e séries da B3, formação v8, metadados v10f e `prepare-estimation`);
- as travas de regressão (formações v5 a v7 e bases v4 a v7) e os testes;
- uma nova reintegração das rodadas v10f, a partir de `integration_partitions`.

**Deixam de rodar** (as saídas continuam guardadas):
- **Pela remoção das rodadas da v10d (D):**
  - a entrega v10d (`data/exports/v10d_20261001/entregar.py`);
  - os metadados das bases v4 e v5 (`didatico_v4/preparar_metadados.py` e `didatico_v5/preparar_metadados.py`). Eles falham antes de gravar, então os arquivos guardados não são sobrescritos;
  - a reintegração e as lacunas da v10d (`reintegrar_*_completo.json`, `lacunas_*_completo*.json`, `executar.sh`);
  - as comparações `v10d_20261001/comparar.py` (que já não rodava) e `v10f_20261002/comparar.py`. Esta última tem os resultados em `comparacao_*_completo2.csv`;
  - os testes de contrato e memória de 02/10: `contrato_por_observacao_20261002/comparar.py` e `medir_pico.py`, e `teste_2_processos_20261002`.
- **Pela remoção do piloto (E):**
  - `teste_integracao/equivalencia_piloto.py` e `reintegracao_limitada.py`, cujos resultados estão nos `.json` da mesma pasta;
  - a reintegração, as lacunas e a comparação do piloto (`comparacao_pit_piloto.csv` fica).
- **Pela remoção da rodada descartada (A):** os diagnósticos de memória da integração (`teste_integracao/medir.py` e `diagnosticar*.py`). As medições estão descritas no LEIA_ME da v10f.

**Retomada** (regra de [RETENCAO.md](../../../docs/operacao/RETENCAO.md)):
- as regenerações `pit_completo2` e `restated_completo2` da v10f não podem mais ser retomadas, porque as etapas e os pontos de controle saíram;
- as rodadas da v10d não podem ser retomadas nem reintegradas;
- refazer qualquer rodada exige uma pasta nova, o que a assinatura do código já exigiria.

**Verificação:** os testes e as travas de regressão rodaram depois da remoção (ver [resultado das travas](../../audits/didatico_v8_20261002/travas/resultado.json)).
