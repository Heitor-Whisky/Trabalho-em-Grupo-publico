# Rodada5, publicação por regra e curadoria do motor

Parte das [pendências abertas](../PENDENCIAS_PROXIMA_VERSAO.md). Seções 0r, 0n, 2 e 3.

## 0r. Rodada5 e a publicação por regra (11-12/12/2026)

- Rodada inteira rodada5 (11/12/2026, master e1ca0abb, safra 20261124): comparação com a rodada4 em [pc/parte_r5](../../../versionado/audits/conferencia_20261209/pc/parte_r5/LEIA_ME.md), origem das células sem marca em [parte_r5b](../../../versionado/audits/conferencia_20261209/pc/parte_r5b/LEIA_ME.md) (conflito de rotas de 08/12, que não deixa chave no JSON).
- Recibo por causa (cartão de 11/12/2026): arquivos de regra com `marcas` e `causas` em `versionado/live/regras_release` (ver o LEIA_ME de lá); a montagem de ensaio passa todas as travas ([parte_r5e](../../../versionado/audits/conferencia_20261209/pc/parte_r5e/LEIA_ME.md)). Falta a autorização do pesquisador para promover a rodada5.
- Abertos: 025704 1T20 com receita trimestral negativa pela regra do acumulado contraditado, que um documento posterior contradiz ([parte_r5c](../../../versionado/audits/conferencia_20261209/pc/parte_r5c/LEIA_ME.md)); a coluna `ebitda_disclosed_ttm_restated` (08/12) nasceu sem entrada no dicionário, suprida pela regra `ebitda_divulgado_20261208`.
- Caminhos nos manifests (12/12/2026, mapa de dependências do PC): o recibo da release (`release.json`) passa a nomear a rodada pelo rótulo, os documentos pelo sha256 e os relatórios das conferências relativos à pasta da release; a configuração do `deliver` lê os arquivos da rodada relativos a `<rodada>/publicacao`; os manifests da formação e da base gravam os insumos relativos à raiz do projeto (`marketdata/utils/paths.py`), o que muda a assinatura da base uma vez. Ficam absolutos até a próxima rodada inteira, porque estão no fecho de imports da rodada: `previous_delivery` e `previous_gap_cells` (o `deliver` só resolve a partir da pasta da configuração) e os insumos do manifest da reintegração (`reintegrate_panel.py`). As cadeias de base que leem `manifest["inputs"]` de uma base antiga precisam normalizar as duas formas.

## 0n. Motor vivo: curadoria e ordem do preparo (05/12/2026)

- **Estado da curadoria.** A fila passa de um release ao seguinte (`curation.carry`), pelas regras decididas pelo pesquisador em 05/12/2026: `linha_nova` não passa adiante; o achado se encerra quando o documento sai das entradas do release, por versão nova do mesmo demonstrativo ou por `versoes_fora`; `escala_suspeita` revisada sai da fila, e esse detector, que relê o painel inteiro, não é carregado; a `v10d_ticker` sai junto com a coluna `ticker`. A publicação para com fila anterior registrada e ausente em disco, e com dois `ttm_policy_sha256` numa visão.
- **Registro de decisões preenchido em 05/12/2026.** `versionado/live/curadoria_decisoes.json` tem 11 decisões `revisado_sem_mudanca`, lidas na fila do `bloco7` (linha 67 de `ATUALIZACAO.md`), com as chaves copiadas da fila publicada do `bloco7_1`, que é a mesma menos a Celgpar. Os 7 da `bloco8_3` são as mesmas chaves, porque a fila foi copiada, e não pedem entrada própria. A Celgpar 3T26 virou regra (`MECHANICAL_ZERO_WINDOW_162684_*`), mas fica fora do registro: a fila do `bloco7`, a única que a tinha, não está mais no PC, e a chave não pode ser copiada. A frase do 2T26 em `ATUALIZACAO.md` foi refeita com o pareamento pela janela.
- **Ordem das linhas novas e a 025070.** Nas rodadas 2, 2b e 3, as mesmas linhas da 025070 em outra ordem mudaram o texto e os hashes do `calculation_json`, sem mudar valor. Agora o preparo ordena só as linhas novas (`canonical_id` nas contas, `document_key` nos documentos) e as antigas continuam conferidas byte a byte, então a v17 não muda. O `canonical_id` é um sha256: a ordem é fixa, mas intercala documentos. Na primeira rodada com a correção, o `calculation_json` das companhias com documento novo pode mudar de texto uma vez. Confirmar no próximo preparo real que nenhum valor depende da ordem.
- **Abertos, menores:** `_ttm_guard` compara só `accepted_quarters` dos contratos copiados; `comparability_policy_sha256` e `scope_policy_sha256` não têm conferência depois da rodada, embora a exportação recuse misturá-los; a suíte inteira e `test_reintegrate_panel.py` precisam rodar no PC.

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

