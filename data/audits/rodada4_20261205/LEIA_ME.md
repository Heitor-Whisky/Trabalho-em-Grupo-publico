# Rodada 4: painel inteiro e base viva sobre ele

Esta pasta prepara, para o computador do pesquisador, a cadeia completa de uma rodada nova e inteira do painel vivo (rótulo `rodada4`) e da base viva sobre ela (release `rodada4_base`). Os scripts ainda não rodaram com dados reais. Neste container foram conferidos só a sintaxe, o `ruff check --select E9,F` e os testes sintéticos das funções puras (`tests/test_rodada4.py`).

## O que muda, em português simples

A rodada4 é a primeira com quatro mudanças do master (`1695c84`):

1. **A coluna `ticker` sai do painel.** O símbolo de negociação muda com o tempo e já tem leitura própria (`tickers_at`). O release agora lista a retirada em `manifest.json` (`dropped_columns`). Na base, a formação copiava `ticker` para `v10d_ticker`. Sem `ticker` no painel, `v10d_ticker` some da formação, de `base_principal`, de `observacoes_auditadas`, do dicionário e da exportação do Gretl.
2. **Cinco exceções novas na trava das quebras da receita** (`data/live/quebras_excecoes.json`, versão `quebras_excecoes_20261205`, prova em `data/audits/receita_ttm_011207_022012_20261205/prova.md`). A trava deixava o TTM de receita vazio, ou na rota do acumulado, quando os quatro trimestres atravessavam uma quebra de apresentação. Nas cinco células a prova mostrou o valor certo. Por isso o TTM dessas células passa a ser o provado, nas duas visões, salvo a 011207 2011-09, que vale só na reapresentada (`visoes`):

   | companhia | referência | visão | valor (R$) |
   |---|---|---|---|
   | 011207 | 2013-09 | consolidada | 9.178.000 (PIT e reapresentada mudam) |
   | 011207 | 2011-09 | individual | 101.655.000 (só a reapresentada; o PIT continua vazio) |
   | 022012 | 2019-06 | consolidada | 314.676.000 (só o PIT muda; a reapresentada já tinha esse valor) |
   | 022012 | 2018-09 | individual | 306.832.000 no PIT (muda); a reapresentada fica em 306.834.000, da reapresentação da própria companhia (não passa pela trava; decisão de 06/12/2026) |
   | 022012 | 2013-09 | individual | 809.724.000 (só o PIT muda; a reapresentada já tinha esse valor) |

   As variáveis que derivam do TTM de receita mudam junto: o crescimento de um ano (na data e um ano depois), as margens e o giro do ativo. Cada uma tem de ser coberta pelo arquivo de regra `data/live/regras_release/quebras_excecoes_20261205.json`.
3. **O preparo ordena as linhas novas**, e a publicação exige um único `ttm_policy_sha256` por visão. A ordem das linhas muda a ordem em que o motor lista as contas no `calculation_json`. Por isso o texto do cálculo pode mudar uma vez, só de ordem, sem mudar valor.
4. **A fila de curadoria tem registro.** As decisões de `data/live/curadoria_decisoes.json` (11) tiram da fila os achados decididos, e a fila carrega o resto da anterior. Os quatro `escala_suspeita` da Revee (BR_CVM_027650) saem por decisão, e o recibo tem de trazer `decisoes_sem_achado` vazio.

**Regra da comparação.** Contra o painel da `rodada3` (o mesmo da `capunica_base`, o latest de hoje), só pode mudar:
- a coluna `ticker`, que sai;
- as células das cinco exceções e as que derivam delas;
- o texto do `calculation_json`, só de ordem.

Qualquer outra diferença de valor é **inesperada** e para a cadeia. Ruído abaixo de 1e-9 relativo (o que `rules.differs` não conta) é registrado e aceito, como em todo release.

A rodada é **inteira**: o `rodar` vai sem `--a-partir`. A rodada3 também foi inteira, e a trava nova muda o contrato de toda companhia.

## Antes de começar

- **Uma rodada pesada por vez.** Não rode testes durante a rodada, a publicação, as formações ou a preparação da base: o vigia de memória mata processos. O preflight para se houver tarefa destacada ativa.
- Rode do commit que traz esta pasta (o branch desta cadeia, ou o master depois do merge), com a árvore limpa em `marketdata/`, nos insumos de `data/live` e nesta pasta: o preflight confere com `git status`.
- Não faça commit nem troque de branch entre os passos 1 e 16 sem necessidade: cada passo confere que o fecho do motor (`marketdata/` e os insumos de `data/live`) é o do commit que o preflight aprovou, e que não há mudança local não commitada nele nem nos scripts desta pasta.
- Nenhum script apaga staging. Se uma pasta já existe, o script para. Apagar staging pede autorização do pesquisador.
- O registro no catálogo (passos 5 e 16) só roda com **confirmação escrita do pesquisador no tópico**.
- Os scripts só leem as pastas protegidas: `data/live/bloco8_3`, `data/live/bases/viva_20261125_auditoria`, `data/live/rodada3`, `data/live/bases/viva_20261125_rodada3`, `data/live/bases/viva_20261125_capunica`, `C:/motor_execucoes/vivo_rodada3*`, `rodada3_formacao`, `rodada3_base`, `auditoria_20261128_*`, `ebitda_divulgado_20261129` e `data/audits/ebitda_divulgado_calibracao_20261129`. Leem também, sem escrever, `data/live/capunica_base`, `data/live/rodada3_base`, `vivo_base_v17`, `data/research/base_viva_rodada3_20261201`, as duas pastas de capitalização e a safra. O preflight tira um retrato de todas, sem seguir junction, e cada passo confere que nada mudou (`comum.require_snapshot`). `C:/motor_execucoes/vivo_capunica` e `vivo_capunica_base` foram apagadas em 05/12/2026; continuam no retrato, registradas ausentes, e nenhum passo as lê (se voltarem a existir, a cadeia para).
- A formação da capunica que a base compara é a refeita pelo passo 7a, em `C:/motor_execucoes/vivo_capunica_refeita/formacao`. Só o 7a grava nela. Ela fica fora do retrato, porque o 7a a cria depois do preflight; cada passo que a lê confere o sha256 de cada arquivo contra `base_viva/capunica_refeita/prova.json` (`base_comum.approved_refeita`).
- Os scripts gravam só em: `C:/motor_execucoes/vivo_rodada4` (rodada e publicação), `C:/motor_execucoes/vivo_rodada4_base` (formação, camadas, base e publicação da base), `data/live/bases/viva_20261125_rodada4`, e, no registro, `data/live/rodada4`, `data/live/rodada4_base` e o catálogo. Os resultados das conferências ficam nesta pasta.

