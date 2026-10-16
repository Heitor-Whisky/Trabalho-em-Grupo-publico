# Desempenho da preparação, das travas e do motor contábil (16/10/2026)

Faz parte da revisão de desempenho e qualidade pedida pelo pesquisador em 16/10/2026 (fase A do plano).

**Regra da revisão:** nenhuma mudança de desempenho muda dado algum. Cada item foi conferido por:
- as travas de regressão (formações v5 a v11.1 e bases v4 a v11.3.1);
- no motor contábil, um piloto e uma rodada completa de PIT, reapresentado e ICPC 09 das 369 companhias, comparada com a rodada oficial v11.2.

## Resultado

| Item | Antes | Depois | Conferência |
|---|---:|---:|---|
| Preparação da base v11.3.1 (A1) | 131 s | 80 s | 67 tabelas idênticas à entrega oficial |
| Travas de regressão (A8) | 10,7 min, em série | 4,8 min, com 3 processos e a base v11.3.1 a mais | Todas idênticas, salvo a exceção conhecida da formação v11-a sem correções |
| Motor contábil, medição controlada (A3, A4, A5) | 177 s e 179 s | 118 s e 121 s (−33%) | Mesmos registros; rodada completa idêntica à v11.2 |
| Reintegração por partição | 25,1 s | 24,5 s | Mesmo sha256 nas 4 partições medidas |

**Medição controlada do motor** ([medir_motor.py](medicoes/medir_motor.py)):
- **Desenho:** o código de antes (commit 1ae48a0, num worktree) e o de depois rodam em série, nas mesmas 3 companhias do piloto, nas 3 etapas de PIT e de reapresentado.
- **O que mede:** só o laço de observações; o serviço é montado fora da medição.
- **Ordem:** duas rodadas, uma em cada ordem, para descartar efeito de cache.

| Etapa | Antes (s) | Depois (s) | Variação |
|---|---:|---:|---:|
| PIT basic | 14,4 / 13,7 | 11,8 / 12,1 | −15% |
| PIT legacy | 18,6 / 19,1 | 13,7 / 13,4 | −28% |
| PIT current | 37,2 / 38,3 | 26,5 / 26,8 | −29% |
| Reapresentado basic | 20,0 / 19,5 | 14,1 / 14,6 | −27% |
| Reapresentado legacy | 28,4 / 28,2 | 16,9 / 17,4 | −39% |
| Reapresentado current | 58,5 / 60,3 | 35,1 / 36,8 | −40% |

Os valores estão em [motor_antes.json](medicoes/motor_antes.json), [motor_depois.json](medicoes/motor_depois.json), `motor_depois_2.json` e `motor_antes_2.json`.

## O que mudou

**Preparação da base e travas:**
- **A1, `estimation_preparation`:**
  - os escopos das regressoras são lidos coluna a coluna (`_scope_column`), em vez de um `apply` por linha a cada `prepare_frame`;
  - a contagem de datas anteriores por companhia (`_prior_count`) usa uma busca ordenada única, em vez de um laço por companhia.
  - Testes de equivalência: `tests/test_preparation_performance.py`. Perfil antes e depois: 314 s → 149 s com o profiler ligado.
- **A8, [rodar_travas_paralelo.py](rodar_travas_paralelo.py):**
  - o mesmo conjunto e as mesmas regras das travas das melhorias, com cada formação e cada base num processo;
  - as saídas vão para o staging (`C:/motor_execucoes/travas_<rótulo>`), o que acaba com o erro de permissão do OneDrive ao apagar as pastas;
  - a exceção conhecida é conferida como exceção: aquelas duas tabelas têm de continuar diferentes.
  - [Resultado com o código da A1](travas_fase_a1/resultado.json): 286 s.
  - [Resultado com o código final](travas_final/resultado.json), depois de todas as fases: 277 s, todas idênticas, salvo a exceção conhecida.
  - A v11.4 entrou no conjunto e se reproduz idêntica ([travas_v11_4](travas_v11_4/resultado.json)). Também é trava lenta em `tests/test_regression_locks.py`.

**Motor contábil:**
- **A3 e A4, índices no histórico** (`analytics/accounting_basis.py`):
  - `matching_rows` só testa as linhas indexadas sob as combinações (demonstração, conta) da regra, na ordem original, porque os dois ramos de `AccountingBasis.matches` exigem demonstração e conta iguais;
  - `AccountingBasis` recebe essas linhas, em vez de varrer o histórico a cada regra;
  - `rows_with_origins` (seleção de linhas pelas origens de um resultado, em `comparability_policy` e `documentary_evidence`) e `row_keys` (teste de existência em `advanced_indicators`) usam índices montados uma vez por lista;
  - os índices seguem o contrato de identidade de `matching_rows`.
  - Testes de equivalência contra as varreduras: `tests/test_engine_indexes.py`.
- **A5, `controlled_rows`:** as linhas controladas de uma companhia são montadas uma vez por lista. Cada observação recebe cópias novas, como antes recebia linhas novas.
- **A10, `refresh_result_metadata`:** só os textos de hipóteses que contêm o nome da hipótese procurada são lidos como JSON. O resultado é o mesmo (teste em `tests/test_engine_indexes.py`).
- **A2, agendamento da regeneração:**
  - com mais de 1 processo, as companhias vão das maiores para as menores pelo número de linhas de contas, o que tira as companhias longas do fim da etapa;
  - cada ponto de controle passa a registrar `task_peak_gb`, a memória residente do processo durante a tarefa;
  - opcionalmente, um orçamento (`memory_budget_gb`) usa como pesos os picos de uma rodada anterior (`memory_weights`) ou um fator por milhão de linhas (`memory_factor`); as três chaves ficam fora da assinatura da rodada.
  - Testes: `tests/test_regeneration_schedule.py`.
