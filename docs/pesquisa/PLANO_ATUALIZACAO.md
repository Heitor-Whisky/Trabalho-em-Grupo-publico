# Replanejamento: atualização, mercado, higiene e pendências

## Situação

- **Blocos 0, 1 e 2:** feitos.
- **Bloco 3, em 31/10/2026:** `atualizar` reproduz a v17 com as entradas dela: 3.057.411 células do PIT e 3.324.531 do reapresentado, nas 429 companhias, sem diferença. Em 2h51 de relógio, com retomada. A regeneração responde por cerca de 80% do tempo.
- **Bloco 4, em 01/11/2026:** prova principal aprovada. Do estado até 2026-07-31, o incremental deu a v17 em 3.057.411 células do PIT e 3.324.531 do reapresentado, sem diferença, e `pit_no_rewrite` conferiu 3.014.004 células sem reescrita. Levou 2h06 contra 2h38 da rodada completa, com 267 companhias recalculadas e 162 reaproveitadas, o pior caso. Faltam dois incrementos iguais a um e a medida com cerca de 20 companhias.
  - **Estado de corte:** `--ate 2026-07-31` levou 2h38 e guarda as assinaturas. Essa rodada ainda tem os 284 documentos no reapresentado, sem contas: o corte não alcançava esse arquivo. Corrigido no preparo. Não afeta a prova, porque toda companhia com documento retido é recalculada.
  - **Caminho da safra real:** `atualizar preparar <rotulo> --safra <pasta> --a-partir <anterior>`. A partir dos ZIPs guardados, refez os 274 documentos com as contas dos seis estágios idênticas às da v17. No motor, um piloto de 22 companhias, com as mais delicadas para esse teste, deu 169.812 células do PIT e 183.327 do reapresentado sem diferença.
  - **Safra inteira, em 01/11/2026:** nas 429 companhias, o caminho da safra levou 2h03. Em valor e situação, diferiu da v17 em 59 células do PIT e 87 do reapresentado, todas em duas companhias dos 10 documentos de pacotes do RAD, que os ZIPs não têm mais. Em origem, a referência 2026-06-30 das 10 companhias passa a vir da versão 2: 1.590 células do PIT e 1.814 do reapresentado, com a data de conhecimento 1 a 15 dias depois em 9 delas. Tirados esses 10 documentos da v17, as entradas das 10 companhias são iguais às da safra nos seis estágios, então não há outra causa. `pit_no_rewrite` conferiu 3.014.004 células sem reescrita. Detalhe em `conferir_safra_inteira.py`.
    - **Smart Fit, 59 células do PIT:** a versão 1 trouxe a receita individual na coluna consolidada do trimestre, e a versão 2 corrigiu no dia seguinte. A v17 lê a versão 1. Ver a limitação em `PENDENCIAS_PROXIMA_VERSAO.md`.
    - **Renova, 87 células do reapresentado:** a versão 2 é de 28/08/2026, depois do corte de 24/08/2026 fixado só para esta prova. Numa safra real, o corte é a data do download.
    - **Comparação mais estrita:** `atualizar comparar` olhava só valor e situação, e a diferença de origem só apareceu ao conferir à mão. Agora ela conta também data de conhecimento, documento, versão e componentes.
  - **Dois incrementos, em 01/11/2026:** de 2026-07-31 a 2026-08-14, com 267 companhias, em 2h14, e dali às entradas da v17, com 11 companhias, em 26 minutos. O fim da cadeia é igual à v17 nas 3.057.411 células do PIT e 3.324.531 do reapresentado, agora também em origem, e `pit_no_rewrite` passou nos dois passos. Com isso, o Bloco 4 está fechado. A medida prevista com 20 companhias foi feita com 11: um dia antes do corte escolhido já seriam 62. `replay_final` é a base do Bloco 7. O guia é [ATUALIZACAO.md](../operacao/ATUALIZACAO.md).
  - **Corte do reapresentado:** `snapshot_cutoff` entra em cada linha do reapresentado e passa a ser a data da safra. Quando ele avança, as etapas do reapresentado rodam inteiras, cerca de 1h30, e as do PIT seguem reaproveitando.
  - **Arquivo de controles:** o conjunto de linhas da v17 é a soma das regras de cada versão desde a v12, e nenhum filtro o refaz. Nos 274 documentos, as linhas em comum são idênticas e toda linha em que um controle teve efeito está na v17. A regra nova guarda as contas das equações e toda linha com efeito. O critério é a célula do motor, não o conjunto de linhas.
