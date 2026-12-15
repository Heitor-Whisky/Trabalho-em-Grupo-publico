# E9l: estender a chave aos prefixos antigos de zero mecânico

Medição no PC em 14/12/2026, no master `49c129a`. Nada foi gravado em `versionado/live` e nada foi apagado.

## A pergunta

A chave `contradicted_zero_comparative_rules` faz o motor descartar uma linha zero marcada quando a mesma conta e janela têm outro valor. Hoje ela vale só para `MECHANICAL_ZERO_CONTRADICTED_`.

A pergunta é se dá para estendê-la, para todas as companhias que os carregam, aos dois prefixos da v17:

- `MECHANICAL_ZERO_COMPARATIVE_`: a coluna comparativa zerada num documento posterior;
- `MECHANICAL_ZERO_WINDOW_`: uma janela inteira zerada.

## Resposta curta

1. **Nenhum valor que já existia muda.** De C para D, nenhuma célula troca de valor e nenhuma vira NA, nas duas visões. O que muda são células que eram NA e passam a ter valor (51 na PIT, 179 na reapresentada), e células NA que só trocam o motivo (71 e 142).
2. **Toda mudança vem dos prefixos novos.** Todas as células que mudam citam, na linhagem, uma linha marcada com prefixo antigo. A exceção são 2 células da reapresentada, ambas `lease_outside`, que mudam por efeito indireto. O mecanismo está em "As 2 células fora", abaixo.
3. **Uma escolha precisa ser decidida.** Em 82 células da PIT e 102 da reapresentada, o valor que entra vem de **outro documento**, e não há linha do próprio período no mesmo escopo para confirmá-lo. Por isso a comparação "outro documento contra próprio período" da E9k ficou vazia aqui: não há o que comparar. Ver a seção "Para decidir".
4. **Há troca de escopo.** Em 8 células da PIT e 70 da reapresentada, o valor que entra é a linha **individual** do próprio período, no lugar de um zero marcado do **consolidado**. Ver "Troca de escopo".
5. **NA com linha do próprio período no mesmo escopo: 0**, nas duas visões, como esperado. Já os NA com linha do próprio período só no **outro** escopo são 946 na PIT e 1.372 na reapresentada. O motor não completa um fluxo consolidado com uma janela individual.
6. **As 10 maiores entradas conferem com o dado aberto da CVM**, e as 6 que diferem do individual também.

## O que é cada estado

- **C** é o estado C da E9k. A chave é `[MECHANICAL_ZERO_CONTRADICTED_]`. `prior_year_balance_zero_comparative_rules` recebe esse mesmo prefixo (M3).
- **D** é C com a chave `[MECHANICAL_ZERO_CONTRADICTED_, MECHANICAL_ZERO_COMPARATIVE_, MECHANICAL_ZERO_WINDOW_]`. `prior_year_balance_zero_comparative_rules` fica exatamente como em C.
- Controles de contabilidade: os mesmos da E9j (sha256 `19c0a0dc…`). Visões PIT e reapresentada. A reapresentada é integrada por companhia.
- **Controle do caminho.** O C da E9l é idêntico ao C da E9k nas 33 companhias comuns: 243.952 células na PIT e 264.334 na reapresentada, 0 diferenças (`controle_c_e9k.json`).

## As regras e o conjunto de companhias

Marcas encontradas (`regras_antigas.json`, `linhas_marcadas_por_prefixo.csv`):

| fonte | prefixo | regras ou linhas | documentos | companhias |
|---|---|---:|---:|---:|
| `regras_curadas.json` do master | CONTRADICTED | 2.184 regras | 39 | 30 |
| `regras_curadas.json` do master | WINDOW | 31 regras | 1 | 1 |
| controles (catálogo da rodada5) | COMPARATIVE | 12.683 linhas | 59 | 28 |
| controles (catálogo da rodada5) | WINDOW | 997 linhas | 53 | 21 |
| controles (catálogo da rodada5) | CONTRADICTED | 2.184 linhas | 39 | 30 |

