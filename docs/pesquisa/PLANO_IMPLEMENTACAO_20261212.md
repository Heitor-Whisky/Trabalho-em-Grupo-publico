# Plano de implementação a partir de 12/12/2026

Versão viva (com o diagrama da ordem): https://claude.ai/artifact/XHYrgnr6x8ZHGqYZGho3Qq. Esta cópia foi tirada em 12/12/2026; quando as duas divergirem, vale a versão viva.

## Resumo

O plano leva o projeto da pausa de 12/12/2026 até a próxima base inteira, refeita a partir da FF3 2.25 com todas as regras já decididas, em seis fases (A a F). A ordem segue uma regra só: primeiro o processo que impede erro silencioso (CI, cópia das fontes, cadeia da base no pacote), depois a estrutura de arquivos, depois as regras e as provas, e só então a rodada pesada.

O PC é o gargalo. Rodadas e conferências pesadas correm numa fila única, uma por vez; código, documentos e revisões correm em paralelo na nuvem, em até três frentes ao mesmo tempo.

**Princípios que o plano respeita**

- Entre o rápido e o mais correto, o mais correto: brecha achada em trabalho antigo é refeita ou vira regra, não é contornada.
- A v17 continua a âncora e não muda; o que é novo vive na base viva.
- PR que muda regra ou método só é mesclado depois de revisão independente (Fable); os demais entram sozinhos com o check `pytest` verde no master protegido.
- O Opus executa; o Fable faz as revisões finais e as auditorias de julgamento.
- Valor sem documento fica NA, com causa. Toda regra vale igual para todas as companhias.

**Como ler as tarefas:** cada uma tem um código (A1, B2...), quem executa e onde (nuvem ou PC), de que depende e o critério de pronto. Os tamanhos são aproximados e não contam respostas do Heitor nem rodadas repetidas.

## Estado de partida

Em 12/12/2026, 13h UTC, a release vigente é a rodada5 (19.537 linhas, 430 companhias), o master do público está em 7884fd6 com o check `pytest` obrigatório, e quatro tópicos estão ativos. O resto do que falta está na seção 0s do [PENDENCIAS](PENDENCIAS_PROXIMA_VERSAO.md) e nas seções 0o a 0r.

| Tópico | Onde está | Próximo passo |
| --- | --- | --- |
| Levar a cadeia da base ao pacote | PR do CI (job `pytest` sempre reporta) e PR 1 em curso | PR 2 e PR 3, prova por sha256 no PC, revisão Fable |
| Provar as linhas da trava da liquidez | Regra nova da trava aprovada às 12:53 UTC; o PC programa e roda | Revisão independente da regra, depois publicar a `rodada5_base` |
| Reorganizar a estrutura de arquivos | PR 68 mesclado (106 pastas fora do master, tag `arquivo-pre-reorganizacao`); PR 2 segurado | Espera a cadeia no pacote |
| Fazer backup das fontes no Google Drive | Comando pronto, inventário sha256 em geração (cerca de 22 GB) | Espera o espaço livre da conta do Drive |

Dois tópicos antigos estão parados e têm o resto absorvido por este plano: "Levar capitalização única ao pacote" (o levantamento das 8 regras e 41 linhas da base inteira vira a tarefa D1) e "Planejar melhorias da ferramenta e do EBITDA" (o que sobra vira tarefas da fase E).

## Fases e tarefas

### Fase A. Fechar o que está em curso e travar o processo (horas a 1 dia)

A fase A termina quando nenhum PR fica preso no CI, as fontes têm cópia conferida fora do PC e a `rodada5_base` está publicada ou reprovada com causa.

