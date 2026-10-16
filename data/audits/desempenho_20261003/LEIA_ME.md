# Desempenho do motor contábil (03/10/2026)

O pesquisador pediu para reduzir o tempo de geração de uma nova base antes de retomar a base didática v9 ([plano adiado](../../../docs/pesquisa/PLANO_BASE_V9_ADIADO.md)). Este registro descreve:
- a medição do tempo;
- as mudanças no código;
- como cada uma foi validada;
- as regras operacionais que resultaram do trabalho.

## Ponto de partida

A medição das rodadas da v10f (277 companhias) usou logs, horários de arquivos e o registro de memória.

**Tempo:** 446 min de cômputo real, distribuídos assim:

| Etapa | Tempo | Participação |
|---|---:|---:|
| `current` | 144 min | 32% |
| Laços de reintegração | 94 min | 21% |
| Integração | 61 min | 14% |
| `legacy` | 49 min | 11% |
| `basic` | 39 min | 9% |
| Consolidação | 22 min | 5% |

Além disso, 176 min se perderam com a máquina em standby no meio das rodadas.

**Causas:**
- **Trilha de cálculo inchada.** O `calculation_json` era 99,5% dos bytes. As receitas copiavam, como texto escapado, a trilha inteira dos componentes, e o contrato é aplicado duas vezes.
- **Picos de memória altos.** Na reintegração, cada companhia pesada passava de 11 GB, por isso ela rodava com 1 processo.
- **Serviço reconstruído a cada companhia e etapa**, com novo hash de cerca de 5 GB de regras a cada vez.
- **Integração serial.**

## Amostra e critério de igualdade

**Amostra** ([amostra.parquet](amostra.parquet)): 20 companhias, o piloto de 16 mais as mais pesadas (BR_CVM_014826, 020788, 015539, 002437 e 004170). Cada variante roda PIT, reapresentado e ICPC 09 em todas as etapas, com os insumos congelados da v10f:
- [preparar_amostra.py](preparar_amostra.py) gera as configurações;
- [executar_amostra.sh](executar_amostra.sh) executa a variante.

**Saídas.** As saídas das variantes da amostra foram removidas na [limpeza de 03/10/2026 (b)](../../maintenance/limpeza_20261003b/LEIA_ME.md). Ficam os resultados (comparações, tempos, referências, logs, configurações) e a rodada PIT completa.

**Determinismo.** A linha de base (código de 1e7d02f) rodou duas vezes, `base` e `base_repeticao`. Com `PYTHONHASHSEED=0`, os 249 arquivos parquet saíram idênticos célula a célula, inclusive a trilha. As únicas exceções são duas tabelas cuja ordem de linhas variava:
- o painel largo da integração (junção sem `maintain_order`);
- a taxonomia das lacunas (ordenação com empates).

O código novo fixa essas duas ordens; a comparação com o código antigo as trata como conjuntos de linhas.

**Comparação** ([comparar_amostra.py](comparar_amostra.py)):
- compara coluna a coluna, alinhando por posição de linha, porque os grupos de linhas mudam com o gravador;
- quando um arquivo difere, refaz a comparação por hash de célula e aponta coluna e chave;
- a fase 2 exclui, com `--ignorar-colunas`, só a trilha e a versão do contrato.

## Mudanças

### Fase 1: conteúdo idêntico

Validada: `novo1` e `novo1b` são idênticos à `base` nos 249 arquivos. O reapresentado de `novo1b` foi interrompido pelo vigia e retomado, o que também valida a retomada.