Ambiente, em todo PowerShell novo, da raiz do projeto:

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$env:MKL_CBWR = "COMPATIBLE"
$env:PYTHONUTF8 = "1"
$env:PYTHONHASHSEED = "0"
$env:POLARS_MAX_THREADS = "2"
$py = "C:/Users/hcarr/anaconda3/envs/P314/python.exe"
$d = "data/audits/rodada4_20261205"
```

**Blocos com mais de um comando.** O PowerShell não para num programa que sai com erro: `& $py ...` com código diferente de zero segue para a linha seguinte. Por isso todo bloco desta página com mais de um comando vem dentro de `& { ... }`, com `$ErrorActionPreference = "Stop"` (para um `Copy-Item` ou `New-Item` que falha) e `if ($LASTEXITCODE) { throw ... }` depois de cada `& $py`. Cole o bloco inteiro: o PowerShell só o executa quando lê a chave final, e o primeiro erro interrompe o resto.

## Qual safra

A rodada4 muda regras, não documentos. Por isso usa a mesma safra da rodada3 (`data/raw/safras/20261124`, constante `SAFRA` em [comum.py](comum.py)) e o mesmo ponto de partida (`a_partir` do `preparo.json` da rodada3). Assim, a única diferença contra a rodada3 é a das regras, e a conferência célula a célula fica possível.

O preflight lê `C:/motor_execucoes/vivo_rodada3/preparo.json` e para se:
- a safra da rodada3 não for a de `SAFRA`;
- houver em `data/raw/safras` uma safra com `manifest.json` mais nova que ela.

Com safra mais nova, as regras para decidir são as mesmas para todas as companhias:
- **(a) Rodada4 na safra da rodada3 (recomendada).** A safra nova entra numa rodada seguinte, com a conferência própria de documento novo. A rodada4 isola a mudança de regra.
- **(b) Rodada4 na safra nova.** Os documentos novos entram junto, e a conferência célula a célula deixa de valer: toda companhia com entrada nova muda por documento. `conferir_painel.py` reprova por desenho, e a cadeia teria de ganhar a classe "entrada nova" com prova, como a Smart Fit na rodada3.

A escolha (b) muda `SAFRA` em `comum.py` e pede outra versão desta cadeia. Não troque a constante sem a decisão escrita.

## A cadeia

### Parte 1: o painel

**1. Preflight** (só leitura, segundos):

```powershell
& $py $d/preflight.py
```

Grava `preflight.json` e `preflight/protegidos.json`. Confere:
- **git:** o commit descende de `1695c84`, sem mudança local em `marketdata/` nem nos insumos, e o código tem as quatro mudanças;
- **disco:** C: com 60 GB livres (o preparo inteiro exige 52; a margem cobre a publicação e a base);
- **tarefas:** nenhuma destacada ativa;
- **safra:** como na seção acima;
- **insumos:** as 5 exceções iguais às da prova, `versoes_fora.json` com as versões que a rodada3 tirou, 11 decisões de curadoria válidas e o arquivo de regra válido;
- **catálogo:** o latest é `capunica_base`, com o painel da rodada3 (mesmo sha256), e `rodada4` e `rodada4_base` estão livres.

Anote o `a_partir` impresso (o da rodada3; o esperado é `base_v17`). Se reprovar, leia `preflight.json` (as checagens com `ok` falso) e pare.

**Rodar o preflight de novo depois do passo 2.** Sem opção, ele reprova quando `C:/motor_execucoes/vivo_rodada4` já existe. Use `& $py $d/preflight.py --retomar`: aceita o staging da rodada quando o `preparo.json` dele é o da cadeia (o mesmo critério do passo 4a), o staging da base e o registro da rodada4 já feito. Nunca aceita a base copiada nem o `rodada4_base`, e exige o retrato das pastas protegidas igual ao anterior. Um preflight reprovado **não apaga** a aprovação anterior: se `preflight.json` aprovado existe, o reprovado vai para `preflight_reprovado.json`.

Os passos seguintes conferem o commit pelo fecho do motor (`marketdata/` e os insumos de `data/live`, `comum.ENGINE_PATHS`), não pelo `HEAD` inteiro: um commit que só muda documentação ou um script de conferência não invalida o preflight. Mudança local não commitada no motor ou em qualquer script desta pasta para todo passo. Mudar `comum.py` ou `preflight.py` (por exemplo, `EXPECTED`) muda a identidade do preflight: rode `preflight.py --retomar`, sem apagar a rodada.

**2. Preparo** (cerca de 10 a 15 minutos):

```powershell
& $py -m marketdata atualizar preparar rodada4 --safra data/raw/safras/20261124 --a-partir <a_partir do passo 1> --versoes-fora --quebras-receita
```

Grava `C:/motor_execucoes/vivo_rodada4` (entradas, contratos e `preparo.json`). `conferir_painel.py` confere depois que o preparo tem a mesma safra, o mesmo ponto de partida, os mesmos documentos novos, reversionados e sumidos, o mesmo corte e as mesmas versões fora da rodada3. As exceções têm de ser as da rodada3 mais 5.

**3. Rodada inteira** (2h40 a 3h, cerca de 27 GB):

```powershell
& $py -m marketdata atualizar rodar rodada4 --destacado
```

Sem `--a-partir`: a rodada é inteira. O comando devolve a pasta da tarefa (`log.txt`, `job.json`) e grava o caminho em `C:/motor_execucoes/vivo_rodada4/job.txt`. Acompanhe pelo `log.txt`. Nada mais roda até ela acabar.

- **A tarefa parou** (memória, reinício): relance o mesmo `rodar`. A regeneração e a reintegração continuam dos checkpoints.
- **A etapa de lacunas parou com "A saída já existe":** renomeie a pasta de saída dela, sem apagar, e relance (docs/operacao/ATUALIZACAO.md).

**4. Publicação montada, sem registro** (10 a 20 minutos):

```powershell
& $py -m marketdata atualizar publicar rodada4 --anterior capunica_base --regra data/live/regras_release/quebras_excecoes_20261205.json --so-montar
```

Monta o release em `C:/motor_execucoes/vivo_rodada4/publicacao/release` e roda dentro dele as conferências da leitura e do catálogo (`publicacao/release/conferencias`). O release só passa se:
- toda mudança fora das companhias com entrada nova for coberta pela regra;
- não houver reescrita do PIT fora dela;
- houver um único `ttm_policy_sha256` por visão;
- a fila carregar a anterior com o registro de decisões.

**Nada é registrado:** `data/live` e o catálogo não mudam.

Se parar com "mudança sem regra", a mudança não é a esperada. Não acrescente regra: siga para o passo 4a só para ver quais células são, e leve ao pesquisador.

**4a. Conferência do painel montado** (minutos):

```powershell
& $py $d/conferir_painel.py
```

Grava `conferencia_painel.json` e `painel/celulas_painel.csv`. Confere contra a `capunica_base` (painel da rodada3):
- **preparo:** igual ao da rodada3, com +5 exceções;
- **recibo:** anterior `capunica_base`, só a regra `quebras_excecoes_20261205` (com o sha256 do arquivo), 0 reescritas do PIT, nenhuma companhia pelo corte, o registro de curadoria com o sha256 de agora;
- **manifest:** `dropped_columns` com `ticker`;
- **esquema:** as colunas do anterior menos `ticker`, na mesma ordem, sem coluna nova; dicionário, documentos e assinaturas iguais (menos `ticker`);
- **células**, uma a uma. A unidade do painel é medida numa célula que não muda (022012 2019-06, reapresentada: 314.676.000 em R$, ou 314.676 em R$ mil). Cada célula diferente ganha uma classe:
  - `excecao`: coluna direta da regra numa das 5 chaves, com o valor provado;
  - `acompanha`: `round7__revenue_ttm` igual ao novo `revenue_ttm`;
  - `derivada`: a fonte mudou na data ou nos meses da regra;
  - `companheira`: `__gap`, `__gap_cause` e afins;
  - `resumo`;
  - `ruido`;
  - `inesperada`, que reprova;
- **as 9 células da tabela acima:** com o valor provado; as 7 que têm de mudar mudaram;
- **`ttm_policy_sha256`:** um por visão;
- **fila:** os 4 `escala_suspeita` da Revee saíram por decisão, `decisoes_sem_achado` vazio, nenhum outro `escala_suspeita` entrou ou saiu e nenhum achado novo de documento.
  - `decisoes_sem_achado` sai vazio por construção: `curation.carry` só confere as decisões lidas na fila do release anterior (campo `release` igual a `capunica_base`), e as 11 foram lidas na do `bloco7`. A prova de que as da Revee pegaram é outra: nenhuma das 4 chaves está na fila nova. `conferencia_painel.json` registra também quantas das 11 chaves a fila anterior tinha (`decisoes_na_fila_anterior`), só informativo.
  - O `escala_suspeita` relê o painel inteiro. Se uma das 5 células mudadas fizer o detector achar ou perder uma linha, a fila reprova (`escala_suspeita_a_mais` ou `_a_menos`): confira a linha antes de concluir.

**4b. Conferência do cálculo** (leitura pesada, 30 a 90 minutos; sozinha):

```powershell
& $py $d/conferir_calculo.py
```

Lê a trilha completa da rodada3 e a da rodada4 (`pit` e `restated`, `analytical_long.parquet`), em lotes de 4 companhias. Grava `conferencia_calculo.json` e `painel/calculo_<visão>.csv`. Uma célula passa quando:
- o valor mudou e está coberto pela regra: a variável direta só numa chave de exceção; a derivada, pela fonte;
- ou só o texto do `calculation_json` mudou, e a mudança é uma destas:
  - `so_ordem`: as mesmas listas noutra ordem;
  - `so_identidade`: só campos de hash ou de versão, porque a versão da trava entra no hash da convenção do TTM de toda linha;
  - `conteudo`: outro conteúdo, aceito só numa chave de exceção ou numa célula coberta.

Uma chave só num lado, ou qualquer outra mudança, reprova.

**5. Registro do painel: só com a confirmação escrita do pesquisador no tópico.**

Leve ao pesquisador `conferencia_painel.json`, `conferencia_calculo.json`, o recibo (`publicacao/release/release.json`) e as conferências da leitura e do catálogo. Com a aprovação escrita:

```powershell
& {
  $ErrorActionPreference = "Stop"
  Copy-Item data/live/catalogo_live.json C:/motor_execucoes/vivo_rodada4/catalogo_live_antes_rodada4.json -ErrorAction Stop
  & $py -m marketdata atualizar publicar rodada4 --anterior capunica_base --regra data/live/regras_release/quebras_excecoes_20261205.json; if ($LASTEXITCODE) { throw "registro do painel: código $LASTEXITCODE" }
}
```

O comando remonta a publicação (apaga e refaz `publicacao`, como no `--so-montar`), confere de novo, copia para `data/live/rodada4` e registra a `rodada4` como `latest`. Depois do registro, nenhum script da Parte 1 roda de novo.

Entre este registro e o da base (passo 16), o `latest` é o painel da rodada4 com o mercado da capunica_base e **sem base viva** (a publicação de um painel não carrega a base do anterior). Foi assim também entre a rodada3 e a rodada3_base. Se o pesquisador não quiser esse intervalo, a base pode esperar, mas o registro do painel não pode ser desfeito sem autorização.

### Parte 2: conferências do release registrado

**6. Leitura, catálogo e painel registrado** (minutos), com saída fora do repositório:

```powershell
& {
  $ErrorActionPreference = "Stop"
  New-Item -ItemType Directory -Force C:/motor_execucoes/vivo_rodada4/conferencias_extra | Out-Null
  & $py data/audits/instrumento_20261031/conferir_leitura.py --release rodada4 --saida C:/motor_execucoes/vivo_rodada4/conferencias_extra/conferencia_leitura.json; if ($LASTEXITCODE) { throw "conferir_leitura: código $LASTEXITCODE" }
  & $py data/audits/instrumento_20261031/conferir_catalogo.py --release rodada4 --saida C:/motor_execucoes/vivo_rodada4/conferencias_extra/conferencia_catalogo.json; if ($LASTEXITCODE) { throw "conferir_catalogo: código $LASTEXITCODE" }
  & $py $d/conferir_painel.py --release data/live/rodada4 --saida conferencia_painel_registrado.json; if ($LASTEXITCODE) { throw "conferir_painel (registrado): código $LASTEXITCODE" }
}
```

As duas primeiras são as mesmas que a publicação já rodou, agora sobre o release registrado; os scripts do instrumento não criam a pasta da saída, por isso o `New-Item`. A terceira refaz a conferência do passo 4a sobre `data/live/rodada4`, exige que a do passo 4a tenha aprovado e grava as células em `painel/celulas_painel_registrado.csv` (o nome vem de `--saida`), sem tocar `painel/celulas_painel.csv`, cujo sha256 está em `conferencia_painel.json`. O registro remonta o release: se a publicação não for determinística, um sha256 pode diferir do staging, e esta conferência é a que vale para a base (`preflight_base.py` e as células que a base lê passam a ser as dela).

### Parte 3: a base viva sobre o painel da rodada4

A base parte da `capunica_base` e troca só o que decorre do painel. Continuam:
- a capitalização única;
- as marcas: as três da frente 5c, `capitalizacao_viva_corrigida` na regra b (decisão de 05/12/2026) e `curadoria_pendente`;
- a decisão de 01/12/2026 sobre as correções da v17: a correção vale só sobre o valor que ela corrigiu. Uma correção cuja célula mudou sai, com classe aceita. O esperado é nenhuma: as 5 exceções não têm correção da v17.

```powershell
& {
  $ErrorActionPreference = "Stop"
  $f = { param($n) if ($LASTEXITCODE) { throw "passo $n saiu com código $($LASTEXITCODE); pare aqui" } }
  & $py $d/refazer_formacao_capunica.py;                                          & $f "7a" # refaz e prova a formação da capunica (cerca de 2 min)
  & $py $d/preflight_base.py;                                                     & $f 7    # só leitura
  & $py $d/configurar_formacao.py;                                                & $f 8
  & $py -m marketdata formation C:/motor_execucoes/vivo_rodada4_base/formacao/A/formacao.json; & $f "9A"   # cerca de 30 s cada
  & $py -m marketdata formation C:/motor_execucoes/vivo_rodada4_base/formacao/B/formacao.json; & $f "9B"
  & $py $d/comparar_formacao.py;                                                  & $f 10
  & $py $d/camadas.py;                                                            & $f 11   # alguns minutos
  & $py $d/configurar_base.py;                                                    & $f 12
  & $py -m marketdata prepare-estimation C:/motor_execucoes/vivo_rodada4_base/base/base.json; & $f 13
  & $py $d/trava.py;                                                              & $f 14
  & $py $d/copiar_base.py;                                                        & $f 15
  New-Item -ItemType Directory -Force C:/motor_execucoes/vivo_rodada4_base/conferencias | Out-Null
  & $py data/audits/instrumento_20261031/conferir_kit.py --base data/live/bases/viva_20261125_rodada4 --release rodada4 --so-colunas --saida C:/motor_execucoes/vivo_rodada4_base/conferencias/conferencia_kit.json; & $f "conferir_kit"
  & $py -m marketdata atualizar base rodada4_base --base data/live/bases/viva_20261125_rodada4 --anterior rodada4 --so-montar; & $f "base --so-montar"
}
```

O primeiro comando que sai com erro interrompe o bloco: a conferência do kit tem de aprovar antes do `--so-montar`. Para rodar `preflight_base.py` de novo depois do passo 8 (o staging da base já existe), use `& $py $d/preflight_base.py --retomar`; um preflight da base reprovado vai para `base_viva/preflight_reprovado.json` quando já há um aprovado.

O que cada passo faz e grava (as saídas desta pasta ficam em `base_viva/`):

**7a. [refazer_formacao_capunica.py](refazer_formacao_capunica.py)**: refaz as formações A e B da capunica em `C:/motor_execucoes/vivo_capunica_refeita/formacao`, porque o staging original foi apagado. Parte da configuração da `rodada3_formacao` e troca só a capitalização (pela única) e a saída, como a capunica fez. Depois prova, sem tolerância e com o que a capunica gravou em `data/audits/base_capunica_20261204`, que a formação refeita é a dela:
- a configuração de origem, as duas capitalizações e cada insumo têm o sha256 gravado, e o número de insumos é o mesmo (19);
- `painel_formacao.parquet` tem o sha256 de `formacao/comparacao.json` da capunica (`painel_A`, `painel_B`). O da B é também o que a base da capunica leu;
- a comparação da capunica com a `rodada3_formacao` é refeita: as mesmas 230 células de `market_value` por execução, com o mesmo antes e o mesmo depois de `formacao/celulas_<A|B>.csv`, e nenhuma outra;
- os outros 8 arquivos são iguais byte a byte aos da `rodada3_formacao`; na B, retornos e demonstrações anteriores têm o sha256 que a base da capunica leu;
- no manifest mudam, contra o da `rodada3_formacao`, só a capitalização, a saída, `market_signals.filled.market_value` (17.225) e a identidade do código, que só pode diferir da da capunica em `formation_panel.py` (a saída do ticker, inócua com o painel da rodada3, que tem ticker).

Grava `base_viva/capunica_refeita/prova.json`, com o sha256 de cada arquivo da pasta refeita, e os logs das formações. Rodar de novo não apaga nada: confere a configuração que já existe e não refaz formação já publicada.

7. **[preflight_base.py](preflight_base.py)**: grava `base_viva/preflight.json`. Confere:
   - o preflight do passo 1 continua aprovado, com o mesmo commit e as pastas protegidas iguais;
   - as conferências do painel e do cálculo aprovaram, e o painel registrado é o conferido. Se o passo 6 gravou `conferencia_painel_registrado.json`, é ela que vale, e as células que a base lê passam a ser as de `painel/celulas_painel_registrado.csv` (`base_comum.PANEL_CELLS`);
   - o latest é `rodada4`, com anterior `capunica_base`;
   - a `viva_20261125_capunica` tem o sha256 da trava da capunica; a prova do 7a aprovou e a formação refeita continua a provada, com o `painel_formacao.parquet` de A e de B com o sha256 da capunica; o `marcas.csv` e o `log_marca.csv` (a cópia versionada em `base_capunica_20261204/marcas/`) têm o sha256 de `marcas/camada.json`;
   - as camadas da rodada3 (`data/research/base_viva_rodada3_20261201`) têm o sha256 do manifest delas;
   - há 10 GB livres, nenhuma tarefa ativa, e o staging, a pasta da base e o release `rodada4_base` estão livres.
8. **[configurar_formacao.py](configurar_formacao.py)**: copia as configurações A e B da formação da capunica (a refeita) e troca só `inputs.panel` (para `data/live/rodada4`) e `output`. Cada insumo mantido tem de ter o sha256 do manifest da formação da capunica.
9. **Formações A e B.**
10. **[comparar_formacao.py](comparar_formacao.py)**: compara cada formação com a da capunica, sem tolerância. Grava `base_viva/formacao/{comparacao.json, celulas_A.csv, celulas_B.csv}`. Passa só se:
    - `v10d_ticker` sai, declarada, e nenhuma outra coluna sai ou entra;
    - toda célula diferente é cópia fiel de uma célula classificada do painel;
    - nenhuma linha troca de demonstração, entra ou sai;
    - `selecao_instrumentos.csv` perde só a coluna `v10d_ticker` (a formação a grava só quando existe), com o resto igual linha a linha;
    - os outros arquivos são iguais byte a byte;
    - no manifest mudam só o painel (de um sha256 conhecido para outro), a saída e a identidade do código, que é registrada e não reprova, porque `formation_panel.py` mudou com a saída do ticker.
11. **[camadas.py](camadas.py)**: refaz as quatro camadas com `marketdata/live/base.py` sobre a trilha da rodada4. `live_capitalization` é o do Bloco 8, mais o log da auditoria, mais o log da marca da capunica, para a marca da regra b sair igual. A trilha é provada igual à linhagem publicada. Cada camada é comparada campo a campo com a que a capunica_base leu, e cada diferença ganha uma classe:
    - `so_ordem`;
    - `regra`: o valor mudou numa célula coberta;
    - `metadado_da_regra`: a rota ou os documentos numa célula coberta ou numa chave de exceção;
    - `herdada`: uma marca de TTM numa linha cuja demonstração é chave de exceção, ou uma revisão herdada;
    - `inesperada`, que reprova.

    `capitalizacao_viva_corrigida` e `curadoria_pendente` não podem mudar. O relatório das chaves curadas sem linha de formação (`base.row_flags`) tem de ser o das camadas da rodada3, com duas diferenças admitidas (`base_comum.curated_report_check`):
    - as contagens de células de TTM (`ttm_perimetro_misto_celulas`, `ttm_quebra_apresentacao_celulas`) ficam registradas, sem reprovar, porque a trilha muda nas chaves de exceção;
    - `capitalizacao_viva_sem_linha` pode ganhar chaves de fim de trimestre do log da marca da capunica (a capunica marcou pela camada, sem passar por `row_flags`) e não pode perder nenhuma.

    Grava as camadas em `C:/motor_execucoes/vivo_rodada4_base/camadas` e, aqui, `base_viva/camadas/{diferencas_camadas.csv, relatorio.json}`.
12. **[configurar_base.py](configurar_base.py)**: parte de `base_rodada.json` da capunica (com o sha256 da trava dela) e troca:
    - os três arquivos da formação B;
    - as três camadas;
    - os documentos e o painel de escala da rodada4;
    - as correções da v17 filtradas;
    - a saída.

    Todo outro insumo tem de ter o sha256 do manifest da capunica. A `base_rodada.json` da capunica cita a formação B e a camada de marcas no staging apagado: esses insumos são lidos da formação refeita e de `viva_20261125_capunica/marcas.csv` (`comum.capunica_source`), com o sha256 que o manifest da capunica registrou para o caminho citado. A configuração nova não pode citar nenhuma pasta `vivo_capunica*`.
13. **Preparação da base.**
14. **[trava.py](trava.py)**: a trava-mestra contra a `viva_20261125_capunica`, com `v10d_ticker` **declarada** como retirada (em `base_principal` e `observacoes_auditadas`, se estava lá). No dicionário, a preparação copia toda entrada da configuração, exista a coluna ou não, e a da v17 tem `v10d_ticker`: a linha deve continuar no dicionário sem a coluna. A trava a declara retirada só se saiu, e registra a sobra em `colunas_retiradas_declaradas.dicionario_sem_coluna`. Tirar a entrada seria mudar a configuração da base, e fica para a próxima versão. Sem a declaração, ela sumiria calada da base e do Gretl, porque a preparação só exporta as colunas presentes na amostra. Qualquer outra coluna que falte reprova. As causas:
    - as classes das células da formação: limite 2,0, porque são cópias provadas;
    - as camadas de valor;
    - as correções retiradas;
    - os metadados, que não podem mudar número sem célula forte na linha;
    - o ruído, com limite de 1e-8.

    Um limite de winsorização que muda precisa de prova por recálculo: os quantis recalculados são os gravados, e a população só difere em linhas com causa. O mesmo vale para um cenário: não pode ser `main`, tem de ler uma coluna cuja origem mudou, e a mudança tem de caber nas linhas com causa. Depois da trava-mestra, a trava confere:
    - as marcas de `base_principal` e `observacoes_auditadas` iguais às da camada;
    - as marcas vivas sem mudança;
    - `observacoes_auditadas` célula a célula;
    - o Gretl, sem a coluna de `v10d_ticker` e com as mesmas linhas;
    - os manifests, que citam o que foi aprovado.

    A amostra principal esperada é a mesma, 11.771 linhas e 353 companhias. A de A tem de ser essa, ou a trava reprova. Se a de B mudar com prova, a trava passa e `trava.json` marca `amostra_principal_mudou`, para o pesquisador decidir. Grava `base_viva/trava.json` e `base_viva/trava/`.
15. **[copiar_base.py](copiar_base.py)**: copia a base aprovada para `data/live/bases/viva_20261125_rodada4`, por uma pasta `.partial` conferida pelo sha256. Vão junto `base_rodada.json`, o CSV de correções e as três camadas, para a base publicada não depender do staging.

Depois, `conferir_kit --so-colunas` e `atualizar base … --so-montar` conferem sem registrar.

**16. Registro da base: só com a confirmação escrita do pesquisador no tópico**, depois de ler `base_viva/trava.json`, a conferência do kit e as conferências do `--so-montar`:

```powershell
& {
  $ErrorActionPreference = "Stop"
  Copy-Item data/live/catalogo_live.json C:/motor_execucoes/vivo_rodada4_base/catalogo_live_antes_rodada4_base.json -ErrorAction Stop
  & $py -m marketdata atualizar base rodada4_base --base data/live/bases/viva_20261125_rodada4 --anterior rodada4; if ($LASTEXITCODE) { throw "registro da base: código $LASTEXITCODE" }
}
```

Depois do registro, nenhum script da Parte 3 roda de novo: `guard_published` para antes de apagar a evidência aprovada.

## Retomada depois da trava do 36116 (06/12/2026)

**O que aconteceu.** A rodada terminou, e o passo 4 (`publicar rodada4 --so-montar`) parou em `document_keys` com "documentos citados só pelo número na linhagem analytical_long.parquet sem exatamente uma chave na lista de documentos: ['36116']". A exceção nova da 011207 em 2013-09 (consolidada) cita os documentos 36116 e 36120. O 36116 é a DFP 2012 versão 1, entregue em 04/04/2014 e substituída pela versão 2 (36134) em 07/04/2014. Os dados abertos da CVM guardam só a versão sobrevivente, por isso a lista de documentos do PIT tem só a versão 2. A lista do reapresentado guarda todas as versões e tem a versão 1.

**A regra nova, igual para todas as companhias** (`marketdata/live/release.py`, `cited_documents`). Um número que a lista do PIT não tem é procurado na lista do reapresentado da rodada. Ele vale só se lá tiver exatamente uma chave e se a lista do PIT tiver uma versão posterior (número de versão maior) da mesma companhia, do mesmo tipo e da mesma data de referência. Ou seja, é uma versão substituída, não um documento que o PIT nunca viu. Em qualquer outro caso a publicação para, como antes. A data de entrega da versão substituída conta na data em que a célula fica conhecida (`tables.known_later`, parâmetro `extra`), e o recibo (`release.json`) a lista em `versoes_substituidas_citadas`, com a chave, a entrega e a versão que a substituiu. O esperado nesta rodada é uma só: `BR_CVM_011207|DFP|2012-12-31|1|36116`, entregue em 2014-04-04, substituída por `BR_CVM_011207|DFP|2012-12-31|2|36134`. Um release sem esse caso sai igual ao de antes.

**A rodada não é refeita.** O que a rodada calcula depende só do fecho de imports dos módulos do motor (`marketdata.live.incremental.CODE_MODULES`: `marketdata.services.derived_regeneration`, `marketdata.services.reintegrate_panel` e `marketdata.services.panel_release`). Conferido com `marketdata.utils.code_identity.import_closure(*CODE_MODULES)`: são 71 arquivos, e nenhum é de `marketdata/live`. `release.py` e `tables.py` ficam fora dele, então a assinatura das companhias e a identidade do código da rodada não mudam. A rodada em `C:/motor_execucoes/vivo_rodada4` é reaproveitada como está. A publicação apaga e refaz só a subpasta `publicacao`, como em todo `--so-montar`.

**Mudou também o passo 11.** `camadas.py` prova a trilha igual à linhagem publicada depois de trocar os números pela chave completa. Agora ele usa a mesma reserva da publicação (a lista do reapresentado de `configs/run_restated.json` da rodada); sem ela, o 36116 pararia o passo 11 do mesmo jeito.

**Como retomar no computador do pesquisador:**

```powershell
& {
  $ErrorActionPreference = "Stop"
  git fetch origin; if ($LASTEXITCODE) { throw "git fetch: código $LASTEXITCODE" }
  git checkout --detach <commit da correção>; if ($LASTEXITCODE) { throw "git checkout: código $LASTEXITCODE" }
  & $py $d/preflight.py --retomar; if ($LASTEXITCODE) { throw "preflight --retomar: código $LASTEXITCODE" }
}
```

O `<commit da correção>` é o do branch desta correção, ou o do master depois do merge. Não use `--force`: se o `checkout` recusar por mudança local, pare e leve ao pesquisador. O `preflight.py --retomar` é obrigatório. O fecho do motor da cadeia (`comum.ENGINE_PATHS`) inclui a pasta `marketdata` inteira, então os passos seguintes recusam o commit novo até um preflight aprová-lo. Pelo código, a retomada aceita o staging já rodado: com `--retomar`, `check_catalog` aceita `C:/motor_execucoes/vivo_rodada4` quando o `preparo.json` dele é o da cadeia (`conferir_painel.check_preparo`), o disco exigido cai para 10 GB, e nada foi registrado, então o latest continua `capunica_base`. `comum.py` e `preflight.py` não mudaram, logo a identidade do preflight é a mesma. Nenhum passo da cadeia exige o commit do passo 3. Cada passo compara o fecho do motor com o commit que o último preflight aprovado gravou, e não com o commit que rodou a rodada. Por isso nada precisou ser ajustado na cadeia para a retomada.

Depois, repita o passo 4 (`publicar rodada4 ... --so-montar`) e siga a cadeia a partir dele (4a, 4b e os seguintes). No passo 4a, o recibo deve trazer `versoes_substituidas_citadas` com a versão 1 da DFP 2012 da 011207. `documentos.parquet` continua sendo a cópia da lista do PIT, igual à do anterior, e a versão 1 não entra nela.

**O que fica para decidir (não muda nesta correção).** A camada de revisões conhecidas da base (`base.known_revisions`) procura as versões só em `documentos.parquet`. Por isso ela não marca que a versão 2 já era conhecida nas formações depois de 07/04/2014 nas linhas que citam a versão 1. É o mesmo tratamento das duas versões substituídas que a v17 já citava (`release.V17_SUBSTITUTED`). Se a base deve marcar esse caso é decisão do pesquisador.

## Retomada depois do staging apagado (06/12/2026)

**O que aconteceu.** O painel da rodada4 foi registrado (latest `rodada4`). O passo 7 parou com `FileNotFoundError: C:\motor_execucoes\vivo_capunica\formacao\A\resultado\painel_formacao.parquet`. Os stagings `C:/motor_execucoes/vivo_capunica` e `vivo_capunica_base` foram apagados em 05/12/2026, com autorização, depois do registro da capunica_base, e a cadeia da base supunha que existiam.

**O que a cadeia lia de lá, e o que lê agora:**

| o que | antes | agora |
|---|---|---|
| formação A/B da capunica (passos 7, 8 e 10) | `vivo_capunica/formacao` | `vivo_capunica_refeita/formacao`, refeita e provada pelo passo 7a |
| formação B e camada de marcas citadas por `base_rodada.json` da capunica (passo 12) | `vivo_capunica/formacao/B/resultado`, `vivo_capunica/marcas/marcas.csv` | a formação refeita e `data/live/bases/viva_20261125_capunica/marcas.csv` (`comum.capunica_source`), com o sha256 do manifest da capunica |
| log da marca da regra b (passos 7 e 11) | já era a cópia versionada, `data/audits/base_capunica_20261204/marcas/log_marca.csv` | a mesma; o sha256 dela (`31c3aba1…`) é o de `marcas/camada.json` |

A força da conferência não muda. A formação nova continua comparada sem tolerância com a da capunica. A referência é provada a da capunica pelos sha256 que ela gravou no repositório (passo 7a). O log da marca continua conferido pelo sha256.

**Por que refazer e não comparar direto com a `rodada3_formacao`.** Daria para comparar a formação da rodada4 com a da rodada3, esperando a união das 230 células da capitalização única e das células da rodada4. Mas os passos 10 a 14 (as células da formação B, as causas da trava, a trava-mestra contra a `viva_20261125_capunica`) foram escritos e testados contra a formação da capunica. Refazer a referência e provar o sha256 dela mantém a cadeia como está e não cria uma comparação nova.

**Como retomar no computador do pesquisador** (o ambiente da seção "Antes de começar" definido; pare antes do 16):

```powershell
& {
  $ErrorActionPreference = "Stop"
  git fetch origin; if ($LASTEXITCODE) { throw "git fetch: código $LASTEXITCODE" }
  git checkout --detach origin/claude/project-thread-ojlh3c; if ($LASTEXITCODE) { throw "git checkout: código $LASTEXITCODE" }
  & $py $d/preflight.py --retomar; if ($LASTEXITCODE) { throw "preflight --retomar: código $LASTEXITCODE" }
  $f = { param($n) if ($LASTEXITCODE) { throw "passo $n saiu com código $($LASTEXITCODE); pare aqui" } }
  & $py $d/refazer_formacao_capunica.py;                                          & $f "7a"
  & $py $d/preflight_base.py;                                                     & $f 7
  & $py $d/configurar_formacao.py;                                                & $f 8
  & $py -m marketdata formation C:/motor_execucoes/vivo_rodada4_base/formacao/A/formacao.json; & $f "9A"
  & $py -m marketdata formation C:/motor_execucoes/vivo_rodada4_base/formacao/B/formacao.json; & $f "9B"
  & $py $d/comparar_formacao.py;                                                  & $f 10
  & $py $d/camadas.py;                                                            & $f 11
  & $py $d/configurar_base.py;                                                    & $f 12
  & $py -m marketdata prepare-estimation C:/motor_execucoes/vivo_rodada4_base/base/base.json; & $f 13
  & $py $d/trava.py;                                                              & $f 14
  & $py $d/copiar_base.py;                                                        & $f 15
}
```

O `checkout` usa o topo do branch desta correção; depois do merge do PR 18, use o master (`git checkout --detach origin/master`). Não use `--force`: se o `checkout` recusar por mudança local, pare e leve ao pesquisador. O `preflight.py --retomar` é **obrigatório**, porque `comum.py` mudou (`OLD_FORMATION` e as constantes da retomada) e ele está na identidade do preflight. Ele aceita o staging da rodada e o registro da rodada4 já feito, e exige o retrato das pastas protegidas igual ao anterior. A lista de pastas do retrato não mudou: `vivo_capunica` e `vivo_capunica_base` continuam nela, ausentes, e a pasta refeita fica fora. Por isso o retrato continua o mesmo.

O 7a roda depois do preflight (ele exige o preflight aprovado) e antes do 7, que exige a prova dele. Se `C:/motor_execucoes/vivo_rodada4_base` já existir de uma tentativa anterior, o 7 reprova por pasta ocupada; nesse caso pare e leve ao pesquisador (apagar pede autorização). Pelo erro de 05/12, o 7 parou antes de gravar qualquer coisa.

Tempo: as duas formações da capunica levaram cerca de 30 s cada (LEIA_ME da capunica; `execucao/formacao_A.log` e `formacao_B.log` não têm hora). Com a prova, que lê os dois painéis de cada execução, o 7a deve levar 2 a 3 minutos. Disco: o tamanho de duas formações, menos de 1 GB.

**Se o 7a reprovar**, leia `base_viva/capunica_refeita/prova.json`:
- `painel.ok` falso com `celulas.ok` verdadeiro: o conteúdo é o da capunica, mas os bytes do parquet diferem (por exemplo, outra versão do polars). Pare e leve ao pesquisador: aceitar exige decisão escrita, porque o preflight do 7 confere o sha256 gravado pela capunica;
- `celulas`, `arquivos` ou `manifesto` falsos: a formação refeita não é a da capunica. Pare e leve o JSON e os logs.

Depois do 15, siga para `conferir_kit` e `--so-montar` (fim da Parte 3) e pare antes do 16, que só roda com confirmação escrita do pesquisador.

## Se algo falhar

| onde | o que fazer |
|---|---|
| preflight (1 ou 7) | Leia o JSON (`preflight_reprovado.json` quando já havia um aprovado), corrija a causa (disco, tarefa, commit, catálogo) e rode de novo; depois do passo 2 (ou do 8, para o 7), com `--retomar`. Não troque `SAFRA` nem constantes de `comum.py` sem decisão escrita: mudar `comum.py` invalida o preflight, e ele é refeito com `--retomar`, sem apagar a rodada; as conferências que dependem da constante mudada (4a, 4b) rodam de novo. |
| preparo (2) | "a safra não traz documento novo" ou entradas diferentes: pare e leve ao pesquisador. Não troque `--a-partir`. |
| rodada (3) | Relance o mesmo `rodar`. Se parar de novo no mesmo ponto, pare e leve o `log.txt`. |
| publicação (4) | "mudança sem regra", "reescrita do PIT" ou "mais de um ttm_policy_sha256": pare. É mudança inesperada. Rode só o 4a para listar as células e leve ao pesquisador. Não acrescente regra para fazer passar. |
| conferir_painel (4a) | Uma célula `inesperada`, um valor provado diferente ou a fila fora do esperado **param a cadeia**. Antes de concluir que o defeito é do código, confira cada caso contra o documento: a unidade (R$ ou R$ mil), a visão e a coluna. A exceção `keep_sum` da 011207 2011-09 (individual) vale só na reapresentada (`visoes`), porque a prova só a fixou ali; no PIT a célula continua vazia, como na rodada3. Se o `revenue_ttm` (PIT) dessa linha ganhar valor, é `inesperada`: pare e leve ao pesquisador. |
| conferir_calculo (4b) | Mudança de conteúdo fora das chaves, ou valor que mudou sem regra: pare e leve `painel/calculo_*.csv`. |
| registro (5 e 16) | Só com confirmação escrita. Se falhar no meio, a cópia do catálogo de antes está em `C:/motor_execucoes/vivo_rodada4/catalogo_live_antes_rodada4.json` (ou `vivo_rodada4_base/catalogo_live_antes_rodada4_base.json`). Não apague `data/live/rodada4` nem `data/live/rodada4_base` sem autorização. |
| refazer_formacao_capunica (7a) | `painel.ok` falso, célula diferente da gravada, arquivo diferente da `rodada3_formacao` ou manifest fora do esperado: pare e leve `base_viva/capunica_refeita/prova.json`. Uma configuração já existente diferente da que o passo grava, ou uma saída sem `manifest.json`, também para: apagar a pasta refeita pede autorização. |
| formação, camadas, base (8 a 13) | O script diz a pasta que já existe ou o insumo diferente. Apagar a pasta de staging (`C:/motor_execucoes/vivo_rodada4_base/<subpasta>`) para refazer **pede autorização**. Depois, recomece do passo que grava essa pasta. |
| comparar_formacao (10) | Célula sem causa ou arquivo diferente: pare. É mudança fora do painel. |
| camadas (11) | `inesperada` em `diferencas_camadas.csv`: confira caso a caso. Uma diferença de lista só na ordem já é `so_ordem`; outra classe nova pede decisão. |
| trava (14) | `sem_causa`, `acima_do_limite`, limite ou cenário sem prova: pare e leve `trava.json` e `trava/`. Nenhuma exceção entra sem conferência caso a caso. |

Onde parar: todo script que reprova sai com código diferente de zero, e os blocos `& { ... }` param no primeiro (sem eles, o PowerShell seguiria para a linha seguinte). Não pule passo, porque cada um exige a aprovação do anterior pelo sha256.

## Tempo e disco (estimativas pelas rodadas anteriores)

| passo | tempo | disco |
|---|---|---|
| preparo | 10 a 15 min (rodadas anteriores: 9 a 13) | entradas da rodada, poucos GB; exige 52 GB livres |
| rodada inteira | 2h40 a 3h, mais retomadas (anteriores: 2h38 a 2h53) | cerca de 27 GB em `vivo_rodada4` |
| publicação `--so-montar` | 10 a 20 min | cerca de 2 GB em `publicacao` |
| conferir_painel | minutos | desprezível |
| conferir_calculo | 30 a 90 min (lê as duas trilhas inteiras) | desprezível |
| registro do painel | 10 a 20 min (remonta) | cerca de 0,5 GB em `data/live/rodada4` |
| leitura e catálogo | minutos | desprezível |
| base (formações, camadas, preparação, trava, cópia) | 20 a 40 min | cerca de 3 GB em `vivo_rodada4_base`, mais a base em `data/live/bases` |
| registro da base | poucos minutos | cerca de 3 GB no pico |

O preflight exige 60 GB livres.

## O que não foi confirmado sem o computador do pesquisador

- Se a formação refeita da capunica (passo 7a) sai com os mesmos bytes que a original. O conteúdo é provado célula a célula; o sha256 do parquet depende também da versão do polars que a escreve, e a capunica a escreveu em 04/12/2026 no mesmo ambiente.
- O `a_partir` do preparo da rodada3. O preflight lê de `preparo.json`, e o esperado é `base_v17`.
- A unidade do painel, R$ ou R$ mil. É medida na hora pela célula âncora.
- Se `round7__revenue_ttm` muda nas chaves de exceção (só PIT).
- A estrutura do `calculation_json`: quais campos são hash ou versão (`comum._drop_hashes` trata `*sha256`, `version`, `contract` e `guard_version`). Um nome diferente cai em `conteudo` e só passa nas chaves de exceção ou nas células cobertas.
- Se os quatro `escala_suspeita` da Revee têm a mesma chave na fila. `comum.queue_check` não depende disso para aprovar: exige que a fila anterior tenha as 4 pela chave do registro e que a nova não tenha nenhum `escala_suspeita` da Revee, qualquer que seja a chave.
- Se a publicação remontada no registro dá os mesmos bytes. Se não der, o passo 6 refaz a conferência.
- Se `v10d_ticker` está mesmo em `base_principal` e em `observacoes_auditadas` da capunica (pela configuração da v17 deve estar: ela vem em `export_columns`), e se a exportação do Gretl a tinha (pela mesma configuração, não: o Gretl leva `ticker`, o da seleção de instrumentos, que fica). A trava declara a retirada só do que existia.
- Se o `revenue_ttm` PIT da 011207 em 2011-09 continua vazio com a exceção restrita à reapresentada (esperado: sim, com a causa da exceção).
- Se o relatório das chaves curadas da rodada3 (`data/research/base_viva_rodada3_20261201/relatorio.json`) tem as chaves que `curated_report_check` espera; o arquivo não é versionado.
- Se `selecao_instrumentos.csv` é o único arquivo da formação, fora das tabelas de demonstrações, que perde `v10d_ticker` (pelo código de `formation_panel.py`, é).
- O `base_comum.LAYER_OUTPUTS` contra as colunas reais das camadas, e a lista das marcas de TTM que podem mudar nas linhas das exceções.