| Tarefa | Quem e onde | Depende de | Pronto quando |
| --- | --- | --- | --- |
| A1. Job `pytest` sempre reporta (PR só de `data/` roda o job e pula os testes) | Opus, nuvem (tópico da cadeia) | — | Um PR só de `data/` fica verde e mescla |
| A2. Regra nova da trava com prova por linha; trava, `conferir_leitura` e `conferir_kit` | Opus, PC (tópico da trava) | — | Trava passa ou reprova com a lista; as 5 chaves de limite e as 140 lacunas `net_income_total_ttm__internal_gap` têm causa |
| A3. Revisão independente da regra da trava | Fable, nuvem | A2 | Parecer sem achado alto, ou achados corrigidos |
| A4. Publicar a `rodada5_base` e registrar em `versionado/audits` | Opus, PC | A3 | Trava e kit `tudo_ok`; registro versionado |
| A5. Backup das fontes no Drive: copiar e conferir contra o inventário sha256 | Opus, PC (leve) | Espaço no Drive (Heitor) | Conferência sem diferença; inventário versionado |
| A6. Rodada só a partir de commit marcado: tag por rodada, gravada no `release.json` | Opus, nuvem | A1 | O preparo para sem tag no HEAD; teste cobre |
| A7. Conferir o que ficou do plano de 31/10: `.git` fora do OneDrive, `ruff` local, coleta dos FREs do RAD terminada (parou em 74% em 09/12) | Opus, PC (só leitura) | — | Cada item com estado anotado no PENDENCIAS |
| A8. Apagar branches mesclados (82 no público, 48 no privado) | Opus, nuvem | — | Só ficam branches com PR aberto ou citados em memória e LEIA_ME |

### Fase B. Cadeia da base no pacote, com insumos declarados (2 a 3 dias)

A fase B termina quando a base sai de um comando do pacote, configurado por rodada, que para ao abrir qualquer arquivo fora da lista declarada, e quando a saída é igual, por sha256, à da `vivo_rodada5_base`. É o caminho crítico: a estrutura (fase C) e a rodada nova (fase F) dependem dela.

| Tarefa | Quem e onde | Depende de | Pronto quando |
| --- | --- | --- | --- |
| B1. Funções da cadeia (formação, camadas, mapa de colunas, causas da trava) viram módulos do pacote, sem mudar cálculo | Opus, nuvem | A1 | Testes de unidade reproduzem os scripts; nenhum valor muda |
| B2. Cadeia única por rodada em JSON: cada etapa declara insumos com sha256; as mudanças esperadas (classes de causa da trava) são dados | Opus, nuvem | B1 | Uma etapa que abre arquivo fora da lista para, com teste |
| B3. Regra nova da trava (A2) levada ao módulo | Opus, nuvem | A2, B2 | O módulo reproduz a trava do PC |
| B4. Cadeia inteira numa amostra sintética pequena no CI | Opus, nuvem | B2 | O CI roda formação → base → trava em menos de 2 minutos |
| B5. Prova no PC: saída igual por sha256 à `vivo_rodada5_base`; recibos só diferem nos campos de identidade do código, listados | Opus, PC (pesada) | B3, A4 | Lista de diferenças vazia fora dos campos listados |
| B6. Revisão independente da cadeia e merge | Fable, nuvem | B5 | Parecer sem achado alto; PRs mesclados |

### Fase C. Estrutura de arquivos e versionamento (cerca de 2 dias)

A fase C termina quando o master só guarda código, conhecimento e dado curado, nenhum código do pacote cita pasta datada de `versionado/audits` ou `versionado/research`, e toda release tem número de versão pelo esquema escolhido.

| Tarefa | Quem e onde | Depende de | Pronto quando |
| --- | --- | --- | --- |
| C1. PR 2 da reorganização: trocar os leitores das 37 pastas "por ora" e tirá-las do master (lista real das aberturas pelo audit hook do PC) | Opus, nuvem; prova no PC | B6 | Cadeia e conferências rodam sem as pastas; tag guarda o histórico. **Feito em 13/12/2026 (PR 85):** 122 lidos em `versionado/insumos/` (mapa `movidos` em `config/insumos.json`), 479 fora do master (tag `arquivo-pre-c1`); prova da cadeia inteira no PC sem dado diferente |
| C2. Dado curado fora de `/data/` ignorado; saídas fora do git, com índice sha256 (destino pela decisão 1) | Opus, nuvem | B6, decisão 1 | Nenhum `git add -f` necessário; teste de links passa |
| C3. Esquema de versão das releases (decisão 2), aplicado ao catálogo e ao `release.json` | Opus, nuvem | Decisão 2 | Catálogo e recibos com o número; a rodada5 e a `rodada5_base` reclassificadas. **13/12/2026:** `marketdata/live/versao.py` (regra do X "Automático e conservador", cartão de 13/12); rodada4/_base = Base 2.0, rodada5/_base = Base 3.0 pelo registro `versionado/live/versoes_base.json`; reclassificação e tags no PC depois do merge |
| C4. Teste que proíbe o pacote de citar pasta datada por caminho em texto (hoje são 25) | Opus, nuvem | C1 | Teste no CI; zero citações. **Feito em 13/12/2026:** `config/insumos.json` e `tests/test_sem_pasta_datada.py` |
| C5. Dividir o PENDENCIAS (189 KB) em abertos por tema e feitos; reescrever as portas de entrada | Opus, nuvem | C1 | Nenhum arquivo de pendências acima de 40 KB; links conferidos. **Feito em 13/12/2026 (PR 82):** índice e 11 arquivos em `docs/pesquisa/pendencias/` |
| C6. Arquivo morto do PC: 125 itens versionados e a `vivo_rodada4` (29,5 GB), com índice e sha256 no Drive | Opus, PC | B6, A5 | Disco do PC com folga para a rodada inteira (≥ 52 GB livres). **Feito em 13-15/12/2026 (cartões do pesquisador):** `vivo_rodada4` (29,5 GB) e ~13 GB de saídas antigas e cópias de prova saíram do PC depois da cópia conferida por sha256 no Google Drive (inventário e listas no privado, `pc/parte_c6`); conferências de leitura e kit ok. O C: chegou a 46 GB livres; rodadas novas voltaram a ocupar (34 GB em 15/12): medir antes da rodada inteira. Backup fora do disco só no Google Drive |
| C7. DVC ou não: decisão separada, com medição, só depois da cadeia | Opus mede, Heitor decide | B6 | Cartão respondido. **Decidido em 13/12/2026: "Não agora, com gatilho e teste"** (`tests/test_tamanho_versionado.py`: arquivo até 50 MB, `versionado/` até 1 GB) |

