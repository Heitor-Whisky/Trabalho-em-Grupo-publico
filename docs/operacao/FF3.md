# A cadeia da capitalização da FF3 no pacote

A base consome da FF3 a capitalização documental (`capitalizacao_documental.parquet` da variante contemporânea), que o `atualizar capitalizacao` recebe como linha-base. Até 13/12/2026 essa tabela só saía do projeto FF3 (`Trabalho Fama 3 Fatores`), fora do repositório. Desde a fase D4 do [plano de implementação](../pesquisa/PLANO_IMPLEMENTACAO_20261212.md), a cadeia que a produz roda pelo pacote: `python -m marketdata ff3`.

O escopo é o que o pesquisador decidiu em 13/12/2026 ("Só a cadeia da capitalização"). Os fatores, as carteiras, as regressões e os relatórios da FF3 continuam no projeto FF3. Os betas da base usam os fatores do NEFIN.

## O que roda

| ordem | etapa | o que faz |
|---|---|---|
| 1 a 6 | `camada/v2_01_universo` … `v2_07_montar` | camada de quantidades: universo, pregões, fontes da CVM, eventos, ações por dia e montagem (`mktcap_mensal`, `base_diaria`) |
| 7 a 10 | `etapas/eB2`, `eA2`, `eA4`, `eA5` | COTAHIST bruta, inventário de negociações, base mestre diária, curadorias documentais aplicadas |
| 11 a 15 | `etapas/e01`, `e02`, `e03`, `e05`, `e04` | eventos, documentos de ações, instrumentos, sucessões e a capitalização documental |

As etapas eB1, eB3 e eB4 do FF3 ficam fora. Elas só diagnosticam, e nenhuma tabela delas chega ao e04. O `v2_02` também fica fora: é a coleta na B3, que a camada da 2.24 não rodou.

## Sem mudança de cálculo