- **Bloco 5, fechado em 02/11/2026:** `atualizar publicar` faz o release vivo com o mesmo `panel_release.deliver` da v17, que está no fecho do motor e não foi alterado. Refeito com as rodadas de `replay_final`, ele dá a entrega da v17 (`conferencia_release_vivo.json`). A fila de curadoria tem seis detectores, e cada um acha o caso real de que nasceu. As páginas Ficha e Triagem têm o seletor de release, conferido no navegador, e `fontes cvm` baixa a safra com o cadastro, de onde sai a proposta de companhias novas. A safra real de 02/11/2026, com 34 documentos, levou 1h51 sobre `replay_final`, com `pit_no_rewrite` limpo. Ela mostrou que o corte do reapresentado em movimento muda 5 companhias sem entrada nova, e a publicação passou a aceitar isso só nas colunas do reapresentado. O release montado tem 19.262 linhas e passou nas duas conferências, sem registro. O bloco levou 2 dias.
- **Bloco 6, fechado em 02/11/2026:** revisão independente com 30 agentes em três frentes. Foram 39 achados únicos, e 16 se confirmaram depois de um verificador tentar refutá-los. Nenhum era de severidade alta. Os 16 foram corrigidos, e a v17 ganhou errata para o ATMP3, o CYRE4 e o Clark-West do par ampliado × mercado. Os 16 sem verificação que restam estão em PENDENCIAS §0j. A publicação agora roda `pit_no_rewrite` contra o próprio release anterior. Pela regra de inclusão corrigida, passa a sucessora da Brisanet (027693), que pede decisão de sucessão. Relatório em `data/audits/revisao_bloco6_20261102`.
- **Bloco 7, preparo e ensaio geral, de 03 a 05/11/2026:** a publicação passou a dar à companhia nova a linha da planilha de referência e a marcá-la pela seleção da rodada (c1250701), e o roteiro do dia está no guia. O ensaio executou esse roteiro com a safra de 04/11/2026, do download à publicação montada sem registro: rodada completa de 430 companhias em 2h53, `pit_no_rewrite` limpo contra a v17, mudanças só nas companhias esperadas, a 027693 na tabela de companhias e na Ficha, e as duas conferências do release aprovadas. Detalhe em `data/audits/bloco7_ensaio_20261104/conferencia_ensaio.json`. A atualização real começa depois do prazo do ITR do 3T26 (14/11/2026), com rodada completa.
- **Bloco 7, fechado em 25/11/2026:** primeiro release vivo registrado, `bloco7_1`, hoje o `latest`. A safra de 24/11/2026 trouxe 311 documentos, 287 deles do ITR 3T26, em 290 companhias. A rodada completa `bloco7` parou duas vezes na junção do reapresentado por memória. A causa era uma thread do Polars por núcleo, e agora a rodada usa 4 (`update.RUN_ENV`). Na fila de curadoria, o ITR 3T26 da Celgpar, em liquidação, veio com o formulário zerado e entrou com 54 zeros. Pela decisão D4/D11 da v17, o pesquisador mandou corrigir antes de publicar. A regra foi para `versionado/live/regras_curadas.json`, e o incremental `bloco7_1` recalculou só a Celgpar em 21 minutos. O `bloco7_1` tem `pit_no_rewrite` limpo contra a v17 (3.057.411 células), 19.537 linhas, 430 companhias e 308 chaves novas, e é idêntico ao `bloco7` fora da Celgpar. O `bloco7` não foi registrado. Detalhe em `data/audits/bloco7_ensaio_20261104/conferencia_bloco7_1.json` e no guia.