### Fase D. Levar ao pacote o que ainda vive em scripts (1 a 2 dias, mais o PC)

A fase D cumpre o "quero levar tudo" de 05/12/2026: termina quando capitalização e FF3 rodam pelo pacote, cada mês novo passa sozinho pelas regras, e o registro de erro provado bate com a linha-base nova ou para com a lista.

| Tarefa | Quem e onde | Depende de | Pronto quando |
| --- | --- | --- | --- |
| D1. Levantamento da base inteira da capitalização: documento, entrega e sha256 das 8 regras e das 41 linhas isoladas (camadas v12.3, v12.4, v15) | Opus, PC (leve, lê o RAD) | A7 (coleta do RAD) | Registro completo; `validar_erro_provado` passa |
| D2. Marcas da base leem o log da base inteira; a formação chama `capitalizacao.cobertura` | Opus, nuvem | B2 | Teste com o log de uma camada só |
| D3. Erro provado divergente: as 7 linhas (3 da curadoria de 2026-10 na v15.3; 021148, 014320 e 023485 ×2 na 2.24) curadas com documento | Opus, PC + nuvem | D1 | Base inteira roda sem parar na lista |
| D4. FF3 no pacote (decisão 3), com a regra do ITR contra o FRE e os defeitos da série `mktcap_serie_v2` (PN fantasma, FRE ignorado depois do primeiro ITR, grupamento duplo) | Opus, nuvem; Fable revisa | Decisão 3 | Reproduz a 2.24 fora das linhas que as regras novas mudam, cada uma com causa |
| D5. Regra para os mecanismos de leitura do FRE: versão substituída que some dos dados abertos e documento de referência anterior entregue depois | Opus, nuvem; Fable revisa | D4 | OceanPact, Gafisa e PDG saídos da regra, não do registro |

### Fase E. Regras e provas antes da rodada inteira (cerca de 1 semana, quase tudo em paralelo)

A fase E termina quando toda regra decidida está programada, conferida no PC e revisada, e cada prova de linha tem documento ou NA com causa. Pela decisão 4, as regras são portão da rodada; as provas de linha podem entrar depois pelo registro.