- **Mercado vivo sem script de rodada antiga.** A tarefa C1 tirou do master os scripts do Bloco 8 (`versionado/audits/bloco8_20261126`, na tag `arquivo-pre-c1`). A base e a formação já saem do comando `cadeia-base`; a fila de curadoria do mercado (`formacao/fila.py`), a sobreposição (`sobreposicao.py`) e a prova da extensão (`prova_extensao.py`) não estão no pacote. Entram na fase D, antes da rodada inteira nova.
  - Em 23/12/2026 a montagem e a fila entraram no pacote (`marketdata/live/mercado_estendido.py`). A sobreposição e a prova da extensão (`sobreposicao.py`, `prova_extensao.py`) ficam na tag: provaram uma vez as contas de `marketdata/live/market.py`, que não mudaram. Rode-as de novo se essas contas mudarem, inclusive para estender séries na fórmula `canonical`.
- **Catálogo da v17.** `ENTREGA_FINAL/catalogo.json` cita insumos da v15 e da v16 que saíram do master (C1). O catálogo é registro da v17; a reprodução exata vem da tag `v17-final`, e `scripts/verificar_clone.py` lista esses insumos como ausentes num clone do master.
- **A cadeia-base não pega o `pesado.lock`: feito em 23/12/2026.** `formation`, `prepare-estimation` e toda etapa da cadeia menos o preflight seguram a trava enquanto rodam, com `--esperar` para aguardar a vez (`conferencia.na_vez`). Falta medir a memória da etapa `camadas` no PC. O registro original: achado na prova do C1 no PC (13/12/2026): o preflight só confere que o lock não existe; as etapas pesadas da cadeia (formação, base, recontagem) não o criam, então outra rodada pesada poderia começar no meio. Fase D: a cadeia segura o lock enquanto roda uma etapa pesada.
- **Cadeia da rodada5_base depende de saída no Drive.** Em 13/12/2026 (C6) `C:/motor_execucoes/vivo_rodada4` foi apagada do PC depois de conferida no Drive (4.916/4.916 por sha256; `G:/Meu Drive/backup_mestrado/saidas_20261213/`). `config/cadeia_base/rodada5_base*.json` citam essa pasta em `rodada_anterior`: refazer a cadeia da rodada5_base pede trazê-la de volta do Drive. A próxima base (sobre a rodada5) não precisa dela. Também ficou curta a folga de memória da etapa `camadas` (pico de 9,06 GB na prova do C1, 0,7 GB acima do vigia): medir antes da rodada inteira.

## Antes da base 4.1 (revisão do PR 154, 23/12/2026)

- **Procedência da saída no Yahoo depois da extensão (revisão do PR 156, B3).** O passo `mercado_estendido` não troca o insumo `sources`. Na janela que fechou, `exit_snapshot` e `exit_chart_sha256` dos símbolos do Yahoo apontam a captura anterior, que não contém o pregão da saída: valem só até o corte. A captura certa está em `fontes_extensao.csv`, na pasta da montagem. Levá-la às colunas de saída pede mudança no motor da formação.
- **Feito em 23/12/2026: a versão da base olha os passos próprios.** `versao.base_method` soma o método de `capitalizacao_nova`, `mercado_estendido`, `retornos_novos` e, desde 24/12/2026, `sinais_b3`, que a cópia grava em `partida.json`; o passo que a cadeia não liga herda o da anterior. O código é o que o manifest da tabela, o da montagem e o `codigo_da_rodada.json` da FF3 gravaram quando cada um foi feito; sem ele, o método é desconhecido e o X sobe. Rótulos, pastas da trava e as datas até onde o mercado vai não contam. Tabela, safra, registro e prova de linha são dado e ficam fora.
- **Feito em 23/12/2026: a partida da base 4.1 tem teste** (`tests/test_cadeia_duas_bases.py`). Ele achou paradas que também atingiriam a rodada6_base: o recibo da trava da rodada5_base tem outro nome (`trava_anterior`), e a procedência das 116 janelas já corrigidas pela B3 é o próprio arquivo de correções, que muda a cada base.