Os scripts são cópias dos do FF3 2.24, salvo o `e02_documentos_acoes.py` e o `v2_06_acoes.py`, que são os da 2.25 com as regras atrás de chaves (ver [As regras da 2.25](#as-regras-da-225)); com as chaves desligadas, eles calculam como os da 2.24. O sha256 de cada um, com fim de linha LF, confere com a árvore que o PC copiou em [versionado/audits/ff3_fonte_20261213](../../versionado/audits/ff3_fonte_20261213/LEIA_ME.md), e `tests/test_ff3_pacote.py` cobra isso. Mudaram três arquivos e uma linha:

- `etapas/comum.py` e `camada/comum.py` leem os caminhos da configuração. A pasta da versão passa a ser só lida: tudo o que a cadeia grava vai para a pasta de saída, inclusive as curadorias aplicadas que o eA5 gravava em `fontes/`. A leitura procura primeiro a cópia da saída, como a variante do FF3 já fazia. As funções e classes são as do FF3, salvo `_na_variante` e `Etapa.codigo`, e o teste confere isso pela árvore sintática.
- `etapas/versao.py` lê os rótulos (`2.24`, `2.23`, `ff3_v3_11`) da configuração.
- Os caminhos com pasta datada (as evidências da revisão v11, o censo 486, o cadastro da CVM de 24/11/2026, as coletas de eventos da B3 e os candidatos da formação v11.1) vêm da chave `datados` da configuração, porque o pacote não escreve caminho de pasta datada ([C4](VERSIONADO.md)). Por isso `camada/v2_03_pregoes.py` tem uma linha trocada: `CANDIDATOS` passa a vir do `comum`.
- O eB2 lê a COTAHIST com o parser do MarketData. No FF3 era o do projeto de origem. No pacote é o deste checkout, `marketdata/sources/b3/cotahist.py`, que é o mesmo arquivo da 2.24 (o sha256 com CRLF bate com o do manifesto, e o teste cobra).

Cada etapa roda num processo próprio, como no `run_all.py` do FF3, no interpretador que a configuração indica (`python`). A 2.24 rodou no Python base do Anaconda.

## Insumos declarados

A configuração aponta um CSV (`insumos_declarados`) com tudo o que a cadeia pode ler, relativo a `raiz`, com o sha256 e os bytes de cada arquivo. O da 2.24, [config/ff3/insumos_v2_24.csv](../../config/ff3/insumos_v2_24.csv), tem 18.940 arquivos: os 18.081 que os manifestos da 2.24 registram como lidos pela cadeia (fora eB1, eB3, eB4 e o que a própria cadeia grava) e 859 que o `v2_06` e o `v2_07` leem sem registrar no manifesto (as respostas da B3 sobre a quantidade atual de ações e o cadastro v1), achados pela vigia na prova de 13/12/2026. A etapa `insumos` confere cada um (existe, bytes, sha256) e grava `<saída>/insumos/conferencia.csv` e `resumo.json`; a `cadeia` a roda antes e não anda se algum faltar ou diferir.

Um insumo que não está mais no lugar de 13/12/2026 (por exemplo os zips da COTAHIST e da CVM de `data/research/round3/raw`, que saíram da pasta do projeto) entra por `espelhos`: prefixo relativo a `raiz` -> pasta com a cópia byte a byte. O sha256 da etapa `insumos` garante que a cópia é a mesma. O espelho vale também para as pastas que o `comum` monta a partir do projeto (os zips da CVM da camada e os da COTAHIST do eB2). Para não deixar um insumo passar despercebido, `conferir` também lista os arquivos declarados que nenhuma etapa abriu (`declarados_nao_lidos.csv`), e `tudo_ok` exige zero: um declarado não lido quer dizer que a cadeia procurou o insumo em outro lugar.

 O `lancar.py` liga a vigia em cada etapa, como a da [cadeia da base](../../marketdata/cadeia_base/insumos.py): o gancho de auditoria do Python e os leitores do polars. Abrir um arquivo fora da declaração e fora da própria saída interrompe a etapa. Com `--so-registrar`, a vigia só registra. Cada etapa deixa `<saída>/aberturas/<etapa>.csv` (o que leu) e `<etapa>.json` (modo, quantas aberturas ficaram fora, `limpa`).

## As regras da 2.25

O pesquisador decidiu em 07/12/2026 as regras novas da 2.25 (cartões daquele dia). Cada uma fica atrás de uma chave com nome, e todas são explícitas na chave `regras` da configuração: uma configuração sem alguma delas, ou com uma chave desconhecida, é recusada. Uma regra que depende de outra desligada (por exemplo `PORTAO_FRE_CONFIRMADO` sem `FRE_TODA_HISTORIA`) também é recusada, para o manifesto não dizer "ligada" de uma regra que não rodou. Com todas desligadas (e `ZERO_REGRA` "atual"), a cadeia é a da 2.24: [config/ff3/v2_24_pacote.json](../../config/ff3/v2_24_pacote.json). As decididas ficam ligadas em [config/ff3/v2_25_pacote.json](../../config/ff3/v2_25_pacote.json).

| chave | etapa | regra |
|---|---|---|
| `QUANTIDADE_IMPOSSIVEL_CONTRA_FRE` | e02 | (a) ITR/DFP com quantidade impossível diante do FRE entregue até ele (escala 10^k, cópia da outra espécie, capital em reais no campo de quantidade) não é usado na espécie |
| `REGRA_A_DUAS_PASSADAS` | e02 | (a) o FRE de comparação não pode ter caído numa primeira triagem |
| `REGRA_A_POTENCIA_BRUTA` | e02 | (a) só medição: a potência de 10 que vem só de um evento exige o evento sozinho (desligada na 2.25) |
| `B2_REFERENCIA_ANTES_DA_APROVACAO` | e02 | (b) na triagem, o documento seguinte com referência anterior à aprovação do capital do FRE não julga o FRE |
| `B2_VIZINHO_CONCORDANTE` | e02 | esse documento seguinte, quando concorda com o FRE (até 2x), mantém o FRE |
| `VERSOES_RAD` | e02 | (d) mecanismo A: as versões vigentes do FRE/ITR/DFP que os dados abertos não guardam vêm dos trechos conferidos do RAD (`rad_versoes`); a rodada para se faltar algum |
| `RAD_NA_PRINCIPAL` | e02 | as versões do RAD também fora da contemporânea (desligada na 2.25) |
| `ZERO_E_PASSO` | v2_06 | (a) âncora zero é passo para zero (espécie extinta); na 2.24, a âncora zero era descartada |
| `ZERO_REGRA` | v2_06 | qual zero vale: "i" (decidida), só quando o mesmo documento traz a outra espécie positiva |
| `REINICIO_COM_TESTES` | v2_06 | o reinício depois de um zero passa pelos testes dos outros ramos |
| `FRE_TODA_HISTORIA` | v2_06 | (b) o FRE vale como âncora em toda a história; na 2.24, só antes do primeiro ITR/DFP |
| `PORTAO_FRE_CONFIRMADO` | v2_06 | (b) depois do primeiro ITR/DFP, o FRE só muda a série se a âncora seguinte o confirmar |
| `ANCORA_NA_DATA_EX` | v2_06 | (c) ITR/DFP que já está na base posterior a um evento entre a referência e a entrega passa para a data ex |
| `CAPITAL_EM_REAIS_IGNORADO` | v2_06 | (d) ITR/DFP com o capital social em reais no campo de quantidade é ignorado |
| `ITR_CONTRA_FRE_ZERO` | v2_06 | espécie com todos os FREs zero e ITR/DFP positivo em pelo menos metade: vale o ITR |
| `EMPATE_ITR_ANTES_DO_FRE` | v2_06 | âncoras na mesma data em ordem de fonte (ITR/DFP, FRE, B3), como no e04 |
| `FRE_DESMENTIDO_PELO_SEGUINTE` | e02 | o FRE que muda a quantidade (diferença de alguma espécie acima de 0,5% do total de ações) fica fora, com a data da prova (`acoes_docs_fre_desmentido`), quando o primeiro ITR/DFP entregue até 200 dias depois, com referência igual ou posterior à aprovação do capital no 17.1 e à entrega do FRE, repete a quantidade antiga e não o FRE. Um ITR/DFP com referência entre a aprovação e a entrega que repete o FRE o confirma; escala de mil não desmente; balanço que, somado à própria tesouraria, dá o FRE (0,01% do total) confirma; balanço igual ao FRE vezes o fator dos eventos de ações com data entre a referência do FRE e a entrega do balanço confirma (N3); FRE sem data de aprovação fica. O documento anterior não é outra versão do mesmo FRE (mesma aprovação e quantidade). O FRE que repete, com a mesma aprovação, a quantidade de um FRE já desmentido por prova entregue antes dele fica fora desde a entrega (`causa` repete_fre_ja_desmentido), salvo se o ITR/DFP seguinte o confirmar. Evento de ações entre o documento anterior e a prova que explica o FRE (FRE = anterior x fator, 0,5%) impede o desmentido. Na contemporânea vale em cada corte o registro da cadeia principal: o FRE desmentido não vale em mês nenhum, e a linha grava `fre_desmentido_data_prova` e `fre_desmentido_prova_posterior` (cartão de 20/12/2026 14:00 UTC, "Fora também antes, com a data"); o FRE cuja prova bate com ele somados os aumentos/reduções registrados entre a entrega e a referência da prova (0,01% ou 1.000 ações) não é desmentido, e o FRE que repete número desmentido e é confirmado depois vale desde a entrega; os dois, com `fre_data_confirmacao` e `fre_confirmacao_posterior` (`acoes_docs_fre_confirmado_depois`); as marcas valem só na linha em que o FRE seria o documento usado: prova posterior quando o FRE é um dos que só o registro da principal tira no corte vigente (`acoes_docs_fre_desmentido_so_pela_principal`: o registro do próprio corte não o tiraria) e a seleção da âncora, com os FRE que só a principal tira, o escolhe em alguma espécie; confirmação posterior quando a âncora é o próprio FRE (N4); a âncora que é um FRE que o registro do próprio corte tiraria e a principal mantém (prova depois retificada: 008672 08/2022) leva `fre_mantido_por_informacao_posterior` e `fre_data_informacao_posterior`, a entrega da última versão da prova ou, sem retificação identificada, a data da confirmação (FRE confirmado depois) ou o primeiro corte seguinte em que o registro do corte já não tira o FRE (`acoes_docs_fre_mantido_so_pela_principal`); ITR/DFP com alguma espécie tirada por reapresentação, descarte documental ou quantidade impossível não entra na comparação (cartões do Heitor de 20/12/2026, "Fora se o seguinte desmente" e "Só balanço depois da entrega") |
| `QUADRO_ANTES_DO_FLUXO` | e02 | o FRE cujo quadro 17.1, aprovado antes de um aumento ou redução registrado até a entrega, repete a quantidade do documento anterior vale na véspera do primeiro fluxo, datado como na projeção (a data mais antiga entre os FRE que informam o mesmo aumento): a projeção para trás não desconta um aumento que o quadro não inclui. Não se aplica se o fluxo zera a quantidade ou se a quantidade dele é o total de ações de outro FRE posterior, não menor que o quadro, e quadro + aumento não aparece em nenhum documento entregue até o corte com referência até 800 dias depois do fluxo (total no campo do aumento) (cartão do Heitor de 20/12/2026, "Não subtrair") |
| `FLUXO_DATA_E_ENTREGA_DO_MESMO_FRE` | e02 | o aumento informado por mais de um FRE (mesma quantidade, datas a até 400 dias) fica com a data mais antiga e a entrega do FRE que informa essa data; desligada, a entrega mais antiga do grupo, de outro FRE, antecipava a data (002437 12/2010: deliberação de 11/01/2011 só no FRE de 28/05/2012; revisão do PR 117, M3) |
| `FRE_SO_O_AUMENTO` | e02 | com `FRE_DESMENTIDO_PELO_SEGUINTE`: o FRE que informa só o aumento no lugar do total (a quantidade é a de um aumento/redução registrado com data até a entrega do FRE, 0,5%) fica fora como desmentido quando o ITR/DFP seguinte é o anterior (último documento com referência até a data do fluxo) + esse fluxo; causa `fre_informa_so_o_aumento`, data da prova = a mais tardia entre o ITR/DFP e o FRE que registra o fluxo (cartão do Heitor de 20/12/2026, "Fora, com a data da prova") |
| `TESOURARIA_BASE_DAS_EMITIDAS` | e02 | no ITR/DFP com evento de ações entre o balanço e a entrega, a tesouraria fica na base (antes ou depois do evento) que o `alinhar_base` provou para as emitidas do mesmo documento; sem essa prova, fica na data do balanço (origem `data_do_balanco_sem_prova_nas_emitidas`). O FRE segue a comparação com o documento anterior. Motivo: as duas quantidades vêm do mesmo quadro e da mesma data, e a tesouraria muda com recompras e cancelamentos (020842 DFP 53954 de 31/12/2015) (cartão do Heitor de 20/12/2026, "A mesma base das emitidas") |
| `ANTECIPADO_PELA_QUANTIDADE` | e02 | documento sem evento entre a referência e a entrega, entregue até 120 dias antes da data ex de um evento de ações, cuja quantidade é a de um documento dos 400 dias anteriores (entregue até ele) vezes a razão do evento, a 1%, e não a mesma quantidade (a busca para, sem marcar, no primeiro documento mais recente que já traz a mesma quantidade, a 1%: aumento de capital real que coincide com a razão, 000094; ITR desatualizado, 021490), já está na base nova: base `pos_evento_antecipado_pela_quantidade`, vale na véspera da data ex dividido pela razão e não prova a base antiga para os seguintes. Com `TESOURARIA_BASE_DAS_EMITIDAS`, a tesouraria do ITR/DFP antecipado segue as emitidas. Pega o FRE que atualiza a quantidade sem atualizar a data de autorização do 17.1 (025399 FRE 141742) (cartão do Heitor de 20/12/2026 23:58 UTC, "Tratar como já na base nova") |

O `e02_documentos_acoes.py` e o `v2_06_acoes.py` do pacote são os do FF3 2.25. O que mudou em relação a eles está inteiro em [tests/ff3_desvios_2_25.diff](../../tests/ff3_desvios_2_25.diff), que o teste cobra: as chaves das regras que não tinham chave no FF3 e uma correção. No `v2_06` da 2.25, a linha que guarda os eventos inferidos por salto de preço ficou dentro do `if pre_conf` (erro de recuo): `eventos_inferidos` só guardava as espécies do `itr_contra_fre_zero`, e a tesouraria deixava de andar com os demais eventos inferidos. Ela volta para o `if inferidos`, como na 2.24. O teste também roda o `serie()` da 2.24 e o do pacote, com as regras desligadas, em 3.000 casos sintéticos, e cobra o mesmo resultado.

A regra `VERSOES_RAD` só roda com a coleta do RAD fechada. Os arquivos que fecham a coleta são curados e ficam versionados em [versionado/insumos/ff3/rad_conferencia](../../versionado/insumos/ff3/rad_conferencia/sem_quadro_conferidos.csv). A chave `rad_conferencia` da configuração aponta para essa pasta, com caminho relativo ao checkout:
- `conferencia_coleta.json`: o sha256 da lista e do `trechos.csv`;
- `sem_quadro_conferidos.csv`: os documentos sem quadro de capital emitido, cada um com a causa, conferidos em 14/12/2026 por máquina e à mão.

Três decisões de 14/12/2026 valem aqui:
- Um FRE que só preenche o campo do capital autorizado vale como ações emitidas se outro documento da companhia confirmar a mesma quantidade, a 0,5%, entregue até 400 dias antes ou depois (cartão das 08:22 UTC). Sem essa confirmação, fica fora com a causa.
  - Desde a revisão independente de 15/12/2026, um mesmo documento confirma todas as espécies. A espécie positiva tem de bater a 0,5%, e a zerada ou vazia tem de vir zerada ou vazia também.
  - Conta como outro documento qualquer um que a cadeia usa: FRE e ITR/DFP dos dados abertos, do RAD e das coletas do ENET. Cada um entra pela linha de capital que a cadeia escolhe, e não pela linha que bate.
  - O registro (`acoes_docs_versoes_rad`) grava qual documento confirmou, a data, as quantidades e se ele é posterior ao FRE.
  - Decisão do Heitor (cartão de 15/12/2026, 15:19 UTC): "Só sem documento contrário no meio". A confirmação não vale se um documento com capital emitido, entregue entre o FRE e o que confirma, traz quantidade diferente. Nesse caso, vale o confirmador mais próximo sem contrário no meio; se não houver nenhum, o FRE fica fora com a causa `so_capital_autorizado_documento_contrario_no_meio`.
- Um documento que o próprio RAD não entrega fica fora com a causa `documento_quebrado_no_rad`.
- O ITR do formato pequeno do RAD é lido como o trecho literal.

A primeira rodada da 2.25 usou uma declaração larga, por pastas ([config/ff3/insumos_v2_25_largo.csv](../../config/ff3/insumos_v2_25_largo.csv)), com `--so-registrar`. Com ela, um arquivo apagado de dentro de uma pasta declarada passa sem aviso. Foi o que aconteceu em 15/12/2026: a limpeza do PC tinha apagado a COTAHIST de 2010 e de 2023, e a cadeia rodou sem os dois anos.

Desde a rodada definitiva de 15/12/2026, a declaração é arquivo a arquivo ([config/ff3/insumos_v2_25.csv](../../config/ff3/insumos_v2_25.csv)). Ela é a saída do `declarar` (18.941 arquivos com sha256 e bytes). A única exceção é a coleta do RAD, que entra como uma linha de pasta, porque o e02 confere a lista e o `trechos.csv` pelo [conferencia_coleta.json](../../versionado/insumos/ff3/rad_conferencia/conferencia_coleta.json). Uma rodada nova para na etapa `insumos` se faltar um arquivo ou se o sha256 dele mudar.

## Uso

```powershell
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -m marketdata ff3 config/ff3/v2_24_pacote.json plano
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -m marketdata ff3 config/ff3/v2_24_pacote.json insumos
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -m marketdata ff3 config/ff3/v2_24_pacote.json cadeia
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -m marketdata ff3 config/ff3/v2_24_pacote.json conferir
```

`cadeia --desde <etapa>` retoma do meio. `conferir` compara cada tabela gravada com a mesma tabela da rodada de referência (`referencia.camada` e `referencia.dados`) pelo sha256 de conteúdo exato do FF3, que não depende da ordem das linhas. Uma tabela que só difere nos floats depois do 12º algarismo significativo conta como igual e fica listada à parte (`igual_12_algarismos`). Na prova de 13/12/2026, a `base_diaria` e a `base_mestre_diaria` saíram assim: o fator de ajuste de 8 papéis difere da 2.24 no último bit (1e-15), com o mesmo script, os mesmos insumos na mesma ordem e o pacote igual entre execuções. O ambiente da camada da 2.24 não foi registrado. O resultado fica em `<saída>/conferencia/` (`tabelas.csv` e `resumo.json`, com `tudo_ok`). Depois dele, `linhas` lista, para cada tabela diferente, as linhas que só estão no pacote e as que só estão na referência (`<saída>/conferencia/linhas/` e `linhas.csv`): é a base da prova linha a linha das regras da 2.25, em que cada linha diferente precisa de uma causa.

Na 2.24, o `run_all.py` inteiro (125 passos) levou cerca de 30 minutos no PC, e a cadeia é uma parte dele. Siga as [regras de memória](ORGANIZACAO.md): uma rodada por vez, nunca durante outra rodada, e a saída em `C:/motor_execucoes`.