- **Bloco 8, 8.0 em 26/11/2026:**
  - **Sub-etapas:** o bloco foi dividido em sub-etapas, com três decisões do pesquisador: o calendário, a capitalização construída aqui e as janelas da Brisanet em todas as datas.
  - **Inventário:** classifica os 53 insumos da formação e da base v17. A capitalização é o único insumo derivado que veio de fora do repositório: é do projeto irmão FF3 v2.23.
  - **Receitas:** as cinco que saíram da árvore na limpeza de 24/10 foram restauradas do git.
  - **Controle antes:** a formação e a base da v17, refeitas pelo código atual, dão a entrega. Na formação, 7 dos 10 arquivos saem iguais; na base, 67 dos 70. As diferenças restantes estão numa lista fechada de causas conferidas: ordem, caminho, identidade do código e o `vif` no último dígito.
  - Detalhe em `versionado/audits/bloco8_20261126/LEIA_ME.md`.
- **Bloco 8, 8.1 em 26/11/2026:**
  - **Emenda:** `marketdata/live/market.py` constrói a extensão dos insumos de mercado (séries B3, volumes, Yahoo, suplementares, candidatos) pela regra de cada receita. O arquivo da v17 vem primeiro, sem mudança, e a extensão é posta no nível dele.
  - **Prova:** cortados em 30/06/2026 e estendidos até 01/10 com as fontes brutas da v17, todos os insumos dão o trecho da v17 (maior diferença real 6,3e-13). As duas configurações da v17 saem byte a byte do gerador.
  - **Fila:** RIAA3 e SAUD3 trocaram de código antes do corte, com ISIN novo, e as séries B3 da v17 pararam no código antigo. Elas vão para a curadoria da 8.4 e da 8.5.
- **Bloco 8, 8.2 em 26/11/2026:**
  - **Safras:** `fontes b3` (COTAHIST e eventos dos 492 códigos) e `fontes yahoo` (360 símbolos) estão em `marketdata/live/market_sources.py`. As safras de 26/11 vão até 25/11/2026. O NEFIN não mudou e ainda termina em 08/09/2026.
  - **Sobreposição até 01/10:** COTAHIST, CDI e NEFIN iguais.
    - Eventos: 1 JCP revisto (PNVL, +0,04%) e 4 grupamentos que a B3 não publica mais.
    - Yahoo: igual dentro do ruído do provedor, exceto o dividendo de 30/04/2026 do CPFE3, que o Yahoo mudou contra o valor da B3. EMAE3, EMAE4 e RAIZ4 perderam o histórico.
    - O trecho de 01/07 a 01/10, refeito com as fontes novas, difere da v17 só na PNVL (1,8e-5).
  - **Decisão do pesquisador (26/11/2026):** congelar e emendar. O passado da v17 não muda com a safra; as revisões da fonte ficam listadas em `versionado/audits/bloco8_20261126/LEIA_ME.md`, sem aplicação.
- **Bloco 8, 8.3 em 26/11/2026:**
  - **Capitalização:** a cadeia do FF3 é muito maior que o previsto (cerca de 2.700 linhas, mais o FRE e as recuperações curadas).
  - **Decisões do pesquisador:**
    - os sinais de 30/09 usam o arquivo congelado da v17, com a curadoria estendida a 2026-09;
    - em janeiro, a capitalização nova sai do FF3 v2.23 rodado nas safras novas, o que substitui a decisão de construí-la aqui;
    - a prova cobre os últimos 12 meses.
  - **Curadoria de setembro:** 28 companhias triadas; 1 correção (Schulz, classe PN fora da soma). A Tenda fica pendente das notas do ITR 2T26.