- **A0:** o recorte da cópia do staging (`utils/staging.regeneration_selection`) passa a levar o `regeneration_checkpoints.json` de cada etapa.

## Conferência no motor

**[Piloto](piloto/)** (as 5 companhias do piloto da v11.2, 2 processos, já pelo agendamento novo):
- PIT: os 26 arquivos são idênticos ao piloto do código anterior.
- Integração, contra a rodada oficial: idêntica no reapresentado e no PIT. No PIT, a oficial tem duas colunas inteiramente nulas que o piloto não tem (`result_available_from`, `result_known_at_observation_cutoff`). Na rodada completa, o painel longo une o esquema de todas as companhias e as que não têm valor diferido herdam essas colunas vazias. Depende da seleção, não do código.

**[Rodada completa](rodada_completa/)** (PIT, reapresentado e ICPC 09 das 369 companhias, com as configurações da v11.2 e saída no staging):
- A [conferência](rodada_completa/conferencia_rodada.json) dá **identidade total com a v11.2**:
  - as 369 partições da integração e as 369 da reintegração, em PIT e no reapresentado;
  - as 369 do ICPC 09;
  - os cinco painéis largos;
  - as lacunas;
  - o catálogo da integração (caminho de origem relativo à pasta da rodada).
- Além da igualdade de tabela, o sha256 foi conferido em parte dos arquivos, todos idênticos byte a byte:
  - no PIT, as 369 partições da integração e as 369 da reintegração, as lacunas e os painéis;
  - no reapresentado, as 369 partições da integração e os arquivos do topo da regeneração.
  A reintegração do reapresentado e o ICPC 09 foram conferidos só por igualdade de tabela.
- Os registros pequenos (logs, pontos de controle com tempo e pico por companhia, manifestos) estão em [rodada_completa/registros](rodada_completa/registros/copia.json). As saídas pesadas não foram copiadas, porque são idênticas às da rodada oficial em `data/audits/v11_2_20261005`.

## Memória e processos nesta máquina

A rodada começou com 3 processos na regeneração, como a da v11.2. Na etapa `current` do PIT, o vigia de memória (piso de 4 GB) interrompeu três tentativas:
- às 14:26, às 14:28 e às 14:33;
- duas delas enquanto eu rodava testes ao mesmo tempo.

**Por quê:**
- os picos por tarefa ficam em torno de 3,1 a 3,2 GB nas companhias grandes, e a máquina tinha cerca de 13 GB livres com os programas do usuário abertos;
- com as maiores primeiro, cada retomada põe as três mais pesadas juntas.

A rodada foi parada e retomada com 2 processos (`REGEN_WORKERS=2`; o número de processos não muda resultados nem invalida os pontos de controle) e terminou sem interrupção.

**Tempos de parede** (regeneração, 2 processos):
- PIT: 2.362 s nesta tentativa, aproveitando o que as anteriores tinham feito;
- reapresentado: 5.488 s;
- ICPC 09: 199 s.

**Reintegração** (4 processos): 670 s e 779 s, contra 473 s e 578 s na v11.2. A medição por partição mostra o mesmo tempo nos dois códigos ([reintegracao_antes.json](medicoes/reintegracao_antes.json), [reintegracao_depois.json](medicoes/reintegracao_depois.json)); a diferença veio do ambiente (leituras de conferência em paralelo, programas abertos).

**Para as próximas rodadas nesta máquina:**
- 2 processos na regeneração;
- ou um orçamento de memória com `memory_weights` apontando para os pontos de controle desta rodada, que registram o pico de cada companhia em cada etapa (até 4,7 GB no `current` do reapresentado).

## O que não foi feito, e por quê

- **A9, hash dos arquivos:** o custo é o próprio SHA-256, cerca de 1,5 GB/s. `hashlib.file_digest` ganha cerca de 6% e blocos maiores pioram ([medição](medicoes/hash_sha256.txt)). A mudança tocaria todos os comandos sem ganho real.
- **A6, a integração grava o painel longo duas vezes:** a integração do reapresentado leva cerca de 20 min. Mudar exige reescrever a montagem por companhia a partir dos arquivos de etapa; fica para depois.
- **A7, grupos de linhas maiores na consolidação:** muda os bytes do arquivo, ainda que não o conteúdo, para um ganho pequeno.
- **A11, A12 e A13** (construção da base do motor compartilhada entre observações, gravação em fluxo e cache de subárvores da trilha), com o perfil da etapa `current` reapresentada:
  - a construção do motor por observação é 13% do tempo, mas a reconstrução (`recover`) chama a mesma fábrica com outras linhas e o mesmo corte, então um cache por corte seria errado;
  - a trilha de cálculo é alterada depois de criada, então guardar subárvores por identidade é inseguro;
  - os riscos de estado compartilhado não compensam.
- **Fora desta revisão, exigem versão nova:** a deduplicação da trilha de cálculo (cerca de metade dos bytes) e a raiz da dependência de semente.

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"; $env:PYTHONHASHSEED = "0"
& $py data/audits/desempenho_20261016/rodar_travas_paralelo.py <rótulo>
& $py data/audits/desempenho_20261016/piloto/lancar_piloto.py; & $py data/audits/desempenho_20261016/piloto/comparar_piloto.py
& $py data/audits/desempenho_20261016/rodada_completa/preparar.py
$env:REGEN_WORKERS = "2"; & "C:\Program Files\Git\bin\bash.exe" data/audits/desempenho_20261016/rodada_completa/rodar.sh
& $py data/audits/desempenho_20261016/rodada_completa/conferir_rodada.py
& $py data/audits/desempenho_20261016/medicoes/medir_motor.py depois
```

A medição do código anterior usa `--codigo <worktree do commit 1ae48a0>`.