- 43 companhias têm marca antiga; 32 delas estão fora da E9i.
- O conjunto da E9l são essas 32 mais as 33 da E9i: 65 companhias (`companhias_e9l.txt`).

## C para D, célula a célula (`celulas_{pit,restated}_C_para_D.csv`)

| | PIT | reapresentada |
|---|---:|---:|
| células que mudam | 122 | 321 |
| citam linha com prefixo antigo | 122 | 319 |
| **fora** (mudam sem citar) | **0** | **2** |
| saem de NA | 51 | 179 |
| só mudam o motivo ou o status do NA | 71 | 142 |
| viram NA | 0 | 0 |
| valor muda | 0 | 0 |
| citam COMPARATIVE / WINDOW / CONTRADICTED | 114 / 8 / 0 | 254 / 65 / 0 |

**Por companhia:**

- PIT: 020540 49, 004693 20, 021334 20, 025704 20, 020184 8, 024929 5.
- Reapresentada: 020540 116, 021440 54, 018368 50, 003174 20, 004693 20, 021334 20, 025704 20, 020184 16, 024929 5.

As que só mudam o motivo perdem `documented_window_not_reported` e continuam NA por outra causa. Exemplos: `accounting_basis_context_insufficient`, `missing_or_restricted_component`, `nonpositive_stock_endpoint`.

### As 2 células fora

São `lease_outside` em 018368 2023-12-31 e em 021440 2010-12-31, na reapresentada. Em C eram NA (`mapping_or_source_unavailable`); em D valem 0.

O mecanismo é este:

1. `lease_outside` vale zero quando o documento que fornece a dívida bruta (`gross_debt_reported`) não tem nenhuma linha de arrendamento fora da dívida. Essa é a política `no_lease_line_outside_debt_in_document_assumed_zero`.
2. Em C a dívida bruta dessas datas era NA, então o teste não rodava.
3. Em D a dívida bruta passa a vir do próprio período. Essa célula cita a linha marcada.
4. Com a dívida bruta disponível, o teste roda no documento dela: DFP 2023 `134350` e DFP 2010 `5224`.
5. A linhagem de `lease_outside` cita documentos, não ids de linha, e por isso o script não acha o prefixo nela.

Não é efeito fora da regra.

Em 018368, o documento `134350` tem o bloco consolidado de 2023-12-31 zerado e marcado WINDOW. O teste de ausência olha os dois escopos do documento, e nenhum tem linha de arrendamento.

### O que fica no lugar do zero em D (`substituicoes_{pit,restated}_D.csv`)

Cada par é um zero descartado e o candidato que ficou. A tabela conta células distintas.

| quem ficou | PIT | reapresentada |
|---|---:|---:|
| linha do próprio período, mesmo escopo | 140 | 435 |
| linha do próprio período, **outro escopo** | 8 | 70 |
| linha de **outro documento** (valor não zero) | 72 | 90 |
| zero não marcado de outro documento | 10 | 12 |
| total de células | 230 | 607 |

A tabela não tem a classe "outra conta no nó": depois de separar o escopo, ela ficou vazia.

### Outro documento (`outros_documentos_D.csv`, `.json`)

Juntando as duas classes de outro documento, são 82 células na PIT e 102 na reapresentada. Nenhuma tem linha do próprio período no mesmo escopo. Isso vale para todas, em todas as companhias.

O caso é sempre o mesmo, em seis companhias:

1. A companhia passou a publicar o consolidado num ano.
2. O documento do ano anterior só tem o individual.
3. Um documento posterior (a DFP, ou um ITR mais tarde) mostra a coluna comparativa consolidada zerada. A v17 marcou esse zero como COMPARATIVE.
4. Um ITR do mesmo ano mostra a mesma coluna comparativa com valores.
5. Em D, o zero sai e fica o valor desse ITR.

Comparação com a linha do próprio período no **outro** escopo (individual), par a par:

| | PIT | reapresentada |
|---|---:|---:|
| pares | 154 | 192 |
| igual ao individual do próprio período | 138 | 138 |
| diferente do individual | 6 | 42 |
| sem linha do próprio período em escopo algum | 10 | 12 |

Igual ao individual não é confirmação: é outro escopo. Mostra só que, nesses casos, o consolidado de abertura repete o individual.

Os pares diferentes estão todos na tabela abaixo. A conferência no dado aberto está em `diferentes_dado_aberto.json`; os valores estão em milhares de reais, como no arquivo da CVM.

| companhia | conta | data | consolidado no ITR que ficou | individual do próprio período |
|---|---|---|---:|---:|
| 003174 (só reapresentada) | 1 Ativo Total | 2010-12-31 | 249.762 (ITR 2011-09-30, 12924) | 88.959 (DFP 2010, 6164) |
| 003174 | 1.01.01 Caixa | 2010-12-31 | 868 | 407 |
| 003174 | 2.01.04 Empréstimos CP | 2010-12-31 | 17.071 | 17.215 |
| 003174 | 2.02.01 Empréstimos LP | 2010-12-31 | 4.774 | 18.115 |
| 003174 | 2.03 Patrimônio Líquido | 2010-12-31 | **85.263** | **−72.562** |
| 025704 (PIT e reapresentada) | 2.01.04 Empréstimos CP | 2021-12-31 | 92.452 (ITR 2022-09-30 v3, 123640) | 89.169 (DFP 2021 v2, 113253) |

Os pares sem linha do próprio período em escopo algum (10 na PIT, 12 na reapresentada) são todos zeros não marcados de outro documento na conta 2.03.09, participação de não controladores no consolidado. O documento do próprio período, só individual, não tem essa conta.

Por companhia e documento que ficou (PIT):

| companhia | documento que ficou | data | células | pares iguais / diferentes / sem próprio |
|---|---|---|---:|---|
| 004693 | ITR 2021-09-30 (110135) | 2020-12-31 | 20 | 36 / 0 / 2 |
| 021334 | ITR 2012-09-30 (22524) | 2011-12-31 | 20 | 36 / 0 / 2 |
| 024929 | ITR 2022-09-30 (121415) | 2021-12-31 | 2 | 0 / 0 / 2 |
| 025704 | ITR 2022-09-30 v3 (123640) | 2021-12-31 | 20 | 30 / 6 / 2 |
| 026069 | DFP 2024 (145719) | 2023-12-31 | 20 | 36 / 0 / 2 |

A reapresentada tem as mesmas linhas. A elas se soma 003174, ITR 2011-09-30 (12924), com 20 células e pares 0 / 36 / 2.

### Troca de escopo

- **018368, reapresentada, 2023-12-31: 50 células.**
  - A DFP 2023 (`134350`) tem o bloco consolidado de 2023-12-31 inteiro zerado e marcado WINDOW; o individual tem valores.
  - Os ITR e a DFP de 2024 repetem o consolidado zerado como comparativo, também marcado.
  - Em D, ativo, PL, dívida e caixa de 2023-12-31 vêm do individual da DFP 2023. O balanço de 2022-12-31 é consolidado e o de 2024 já é individual.
  - Por isso `invested_capital_average`, `assets_average` e as médias de PL de 2023-12-31 misturam consolidado (2022) com individual (2023).
- **020184, PIT e reapresentada: 8 e 20 células.**
  - O DFC 6.01 individual de 2011 (DFP 2011, `15591`, −465) entra no lugar do comparativo consolidado zerado WINDOW da DFP 2012.
  - Isso alimenta `cfo_ttm_prior_year_at_current_cutoff` e `cfo_ttm_yoy`, ou seja, uma variação anual entre consolidado 2012 e individual 2011.

## NA em D com `documented_window_not_reported` (`na_em_D_{pit,restated}_causas.csv`, `.json`)