- **Bloco 8, 8.4 em 26/11/2026:**
  - **Símbolos:** a pasta `versionado/research/simbolos_bloco8_20261126` tem os candidatos com a 026085 até 04/12/2024 e a 027693 desde 05/12/2024, as janelas com o ATMP3 e o CYRE4, e as datas dos símbolos até 25/11/2026.
  - **Release `bloco8_1`:** o painel do `bloco7_1` byte a byte, com esses símbolos (`atualizar mercado`). As errata do ATMP3 e do CYRE4 e o BRST3 da 027693 têm resposta no release vivo.
  - **Herança:** um release contábil novo herda os símbolos do anterior, e não volta aos da v17.
- **Bloco 8, 8.5 em 26/11/2026:**
  - **Formação viva:** vai até 30/09/2026 sobre o painel do `bloco8_1`, com os insumos emendados de `versionado/research/mercado_vivo_bloco8_20261126`. São 299 linhas em 30/09, 224 com instrumento, nenhuma com retorno.
  - **Trava:** contra a v17, nas formações até 30/06, só com as causas Brisanet e painel do Bloco 7, mais o caminho do insumo. A causa do painel não estava na lista do plano e não muda nenhum valor PIT. A emenda não muda nenhum sinal.
  - **Decisões do pesquisador:** a Brisanet segue a regra D1 das outras sucessões (camadas em `versionado/research/formacao_viva_bloco8_20261126`), e dois downloads do RAD foram autorizados. Com eles, o JCP de 22/12/2025 da Brisanet entra como correção documental, e a Tenda é corrigida pela regra `campo_do_formulario_errado` (nota 17.3 do ITR 2T26).
  - **Fila:** a fila de curadoria do mercado tem 86 itens, quatro resolvidos; o resto pesa só no retorno de 30/09, em janeiro.
- **Bloco 8, 8.6 em 26/11/2026:**
  - **Camadas:** `marketdata/live/base.py` reproduz byte a byte as camadas da trilha da v17 (metadados, revisões conhecidas, regra B3, marcas) sobre as entradas da v17, e as refaz sobre a trilha viva (`versionado/research/base_viva_bloco8_20261126`).
  - **Base viva:** 11.771 observações e 353 companhias até 30/06/2026; as 299 linhas de 30/09 só com os sinais. Trava-mestra em três passos aprovada: só a Brisanet, a proveniência dos arquivos e as camadas vivas mudam células.
  - **Conferências:** `quality-gate` sem falha, kit igual à base, estudo de exemplo com a mesma leitura da v17.
  - **Deslistagem corrigida por decisão do pesquisador:** o cenário contava as janelas de 30/09, ainda sem vencer (`quality_flags.delisting_rows`, dentro do fecho). Com a correção, a v17 refeita é igual à v17.
  - **Release `bloco8_2`:** o `bloco8_1` com a base viva como linhas de formação (`atualizar base`), registrado como `latest`.

## Contexto

As Fases 0 a 6 do [plano do instrumento](PLANO_INSTRUMENTO.md) estão prontas sobre a v17. Este plano substitui as Fases 7 e 8 daquele documento e fecha as pendências adiadas das outras fases.

**Decisões do pesquisador (31/10/2026):**

1. Atualização incremental, mantendo a opção de rodada completa.
2. Tudo neste plano, inclusive preços, NEFIN, formação e base.
3. Dividir `estimation_preparation.py`.
4. Uma revisão independente pequena, antes do primeiro uso real.

**O que a medição mudou:**

