# Versão 1 dos documentos reapresentados programada (A2, 13/12/2026)

A decisão do pesquisador de 08/12/2026 (entre a versão 1 e a reapresentação vale o número da versão 1) não estava programada: a medição M5 de 13/12/2026 achou 312 linhas de 185 companhias lendo documento com mais de 15 dias de atraso. O código está em [marketdata/live/versao1.py](../../../marketdata/live/versao1.py), a regra em [versionado/live/versao1.json](../../live/versao1.json) e os insumos pelo nome `rad_versao1` em [config/insumos.json](../../../config/insumos.json): os 396 pacotes do RAD (309 versões 1 e 87 intermediárias) no PC e a lista, o índice sha256 e a medição das seis contas em [rad_versao1_20261208/pc](../rad_versao1_20261208/pc/LEIA_ME.md).

## Como entra

`python -m marketdata atualizar preparar <rotulo> --versao1 --a-partir <rodada anterior> --quebras-receita [--safra-guardada <pasta>]` soma as versões às entradas da rodada anterior pelo mesmo caminho de uma safra: pasta liberada, projeção das três etapas, contas candidatas, listas de documentos e controles. Fica de fora, com causa no `preparo.json` (`por_versao`): a versão cuja leitura não reproduz as seis contas que a medição do PC leu com outro leitor, a versão sem a demonstração consolidada que a guardada tem (003190 DFP 2012 e ITR 1T13, 027626 ITR 3T24), a versão em escala trocada contra a seguinte (regra da v15), a versão sem a guardada na rodada e a que já foi lida e retirada antes. A lista PIT aplica a seleção de versões da v15.1 (`fora_da_lista_pit`); a reapresentada recebe todas. As regras curadas de controle e de metadados da versão guardada valem para a nova quando a linha e o valor bruto são iguais (`regras_copiadas`); as de controle ficam em `regras_copiadas_versao1.json`, ao lado dos controles, e as safras seguintes as mantêm.

`--safra-guardada` dá as safras cujos arquivos trazem a versão guardada de documentos entregues depois da v17 (sem elas, essas versões saem com a causa `sem_versao_guardada`). Pasta relativa é lida a partir da raiz do projeto (`MARKETDATA_ROOT`). Rodando de um worktree, defina também `MARKETDATA_CONFIG=<projeto>/config.yaml`: o `config.yaml` do worktree não tem as pastas locais.

## Prova no PC

1. Preparar a partir da rodada vigente, numa cópia do código fora do OneDrive:
   `python -m marketdata atualizar preparar versao1_prova --versao1 --a-partir rodada5 --quebras-receita --safra-guardada <cada safra da rodada5>`
2. Conferir: `python -m marketdata conferir --esperar versionado/audits/versao1_20261213/conferir_versao1.py versao1_prova rodada5 data/audits/versao1_20261213/pc`
3. Publicar `preparo.json` (sem os caminhos locais) e a saída da conferência em `versionado/audits/versao1_20261213/pc/`.

A rodada `versao1_prova` não é rodada (`atualizar rodar`) nesta prova: a regra entra na rodada inteira nova (fase F do plano).

## As linhas liberadas do round16

A reorganização de 12/12/2026 (PR 68) tirou do git as 10 partições de `research/round16/contabil_2011_2025/accounting_released` (dfp 2012 a 2016, itr 2013 a 2017), e o `git pull` as apagou da pasta do projeto. O preparo as lê (`update.released_paths`, 205 arquivos em data/ e versionado/). Este PR as traz de volta em `versionado/`, com os blobs de antes do PR 68. Para a prova, antes do merge, o código roda de um worktree do branch, mas a raiz (`MARKETDATA_ROOT`) é a pasta do projeto, que ainda não tem os arquivos novos do PR em `versionado/`. São 14: as 10 do round16, os 3 CSVs de `rad_versao1_20261208/pc` (lista, índice e medição) e `versionado/live/versao1.json`. O PC os copia do worktree como arquivos não rastreados. **No `git pull` que trouxer o merge do PR 89**, o git recusa sobrescrever esses arquivos. Antes do pull, confira que o sha256 de cada um é igual ao do arquivo no master (`git show origin/master:<caminho> | sha256sum`), e só então tire as 14 cópias não rastreadas. O pull as devolve rastreadas.