| causa | PIT | reapresentada |
|---|---:|---:|
| zero da chave **com** linha do próprio período no mesmo escopo | **0** | **0** |
| zero da chave sem próprio período no escopo dele, **com** próprio período no outro escopo | 946 | 1.372 |
| zero da chave sem próprio período em escopo algum | 1.121 | 2.171 |
| a variável é de mesmo documento (`same_doc`) | 536 | 0 |
| o zero tem regra fora da chave (COMPARATIVE_REVIEW_, REVIEWED_COMPARATIVE_, CELG, sem regra) | 86 | 109 |
| total | 2.689 | 3.652 |

Notas:

- **Linha marcada não conta como próprio período.** A primeira versão do script contava a própria linha marcada (021393, ITR 2026-03-31 `158087`, WINDOW, valor 0) como próprio período. A versão final exclui linhas com marca `MECHANICAL_ZERO_`, porque um zero marcado não prova o período.
- **Outro escopo.** Os 946 e 1.372 são, quase todos, fluxos TTM ou anuais. Um exemplo é 000701 2017-03-31 `cfo_ttm`: a janela consolidada de 2016 está zerada e só o individual de 2016 existe. O motor não completa um fluxo consolidado com janela individual, e a célula fica NA.
  - Por companhia, PIT: 016705 126, 008818 118, 022330 111, 020184 94, 000701 81, 018368 76, 026069 60 e outras.
- **020540, 2011-09-30, `fcf_quarter`, reapresentada.** É a única célula alterada que continua NA com `documented_window_not_reported`.
  - Os zeros são DFC 6.02.04 e 6.02.06 consolidados do 1º semestre de 2011, do ITR 2012-06-30 v2. Nenhum escopo tem linha do próprio período para eles, então a célula segue NA.
  - O que mudou foi o motivo adicional `accounting_basis_unproven_after_restatement`.

## As 10 maiores entradas, conferidas no dado aberto (`dez_maiores.json`, `dez_maiores_dado_aberto.json`)

Como nenhum valor existente muda, conferi os 10 maiores valores que entram no lugar de um zero. Cada um conta uma vez por documento, conta e janela.

A leitura usou os zips da CVM no PC, com `python -I` e só a biblioteca padrão:

- a linha do documento que ficou;
- a linha do próprio período, quando existe, que aqui é sempre a individual.

Valores em milhares de reais:

| companhia | conta | data | documento que ficou (escopo) | valor | próprio período (individual) | confere |
|---|---|---|---|---:|---|---|
| 026069 | 1 Ativo Total | 2023-12-31 | DFP 2024, 145719 (C) | 3.982.727 | DFP 2023, 135146: 3.982.727 | sim / sim |
| 018368 | 1 Ativo Total | 2023-12-31 | DFP 2023, 134350 (I) | 3.689.053 | é o próprio período | sim |
| 026069 | 2.02.01 Empréstimos LP | 2023-12-31 | DFP 2024, 145719 (C) | 1.866.845 | 1.866.845 | sim / sim |
| 018368 | 2.03 Patrimônio Líquido | 2023-12-31 | DFP 2023, 134350 (I) | 1.822.144 | é o próprio período | sim |
| 026069 | 2.03 PL Consolidado | 2023-12-31 | DFP 2024, 145719 (C) | 1.229.942 | 1.229.942 | sim / sim |
| 025704 | 1 Ativo Total | 2021-12-31 | ITR 2022-09-30 v3, 123640 (C) | 955.127 | DFP 2021 v2, 113253: 955.127 | sim / sim |
| 025704 | 2.03 PL Consolidado | 2021-12-31 | ITR 2022-09-30 v3, 123640 (C) | 652.838 | 652.838 | sim / sim |
| 004693 | 1 Ativo Total | 2020-12-31 | ITR 2021-09-30, 110135 (C) | 585.685 | DFP 2020 v2, 102302: 585.685 | sim / sim |
| 018368 | 2.02.01 Empréstimos LP | 2023-12-31 | DFP 2023, 134350 (I) | 428.644 | é o próprio período | sim |
| 018368 | 2.02.01.02 Debêntures | 2023-12-31 | DFP 2023, 134350 (I) | 428.644 | é o próprio período | sim |

