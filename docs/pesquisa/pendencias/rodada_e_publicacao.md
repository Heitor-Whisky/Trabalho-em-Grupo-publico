# Rodada5, publicação por regra e curadoria do motor

Parte das [pendências abertas](../PENDENCIAS_PROXIMA_VERSAO.md). Seções 0r, 0n, 2 e 3.

## 0r. Rodada5 e a publicação por regra (11-12/12/2026)

- Rodada inteira rodada5 (11/12/2026, master e1ca0abb, safra 20261124): comparação com a rodada4 em [pc/parte_r5](../../../versionado/audits/conferencia_20261209/pc/parte_r5/LEIA_ME.md), origem das células sem marca em [parte_r5b](../../../versionado/audits/conferencia_20261209/pc/parte_r5b/LEIA_ME.md) (conflito de rotas de 08/12, que não deixa chave no JSON).
- Recibo por causa (cartão de 11/12/2026): arquivos de regra com `marcas` e `causas` em `versionado/live/regras_release` (ver o LEIA_ME de lá); a montagem de ensaio passa todas as travas ([parte_r5e](../../../versionado/audits/conferencia_20261209/pc/parte_r5e/LEIA_ME.md)). A rodada5 foi promovida em 12/12/2026.
- **Limite aceito:** 025704 1T20 com receita trimestral negativa pela regra do acumulado contraditado, que um documento posterior contradiz ([parte_r5c](../../../versionado/audits/conferencia_20261209/pc/parte_r5c/LEIA_ME.md)). A entrada de `ebitda_disclosed_ttm_restated` no dicionário vem das regras de release.
- Caminhos nos manifests (12/12/2026, mapa de dependências do PC): o recibo da release (`release.json`) passa a nomear a rodada pelo rótulo, os documentos pelo sha256 e os relatórios das conferências relativos à pasta da release; a configuração do `deliver` lê os arquivos da rodada relativos a `<rodada>/publicacao`; os manifests da formação e da base gravam os insumos relativos à raiz do projeto (`marketdata/utils/paths.py`), o que muda a assinatura da base uma vez. Ficam absolutos até a próxima rodada inteira, porque estão no fecho de imports da rodada: `previous_delivery` e `previous_gap_cells` (o `deliver` só resolve a partir da pasta da configuração) e os insumos do manifest da reintegração (`reintegrate_panel.py`). As cadeias de base que leem `manifest["inputs"]` de uma base antiga precisam normalizar as duas formas.

## 0n. Motor vivo: curadoria e ordem do preparo (05/12/2026)

- **Estado da curadoria.** A fila passa de um release ao seguinte (`curation.carry`), pelas regras decididas pelo pesquisador em 05/12/2026: `linha_nova` não passa adiante; o achado se encerra quando o documento sai das entradas do release, por versão nova do mesmo demonstrativo ou por `versoes_fora`; `escala_suspeita` revisada sai da fila, e esse detector, que relê o painel inteiro, não é carregado; a `v10d_ticker` sai junto com a coluna `ticker`. A publicação para com fila anterior registrada e ausente em disco, e com dois `ttm_policy_sha256` numa visão.
- **Registro de decisões preenchido em 05/12/2026.** `versionado/live/curadoria_decisoes.json` tem 11 decisões `revisado_sem_mudanca`, lidas na fila do `bloco7` (linha 67 de `ATUALIZACAO.md`), com as chaves copiadas da fila publicada do `bloco7_1`, que é a mesma menos a Celgpar. Os 7 da `bloco8_3` são as mesmas chaves, porque a fila foi copiada, e não pedem entrada própria. A Celgpar 3T26 virou regra (`MECHANICAL_ZERO_WINDOW_162684_*`), mas fica fora do registro: a fila do `bloco7`, a única que a tinha, não está mais no PC, e a chave não pode ser copiada. A frase do 2T26 em `ATUALIZACAO.md` foi refeita com o pareamento pela janela.
- **Ordem das linhas novas e a 025070.** Nas rodadas 2, 2b e 3, as mesmas linhas da 025070 em outra ordem mudaram o texto e os hashes do `calculation_json`, sem mudar valor. Agora o preparo ordena só as linhas novas (`canonical_id` nas contas, `document_key` nos documentos) e as antigas continuam conferidas byte a byte, então a v17 não muda. O `canonical_id` é um sha256: a ordem é fixa, mas intercala documentos. Na primeira rodada com a correção, o `calculation_json` das companhias com documento novo pode mudar de texto uma vez. Confirmar no próximo preparo real que nenhum valor depende da ordem.
- **Aberto, menor, sem efeito em valor:** `_ttm_guard` compara só `accepted_quarters` dos contratos copiados; `comparability_policy_sha256` e `scope_policy_sha256` não têm conferência depois da rodada, embora a exportação recuse misturá-los. Fica para depois da Base 4.0, porque o módulo está no fecho de imports da rodada.