| Fato medido | Consequência |
|---|---|
| Em 21 meses, 4 picos por ano com 230 a 280 companhias, e de 2 a 57 documentos nos outros meses | O incremental ganha pouco em temporada e muito entre elas. Precisa medir o ganho real, e a rodada completa continua sendo o caminho normal depois de cada pico |
| `run_id` cobre todas as entradas juntas (`derived_regeneration.py:187`), e qualquer documento novo invalida todas as companhias | O incremental precisa de assinatura por companhia, fora desse arquivo |
| A rodada completa leva cerca de 2h30 e já retoma por checkpoint | É o oráculo do incremental e o caminho de reserva |
| 284 documentos de 267 companhias depois de 2026-07-31, e o ZIP de 2026 está em `data/raw` | O teste de reprodução é viável sem baixar nada |
| 70 GB livres; rodada com cerca de 27 GB de staging; cache de 12 a 15 GB | Cabe, com piso de 25 GB livres e uma rodada pesada por vez |
| ITR do 3T26 por volta de 15/11/2026; retorno da formação de 30/09 só em janeiro de 2027; safra nova do NEFIN sem data | Três etapas dependem do calendário |

## Princípio da ordem

**A rodada completa vem antes do incremental, e o incremental só vale se der célula a célula o mesmo resultado.** Assim, a opção de rodada completa não é um extra: é a prova, e o caminho de reserva se o incremental falhar. Se o incremental reprovar, o programa continua atualizando pela rodada completa.

## Regras

- A v17 segue como âncora. Pesquisa fixa `release="v17"`, e o novo vive em `data/live/<data>/`.
- **Mudança de regra:** os Blocos 1 e 8 tocam código dentro do fecho de imports, por decisão do pesquisador. A reprodução exata da v17 passa a ser feita pela tag `v17-final`.
- Código novo fica em `marketdata/live/`, fora do fecho. `derived_regeneration.py` não muda: o pacote novo chama `_company_partition` e `_integrate_company_from_parts`.
- Suíte, depois leitura do resultado, depois commit e push, e CI até o fim, em comandos separados.
- Uma rodada pesada por vez, com testes parados durante ela. Staging em `C:/motor_execucoes`, com autorização para apagar.
- Em cada bloco com ponto de parada, mostro os números e sigo só se o critério passar.

## Blocos

| Bloco | Conteúdo | Trabalho | Máquina | Depende de |
|---|---|---|---|---|
| 0 | Pendências pequenas | Meio dia a 1 dia | — | — |
| 1 | Divisão da preparação e formação reproduzível | 1 a 2 dias | Minutos a 1 hora | — |
| 2 | Download datado e ingestão | 1 a 2 dias | Minutos | — |
| 3 | Rodada completa como comando, com reprodução | 1 a 2 dias | 2 a 3 rodadas de 2h30 | Bloco 2 |
| 4 | Incremental | 2 a 3 dias | 1 a 2 rodadas | Bloco 3 |
| 5 | Release vivo e fila de curadoria | 1 dia | — | Bloco 3 |
| 6 | Revisão independente pequena | Meio dia a 1 dia | — | Blocos 3 a 5 |
| 7 | Primeira atualização real | Meio dia | 1 rodada | ITR 3T26, cerca de 15/11 |
| 8 | Mercado e base viva | 2 a 3 dias | Cerca de 1 hora | Bloco 7; fecha em janeiro de 2027 |

Total: cerca de 9 a 14 dias de trabalho meu, sem contar repetições e o tempo das suas respostas. Com o Bloco 4 no fim da fila de risco, a atualização já funciona depois do Bloco 5.

## Bloco 0. Pendências pequenas

- Teste instável de `job_runner`: capturar a mensagem em repetição sob carga, e só corrigir com a causa provada.
- Tela Tarefas abrindo na configuração principal; `derivar_excel_v17.py` alinhado ou removido.
- `cli.py`: os 7 avisos de lint.
- Conferir o modo escuro e a Triagem final no navegador.
- Comando para o BCB (`sources/bcb/sgs.py`) e conector de renovação do NEFIN, com sha256 de cada safra.
- Decomposição generalizada para estudos, a partir de `decompor_v17.py`.

## Bloco 1. Higiene dentro do fecho