"Confere" diz que o motor leu a linha exatamente como está no arquivo da CVM. Quando o próprio período é a linha individual e o valor que ficou é consolidado, a igualdade mostra só que os dois escopos coincidem naquela data; não confirma o consolidado.

## Para decidir

Em linguagem simples, há duas questões.

**1. Valor de outro documento sem próprio período no mesmo escopo** (82 células na PIT, 102 na reapresentada; 6 companhias).

O que acontece: a companhia só passa a publicar o consolidado num ano. O ano anterior só tem o individual. O consolidado do ano anterior aparece como comparativo em um documento posterior com valores e em outro com zeros. A v17 marcou os zeros. Com a chave estendida, fica o comparativo com valores.

Regras possíveis, iguais para todas:

- (a) aceitar o comparativo publicado num documento posterior. É o que D faz.
- (b) exigir uma linha do próprio período no mesmo escopo e, sem ela, deixar NA. Seria a regra "NA sem confirmação própria", se ela vale para esta escolha.
- (c) aceitar só quando o comparativo coincide com o individual do próprio período. Isso tiraria 003174 e uma conta de 025704.

**2. Troca de escopo** (018368 e 020184).

O que acontece: quando a janela consolidada inteira é zero marcado, entra o individual do próprio período. Isso cria médias e variações anuais que misturam consolidado e individual.

Regras possíveis:

- (a) aceitar, como D faz;
- (b) aceitar o individual só para o saldo e deixar NA as médias e variações que cruzam a troca de escopo.

## Tempo e pico de memória

Tudo foi rodado por `python -m marketdata conferir --esperar --teto 4`, um passo por vez. A lista completa está em `rodadas_picos.txt`.

| passo | tempo | pico |
|---|---:|---:|
| 1, regras (`e9l_1_regras.py`) | n/d | 0,23 GB |
| 2, regeneração C PIT, lotes 0/1/2 | 337 / 335 / 355 s | 2,99 / 2,58 / 3,41 GB |
| 2, regeneração D PIT, lotes 0/1/2 | 332 / 334 / 356 s | 3,04 / 2,52 / 3,49 GB |
| 2, regeneração C reapresentada, lotes 0/1/2 | 415 / 439 / 471 s | 3,77 / 3,18 / **4,05 GB, código 4** |
| 2, regeneração D reapresentada, lotes 0/1/2 | 430 / 454 / 473 s | 3,73 / 2,88 / **4,05 GB, código 4** |
| 3, integração PIT, lote 1 (C / D) | 49 / 49 s | 1,39 / 1,47 GB |
| 3, integração PIT, lotes 0 e 2 | código 1, 1,5 s | `SchemaError: extra column result_available_from` |
| 3, integração reapresentada por companhia, C lotes 0/1/2 | 61 / 57 / 64 s | 1,80 / 1,42 / 1,93 GB |
| 3, integração reapresentada por companhia, D lotes 0/1/2 | 63 / 58 / 63 s | 1,70 / 1,37 / 1,86 GB |
| 4, comparação, tentativas (contas das 65 companhias em memória) | 2 a 10 s | 4,07 a 4,83 GB, **código 4** (8 tentativas) |
| 4, comparação final, PIT / reapresentada | 9,4 / 10,0 s | 1,72 / 1,79 GB |
| 5, NA em D, PIT / reapresentada | 4,2 / 4,0 s | 0,95 / 0,64 GB |
| controle C da E9l contra C da E9k | 1,1 s | 0,29 GB |
| 7, outro documento | 2,9 s | 0,35 GB |

Notas sobre as falhas:

- **Regeneração com código 4 (reapresentada, lote 2).** O vigia matou o passo final de concatenação, depois que as partições por companhia já estavam gravadas. A integração por companhia rodou sobre elas com código 0, e as 65 companhias estão presentes em C e em D. A comparação confere isso.
- **Integração PIT com código 1 (lotes 0 e 2).** A regeneração já grava as próprias partições de integração. Para a PIT a comparação usa essas.
- **Comparação.** A versão final carrega as contas uma vez e monta os dicionários só da companhia da vez. A linhagem só é lida para as células que mudam e para os nós de substituição.