- **Serviço por processo** (`derived_regeneration._service`). Um serviço por processo e configuração de etapa; na etapa `conventions`, só as variáveis preservadas do legacy mudam por companhia.
- **Rótulos.** Cache de `normalized_label` e dos conjuntos normalizados (`account_labels.py`).
- **Base contábil.** Não normaliza de novo o histórico que o `KnowledgeQuarters` já entrega normalizado (`accounting_basis.py`, `rows_normalized`). Prova: um subconjunto da saída normalizada é normalizado de novo com conteúdo idêntico, e nada altera as linhas.
- **Checagem de comparabilidade.** As linhas da conta ficam guardadas por motor, lista e conteúdo da regra (`accounting_basis.matching_rows`). As listas só são atribuídas, nunca alteradas, e as regras são reconstruídas a cada chamada, por isso a chave é o conteúdo.
- **Contrato em fluxo** (`analytical_contract.apply_contract_to_parquet`):
  - segmentos em memória até 512 MB e, acima disso, comprimidos;
  - esquema unificado como no `pl.concat` diagonal;
  - gravação agrupada em até 2.048 linhas;
  - pico por companhia pesada de 3,6 GB, contra 11,9 GB.
- **Integração paralela** (`analytical_export`): companhias em processos, montadas na ordem; agendamento por memória (`bounded_pool.run_bounded`).
- **Reintegração.** Orçamento de memória, as mais pesadas primeiro, e registro do tempo e do pico de cada tarefa.
- **Regeneração.** Quadro em blocos e gravação em fatias, com tempo e pico por companhia no ponto de controle.
- **Gravações.** Usam `replace_file`, que tenta de novo quando o Windows bloqueia o arquivo, até cerca de 50 s (ver OneDrive, abaixo).

### Fase 2: trilha por referência, valores idênticos

Validada: `novo2` e `novo2b` são idênticos a `novo1b` em todas as colunas, menos a trilha e a versão do contrato, inclusive as lacunas. [verificar_referencias.py](verificar_referencias.py) resolve todas as referências.

- **Chave de contrato** `lineage_mode: "reference"`, em cópias versionadas (`+lineage-ref`) em [contratos/](contratos/). Os contratos originais não mudam e continuam gerando exatamente o mesmo texto.
- **Componentes:** guardam o sha256 da trilha do componente, que fica na própria linha, na mesma saída. A exceção é quando uma receita posterior do mesmo contrato reescreve o componente; aí o texto visto no uso é embutido.
- **Receita substituída na reintegração:** sha256 do texto, que está nas partições da integração. Se os trimestres aceitos alteraram a linha antes da receita, o texto é embutido.
- **Receita substituída na integração:** sempre embutida (`superseded_lineage: "embedded"`), porque a entrada dessa passada é sobrescrita e os estágios não são guardados.
- **Receitas não recalculadas** (`only_if_dependency_changed`): mantêm a trilha da integração, e as referências se resolvem nas partições da integração. Cada trilha registra o contrato que a gerou.
- **Tamanho da trilha na amostra** (soma dos `calculation_json`):

| Arquivos | Antes | Depois | Redução |
|---|---:|---:|---:|
| Partições reintegradas, PIT | 35,0 GB | 4,4 GB | 8× |
| Partições reintegradas, reapresentado | 49,9 GB | 6,1 GB | 8,2× |
| Partições da integração | — | — | cerca de 2× |

**Guarda:** com a trilha por referência, as partições da integração passam a ser saída final, junto com o reintegrado, porque as referências da reintegração se resolvem nelas. Ao trazer uma rodada de `C:\motor_execucoes` para o projeto, copie `regeneracao/integration_partitions`, `reintegrado/` e `lacunas/`, mantendo essa estrutura de pastas. `verificar_referencias.py` resolve pela estrutura, não pelo caminho absoluto que o manifesto da reintegração registrou, e esse caminho fica só como histórico depois da cópia. Os estágios `basic`, `legacy` e `current` não precisam vir.

## Tempos na amostra

Segundos de relógio, das marcas das etapas e dos horários dos arquivos ([tempos.py](tempos.py)).