- **Dividir `estimation_preparation.py`** em módulos por responsabilidade, sem mudar comportamento. **Critério:** a preparação refeita dá a base v17 idêntica, conferida pela trava-mestra (`validation/delivery_lock.py`).
- **Formação reproduzível:** fixar a ordem de soma em `formation_panel.py`, hoje com variação de até 1e-12. **Critério:** duas execuções dão o mesmo sha256, e a diferença contra a v17 fica dentro de 1e-12.
- Regravar a política de identidade em `docs/operacao/COMO_FAZER_UMA_VERSAO.md`.

## Bloco 2. Download e ingestão

**Ponto de parada:** se a ingestão não reproduzir a v17, os Blocos 3 e 4 não começam.

1. `live/download.py`: pasta datada, sem sobrescrever, com sha256, por chamadas com caminho explícito ao `downloader`. Cada download vira uma safra: é assim que passamos a guardar as versões que a CVM apaga.
2. `live/ingest.py`: promover `treat` e `project` de `preparar_v11.py`, `append`, `released_documents` e os controles de `preparar_v16.py` e `preparar_v17.py`. Regra acumulativa: uma linha entra e nunca sai, e versão nova não apaga a anterior.
3. Detectar documento novo, sumido ou reversionado pelos índices dos ZIPs.

**Critério:** retirar os 284 documentos posteriores a 2026-07-31 das candidatas v17 e reingeri-los do ZIP dá as mesmas linhas nos três estágios, e os mesmos controles.

## Bloco 3. Rodada completa como comando

`python -m marketdata atualizar <config> --completa` junta o que hoje são scripts por versão (`rodar_v17.sh`, `copiar_e_comparar_v17.sh`): PIT, reapresentado e ICPC 09, reintegração, lacunas e `release-panel`, com retomada e o vigia de memória de `executar_limitado.py`.

- **Replay:** rodar com os documentos até 2026-07-31, depois com todos. O segundo estado tem de dar a v17 célula a célula (`comparar_v17_v16_2.py`, `compare_previous`). Piloto de 16 companhias antes (194 s).
- **Gate novo `pit_no_rewrite`:** célula de referência antiga só muda se era nula ou ficou disponível depois do corte anterior.
- Curadoria de cada documento continua aplicada pelos catálogos existentes.

## Bloco 4. Incremental

**Ponto de parada:** se não der o mesmo resultado da rodada completa, o incremental não é publicado, e a atualização segue completa.

- `live/update.py`, `python -m marketdata atualizar <config>` sem `--completa`.
- **Assinatura por companhia:** sha256 das linhas de contas, dos documentos e das regras daquela companhia, mais uma assinatura compartilhada de configurações, políticas e fecho de imports. Mudança compartilhada força a rodada completa, com aviso.
- **Cache:** as partições da última rodada completa, em `C:/motor_execucoes/cache_vivo`. Recalcula a companhia inteira, nunca um trimestre.
- **Sucessões:** companhia ligada a uma que mudou entra junto.

**Critérios:** do estado até 2026-07-31, o incremental dá a v17 célula a célula; dois incrementos dão o mesmo que um; o tempo é medido com 20 companhias e com 267. O guia diz quando compensa.

## Bloco 5. Release vivo e fila de curadoria

- Promover `gerar_colunas_e_conhecimento.py` e `gerar_tickers_b3.py` para `marketdata/live`, com as conferências `conferir_leitura.py` e `conferir_catalogo.py` rodando sobre qualquer release.
- `data/live/catalogo_live.json`, `Fundamentals("latest")`, seletor de release na interface e dossiês por release.
- **`curation_pending`:** linhas novas não têm nenhuma das regras feitas à mão. Saem marcadas, com fila gerada por detectores: `declared_scale_guard`, escala suspeita, `varrer_comparativos_zerados_v16.py`, quebra de FCO, e consolidado do período atual igual ao individual quando o comparativo difere, o erro da versão 1 da Smart Fit no 2T26.
- Companhia nova: proposta por cadastro, sem financeiras, com sua confirmação.

## Bloco 6. Revisão independente

Uma revisão de 3 frentes, com cerca de 15 a 30 agentes: atualização, kit de pesquisa, catálogo e a conferência de leitura. Só depois dela a atualização é usada de verdade. A partir daqui, o tamanho é informado antes.