## 2. Cadeia e curadoria que continuam

- **Casos documentados de `versionado/audits/v15_20261024/c2/casos_pendentes.json`:** TIM 1T24 (resolvido pela B3), Locamerica 2015 e
  CELGPAR 2022 (ausências justificadas) e Americanas 3T21 (total do FCO ausente do formulário; ausência justificada, com a opção de
  código registrada). O LEIA_ME da base lista também o PL ambíguo da Viver e da CBA como ausência justificada.
- **Marcas por linha das regras B1–B11 na base:** a rolagem das pontas (B2) tem marca na base; as demais regras ficam nas trilhas
  do painel e não viram marca na base.

## 3. Decisões abertas do pesquisador

Nenhuma aberta. A **B5** (rota acumulada do documento corrente, `route_disagreement_action`) foi **encerrada como não adotada** em
30/10/2026: no piloto da v15, a rota bateu com o reapresentado em 8 de 81 células (a v14.1 em 55; evidência em
`versionado/audits/v15_20261024/piloto/b5_guarda_comparativo.json`). As 1.503 células de TTM com rotas divergentes ficam com a soma aceita;
a v17 acrescenta marca e cenário e corrige a documentação.

## Estrutura (fase C, 13/12/2026)

- **Mercado vivo sem script de rodada antiga.** A tarefa C1 tirou do master os scripts do Bloco 8 (`versionado/audits/bloco8_20261126`, na tag `arquivo-pre-c1`). A base e a formação já saem do comando `cadeia-base`; a fila de curadoria do mercado (`formacao/fila.py`), a sobreposição (`sobreposicao.py`) e a prova da extensão (`prova_extensao.py`) não estão no pacote.
  - Em 23/12/2026 a montagem e a fila entraram no pacote (`marketdata/live/mercado_estendido.py`). A sobreposição e a prova da extensão (`sobreposicao.py`, `prova_extensao.py`) ficam na tag: provaram uma vez as contas de `marketdata/live/market.py`, que não mudaram. Rode-as de novo se essas contas mudarem, inclusive para estender séries na fórmula `canonical`.
- **Catálogo da v17.** `ENTREGA_FINAL/catalogo.json` cita insumos da v15 e da v16 que saíram do master (C1). O catálogo é registro da v17; a reprodução exata vem da tag `v17-final`, e `scripts/verificar_clone.py` lista esses insumos como ausentes num clone do master.
- **A cadeia-base não pega o `pesado.lock`: feito em 23/12/2026.** `formation`, `prepare-estimation` e toda etapa da cadeia menos o preflight seguram a trava enquanto rodam, com `--esperar` para aguardar a vez (`conferencia.na_vez`). Falta medir a memória da etapa `camadas` no PC.
- **Cadeia da rodada5_base depende de saída no Drive.** Em 13/12/2026 (C6) `C:/motor_execucoes/vivo_rodada4` foi apagada do PC depois de conferida no Drive (4.916/4.916 por sha256; `G:/Meu Drive/backup_mestrado/saidas_20261213/`). `config/cadeia_base/rodada5_base*.json` citam essa pasta em `rodada_anterior`: refazer a cadeia da rodada5_base pede trazê-la de volta do Drive. A próxima base (sobre a rodada5) não precisa dela. Também ficou curta a folga de memória da etapa `camadas` (pico de 9,06 GB na prova do C1, 0,7 GB acima do vigia): medir antes da rodada inteira.

## Antes da base 4.1 (revisão do PR 154, 23/12/2026)