| Etapa | base | novo2 | novo2b (fora do OneDrive) |
|---|---:|---:|---:|
| PIT: estágios da regeneração | 402 | 155 | 136 |
| PIT: integração | 158 | 51 | 52 |
| PIT: reintegração | 278 | 35 | 43 |
| PIT: total | 846 | 244 | 236 |
| Reapresentado: estágios | 548 | 204 | 222 |
| Reapresentado: integração | 200 | 50 | 71 |
| Reapresentado: reintegração | 379 | 39 | 49 |
| Reapresentado: total | 1.137 | 299 | 347 |
| ICPC 09 | 52 | 12 | 12 |
| **Total** | **2.036** | **555** | **595** |

Configuração das variantes:
- **`base`:** 3 processos na regeneração e 1 na reintegração.
- **`novo2` e `novo2b`:** 4 processos na regeneração, na integração e na reintegração.

## O que se aprendeu na execução

- **Regeneração com 6 processos não cabe.** O vigia interrompeu `novo1b` no `current` reapresentado, com 3,6 GB livres. O limite é 4.
- **O executor limitava a reintegração a 1 processo.** O `executar_amostra.sh` copiou o `--workers 1` fixo do `executar.sh` da v10f, onde era uma decisão deliberada: cada companhia pesada passava de 11 GB. Agora é argumento. Por isso a reintegração de `novo1` pareceu mais lenta: rodou em série, já com o custo extra da gravação em fluxo.
- **OneDrive.** Com a sincronização pausada, ele ainda bloqueava os arquivos recém-gravados (`os.replace` → WinError 5) e relia dezenas de GB por rodada:
  - teste de estresse com 3.000 trocas por pasta (código em [teste_estresse_onedrive/](teste_estresse_onedrive/), copiado do rascunho da sessão em 04/10/2026): na pasta do projeto, 2 e 4 falhas no ponto de controle e 56 e 99 nos arquivos de 2 MB gravados ao lado; em `%TEMP%`, nenhuma falha;
  - o Defender verifica as duas pastas, por isso não explica a diferença;
  - a proteção de pastas do Defender está desligada, e a pasta do projeto está fora do indexador;
  - decisão do pesquisador: as rodadas pesadas gravam em `C:\motor_execucoes\<rodada>` (registro em [locais.json](locais.json) e [pastas.py](pastas.py)); só as saídas finais e os registros vêm para o projeto.
- **Não editar um script `sh` em execução.** O shell continua lendo o arquivo do ponto em que estava. Na linha de base, isso quebrou só a linha final de marcação, e o fato está registrado no log.

## Ferramentas

- **[executar_amostra.sh](executar_amostra.sh):** `<variante> <base|atual> [processos_regeneração] [processos_reintegração] [rodadas...]`. Serve para qualquer rodada, não só para a amostra: a validação completa usou `pit_completa atual 4 4 pit`. Use-o no lugar do `executar.sh` da v10f, que fixa 1 processo na reintegração e não exporta `PYTHONHASHSEED`.
- **[progresso.py](progresso.py):** situação da rodada.
  - O arquivo [PROGRESSO.md](PROGRESSO.md) é reescrito a cada 10 s e pode ficar aberto no editor (opção `--arquivo`).
  - `--eventos` emite eventos para o monitor.
  - `--seguir` atualiza uma linha no terminal.
- **Comparação, verificação e medição:** [comparar_amostra.py](comparar_amostra.py), [verificar_referencias.py](verificar_referencias.py), [tempos.py](tempos.py) e [perfil.py](perfil.py) (cProfile de uma etapa).
- **Lançador** [executar_limitado.py](../v10d_20261001/executar_limitado.py):
  - mantém o Windows acordado e fixa `PYTHONHASHSEED=0`;
  - marca as suspensões no registro de memória e registra a duração de cada etapa.

## Rodada PIT completa de validação