## Scripts (`scripts/`)

| script | o que faz |
|---|---|
| `e9l_1_regras.py` | conta as regras e linhas por prefixo e monta o conjunto de 65 companhias |
| `e9l_2_regenerar.py` | regenera C ou D, por visão e lote (confere o commit e o sha dos controles) |
| `e9l_4_integrar.py` | integra a reapresentada por companhia |
| `e9l_3_comparar.py` | compara C com D célula a célula e classifica as substituições |
| `e9l_5_na.py` | dá a causa de cada NA em D |
| `e9l_6_controle_e9k.py` | compara o C da E9l com o C da E9k |
| `e9l_7_outros.py` | compara outro documento com o próprio período no outro escopo |
| `e9l_8a_escolher.py`, `e9l_8c_diferentes.py` | escolhem as linhas a conferir |
| `e9l_8b_dado_aberto.py` | confere essas linhas nos zips da CVM (`python -I`) |
| `rodar.sh`, `rodar_comparar.sh` | encadeiam os passos |

O trabalho fica em `C:/motor_execucoes/fase_e_20261214/e9l` (estados, integrações e logs), fora do git.

## Limpeza depois da E9l (`apagado.csv`)

Apaguei `C:/motor_execucoes/fase_e_20261214/e9j` (5,16 GiB, 1.412 arquivos), autorizado pelo Heitor no cartão "Apagar depois da E9k". Fiz isso depois do push da E9l.

- Antes de apagar, conferi que `parte_e9j` e `parte_e9k` estão no branch remoto e que não há junction nem link na árvore. O script (`scripts/e9l_9_apagar_e9j.py`) recusa tudo se houver e não segue links.
- `apagado.csv` registra caminho, bytes e sha256 de cada arquivo.
- Ia junto o arquivo de controles da E9j (sha256 `19c0a0dc…`). Ele se refaz com `parte_e9j/scripts/e9j_1_controles.py`.
- Livre em C: passou de 28 GB para 33 GB.
- Não apaguei o trabalho da E9k (`fase_e_20261214/e9k`) nem o da E9l: o cartão nomeia só a pasta da E9j.

### Pasta de trabalho da E9k (`apagado_e9k.csv`)

Em 14/12/2026, depois das 19:20 UTC, apaguei também `C:/motor_execucoes/fase_e_20261214/e9k` (1,55 GiB, 440 arquivos). A autorização é o cartão do Heitor "Apagar no PC as pastas de trabalho da E9k e da E9l?", opção "E9k agora, E9l depois".

- Mesmas conferências de antes: sem junction nem link, e `parte_e9k` no branch remoto. O script é `scripts/e9l_10_apagar_e9k.py`.
- O registro (caminho, bytes e sha256 de cada arquivo) está em `apagado_e9k.csv`.
- Livre em C: passou de 32 GB para 34 GB.
- A pasta da E9l (`fase_e_20261214/e9l`) continua no PC até a mesclagem do PR da extensão.

### Pasta de trabalho da E9l (`apagado_e9l.csv`)

Em 14/12/2026, depois do merge do PR 108 (4762f8f), apaguei `C:/motor_execucoes/fase_e_20261214/e9l` (5,32 GiB, 1.505 arquivos). A autorização é o mesmo cartão do Heitor: "E9k agora, E9l depois".

- Antes, conferi que não há junction nem link e que `parte_e9l` está no branch remoto. O script é `scripts/e9l_11_apagar_e9l.py`.
- O registro (caminho, bytes e sha256 de cada arquivo) está em `apagado_e9l.csv`.
- Também removi, com `git worktree remove`, o worktree `C:/motor_execucoes/wt_e9l_codigo`. Ele estava no 49c129a, sem mudança local.
- Livre em C: passou de 34 GB para 40 GB.
