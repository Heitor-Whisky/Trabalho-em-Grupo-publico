# Atualização do painel contábil

`python -m marketdata atualizar` leva documentos novos da CVM ao painel, sem tocar na v17. Há dois caminhos: a rodada completa, que recalcula tudo, e a incremental, que recalcula só as companhias com entrada nova e reaproveita as outras. Os dois deram a v17 célula a célula, então a escolha é só de tempo.

Rode com `MKL_THREADING_LAYER=sequential`, `MKL_CBWR=COMPATIBLE`, `PYTHONUTF8=1` e `PYTHONHASHSEED=0`. As rodadas ficam em `C:/motor_execucoes/vivo_<rotulo>`. Uma rodada pesada por vez e sem testes durante ela. Use `--destacado`, porque a rodada leva horas e assim sobrevive ao fim da sessão: o comando devolve a pasta da tarefa, com `log.txt` e `job.json`, e grava esse caminho em `job.txt`, na pasta da rodada.

## Passo a passo

```bash
# rodada real: entradas da rodada anterior mais os documentos novos da safra datada
python -m marketdata atualizar preparar <rotulo> --safra <pasta da safra> --a-partir <rotulo anterior>
python -m marketdata atualizar rodar <rotulo> --a-partir <rotulo anterior> --destacado
python -m marketdata atualizar reescrita <rotulo> --a-partir <rotulo anterior>

# rodada completa com as entradas da v17, ou até uma data
python -m marketdata atualizar preparar <rotulo> [--ate AAAA-MM-DD]
python -m marketdata atualizar rodar <rotulo> --destacado
python -m marketdata atualizar comparar <rotulo>
```

`comparar` confere a rodada contra a v17: valor, situação e origem da célula. Só dá igual quando as entradas são as da v17. `reescrita` é o gate `pit_no_rewrite`: uma célula antiga só pode mudar se o valor novo ficou disponível depois do corte anterior.

O incremental para com erro quando algo compartilhado por todas as companhias muda, como regra, configuração ou código do motor. Aí o certo é a rodada completa, sem `--a-partir`.

## Quando compensa

| Situação | Companhias que mudam | Tempo medido |
|---|---|---|
| Rodada completa | 429 | 2h38 sem interrupção, e 2h51 quando o vigia de memória fez retomar |
| Incremental em temporada de ITR | 267 | 2h14 |
| Incremental entre temporadas | 11 | 26 min |

Em temporada, o incremental economiza pouco: 15%. Entre temporadas, recalcular 11 companhias custa um sexto da rodada completa. Cerca de 11 desses 26 minutos não dependem de quantas companhias mudam: o ICPC 09 roda inteiro, cerca de 3 minutos, as lacunas levam cerca de 3 minutos, e a reintegração reescreve os arquivos consolidados, cerca de 5 minutos.

**Esses tempos têm o corte do reapresentado parado, e uma safra real o move.** `snapshot_cutoff` entra em cada linha do reapresentado, então, quando a safra avança a data, as etapas do reapresentado rodam inteiras e só as do PIT reaproveitam. Isso ainda não foi medido. Na rodada de 267 companhias, o reapresentado sozinho levou 1h14, então uma safra real pequena deve levar cerca de 1h30 a 2 horas. A primeira atualização real mede esse caso, e esta tabela será corrigida com o resultado.

**Regra de uso:** com mudança compartilhada, rodada completa. Fora isso, incremental, inclusive em temporada, porque o ganho é pequeno, mas não custa nada. A rodada completa fica como reserva e como conferência quando algo parecer errado.

## Disco

| Caminho | Piso livre para preparar | Escrita |
|---|---|---|
| Rodada completa | 52 GB | cerca de 27 GB |
| Incremental | 35 GB | de 13 a 22 GB |

As partições das companhias reaproveitadas são hard links para a rodada anterior: não ocupam espaço novo e sobrevivem quando ela é apagada. Os arquivos consolidados, cerca de 12 GB, são sempre reescritos. Numa safra que move o corte, o reapresentado é reescrito inteiro, então espere ficar acima dos 22 GB da tabela. A rodada anterior só precisa ficar enquanto for a base da próxima: as partições continuam, e cada rodada guarda seus arquivos de rodada. Antes de apagar staging, peça autorização e confira que a pasta não tem junction.

## O que foi provado

Conferências em `data/audits/atualizacao_20261031/`:

- **Rodada completa:** igual à v17 em 3.057.411 células do PIT e 3.324.531 do reapresentado, nas 429 companhias.
- **Um incremento:** do estado até 2026-07-31, igual à v17 em valor e situação, nas mesmas células. Essa prova é anterior à comparação de origem.
- **Dois incrementos:** de 2026-07-31 a 2026-08-14 e dali às entradas da v17, igual à v17 em valor, situação e origem, com `pit_no_rewrite` limpo nos dois passos. No estado intermediário, as 418 companhias sem documento retido não tiveram nenhuma diferença. Ver `conferencia_dois_incrementos.json`.
- **Safra real:** nas 429 companhias, 146 células diferem da v17, todas com causa registrada em `conferencia_safra_inteira.json`.