**Rodada:** 277 companhias, com os insumos congelados da v10f e o código das fases 1 e 2.
- **Configurações:** [configs/](configs/), arquivos `*_pit_completa.json`.
- **Processos:** 4 na regeneração, na integração e na reintegração.
- **Saídas:** gravadas fora do OneDrive, em `C:\motor_execucoes\desempenho_20261003\pit_completa` (9 GB). Foram apagadas na [limpeza de 04/10/2026](../../maintenance/limpeza_20261004/LEIA_ME.md), depois que a rodada v10g das 335 reproduziu as 277 idênticas a elas. Os registros pequenos estão em [pit_completa_registros/](pit_completa_registros/): manifestos, pontos de controle e lacunas.

**Igualdade com a `pit_completo2` da v10f** ([comparação](comparacao_v10f_pit_completa.json)):
- **Arquivos comparados:** os 563 presentes nos dois lados são idênticos em todas as colunas, menos a trilha e a versão do contrato. Entram as 277 partições da integração, as 277 reintegradas, os painéis longo e largo, as mudanças das receitas e as lacunas.
- **Só na v10f:** `lacunas_final`, a rodada de lacunas feita contra a v10d.
- **Só na nova:** os estágios e o painel longo da integração. Na v10f, a limpeza de 03/10/2026 os removeu.
- **Desde 04/10/2026** os dois lados desta comparação saíram: a `pit_completa` na limpeza de 04/10/2026, e o painel longo e as partições da `pit_completo2` na [de 04/10/2026 (b)](../../maintenance/limpeza_20261004b/LEIA_ME.md). O resultado fica só neste registro, como o de `comparacao_v10f_v10g_restated.json`. `comparar_amostra.py` contra a v10f continua valendo só para `icpc09_completo2`.

**Referências** ([verificação](referencias_pit_completa.json)): todas resolvem.
- 715.712 de componentes;
- 369.974 de receitas substituídas na reintegração, mais 27.332 embutidas porque os trimestres aceitos tinham alterado a linha antes da receita;
- na integração, as receitas substituídas ficam embutidas por regra.

**Tamanho da trilha** (soma dos `calculation_json`, descomprimido):

| Arquivos | v10f | Nova | Redução |
|---|---:|---:|---:|
| Partições reintegradas | cerca de 323 GB | 42 GB | 7,7× |
| Partições da integração | cerca de 162 GB | 79 GB | 2× |

O disco usado pela rodada caiu de 19–21 GB para 9 GB.

**Tempos** ([tempos_pit_completa.json](tempos_pit_completa.json)): 43 min de relógio, sem suspensões. A v10f levou 136 min de cômputo e 159 min de relógio, por isso o ganho é de 3,2 vezes sobre o cômputo e de 3,7 vezes sobre o relógio.

| Etapa | v10f, cômputo (s) | Nova (s) | Ganho |
|---|---:|---:|---:|
| basic | 684 | 270 | 2,5× |
| legacy | 816 | 419 | 1,9× |
| current | 1.458 | 876 | 1,7× |
| Integração | 1.572 | 526 | 3,0× |
| Reintegração (laço + consolidação) | 3.444 | 437 | 7,9× |
| Lacunas | 90 | 35 | 2,6× |
| **Total** | **8.160** | **2.563** | **3,2×** |

**Estimativa para a base completa** (PIT + reapresentado + ICPC 09), pelas proporções da amostra: cerca de 1 h 40, contra cerca de 7,4 h de cômputo e 10 h de relógio na v10f.

**Outras verificações:**
- 832 testes passam;
- as travas da base didática continuam idênticas (formações v5 a v7 e preparações v4 a v7, [resultado](../didatico_v8_20261002/travas/resultado.json)).

## Fora do escopo

Não fazem parte deste trabalho:
- aplicar o contrato uma vez só;
- reaproveitar resultados entre rodadas, por observação ou por companhia;
- cortar a etapa `legacy`;
- mudar o Excel;
- a memória por companhia do reapresentado (B8). Depois do cache de rótulos, o ganho estimado ficou em cerca de 4% do reapresentado, pouco para o risco.