## Bloco 7. Primeira atualização real

Depois de 15/11/2026, com o ITR do 3T26: download, escolha entre incremental e completa pelo critério do Bloco 4, gates, leitura da fila de curadoria com você e publicação em `latest`. A v17 continua intacta.

## Bloco 8. Mercado e base viva

- Renovar COTAHIST, Yahoo, eventos, CDI e NEFIN em safras datadas, na mesma regra de não sobrescrever.
- `formation` e `prepare-estimation` sobre o painel vivo, com configurações derivadas das da v17 e um mês de corte novo.
- **Critério:** com as entradas da v17, a cadeia reproduz a base v17. Com as novas, as linhas antigas só mudam com causa registrada.
- A base viva recebe nome próprio, com as linhas novas marcadas, e entra no kit de estudos.
- **Fechamento:** a formação de 30/09/2026 só tem retorno em janeiro de 2027. Até lá, a extensão cobre sinais e a formação de 2026-06-30 com janela completa. O fator do NEFIN depende de safra nova.

**Sub-etapas, decididas em 26/11/2026:**

| Etapa | Conteúdo |
|---|---|
| 8.0 | Inventário dos insumos e controle antes, a v17 refeita pelo código atual |
| 8.1 | Insumos derivados por comando em `marketdata/live/market.py`, por emenda; prova pelo trecho de 01/07 a 01/10/2026 refeito igual |
| 8.2 | Safras de mercado (B3, Yahoo, CDI, NEFIN) e medida da sobreposição; o pesquisador escolhe a regra do histórico antigo |
| 8.3 | Capitalização construída aqui, reproduzindo a da v17 |
| 8.4 | Símbolos da leitura (BRST3 da 027693, ATMP3, CYRE4) num release novo, `bloco8_1` |
| 8.5 | Formação viva até 30/09/2026, com trava contra a v17 e fila de curadoria do mercado |
| 8.6 | Base viva, com as camadas curadas congeladas e as linhas novas marcadas |
| 8.7 | Janeiro de 2027: retorno de 30/09 e sinais de 31/12 |

**Decisões do pesquisador:**
- **Calendário:** agora até os sinais de 30/09; o resto em janeiro.
- **Capitalização:** construída neste repositório pela regra do FF3 v2.23, com as correções curadas da v17.
- **Brisanet:** as janelas de `round20` valem em todas as datas. As linhas da 026085 depois de 04/12/2024 perdem o preço do BRST3, com causa, e a 027693 ganha as dela.

O plano original previa de 2 a 3 dias. Com a capitalização e as camadas da base, são de 6 a 9 dias agora e cerca de 1 em janeiro.

## Fica para você

- **Cópia no HD externo:** com `data/maintenance/inventario_20261031/copiar_acervo.py`, de preferência antes do Bloco 3.
- **Staging:** autorização para apagar a cada rodada.
- **Fila de curadoria:** decisões caso a caso, nos Blocos 7 e 8.

## Verificação

- **Blocos 0 e 5:** suíte, CI verde e páginas abertas no navegador.
- **Bloco 1:** trava-mestra sem célula sem causa contra a v17, e sha256 igual em duas execuções da formação.
- **Bloco 2:** igualdade das linhas dos 284 documentos, nos três estágios.
- **Blocos 3 e 4:** comparação célula a célula contra a v17, sem diferença sem causa; `pit_no_rewrite` limpo; dois incrementos iguais a um.
- **Bloco 6:** achados confirmados corrigidos antes do Bloco 7.
- **Bloco 7:** `conferir_leitura.py` e `conferir_catalogo.py` sobre o release novo, e valores amostrados contra o documento da CVM.
- **Bloco 8:** reprodução da base v17 pela cadeia nova, antes de usar entradas novas.

## Fora deste plano

Financeiras, execução agendada sem supervisão e edição da v17.