| Tarefa | Quem e onde | Depende de | Pronto quando |
| --- | --- | --- | --- |
| E1. Deslistagem: registro das 65 janelas, com os documentos do valor recebido (regra B1 já programada) | Opus, PC baixa; nuvem registra | — | Cada janela com valor documentado ou NA com causa |
| E2. Abertos da auditoria de 08/12: acumulado do conflito sem trava de sinal e tamanho; caixa operacional fora da rota da DRE; veículo cego ao ativo anterior zero; divulgado por igualdade exata, visão reapresentada e caminho local no digest; erro provado sem data da prova; tesouraria mil vezes menor | Opus mede no PC, cartões ao Heitor, Opus programa, Fable revisa | Medições | Cada item decidido e programado, ou fechado por decisão |
| E3. Estresse A1 a A3: ativo médio com a companhia-veículo, versão 1 ausente (conferir que a regra de 08/12 está ligada), identidade do lucro TTM na conferência | Opus, nuvem + PC | — | As 18 linhas do A1 e as 20 do A3 com causa ou corrigidas |
| E4. Baterias de estresse viram controles automáticos da conferência: quedas abaixo de −50%, caixa cem vezes que volta, dívida zero entre trimestres com dívida, componentes acima do total, PL maior que o ativo, ativo zero, situação do cadastro | Opus, nuvem | B2 | A conferência lista cada caso com causa; teste por controle. **13/12/2026:** `marketdata/validation/stress_controls.py` no portão de qualidade (painel: componentes acima da dívida, PL maior que o ativo, ativo não positivo, caixa e dívida que vão a 100 vezes e voltam, caixa e dívida zero entre trimestres com valor; base: queda abaixo de −50%), causas em `versionado/live/causas_controles_estresse.json`. Na v17: 36 casos no painel e 218 quedas na base, todos sem causa. Falta a situação do cadastro, que pede a situação do emissor no FCA vigente na formação como coluna da base |
| E5. Tesouraria: trocar o controle do vizinho por prova automática pelo balanço e pelo FRE | Opus, nuvem; Fable revisa | D4 | As 669 linhas provadas saíram iguais pela regra |
| E6. Quantidade de ações, provas soltas: 32 linhas multiclasse do caso inverso, 21 aumentos sem documento e 361 sem ata, CTAX11, KROT11, Biomm 2016-12, RNEW11, 6 units sem composição, Americel 2010-12 | Opus, PC baixa e mede; nuvem registra | — | Cada linha com documento ou NA com causa |
| E7. Trava da liquidez: 32 linhas (44 estatutos do RAD) e 6 linhas de 2010 pela COTAHIST de 2009 | Opus, PC + nuvem | — | Trava sem linha segurada sem prova |
| E8. Saltos de preço com a mesma quantidade (004693, 003549, 005983, 019569, 024961, MTIG4F, 021440, GOL 2025) | Opus, PC + nuvem | — | Cada caso com causa |
| E9. Abertos da rodada5 e menores: 025704 1T20; `ebitda_disclosed_ttm_restated` no dicionário; sinal do PL de holdings e da Springer; subscritas de 2020 em diante contra balanço e DMPL; situação e nome do emissor na data; BRST3 ambíguo; `component_documents` vazio na versão posterior | Opus, nuvem | — | Cada item com PR ou decisão registrada |

### Fase F. Rodada inteira nova e base nova (2 a 3 dias de PC)

A fase F termina quando a base nova, refeita a partir da FF3 2.25 sem nada congelado, está publicada com o número de versão novo, todas as conferências `tudo_ok` e uma auditoria independente sem achado alto.

**Preparação (19/12/2026):** roteiro, portão (bloqueios B1 a B8), insumos, estresse como controles e checklist da auditoria em [FASE_F_RODADA_INTEIRA.md](FASE_F_RODADA_INTEIRA.md); parâmetros em `config/fase_f/rodada6.json`; conferência leve em `scripts/conferir_fase_f.py`.

| Tarefa | Quem e onde | Depende de | Pronto quando |
| --- | --- | --- | --- |
| F1. FF3 2.25 pelo pacote | Opus, PC (pesada) | D4, D5 | Série com recibo e sha256 |
| F2. Capitalização da base inteira | Opus, PC | F1, D1, D3 | Sem parada na lista do erro provado |
| F3. Safra nova de documentos e rodada inteira do motor com as regras novas (cerca de 3 h, ≥ 52 GB livres) | Opus, PC (pesada) | E1-E5, E9, C6 | Código 0; comparação com a rodada5 explicada por causa |
| F4. Base pela cadeia do pacote | Opus, PC (pesada) | B6, F2, F3 | Trava e kit `tudo_ok` |
| F5. Baterias de estresse 1 e 2 refeitas sobre a base nova | Opus, PC + nuvem | F4 | Nenhum achado alto sem causa |
| F6. Auditoria independente e publicação com versão nova | Fable revisa; Opus publica | F5, C3 | Parecer sem achado alto; release publicada |

## Ordem de execução e paralelismo