- **Procedência da saída no Yahoo depois da extensão (revisão do PR 156, B3).** O passo `mercado_estendido` não troca o insumo `sources`. Na janela que fechou, `exit_snapshot` e `exit_chart_sha256` dos símbolos do Yahoo apontam a captura anterior, que não contém o pregão da saída: valem só até o corte. A captura certa está em `fontes_extensao.csv`, na pasta da montagem. Levá-la às colunas de saída pede mudança no motor da formação.
- **Feito em 23/12/2026: a versão da base olha os passos próprios.** `versao.base_method` soma o método de `capitalizacao_nova`, `mercado_estendido`, `retornos_novos` e, desde 24/12/2026, `sinais_b3`, que a cópia grava em `partida.json`; o passo que a cadeia não liga herda o da anterior. O código é o que o manifest da tabela, o da montagem e o `codigo_da_rodada.json` da FF3 gravaram quando cada um foi feito; sem ele, o método é desconhecido e o X sobe. Rótulos, pastas da trava e as datas até onde o mercado vai não contam. Tabela, safra, registro e prova de linha são dado e ficam fora.
- **Feito em 23/12/2026: a partida da base 4.1 tem teste** (`tests/test_cadeia_duas_bases.py`). Ele achou paradas que também atingiriam a rodada6_base: o recibo da trava da rodada5_base tem outro nome (`trava_anterior`), e a procedência das 116 janelas já corrigidas pela B3 é o próprio arquivo de correções, que muda a cada base.
- **A linhagem da base 4.1 (29/12/2026).** `configurar-decisoes` grava a camada da linhagem da 4.0 com a dívida sem arrendamento (`base_decisoes/metadados.parquet`), que a cópia leva para a base. A cadeia da 4.1 compara as camadas dela, que já leem essa dívida e deixam de ler a dívida identificada, com as da cadeia da 4.0 no staging (`base_sinais/camadas`, sem a variável nova). A etapa `camadas` vai acusar essas linhas como novas ou retiradas sem causa. Antes da 4.1, ela tem de comparar com a linhagem que a base publicada levou.
- **O Gretl na conferência das decisões (revisão do PR 275, M1).** A coluna que a decisão pode mudar é aceita na exportação com qualquer valor. Falta comparar a exportação com a própria base principal, coluna por coluna.

## Depois que a Base 4.0 fechar: a publicação chama as conferências do pacote (25/12/2026)

`marketdata/live/release.py` está no fecho da rodada, então não mudou durante a rodada definitiva. A função `check` ainda roda `conferir_leitura.py` e `conferir_catalogo.py` da pasta de 31/10. O que muda, junto:

1. `check` recebe o nome da rodada e chama, em processo próprio, `python -m marketdata.live.conferir_rodada leitura <rodada> --release <pasta> --saida <relatório>` e o mesmo com `catalogo`. As chaves do recibo (`conferir_leitura`, `conferir_catalogo`) e os nomes dos relatórios ficam.
2. O nome da rodada chega a `_check_and_register` por `publish`, `with_market` e `with_base` (e pelos comandos de `atualizar`), porque o rótulo da base (`rodada6_base`) não é o da rodada. Rodada sem `config/conferencias/<rodada>.json` não publica.
3. Release só de painel tem de estar em `releases_sem_base` da configuração. Hoje a publicação aceita qualquer um e não diz que os múltiplos ficaram sem conferir.
4. `conferencias_instrumento` sai de `config/insumos.json`. Os scripts de 31/10 ficam, como registro da v17.
5. Antes da troca, rodar no PC os dois caminhos sobre a v17 e a `rodada6_base` e comparar os relatórios: só `sem_conferencia` pode diferir. O código do fecho muda, e a versão seguinte sobe o X.

## Código novo depois do corte, com outro nome que o símbolo (29/12/2026)

A Raízen passou de RAIZ4 a RAIZ55 em 03/11/2026 (PN que virou PNA, cotada por lote de 100). As séries canônicas seguem o código novo por `codigos_novos`. A montagem do mercado (`mercado_estendido`) não: preço do Yahoo e volume da RAIZ4 param em 30/10, e ela sai na fila como `sem_barra_nova`. Para a Base 4.0 basta, porque a última formação é a de 30/09/2026. Antes da formação de 31/12/2026, levar o código novo também ao volume, ou a companhia perde a liquidez. O dia ex dos direitos, 09/11/2026, também: a B3 não pôs a letra, a série não quebra nele, e os sinais leriam a queda do dia como retorno.

Outro ponto da revisão do PR 277: papel do Yahoo sem retorno e sem direito fica vazio mesmo com a série da B3 completa, e não aparece em lista nenhuma. Na v17 não há caso. Listar no recibo da etapa dos retornos.

**Provento que falta no dia ex de um direito (30/12/2026).** Quando a B3 marca juros e subscrição no mesmo dia, a série mostra só a quebra do direito. Se a coleta ainda não tem o provento, nada acusa a falta, e `rights_corrections` soma o direito sem o juro. Aconteceu em SMFT3, ASAI3 e PGMN3 no ensaio até 28/12. Na Base 4.0, `montar_direitos.py` confere os quatro casos. Na versão seguinte, a série deve marcar a letra de provento sem valor também nesse caso.