O caminho crítico é base da rodada5 → cadeia no pacote provada por sha256 → revisão e estrutura → disco livre → rodada inteira → auditoria. Tudo fora dele (regras, FF3 no pacote, provas de linha, backup) corre ao lado e precisa estar pronto antes da etapa 6.

| Etapa | PC (fila única) | Nuvem (em paralelo) | Heitor |
| --- | --- | --- | --- |
| 1 | **A2-A4 base da rodada5** | **A1, A6, A8 e B1** | Cota do Drive; decisões 1 a 4 |
| 2 | — | **B2-B4 cadeia por rodada** | Cartões da E2 |
| 3 | **B5 prova por sha256** | D4, D5, E2-E5 regras | — |
| 4 | Leves: A5, D1, E1, E6-E8 | **B6 revisão e C1-C5** | C7 DVC |
| 5 | **C6 arquivo morto** | E4, E9, D2 fechamento | — |
| 6 | **F1-F4 rodada inteira** | **F5-F6 estresse e auditoria** | Aceite da base |

Em negrito, o caminho crítico.

**Fila do PC, na ordem.** Pesadas: A2 (trava da rodada5), B5 (prova da cadeia), C6 (arquivo morto e disco), F1 a F4 (FF3, capitalização, motor, base). Leves, só entre pesadas: A5 (backup), A7 (conferências do plano antigo), D1 (levantamento da capitalização), E1, E6, E7 e E8 (downloads do RAD e medições), e as medições que os cartões da E2 pedem.

**Frentes da nuvem, até três ao mesmo tempo.** (1) Cadeia e estrutura: A1, A6, B1 a B4, B6, C1 a C5, no tópico da cadeia e depois no da reorganização. (2) Regras e pacote: D2, D4, D5, E2 a E5, E9, cada PR de regra com revisão Fable. (3) Registro das provas de linha: E1, E6 a E8, alimentado pelo PC. Os PRs das frentes entram um de cada vez no master, que exige o branch atualizado.

## Decisões em aberto

Quatro decisões do Heitor destravam o plano. As quatro foram tomadas em 12/12/2026, todas pela opção recomendada. Na decisão 1, o Heitor pediu que dados e backups fiquem no Google Drive.

| Decisão | Recomendado | Por quê | Destrava |
| --- | --- | --- | --- |
| 1. Onde ficam o dado curado e as saídas (decidido) | Curado numa pasta versionada fora de `/data/`; saídas fora do git, no Drive, com índice sha256 | Hoje 614 MB de `data/` entram por `git add -f`, e curado e saída se misturam; separar deixa claro o que é insumo permanente | C2 |
| 2. Esquema de versão das releases (decidido) | Base X.Y: X sobe quando muda regra ou método, Y quando só entram documentos novos; cada versão ligada a uma tag de commit | O número diz se um estudo pode comparar duas versões sem rever o método | C3, F6 |
| 3. FF3 no pacote antes da 2.25 (decidido) | Sim: a 2.25 já sai do pacote | A regra do ITR contra o FRE e os defeitos da série viram código testado e revisado, e um mês novo passa sozinho por eles | D4, F1 |
| 4. Portão da rodada inteira (decidido) | Regras antes; provas de linha (quantidade, liquidez, saltos) entram depois pelo registro, na base | A rodada do motor só precisa das regras; as provas de linha mudam a base, que se refaz em horas, sem nova rodada | F3 |

## Regras de operação do plano

- **Fila única do PC.** Uma tarefa pesada por vez (rodada, conferência, prova da cadeia), pelo comando `conferir` com teto de 4 GB onde couber; downloads e leituras leves podem correr entre elas, nunca durante uma rodada. O tópico da trava da liquidez é o dono da fila e avisa os outros.
- **Merges em série.** O master exige o branch atualizado e o CI leva cerca de 8 minutos; PRs pequenos do mesmo tópico entram juntos quando possível.
- **Revisão.** PR de regra ou método: Fable revisa antes do merge, com o código e sem a conclusão de quem fez. Demais PRs: CI verde e conferência limpa.
- **Rodada só de commit marcado** (A6), com a pasta do projeto no PC atualizada fora de rodada.
- **Decisões vão ao Heitor na hora**, em cartão, com o mecanismo explicado e a opção como regra igual para todas as companhias. O trabalho segue pela opção recomendada enquanto ele não responde, salvo passo irreversível.
- **Este plano é vivo.** A seção 0s do PENDENCIAS aponta para ele; cada tópico marca aqui a tarefa que fecha.
