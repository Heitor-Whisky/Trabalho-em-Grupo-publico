# Atualização do painel contábil

`python -m marketdata atualizar` leva documentos novos da CVM ao painel, sem tocar na v17. Há dois caminhos: a rodada completa, que recalcula tudo, e a incremental, que recalcula só as companhias com entrada nova e reaproveita as outras. Os dois deram a v17 em valor e situação de cada célula, e o incremental também em origem, então a escolha é só de tempo.

Rode com `MKL_THREADING_LAYER=sequential`, `MKL_CBWR=COMPATIBLE`, `PYTHONUTF8=1` e `PYTHONHASHSEED=0`. As rodadas ficam em `C:/motor_execucoes/vivo_<rotulo>`. Uma rodada pesada por vez e sem testes durante ela. Use `--destacado`, porque a rodada leva horas e assim sobrevive ao fim da sessão: o comando devolve a pasta da tarefa, com `log.txt` e `job.json`, e grava esse caminho em `job.txt`, na pasta da rodada.

## Passo a passo

```bash
# safra datada: ZIPs de DFP e ITR deste ano e dos seis anteriores, o cadastro e o FCA, em data/raw/safras/<data>
python -m marketdata fontes cvm

# rodada real: entradas da rodada anterior mais os documentos novos da safra datada
python -m marketdata atualizar preparar <rotulo> --safra <pasta da safra> --a-partir <rotulo anterior>
python -m marketdata atualizar rodar <rotulo> --a-partir <rotulo anterior> --destacado
python -m marketdata atualizar reescrita <rotulo> --a-partir <rotulo anterior>

# rodada completa com as entradas da v17, ou até uma data
python -m marketdata atualizar preparar <rotulo> [--ate AAAA-MM-DD] [--dicionario <arquivo>]
python -m marketdata atualizar rodar <rotulo> --destacado
python -m marketdata atualizar comparar <rotulo>
```

### Dicionário novo da etapa current

`preparar <rotulo> --dicionario <arquivo>` troca o dicionário v10d da v17 pelo arquivo dado em toda configuração que o lê, e anexa às candidatas da etapa current (PIT e reapresentado) as linhas liberadas que os componentes mudados leem: as candidatas da v17 foram projetadas com o v10d, então uma linha que ele não lia não está lá. As linhas antigas ficam primeiro e sem mudança, e o `preparo.json` conta as anexadas em `dicionario`. O dicionário novo precisa de versão própria. É uma mudança compartilhada por todas as companhias: a rodada é inteira, e uma safra preparada `--a-partir` dela herda o dicionário (`--safra` recusa `--dicionario`).

O primeiro uso é `versionado/audits/ebitda_dfc_20261128/current_dictionary_20261128.json` (ver o LEIA_ME da pasta): a D&A da DFC pela definição do pesquisador, com soma das linhas folha, e a confirmação pela DFC estendida à DVA com outras retenções.

### Juiz do EBITDA divulgado

Quando a D&A da DVA e a da DFC divergem além de qualquer leitura aceita, o motor deixa a célula vazia (`known_DVA_DFC_scope_divergence`). O juiz (decisão do pesquisador de 28/11/2026) usa o EBITDA que a própria companhia divulgou, sem ajuste, para a mesma janela e entregue até o corte da observação: vale a fonte cujo EBIT + D&A fica dentro da tolerância relativa em torno dele. Se bate com as duas, a célula continua vazia (`disclosed_EBITDA_judge_ambiguous`). Se não bate com nenhuma, vale `no_match`: com `use_disclosed` (decisão do pesquisador de 07/12/2026), a D&A é o divulgado menos o EBIT, então o EBITDA é o próprio divulgado, com `primary_source` `disclosed_EBITDA` (e `implied_dda_negative` quando o divulgado fica abaixo do EBIT); com `unavailable`, fica vazia (`disclosed_EBITDA_matches_neither_DVA_nor_DFC`). O juiz sozinho não preenche a coluna do divulgado; isso é papel do último recurso (D9 revista em 08/12/2026, ver abaixo). A DVA escolhida ainda passa pelas próprias travas de escopo. Toda escolha do juiz leva o registro no `calculation_json` e um `scope_assumption`, então a célula sai como `scope_hypothesis`, nunca como DVA ou DFC simples.

```
# o catálogo a partir de uma coleta no contrato da 6a (PDFs procurados pelo sha256; dados não confiáveis, só lidos como bytes)
python -m marketdata atualizar ebitda-divulgado <rotulo> --coleta versionado/audits/ebitda_divulgado_calibracao_20261129/coleta_final/coleta.csv \
    --documentos versionado/audits/ebitda_divulgado_calibracao_20261129/documentos_candidatos.csv --pdfs <pasta dos PDFs> --revisado-em 2026-12-06 \
    --saida C:/motor_execucoes/ebitda_divulgado_<data> [--exercicio-nao-civil <csv>]
# a rodada inteira com o juiz: o dicionário traz disclosed_ebitda_judge ligado; o catálogo vai para as configurações current (PIT e reapresentado)
python -m marketdata atualizar preparar <rotulo> --dicionario <dicionário com o juiz> --juiz-ebitda C:/motor_execucoes/ebitda_divulgado_<data>/catalogo_ebitda_divulgado.json
```

No dicionário: `"disclosed_ebitda_judge": {"enabled": true, "version": "...", "tolerance_relative": "0.01", "no_match": "use_disclosed", "accepted_proofs": ["declarado", "conciliacao", "rotulo_sem_qualificador"]}`. `accepted_proofs` diz quais provas da definição da CVM (`cvm_fundamento` da coleta) podem decidir. Uma é exigida sem a outra: o `preparar` recusa o dicionário com o juiz ligado sem `--juiz-ebitda`, e o contrário. Carregar o catálogo confere o sha256 de cada PDF. O juiz só age na janela exata do valor divulgado (hoje, o exercício civil) e só na divergência direta; a divergência só no acumulado do ano (`known_YTD_DVA_DFC_scope_divergence`) não passa por ele.

### A coleta do EBITDA divulgado: contrato e medição

O contrato da coleta e a medição do erro da 6a moram no pacote, em `marketdata/live/ebitda_coleta` (vieram de `ferramentas/medir_erro.py`, `rotulos.py` e `ponderar.py` da 6a, sem mudar regra). O `atualizar ebitda-divulgado` passa cada linha da coleta pelo contrato (`medicao.validar`) antes de montar o catálogo: o valor em reais tem de ser o impresso vezes a unidade provada pelo texto, o rótulo do campo sem ajuste não pode ter ajuste, a prova tem de combinar com a nota e com a conta, a linha tem de ter leitor e conferência, e a chave não se repete. Uma linha reprovada para o comando inteiro, com a lista dos problemas, e nenhum valor da coleta entra. A coleta da 6a passa inteira. Uma coleta nova (a 6b) é medida com o mesmo programa:

```
python -I -X utf8 -m marketdata.live.ebitda_coleta chaves <amostra.csv> <chaves.csv>       # só as chaves, para a leitura cega
python -I -X utf8 -m marketdata.live.ebitda_coleta medir <coleta.csv> <amostra.csv> --saida <pasta> [--ponderar <pasta dos pesos> --insumos <pasta das populações>]
```

Com a coleta e a amostra versionadas da 6a, a medição do pacote refaz `medicao/` de 06/12/2026 (`tests/test_ebitda_coleta.py`): os arquivos sem pesos saem iguais, e o resumo ponderado muda só no último dígito entre o numpy do Windows e o do Linux.

### EBITDA divulgado como coluna e como último recurso

A chave `disclosed_ebitda_last_resort` do dicionário põe em código a decisão do pesquisador de 28/11/2026: o divulgado sem ajuste é valor de último recurso, com a origem marcada. A D9 foi revista em 08/12/2026, e o pesquisador escolheu que o divulgado entre no próprio `ebitda_ttm`, com a ordem calculado, divulgado, estimado. A chave usa o mesmo catálogo do juiz e faz três coisas:

- `ebitda_disclosed_quarter` e `ebitda_disclosed_ttm` recebem o EBITDA sem ajuste que a companhia divulgou para a janela exata da observação (o trimestre ou os doze meses), entregue até o corte, venha do release ou da DFP. A célula fica vazia, com a causa, quando o registro não está validado, a prova não está em `accepted_proofs`, a janela cruza uma quebra contábil ou dois registros discordam. Hoje o catálogo traz exercícios civis, então só o TTM do quarto trimestre ganha valor.
- `ebitda_quarter` e `ebitda_ttm`: onde o cálculo deixa a célula vazia, ela recebe o divulgado. A D&A continua vazia, e a classe de evidência é `externally_reported`. Toda célula de EBITDA leva o registro `ebitda_last_resort` no `calculation_json`, com a origem: `calculado`, `divulgado` (este último recurso) ou `divulgado_sem_par` (o `no_match: use_disclosed` do juiz). A margem e a dívida sobre EBITDA herdam o valor.
- `ebitda_estimated_quarter` e `ebitda_estimated_ttm` seguem a mesma ordem: onde o `ebitda_*` recebeu o divulgado, o estimado também recebe, antes da própria estimativa da D&A. Sua margem e sua dívida sobre EBITDA são refeitas.

O painel ganha `ebitda_ttm__source` e `ebitda_estimated_ttm__source`. Onde a origem é um divulgado, `ebitda_ttm__dda_scope` diz `divulgado` ou `divulgado_sem_par`, em vez de `validado`.

```
"disclosed_ebitda_last_resort": {"enabled": true, "version": "...", "accepted_proofs": ["declarado", "conciliacao", "rotulo_sem_qualificador"]}
```

O `preparar` pede `--juiz-ebitda` também quando só esta chave está ligada. O código está em `research_indicators.py` e `estimated_ebitda.py`, dentro do fecho: a rodada é inteira. Sem a chave, o motor sai igual.

### Primeira atualização com seleção nova (Bloco 7)

A seleção de `versionado/research/round20` traz a sucessora da Brisanet (027693), e a última rodada já foi apagada. Por isso a primeira atualização real parte de uma base preparada com as entradas da v17 e roda inteira:

```bash
python -m marketdata fontes cvm                                              # safra de sete anos, depois do prazo do ITR
python -m marketdata atualizar preparar base_v17                             # entradas da v17, em minutos; não roda
python -m marketdata atualizar preparar bloco7 --safra <pasta da safra> --a-partir base_v17
python -m marketdata atualizar rodar bloco7 --destacado                      # sem --a-partir: a seleção mudou
python -m marketdata atualizar publicar bloco7 --anterior v17 --so-montar
python -m marketdata atualizar publicar bloco7 --anterior v17                # depois de ler a fila de curadoria
```

- **Seleção nova:** é uma mudança compartilhada por todas as companhias. Então `rodar --a-partir` recusa, e o preparo já exige os 52 GB livres da rodada completa. A rodada leva cerca de 2h40, sem testes durante ela.
- **Sem `reescrita`:** a base não tem rodada para comparar. A publicação roda `pit_no_rewrite` contra a própria v17.
- **Antes de rodar, leia o `preparo.json`:**
  - `companhias_novas_inteiras_na_safra` deve ser só `["027693"]`;
  - `retirados_pela_curadoria` deve conter o 125703 da Tenda;
  - `sumidos` deve ter só versões substituídas ou documentos dos pacotes do RAD, porque a CVM guarda só a versão sobrevivente;
  - a companhia de cada documento reversionado deve aparecer entre as com entrada nova na publicação.
- **Depois do `--so-montar`:** confira, no recibo e na pasta montada,
  - `pit_no_rewrite` com 0 reescritas;
  - mudanças só nas companhias com entrada nova e, nas vistas só pelo corte, só no reapresentado;
  - a 027693 em `empresas_bloco7.parquet`;
  - as duas conferências aprovadas;
  - a fila de curadoria, que se lê com o pesquisador.
- **Conferência pronta:** `python data/audits/bloco7_ensaio_20261104/conferir_ensaio.py --rotulo bloco7`, da raiz e com `PYTHONPATH=.`, confere tudo isso, a leitura sobre a pasta montada e o código de saída da última tarefa da rodada, e grava `conferencia_<rotulo>.json` ao lado do script. Os sumidos dos pacotes do RAD aparecem à parte, em `so_dos_pacotes_do_rad`. O JSON guardado do ensaio é da versão anterior do script, sem esses dois campos: a pasta do ensaio já foi apagada.
- **Memória:** feche navegadores e outros aplicativos pesados antes de rodar. A rodada usa no máximo 4 threads do Polars (`POLARS_MAX_THREADS=4` em `update.RUN_ENV`). Com uma thread por núcleo, a junção dos 430 arquivos de companhia do reapresentado guardava um bloco descomprimido grande por thread: o texto do cálculo de cada célula tem 84 GB descomprimido. No Bloco 7 isso passou de 21 GB, e o vigia interrompeu a etapa até esgotar as 15 tentativas, mesmo com a máquina livre. Com 4 threads, o pico é de 6,7 GB, e o arquivo juntado do PIT saiu byte a byte igual ao de 20 threads.
- **Retomar uma rodada que parou:** relance o mesmo `rodar`. A regeneração e a reintegração continuam dos checkpoints, e o PIT inteiro volta em cerca de 13 minutos. A etapa de lacunas não continua: se a pasta de saída dela existe, ela para com "A saída já existe". Renomeie a pasta, sem apagar, antes de relançar. No Bloco 7, as lacunas refeitas saíram iguais, arquivo por arquivo, às da primeira tentativa.
- **Ensaio geral de 04/11/2026**, com a safra do dia (`data/raw/safras/20261104`): preparo em 9 minutos, rodada em 2h53 com uma retomada, e publicação montada em 4 minutos. Tudo aprovado em `data/audits/bloco7_ensaio_20261104/conferencia_ensaio.json`:
  - **preparo:** só a 027693 nova, o 125703 retirado, e os 345 sumidos com versão mais nova na safra; o único reversionado, a DFP 2025 da 018309 (versão 2), está entre as com entrada nova;
  - **publicação:** `pit_no_rewrite` com 0 em 3.057.411 células; 33 companhias com entrada nova e 6 pelo corte; 15 mudaram, nenhuma fora dessas e nenhuma mudança inesperada; 44 chaves novas, 11 delas da 027693; 19.273 linhas e 430 companhias; o `deliver` conta só a 027693 como nova;
  - **leitura:** a Ficha da 027693 abre com nome, CNPJ, setor e 11 referências, sem ticker até o Bloco 8; `BRST3` sem data é ambíguo, e em 2025-06-30 responde a 026085;
  - **fila de curadoria:** 44 itens, todos `linha_nova`, sem achado de detector.
- **Bloco 7, em 24 e 25/11/2026**, com a safra de 24/11/2026 (`data/raw/safras/20261124`):
  - **preparo:** 13 minutos e 311 documentos novos, 287 do ITR 3T26. A 027693 é a única companhia nova, o 125703 foi retirado, e os 347 sumidos têm versão mais nova na safra. Os três reversionados (018309 DFP 2025 v2, 021067 ITR 2T26 v2 e 025461 ITR 2T26 v3) são de companhias com entrada nova.
  - **rodada `bloco7`:** parou duas vezes na junção do reapresentado, por memória, e uma vez nas lacunas, ao retomar. Com 4 threads, a última retomada levou 39 minutos.
  - **fila:** 320 itens, 308 `linha_nova` e 12 achados. Só um pediu regra: a Celgpar 3T26 (ver "Da fila à regra"). Os demais foram lidos com o pesquisador e não pedem mudança. TIM, Dohler e Minasmáquinas enviaram zerado o comparativo consolidado, e os valores de 2025 continuam os da v17. Dohler, Recrusul e Nexpe têm receita consolidada igual à individual, e o valor não muda com o escopo. A Revee mantém os valores pré-operacionais da v17 e mudou o método da DFC.
  - **release `bloco7_1`:** incremental sobre o `bloco7` em 21 minutos, só com a Celgpar recalculada. `pit_no_rewrite` limpo contra a v17 em 3.057.411 células. São 19.537 linhas e 430 companhias, e o painel é idêntico ao do `bloco7` fora da Celgpar. Registrado em 25/11/2026, é o `latest`. Conferência em `data/audits/bloco7_ensaio_20261104/conferencia_bloco7_1.json`; a do `bloco7`, não registrado, em `conferencia_bloco7.json`.

`comparar` confere a rodada contra a v17: valor, situação e origem da célula. Só dá igual quando as entradas são as da v17. `reescrita` é o gate `pit_no_rewrite`: uma célula antiga só pode mudar se o valor novo ficou disponível depois do corte anterior.

O incremental para com erro quando algo compartilhado por todas as companhias muda, como regra, configuração ou código do motor. Aí o certo é a rodada completa, sem `--a-partir`.

O mesmo vale para a convenção do TTM. Cada linha do painel guarda o `ttm_policy_sha256`, o hash do bloco `accepted_quarters` do contrato. Por isso o incremental compara esse hash, configuração por configuração, entre a rodada nova e a anterior, e recusa a rodada se ele mudou. A recusa vale para qualquer mudança nesse bloco, não só para a trava das quebras. No fim de um `rodar --a-partir`, a rodada confere que cada visão (PIT e reapresentada) saiu com um único `ttm_policy_sha256` no `analytical_long` reintegrado. Se houver dois, ela para com erro e pede a rodada inteira: não publique.

Ordem das linhas novas (desde 05/12/2026): o preparo grava as linhas antigas primeiro, sem mudança, e depois as novas ordenadas por `canonical_id` (contas) ou `document_key` (documentos). Antes, as linhas novas entravam na ordem em que chegavam, e essa ordem variava de um preparo para outro. O motor lista as contas do `calculation_json` na ordem em que as lê. Com isso, as mesmas linhas em outra ordem mudavam o texto e os hashes da linhagem, sem mudar o valor. Isso aconteceu na 025070, nas rodadas 2, 2b e 3. Na primeira rodada com a correção, o texto do `calculation_json` das companhias com documento novo pode mudar uma vez em relação à rodada anterior, sem mudar o valor. A comparação célula a célula vai mostrar essa diferença de ordem. A assinatura por companhia não vê ordem, então não acusa a mudança.

## Publicar

```bash
python -m marketdata atualizar publicar <rotulo> --so-montar   # monta e confere, sem publicar
python -m marketdata atualizar publicar <rotulo>               # sobre o release mais recente, ou --anterior v17
```

A rodada vira um release que a leitura abre como `Fundamentals("<rotulo>")` e como `Fundamentals("latest")`. A v17 não muda. O painel sai do mesmo código que fez a v17 (`panel_release.deliver`), e o que muda é só a configuração:

- **O que pode mudar:** só as companhias com entrada nova, pela mesma assinatura por companhia do incremental, comparada com as entradas do release anterior. Uma chave nova ou uma célula mudada em qualquer outra companhia faz o release parar.
- **Nenhuma reescrita do PIT:** a publicação roda o gate `pit_no_rewrite` contra o próprio release anterior, com a linhagem e os documentos dele, e não contra uma pasta de rodada que pode já ter sido apagada. Uma célula do primeiro divulgado que o release anterior publicou com valor só muda se o valor novo ficou disponível depois do último documento dele. Na safra de 02/11/2026, contra a v17: 0 em 3.057.411.
- **Corte do reapresentado:** uma safra real move o corte do reapresentado para o dia do download. Um documento que já estava nas entradas, entregue entre o corte do release anterior e o novo, só agora entra no reapresentado. A assinatura dessa companhia não muda, mas o reapresentado dela pode mudar. A regra vale igual para todas: essa companhia só pode mudar em colunas do reapresentado, e o crescimento em base única conta como reapresentado, porque usa o comparativo reapresentado. Uma coluna do PIT que mude nela faz o release parar. O recibo lista essas companhias em `companhias_pelo_corte`, com os documentos.
- **Trava das lacunas:** contra as lacunas do release anterior, refeita na publicação. A rodada a calcula contra a referência escrita na configuração dela, que não pode mudar a cada atualização sem mudar a assinatura compartilhada.
- **Escala suspeita não para o release.** Na v17, parava. Agora, o que ninguém revisou vai para a fila de curadoria.
- **Uma convenção de TTM por visão:** a montagem confere antes de tudo (`update.single_ttm_policy`) que cada visão da rodada tem um único `ttm_policy_sha256`, contando o nulo como valor, como a exportação. Uma rodada `--a-partir` que misturou dois contratos não é publicada; rode inteira.
- **Coluna `ticker` fora do painel vivo (decisão de 05/12/2026):** todo release vivo passa `dropped_columns: ["ticker"]` à entrega. A coluna sai do painel, da aba Painel do Excel e do dicionário, e o manifest registra a saída. A `v10d_ticker`, cópia dela na formação, sai junto. O símbolo vem da leitura (`instruments.ticker_at`, `resolve`).
- **Montagem fora de `versionado/live`:** o release é montado e conferido em `C:/motor_execucoes/vivo_<rotulo>/publicacao`. Só vai para `data/live/<rotulo>` e para o catálogo `data/live/catalogo_live.json` se `conferir_leitura.py` e `conferir_catalogo.py` passarem sobre ele.
- **Linhagem sem `calculation_json`:** ela ocupa 1,3 dos 1,9 GB, e `provenance` responde sem ela, menos com `full=True`. A pasta da rodada, ou uma rodada nova com as mesmas entradas, devolve esse campo. Cada release ocupa cerca de 0,5 GB.
- **Mercado da v17:** preços, tickers, janelas e sucessões continuam os da v17 até a renovação do mercado. Uma troca de ticker posterior a 2026-10 ainda não aparece, e os múltiplos não estão disponíveis num release vivo.

Na interface, as páginas Ficha e Triagem têm um seletor de release que começa na v17. Escolhido um release vivo, a Ficha mostra os itens da fila da companhia antes dos números, e a planilha baixada leva o nome do release.

### Mudança de regra

```bash
python -m marketdata atualizar publicar <rotulo> --regra <arquivo.json> --so-montar   # monta e lista o que nenhuma regra cobre
python -m marketdata atualizar publicar <rotulo> --regra <arquivo.json>               # repita --regra para mais de uma
```

A publicação comum só espera mudança nas companhias com entrada nova, e o `pit_no_rewrite` para em qualquer célula antiga que mudou sem documento novo. Isso é certo para documentos e errado para uma regra: a leitura nova da DFC muda células antigas de quase todas as companhias sem documento nenhum. O arquivo de regra (`marketdata/live/rules.py`) diz o que a regra pode mudar, e vale igual para todas as companhias:

- `id`, `data` (a da decisão do pesquisador), `descricao`, `decisao` e `documentos` (arquivos do projeto com a prova e a descrição);
- `variaveis`: padrões (fnmatch) das variáveis da linhagem que a regra pode mudar, para o `pit_no_rewrite` e a trava das lacunas;
- `colunas`: padrões das colunas do painel que a regra pode mudar, para a trava contra o painel anterior;
- `derivadas` (opcional): `{variável: {"fontes": [...], "meses": [0, 12]}}`, variáveis que só mudam como consequência de outra, como a margem de uma receita que a regra mudou. A célula derivada só fica coberta quando uma das fontes mudou na mesma companhia, na mesma data ou `meses` antes dela (sem o campo, só na mesma data). A fonte pode ter mudado por qualquer regra ou documento. Um nome que casa com uma derivada da regra nunca é variável direta dela: `ebitda*` em `variaveis` não deixa `ebitda_margin` mudar quando só a receita mudou;
- `colunas_derivadas` (opcional): o mesmo para as colunas do painel, linha a linha: cada linha da coluna derivada que mudou precisa de uma coluna fonte que mudou na mesma companhia, na mesma data ou `meses` antes. Cada linha vai para a primeira regra cuja fonte mudou, então uma margem pode mudar pelo EBITDA numa data e pela receita em outra; a linha sem fonte mudada para a publicação.
- `marcas` (opcional, decisão de 11/12/2026, cartão "Por causa"): textos da linhagem da própria célula que nomeiam o mecanismo da regra, como a versão da regra (`conflito_rotas_20261208`) ou o código de causa (`accumulated_route_preferred_over_disagreeing_quarter_sum`). A publicação procura esses textos nas colunas da linhagem da rodada que guardam o cálculo (calculation_json, formula, calculation_route, calculation_warnings, reasons e hypotheses_json), nos documentos da célula dos dois lados e no recibo da integração (`integration_recipe_changes.parquet`, onde fica o motivo de uma célula que a regra esvaziou e outra rota preencheu). Uma regra com marcas só cobre a célula cujo nome casa e cuja linhagem tem uma das marcas, e é tentada antes das regras sem marcas: as regras de 08 e 09/12 mudam os mesmos nomes (`*_ttm`), e o recibo tem de contar cada célula na regra que a mudou, não na primeira cujo padrão casa. A derivada de uma regra com marcas precisa de uma fonte que carregue as marcas, e a coluna do painel segue a célula da linhagem, linha a linha;
- `causas` (opcional, só com `marcas`): causas de lacuna (gap_diagnostics) que a regra produz; a linha da trava das lacunas sem data (contagem por causa) de um nome coberto segue a regra quando a causa está na lista.

As colunas que descrevem uma coluna (`X__gap`, `X__gap_cause`, `X__gap_operand`, `X__route_class`) seguem a regra que cobre `X`. As colunas de resumo (`core_internal_gap_variables`, `variables_known_later`, `variables_mixed_scope`) listam variáveis de uma linha, e várias regras podem mudá-las: a linha fica coberta quando toda variável que entrou ou saiu da lista é de alguma regra naquela célula (a própria célula mudou de valor, de data de disponibilidade ou de escopo, ou, numa derivada, uma fonte mudou), e as colunas calculadas da lista (`core_internal_gap_count`, `last_component_available_from`, `has_values_known_after_cutoff`, `knowledge_date_after_next_observation`, `has_mixed_scope_rolling_values`) seguem a lista na mesma linha; numa linha em que a lista não mudou (uma variável que já estava nela ficou conhecida em outra data), seguem as variáveis da lista cobertas. O recibo as conta em `colunas_de_resumo`.

Entrada nova é documento novo, reapresentado ou retirado, ou controle de conta da companhia. Um dicionário novo lê mais linhas dos mesmos documentos de todas as companhias, e isso é mudança de regra, não entrada nova: na montagem de 01/12/2026, sem essa separação, as 430 companhias contavam como entrada nova e nenhuma coluna chegava à conferência das regras. Sem `--regra`, essa mudança faz a publicação parar. O recibo conta essas companhias em `companhias_com_leitura_mudada`.

A conferência do catálogo (`conferir_catalogo.py`) compara o EBITDA aproximado (EBIT mais a D&A da DVA) com `ebitda_ttm` (EBIT mais a D&A da DRE) somado à diferença entre as duas D&A. As duas podem ler versões diferentes de um trimestre: na 014869 em 31/03/2026, o ITR do 1T26 mudou em R$ 1 mil o comparativo do 1T25 da DVA, e cada D&A usa uma versão. A comparação direta acusava isso como erro de soma.

Uma versão retirada (`--versoes-fora`) muda as células que a liam e as que passam a ler a reapresentação. Uma célula que já lia a reapresentação no release anterior e mudou tem outra causa e não entra nessa conta. O `pit_no_rewrite` conta essas células à parte, em `reescritas_versoes_fora`, antes das regras, e o recibo as registra em `versoes_fora`.

A linhagem cita os documentos dos valores provados das quebras (`proven_value`) só pelo número. A linhagem do release troca o número pela chave completa da lista de documentos da rodada, em cada visão, e para quando um número não tem exatamente uma chave. Os dados abertos da CVM guardam só a versão sobrevivente de cada documento, então a lista do PIT não tem uma versão entregue e depois substituída que uma prova cite (a DFP 2012 v1 da 011207, 36116). Desde 06/12/2026, um número ausente da lista do PIT é procurado na lista do reapresentado, que guarda todas as versões, e só vale quando lá tem exatamente uma chave e a lista do PIT tem uma versão posterior da mesma companhia, tipo e data de referência; a entrega dessa versão conta na data em que a célula fica conhecida, e o `release.json` a lista em `versoes_substituidas_citadas`. Qualquer outro caso continua parando a publicação.

Fora das companhias com entrada nova, toda mudança tem de casar com uma regra. A que não casa para o release, e a mensagem lista todas. Uma regra explica valor perdido, lacuna que virou interna e aumento da contagem de lacunas internas nas variáveis dela, nunca lacuna sem causa mapeada nem chave nova ou sumida. As células reescritas pela regra vão para `reescritas_por_regra.parquet`, na pasta da publicação, e o recibo conta, por regra, as reescritas, as colunas mudadas e as falhas de lacuna explicadas, com o sha256 do arquivo da regra. Uma regra não lista companhia.

### Companhias novas

`atualizar publicar` grava `companhias_propostas.csv` no release. Ele lista quem entregou documento na safra sem estar coberto por decisão anterior, ou seja, nem no universo nem na aba de referência, que guarda o motivo de cada exclusão. Entram só as companhias com registro de ações ativo (Categoria A) e fora dos setores financeiros do cadastro da CVM. Nenhuma das 429 companhias do universo está nesses setores. As negociadas em bolsa vêm primeiro. O cadastro é baixado com a safra (`python -m marketdata fontes cvm`).

A lista só propõe. Sobre ela vale a regra de inclusão do universo, escolhida pelo pesquisador em 02/11/2026 e igual para todas as companhias ([UNIVERSO.md](../pesquisa/UNIVERSO.md)). A companhia precisa ser emissora brasileira, não ter negociação só em balcão no cadastro, ter ação ON, PN ou Unit no FCA que ela mesma entrega à CVM, com o ticker vindo pelo CNPJ e não pelo nome, ter pelo menos um pregão no lote padrão (BDI 02) desde 2011 e não ter estreado no ano da safra. O campo de mercado do FCA não é lido, porque é declarado pela companhia: a negociação vem do COTAHIST. Não há histórico mínimo: o universo o abandonou porque contar anos no período inteiro olhava para o futuro. As colunas `atende_regra` e `motivo` dizem quem passa e, para quem não passa, a primeira regra que falhou. Uma companhia que passa entra na seleção, que todas as companhias compartilham, e a rodada seguinte é completa. Uma safra só traz os arquivos dos últimos sete anos, então a preparação por safra só aceita uma companhia nova quando a história dela cabe inteira na safra: registro na CVM pelo menos quatro anos depois do primeiro ano da safra, que não pode ter ano faltando, porque o registro traz no máximo as demonstrações dos três exercícios anteriores. Fora disso, a preparação por safra recusa a companhia e pede a preparação completa. A troca de seleção vai às configurações da rodada, e o recibo do preparo registra a seleção de antes e a de depois. Na safra de 02/11/2026, uma das 108 passou: a sucessora da Brisanet (027693), que negocia BRST3 desde 2024-12-05, depois da reorganização. Pela decisão do pesquisador, ela entra pela regra D1: companhia nova a partir da estreia, sem herdar o histórico da Brisanet do universo (026085), na rodada completa do Bloco 7. A seleção com ela é a de `versionado/research/round20`, e a história dela, da DFP 2023 ao ITR de 2026-06-30, cabe na safra de sete anos. A prova, com uma safra montada com os ZIPs guardados, está em `data/audits/bloco7_20261103/conferencia_brisanet.json`. Das outras, 51 não têm ação no FCA, 33 têm ticker sem pregão no lote padrão, como a Suzano Holding e a Rio-Teresópolis, 21 negociam só em balcão, e 2 estrearam em 2026: Compass (PASS3) e União Pet (AUAU3). Essas duas passam na primeira safra de 2027. Os pregões vêm do COTAHIST guardado, que termina em 2026-10-01 até a renovação do mercado (Bloco 8). O FCA é baixado com a safra, e uma safra sem ele usa o de `data/raw/cvm/fca`.

Na publicação, uma companhia do painel sem linha na tabela de companhias do release anterior recebe a linha da planilha de referência (`ingest.REFERENCE`): nome, ticker, código CVM, CNPJ, setor e situação, como a v16 fez com a Rumo. É por essa tabela que a leitura acha a companhia e monta a Ficha, então a publicação para se faltar essa linha. Os relatórios de cobertura chamam de nova a companhia que o release anterior não tinha. **Até a renovação do mercado:** os símbolos são os da v17, que dão o BRST3 à Brisanet antiga (026085) desde 2021. Num release com a 027693, `BRST3` sem data é ambíguo e pede a data, e com a data responde a 026085. A 027693 fica sem ticker nos cortes até o Bloco 8, que usa as janelas de `round20`.

### Fila de curadoria

`curadoria_pendente.parquet`, no release, lista o que uma pessoa precisa olhar. Ela não muda nenhum valor. Toda chave nova entra como `linha_nova`, porque nenhuma regra feita à mão passou por ela. Os detectores apontam os documentos que mais provavelmente pedem uma regra, e cada um nasceu de um caso real:

| Detector | O que acha | Caso de origem |
|---|---|---|
| `escala_declarada_contraditoria` | A regra do próprio motor (D14): mesma conta e janela cerca de mil vezes maior ou menor em outro documento, com escala declarada diferente | Springer, ITR 1T20 |
| `escala_suspeita` | Linha de escala suspeita do portão de qualidade sem explicação registrada | Lista de explicações da v16 e da v17 |
| `transicao_de_escala` | Mudança de escala do portão de qualidade que entra num documento novo | Portão de qualidade |
| `comparativo_consolidado_zerado` | Comparativo consolidado da DRE todo zero, com o individual preenchido | TIM, ITR 1T21 a 3T21 |
| `consolidado_igual_individual` | Receita consolidada do período igual à individual, com os comparativos diferentes | Smart Fit, ITR 2T26, versão 1 |
| `quebra_fco` | DFC pelo outro método em relação ao documento anterior da companhia | Alertas de FCO da v17 |

Refeito em 05/12/2026 com o pareamento do comparativo pela janela, sobre as entradas da rodada3: nos 305 ITR do 2T26 (289 de versão 1), tratados como novos, os detectores de documento deram 7 achados em 6 documentos. São 3 `comparativo_consolidado_zerado` (Dohler, Minasmáquinas e TIM), 3 `consolidado_igual_individual` (Dohler, Recrusul e Nexpe) e 1 `quebra_fco` (024953, direto depois de indireto). A Smart Fit não aparece porque a versão 1 do ITR 2T26 (160180) saiu das entradas por `versoes_fora`. A conta de antes também dava 7 achados em 6 documentos, mas sobre 284 documentos e com a Smart Fit entre eles. O detector de escala acha a Springer quando o ITR 1T20 é tratado como novo.

### Estado da fila entre releases

Os detectores só olham os documentos que o release anterior não tinha. Sem estado, um achado que ninguém resolveu sumia no release seguinte quando a companhia não entregava documento novo, e não dava para saber se tinha saído por estar resolvido. Agora a decisão sobre cada achado fica num registro, e a fila de um release é a soma de duas partes (`curation.carry`):

- os achados novos, como antes;
- os achados da fila do release anterior que continuam abertos.

Cada linha da fila ganha duas colunas: `estado` (`pendente`, ou `revisado_sem_mudanca` quando fica visível depois de revisado) e `desde`, o release em que o achado apareceu pela primeira vez. Uma fila publicada antes dessas colunas conta como `desde` o próprio release anterior. A fila publicada nunca é reescrita: uma decisão vale a partir do release seguinte. O recibo (`release.json`) traz as contagens em `curadoria` (`novos`, `carregados`, `fora_por_decisao`, `encerrados_por_documento` quando o documento saiu da lista, `encerrados_por_versao_nova`, `linha_nova_nao_carregada`, `painel_inteiro_nao_carregado` e o total `por_estado`), a lista `decisoes_sem_achado` e o sha256 do registro em `curadoria_decisoes`. Os releases de mercado e de base copiam a fila do anterior sem mudança.

A fila anterior vem da chave `curation` do release anterior. Um release anterior sem essa chave (antes da fila) começa a fila do zero. Com a chave e sem o arquivo em disco, por exemplo porque o OneDrive não sincronizou, a publicação para: seguir apagaria os achados abertos sem aviso.

As regras, iguais para todas as companhias, foram decididas pelo pesquisador em 05/12/2026 e decidem o que passa adiante. Cada uma é uma constante no topo de `marketdata/live/curation.py`: mudar a resposta é mudar a constante, e os testes (`tests/test_live_curation.py`) cobrem os dois valores de cada uma.

| Constante | Valor | O que faz |
|---|---|---|
| `LINHA_NOVA_PASSA_ADIANTE` | `False` | `linha_nova` não passa adiante. A marca `curadoria_pendente` da base viva já carrega a chave nova, contra a v17. |
| `ENCERRA_QUANDO_DOCUMENTO_SAI` | `True` | O achado se encerra sozinho quando o documento sai das entradas do release, por versão nova ou por `versoes_fora`. A pergunta era sobre aquele documento; a versão nova passa pelos detectores como documento novo. A lista de documentos da rodada só cresce, e a versão substituída continua nela. Por isso a versão nova encerra o achado quando a lista tem uma versão maior (`filing_version`) do mesmo demonstrativo: mesma companhia, tipo de documento e data de referência. `versoes_fora` tira o documento da lista. |
| `ESCALA_REVISADA_SAI_DA_FILA` | `True` | `escala_suspeita` lê o painel inteiro e volta em todo release. Depois de decidida no registro, sai da fila. Com `False`, fica na fila com o estado da decisão. |
| `DETECTORES_DE_PAINEL_INTEIRO` | `("escala_suspeita",)` | Consequência da regra anterior. Um detector que relê o painel inteiro não é carregado: se não achou a linha de novo, a condição acabou, por explicação em `scale_explanations` ou porque o valor mudou. Carregado, o achado voltaria `pendente` (a mesma decisão teria de ir a dois lugares) ou sairia duplicado quando o documento da linha muda. Achado de novo, mantém o `desde` da primeira vez. |

A decisão de 05/12/2026 também tirou a coluna `ticker` dos releases vivos, e a `v10d_ticker` sai junto (ver acima).

**Como registrar uma decisão.** O registro é `versionado/live/curadoria_decisoes.json`. Ele fica em `/data/`, que o git ignora, então entra no controle com `git add -f`, como `regras_curadas.json`. Cada decisão vai na lista `decisoes`, com estes campos:

```json
{"company_id": "BR_CVM_<código>", "reference_date": "<AAAA-MM-DD, da fila>", "document_id": "<número, da fila>", "detector": "comparativo_consolidado_zerado",
 "estado": "revisado_sem_mudanca", "data": "<dia da decisão>", "release": "<release cuja fila foi lida>",
 "motivo": "comparativo consolidado enviado zerado; os valores do ano anterior continuam os da v17", "prova": "<caminho da nota ou do documento>"}
```

- A chave do achado é `company_id`, `reference_date`, `document_id` e `detector`, copiados da fila. O texto do `detalhe` não entra na chave, então mudar a redação de um detector não traz de volta um achado decidido.
- `estado` é `revisado_sem_mudanca` (lido, o valor fica), `regra` (virou regra curada) ou `pendente` (lido, ainda sem decisão: o achado continua na fila).
- `prova`: com `regra`, o `rule_id` da regra em `versionado/live/regras_curadas.json`. A publicação confere que ele existe. Nos outros estados, o caminho do documento ou da nota que sustenta a decisão. Só fica vazio em `pendente`.
- Um achado tem uma decisão só. Para mudar uma decisão, edite a entrada existente.

A publicação lê e confere o registro antes de montar qualquer coisa (`curation.load_decisions`). Um campo faltando, um estado ou detector desconhecido, uma data (`reference_date` ou `data`) fora de AAAA-MM-DD, um achado repetido ou uma regra que não existe param a publicação. Uma decisão lida na fila do release anterior (campo `release` igual a ele) cuja chave não casa com nenhum achado da fila nova nem da anterior não para nada, mas vai para `decisoes_sem_achado` no recibo: confira a chave copiada da fila. Decisões de releases mais antigos já foram aplicadas e não entram nessa lista. Um achado sem `document_id` (por exemplo, `escala_suspeita` com `observation_document` nulo) é decidido com `document_id` vazio (`""` ou `null`) no registro. A decisão vazia casa só com achado sem documento: não decide o achado da mesma companhia, data e detector que tem `document_id`, e uma decisão com documento não decide o achado sem ele. A chave vazia continua única, então duas decisões vazias para o mesmo achado param a publicação.

Para o `detalhe` não mudar entre duas execuções das mesmas entradas, cada detector escolhe sempre a mesma linha quando um documento tem mais de uma janela ou escopo: ordena antes de ficar com a primeira. Em `consolidado_igual_individual`, o comparativo de uma janela é a mesma janela um ano antes, no mesmo documento. Uma data que é fim de mês vai ao fim do mesmo mês um ano antes, para todas as companhias: o exercício que fecha em 2025-02-28 compara com a janela que fecha em 2024-02-29. Antes, ele era casado só pelo número do documento e podia ler o comparativo de outra janela (Nexpe: 179.000 contra 513.000).

### Da fila à regra

Uma regra que o pesquisador aprova ao ler a fila vai para `versionado/live/regras_curadas.json`, nunca para o catálogo da v17 (`documentary_control_rules_v8.json`), que não muda. O preparo de uma safra soma as duas listas (`vintage.release_catalog`) e para se um id se repetir: a regra curada acrescenta, não substitui. Cada regra leva a prova, com o pacote do RAD guardado em `data/audits/<pasta>/fontes`, baixado com `python -I`.

**Regra nova em documento que a rodada já tem (11/12/2026).** Os controles são escritos no preparo, um documento por vez. Até 11/12/2026 o preparo de uma safra só aplicava o catálogo aos documentos novos, e uma regra curada para um documento já processado (as 16 da 004448 no ITR 3T26, doc 162721) ficava de fora em silêncio. Agora:

- O preparo grava, ao lado dos controles da rodada, as regras curadas com que eles foram escritos (`insumos/regras_curadas_aplicadas.json`).
- Na safra seguinte, todo documento da rodada anterior que uma regra nova, mudada ou retirada alcança tem os controles refeitos com as linhas da safra (`vintage.refreshed_controls`). Antes de trocar, a prova: os controles refeitos com as regras de antes têm de devolver, coluna por coluna, as linhas que estão no arquivo. Só então as linhas da safra são as mesmas de que o arquivo saiu, e só a regra muda. Documento que a safra não traz, ou que não devolve as linhas, para o preparo. Numa rodada de antes do registro, o documento que já mostra a regra na linha que ela seleciona e não está na safra conta como em dia (`em_dia_pela_marca`).
- Uma safra sem documento novo é aceita quando alguma regra curada mudou: as contas e os documentos são os da rodada anterior, e só os controles mudam. O recibo traz `controles_refeitos` e `regras_curadas`.
- O `preparar` e o `rodar` (inteiro, piloto ou `--a-partir`) param se uma regra curada alcança documento da rodada e não está na linha que ela seleciona, ou se difere do que o registro diz (`update.curated_rules_guard`). Uma regra aprovada depois do preparo não passa em silêncio: prepare de novo.
- O registro guarda também a política dos controles (`ingest.control_policy()`). Desde 11/12/2026 ela inclui `reconciliation_before_documentary_rules` (decisão do pesquisador): a equação que reprova com os valores do documento continua restringindo as parcelas que nenhuma regra documental alcança. Quando a política muda, a safra refaz, com a mesma prova, os documentos da rodada anterior que uma regra documental alcança e que `versionado/live/politica_controles_provas.json` não mostra sem mudança (medição no PC, parte R2); o `preparar` e o `rodar` param se algum ficar de fora. Uma mudança nas chaves do próprio motor (`ingest.CONTROL_RULES`) para a safra: pede os controles refeitos inteiros.
- A safra leva para os insumos novos os arquivos da rodada anterior que as configurações leem e ela não reescreveu (cópia do dicionário, catálogo do EBITDA divulgado), em `herdados`. Antes, as configurações apontariam para um arquivo ausente.

As regras de controle valem por documento, então aplicar uma regra nova não pede a rodada completa:

```bash
python -m marketdata atualizar preparar <rotulo>_1 --safra <a mesma safra> --a-partir <rotulo> [--quebras-receita] [--versoes-fora]   # as mesmas opções da rodada
python -m marketdata atualizar rodar <rotulo>_1 --a-partir <rotulo> --destacado   # só a companhia da regra é recalculada
```

O preparo a partir da base pede o disco da rodada completa quando a seleção mudou. Para o incremental, chame `update.prepare_vintage(..., minimum_gb=update.MIN_FREE_INCREMENTAL_GB)`. A troca de caminhos nas configurações é feita numa passada só, o caminho mais longo primeiro: `vivo_<rotulo>_1` a partir de `vivo_<rotulo>` não vira mais `vivo_<rotulo>_1_1`.

**Primeiro caso, Bloco 7:** a Celgpar (021393) adotou em 2026 o pronunciamento para entidades em liquidação. Ela envia os quadros padrão do ITR com a coluna do período zerada, com a justificativa do item 35, e publica as demonstrações de liquidação nas notas. A v17 marcou o 1T26 e o 2T26 como janela não reportada (D4/D11: extinção real fica, modelo zerado sai). O ITR 3T26 (162684) chegou na safra sem regra, e a linha dela no painel saiu com 54 células em zero, o ativo entre elas, até o detector `escala_suspeita` apontar o caso. `versionado/audits/bloco7_20261125/regras_celgpar.py` gera as 31 regras pelo critério da v17. O mesmo critério aplicado ao 2T26 devolve as 31 regras do catálogo v8. Enquanto a Celgpar estiver em liquidação, cada ITR novo dela pede o mesmo passo.

### Versão com erro provado

Pela regra do PIT, a primeira versão entregue é a que vale, porque foi o que o mercado viu. Às vezes ela traz um erro de preenchimento que a companhia corrige dias depois: no ITR 2T26 da Smart Fit (160180), a coluna consolidada repetiu a receita individual, e a versão 2 (160235) corrigiu no dia seguinte. Por decisão do pesquisador (28/11/2026), com o erro provado a reapresentação toma o lugar da primeira versão, com a data de conhecimento da reapresentação. A prova é uma regra só, igual para todas as companhias (`marketdata/live/versions.py`): a primeira versão tem a receita consolidada do período igual à individual, sem ser zero, e uma versão posterior do mesmo documento traz a receita consolidada da mesma janela diferente da individual e da primeira versão. O comparativo não entra na prova: a DFP 2022 da Smart Fit (124210) repete a receita individual nos dois anos, e o detector `consolidado_igual_individual`, que exige comparativos diferentes, não a pega. Sem versão posterior que corrija, a versão fica. Na rodada vivo_bloco7_1 (20.937 documentos), 35 versões têm a receita igual nos dois escopos e uma versão posterior; duas ficam provadas, 124210 e 160180.

Retirar a primeira versão vale também para o passado: na formação de 31/03/2023 a DFP 2022 da Smart Fit ainda não tinha a versão 2 (entregue em 30/05/2023), então a linha usa o documento anterior ou fica sem o dado até a reapresentação.

```bash
python versionado/audits/versoes_erro_20261130/buscar_versoes.py <rodada>          # lista as versões provadas em todo o histórico
python -m marketdata atualizar preparar <rotulo> --versoes-fora [...]          # tira das entradas as versões de versionado/live/versoes_fora.json
```

`versionado/live/versoes_fora.json` é escrito por uma pessoa depois de conferir a lista, com a prova de cada versão. Sem `--versoes-fora`, as entradas guardam todas as versões. A linha da reapresentação sai com `first_version_missing_alert` verdadeiro.

### Receita que muda de apresentação no meio do ano

Um ITR traz o trimestre isolado e o acumulado do ano. Quando a companhia muda a forma de apresentar a receita no meio do exercício, o trimestre que o documento novo informa não bate com o acumulado dele menos o acumulado do documento anterior. A Hapvida, em 2024 e 2025, apresenta o 1T e o 2T líquidos da despesa de seguros e o 3T e o ano brutos. O TTM somado de quatro trimestres junta as duas apresentações: em 31/03/2025 deu R$ 17,1 bi, contra R$ 28,9 bi do ano de 2024, e o motor não marcava nada.

A prova é uma regra só, igual para todas as companhias (`marketdata/live/breaks.py`): na primeira versão de um ITR, a receita (3.01) do trimestre isolado difere da diferença dos acumulados em mais de 5% do trimestre e em mais de R$ 1 milhão. A quebra prova que os números não batem, não a causa. Na medição de 29/11/2026, a seleção tem 142 quebras no consolidado, em 86 companhias.

Regra do pesquisador (29/11/2026): o TTM somado que contém um trimestre com quebra passa para a rota do acumulado do próprio motor (anual anterior mais o acumulado do ano menos o acumulado do ano anterior), marcado com `accepted_quarters_presentation_break` nos avisos. Os dois acumulados vêm dos documentos conhecidos no corte, então só o anual pode estar na outra apresentação, e o erro que sobra é a variação, de um ano para o outro, do que foi reclassificado. Sem essa rota, o TTM fica vazio com a mesma causa. Uma rota do acumulado negativa não é aceita para a receita: o TTM fica vazio com a causa `accepted_quarters_presentation_break_negative_accumulated_route`. Na simulação de 30/11/2026, na trilha da vivo_bloco7_1, foram 231 TTMs somados afetados, de 86 companhias: 170 ganham a rota do acumulado, 61 ficam vazios (58 por base contábil não comprovada depois da reapresentação) e 2 seriam negativos. Na base viva, a linha ganha a marca `ttm_quebra_apresentacao`. O anual de dezembro e as rotas próprias do motor não mudam.

```bash
python -m marketdata atualizar preparar <rotulo> --quebras-receita [...]       # põe a trava nos dois contratos, a partir das entradas da rodada
```

Uma célula cujos documentos uma pessoa leu entra em `versionado/live/quebras_excecoes.json`, com a prova: `keep_sum` mantém a soma (o comparativo do documento estava errado, como na 004448 em 31/03/2026) e `empty` deixa vazio (nenhuma rota tem documento, como na 003182 em 31/03/2014). `proven_value` grava o TTM montado pela pessoa a partir dos documentos (valor em R$, `documents` com os document_id, `accounts` com as contas e `known_at` com a data de entrega do último deles); a célula sai com a rota `documented_value_across_presentation_break` e a marca da quebra, e fica vazia com causa se o corte dela é anterior a `known_at`. Uma célula da lista vale mesmo onde a regra não viu quebra (Hapvida 31/03 e 30/06/2024: a mudança no 1T não tem trimestre isolado para comparar), mas só nas variáveis da receita trimestral. Prova das três células extremas: `versionado/audits/receita_apresentacao_20261129/prova_extremos.md`. Uma nota explicativa de documento entregue até o corte vale como prova da ponte quando a companhia reclassifica a receita e reapresenta só o ano anterior (regra do pesquisador de 05/12/2026; Mills 30/09/2013 e 30/09/2018, prova em `versionado/audits/receita_ttm_011207_022012_20261205/prova.md`). A lista sai em `quebras_receita.csv`, na pasta de insumos da rodada. Uma exceção pode valer numa visão só (`visoes`: `["pit"]` ou `["reapresentado"]`; sem o campo, nas duas): na outra a célula fica vazia, com a mesma prova, porque nada prova o valor ali (Hapvida 31/03, 30/06 e 30/09/2024: o valor provado usa a anual de 2023 conhecida na data, e a reapresentada lê a anual corrigida na DFP 2024). Por isso cada contrato sai em duas cópias nas entradas da rodada, a do ponto no tempo e a `_reapresentado`, lida pelas configurações reapresentadas. O incremental (`--a-partir` em `rodar`) recusa duas rodadas cujas travas diferem em qualquer ponto (quebras, exceções, versão ou variáveis), e também uma com trava contra outra sem: a trava inteira, com a versão, entra no hash da convenção do TTM (`ttm_policy_sha256`) de todas as linhas de todas as companhias, e uma companhia reaproveitada ficaria com o hash antigo, que a exportação recusa misturar (rodada 2b, 01/12/2026). Uma rodada anterior às cópias `_reapresentado` conta como tendo a mesma trava nas duas visões. Uma safra (`preparar --safra --a-partir`) aceita `--quebras-receita` e refaz a lista com os documentos novos, gravando os contratos nas entradas dela; sem a opção, uma safra preparada a partir de rodada com a trava é recusada. A versão da trava segue a lista, não o rótulo da rodada. Limites: uma quebra que só aparece no 1T ou no anual não é vista (não há trimestre isolado para comparar); dois acumulados que mudam juntos se compensam; o exercício precisa começar em janeiro.

**Obra de concessão no capex** (decisão do pesquisador de 09/12/2026; `marketdata/analytics/concession_works.py`, regra em `versionado/live/capex_obra_concessao.json`). Com o arquivo da regra presente, o `preparar` grava em `insumos/dicionario_obra_concessao.json` uma cópia do dicionário do estágio corrente (o de `--dicionario`, ou o da v17) com a chave `capex_concession_works` e versão própria, e as configurações passam a ler essa cópia; o recibo traz `obra_concessao`. Com `--contratos-v17` a regra fica desligada. A linha de investimento da DFC que é só adição ao ativo contratual entra no `capex`, no `capex_intangible` e no `fcf`; a linha mista, a de transmissão e a que não tem prova ficam fora. Duas decisões do pesquisador de 09/12/2026 fecham os casos de borda. "Linha ausente antes vale zero" (cartão das 16:27 UTC): no ano em que a obra troca de linha, a janela que termina antes da primeira aparição da linha (a data de referência do primeiro documento da companhia que a traz), em documento que publicou a janela na DFC de investimento sem a linha, vale zero; a obra soma só os períodos em que a linha existe e a célula leva também a hipótese `concession_works_line_absent_before_first_appearance_counts_as_zero`. O trimestre em que a linha aparece no meio do ano é o acumulado atual menos zero. A linha que some depois de ter aparecido e a janela que nenhum documento publicou não valem zero. "Fica como hoje, com aviso" (cartão das 16:28 UTC): com linha de obra que o motor não prova (duas linhas, soma negativa, unidade incompatível, janela que falta, obra lida de documento diferente do que o capex lê na mesma janela), o capex da célula fica como está, com o rótulo `obra_de_concessao_sem_prova`. O painel ganha `capex_ttm__concession_works` e `capex_quarter__concession_works` (`inclui_obra_de_concessao`, `obra_de_concessao_sem_prova`, `sem_linha_de_obra`). É mudança de dicionário: só vale em rodada inteira. **Atenção ao dicionário de origem:** sem `--dicionario`, a chave é posta numa cópia do dicionário da v17 (v10d), como em todo preparo; a rodada que usa outro dicionário (o de 30/11 da rodada4, o do juiz do EBITDA) tem de passá-lo em `--dicionario`, e o recibo (`obra_concessao.dicionario_de_origem` e `origem_dada_por_dicionario`) diz de qual partiu (conferência M2 de 09/12/2026).

## Quando compensa

| Situação | Companhias que mudam | Tempo medido |
|---|---|---|
| Rodada completa | 429 | 2h38 sem interrupção, e 2h51 quando o vigia de memória fez retomar |
| Rodada completa com seleção nova, ensaio de 04/11/2026 | 430 | 2h53, com uma retomada |
| Incremental por uma regra curada, Bloco 7 (25/11/2026) | 1 | 21 min |
| Incremental em temporada de ITR | 267 | 2h14 |
| Incremental entre temporadas, corte parado | 11 | 26 min |
| Safra real fora de temporada, corte movido | 32 | 1h51 |

Em temporada, o incremental economiza pouco: 15%. Entre temporadas, recalcular 11 companhias custa um sexto da rodada completa. Cerca de 11 desses 26 minutos não dependem de quantas companhias mudam: o ICPC 09 roda inteiro, cerca de 3 minutos, as lacunas levam cerca de 3 minutos, e a reintegração reescreve os arquivos consolidados, cerca de 5 minutos.

**Uma safra real move o corte do reapresentado, e isso domina o tempo.** `snapshot_cutoff` entra em cada linha do reapresentado, então, quando a safra avança a data, as etapas do reapresentado rodam inteiras e só as do PIT reaproveitam. Na safra de 02/11/2026, com 34 documentos de 32 companhias, o PIT levou 14 minutos, sendo 10 de regeneração, 3 de reintegração e 1 de lacunas. O reapresentado levou 1h33, sendo 81 minutos de regeneração, 10 de reintegração e 1 de lacunas. O ICPC 09 e as lacunas finais levaram 4 minutos. Mesmo assim, são 47 minutos a menos que a rodada completa.

**Regra de uso:** com mudança compartilhada, rodada completa. Fora isso, incremental, inclusive em temporada, porque o ganho é pequeno, mas não custa nada. A rodada completa fica como reserva e como conferência quando algo parecer errado.

## Disco

| Caminho | Piso livre para preparar | Escrita |
|---|---|---|
| Rodada completa | 52 GB | cerca de 27 GB |
| Incremental | 35 GB | de 13 a 22 GB |

O preparo de uma safra pede o piso do incremental, ou o da rodada completa quando a seleção muda. As partições das companhias reaproveitadas são hard links para a rodada anterior: não ocupam espaço novo e sobrevivem quando ela é apagada. Os arquivos consolidados, cerca de 12 GB, são sempre reescritos. Numa safra que move o corte, o reapresentado é reescrito inteiro: a safra de 02/11/2026 escreveu 22 GB próprios e dividiu só 5 GB com a rodada anterior. A rodada anterior só precisa ficar enquanto for a base da próxima: as partições continuam, e cada rodada guarda seus arquivos de rodada. Antes de apagar staging, peça autorização e confira que a pasta não tem junction.

## Mercado e base viva

O mercado (preços, eventos, juros e fatores) é renovado em safras datadas, separadas da safra da CVM. O Bloco 8 do [plano](../pesquisa/PLANO_ATUALIZACAO.md) é a primeira vez; o registro está em `versionado/audits/bloco8_20261126/LEIA_ME.md`.

```powershell
python -m marketdata fontes b3      # COTAHIST do ano (data/research/cotahist_b3_<data>) e eventos B3 dos códigos das séries da v17 e dos negociados depois delas (eventos_b3_<data>)
python -m marketdata fontes yahoo   # gráfico diário dos símbolos do Yahoo da v17, até o último pregão da safra do COTAHIST (precos_yahoo_<data>)
python -m marketdata fontes cdi     # SGS 12 do BCB (cdi_bcb_<data>)
python -m marketdata fontes nefin   # fatores do NEFIN; sem pasta nova quando o arquivo não mudou
```

- **Ordem:** `fontes b3` antes de `fontes yahoo`, porque o fim do Yahoo é o último pregão do COTAHIST novo, nunca o dia corrente. Uma barra de pregão aberto entraria na safra.
- **Códigos consultados na B3:** os códigos de quatro letras das séries de referência da v17, com a companhia de antes (`issuer_codes`), e mais todo código negociado no à vista da safra (mercado 010, BDI v1) depois do fim dessas séries. As séries terminam em 01/10/2026, e uma companhia que trocou de código depois disso só é consultada por essa segunda parte: a Fictor (015423), ex-ATOM, negocia FICT e depois FASA. A companhia do código novo vem do FCA, onde a própria companhia declara pelo CNPJ o código de negociação das ações, e do cadastro da CVM, que dá o código CVM desse CNPJ (o ativo, quando o CNPJ tem mais de um). O ticker negociado tem de estar declarado inteiro no FCA (FASA3, não só FASA): um código de outro mercado com as mesmas quatro letras não dá a companhia. O FCA e o cadastro são os da safra da CVM mais nova em `data/raw/safras`, ou os guardados em `data/raw/cvm` quando ela não os tem. Sem FCA ou sem cadastro, a coleta para antes de gravar o COTAHIST, para que a nova tentativa no mesmo dia não pare em "a safra já existe". A regra é a mesma para todas as companhias, sem filtro de setor nem de universo: entram também bancos, seguradoras e outras companhias fora do universo que negociam desde antes das séries, e cada BDR vai para `sem_companhia` (do FCA só se leem ações e units). A consulta à B3 é maior do que a lista das companhias que trocaram de código. Restringir é decisão pendente do pesquisador ([pendências](../pesquisa/PENDENCIAS_PROXIMA_VERSAO.md)). O uso dos eventos em `capitalizacao.eventos_b3` é por `company_id`, então uma companhia fora do universo não muda a base. Um código sem CNPJ no FCA, com o ticker não declarado inteiro, declarado por mais de um CNPJ ou com um CNPJ sem um único código CVM não é consultado nem adivinhado: fica em `pedido.json`, em `depois_das_series.sem_companhia`, com a causa. O `pedido.json` diz a origem de cada código (`origem_do_codigo`: `series` ou `negociado_depois_das_series`) e guarda a prova de cada código acrescentado: tickers, CNPJ, companhia, o primeiro pregão depois das séries (`primeiro_pregao_depois_das_series`), o primeiro pregão em toda a série à vista (`primeiro_pregao_na_serie`) e se o código estreou depois das séries (`estreou_depois_das_series`). Um banco antigo aparece com o primeiro pregão depois das séries em 02/10/2026, mas com `estreou_depois_das_series` falso. O retorno da coleta lista os acrescentados que estrearam depois das séries e os acrescentados cujo código CVM da B3 difere do da companhia do FCA (em `emissores.parquet`, `code_cvm` e `same_cvm`).
- **Safra:** pasta nova com sha256, nunca sobrescrita. Uma coleta interrompida retoma da pasta `.parcial`, porque as respostas e capturas guardadas são reaproveitadas. O ZIP do COTAHIST da v17, em `data/raw/b3/cotahist`, não é tocado.
- **Leitura do COTAHIST:** `market.parse_cotahist_vista` refaz o arquivo à vista de 2026 da v11 a partir do ZIP que ele cita. Uma linha de outro mercado com tamanho errado chega ao leitor em branco e fica no manifesto. A safra de 26/11/2026 trouxe uma: o FR0T5L, do mercado 017, tem um "Â" em UTF-8 dentro do arquivo latin1. Uma linha do à vista com tamanho errado para a leitura.
- **Emenda, por decisão do pesquisador (26/11/2026):** os insumos da v17 ficam como estão, e a safra nova só estende depois de 01/10/2026. Revisão do passado vai para lista, sem aplicação (`marketdata/live/market.py`, prova em `versionado/audits/bloco8_20261126/prova_extensao.py`).
- **Sobreposição:** `versionado/audits/bloco8_20261126/sobreposicao.py` mede o que a safra nova diz sobre o passado que a v17 já tinha.

### Formação viva

> **Desde 13/12/2026 (tarefa C1 do plano):** os scripts de `versionado/audits/bloco8_20261126` citados abaixo saíram do master e ficam na tag `arquivo-pre-c1` (`git checkout arquivo-pre-c1 -- versionado/audits/bloco8_20261126`). A parte da base e da formação é feita pelo comando `python -m marketdata cadeia-base` ([cadeia da base](../../versionado/audits/cadeia_base_20261212/LEIA_ME.md)); a fila de curadoria do mercado (`formacao/fila.py`) e a sobreposição ainda não estão no pacote e entram na fase D do plano, antes da rodada inteira nova. Os insumos que esses scripts liam estão em `versionado/insumos/`, e o caminho antigo continua valendo pela leitura.

```powershell
python versionado/research/mercado_vivo_bloco8_20261126/montar.py        # insumos emendados até o último pregão da safra
python versionado/audits/bloco8_20261126/formacao/configurar.py         # rodadas A (mercado da v17) e B (emendado) em C:/motor_execucoes/bloco8_formacao
python -m marketdata formation C:/motor_execucoes/bloco8_formacao/A/formacao.json
python -m marketdata formation C:/motor_execucoes/bloco8_formacao/B/formacao.json
python versionado/audits/bloco8_20261126/formacao/comparar.py           # trava: A contra a v17 por causa, B contra A
python versionado/audits/bloco8_20261126/formacao/fila.py               # fila de curadoria do mercado
```

- **Duas rodadas:** a A isola as causas decididas (painel, símbolos, capitalização), e a B, a emenda. B tem de dar os mesmos sinais que A. Cada rodada leva menos de 20 segundos.
- **Retorno da última data:** a linha da data nova fica só com os sinais (`window_not_complete_in_calendar`). O retorno entra na atualização seguinte do mercado.

### Símbolos da leitura

```powershell
python versionado/research/simbolos_bloco8_20261126/montar.py   # instrumentos, janelas e datas dos símbolos, com mercado.json
python -m marketdata atualizar mercado bloco8_1 --mercado versionado/research/simbolos_bloco8_20261126 --anterior bloco7_1 [--so-montar]
```

- **Release de mercado:** `atualizar mercado` publica os arquivos do release anterior byte a byte, conferidos contra o sha256 do `release.json` dele, com os símbolos da pasta de mercado. Ele passa pelas mesmas conferências da leitura e do catálogo e só então é registrado.
- **Herança:** um release contábil novo (`atualizar publicar`) herda os símbolos do release anterior, e não os da v17. Antes, ele voltaria aos da v17 e desfaria o `bloco8_1`.
- **Conferência:** `versionado/audits/bloco8_20261126/simbolos/comparar_simbolos.py` compara os intervalos de símbolo com os do release anterior e exige uma causa de uma lista fechada para cada mudança. A conferência da leitura do release novo tem de dar zero omissões conhecidas.

### Capitalização

Depois de `atualizar mercado` e antes da formação viva, a capitalização (valor de mercado por companhia e mês) recebe as correções com documento. O valor de mercado é a soma, classe por classe, de ações vezes preço no fim do mês, e a formação lê só a linha mensal e dela só `me_documental`. Por isso só `me_documental` muda.

```powershell
python -m marketdata atualizar capitalizacao <rotulo> --base-capitalizacao <parquet> --regras versionado/live/capitalizacao `
    --esperado versionado/live/capitalizacao/esperado/<safra>.json --saida C:/motor_execucoes/capitalizacao_<rotulo> [--mes-cobertura AAAA-MM]
```

- **O que faz:** as partes A (erros provados com documento), B (recuo com o quadro de capital do FRE nos meses de `ESCOPO_B`) e C (escala de preço que contradiz o capital e o patrimônio), nessa ordem, com as regras iguais para todas as companhias de [versionado/live/capitalizacao](../../versionado/live/capitalizacao/LEIA_ME.md). Código: `marketdata/live/capitalizacao.py`.
- **Para quando:** uma contagem difere da do arquivo `esperado` (como o `EXPECTED` de `corrigir.py`), um insumo tem sha256 diferente do registrado no esperado, o "antes" de uma correção não bate com a tabela, uma linha é decidida duas vezes, ou um salto de preço acima de `FATOR_SALTO` aparece sem conferência em `conferidos.json`.
- **Trava de cobertura:** a formação junta a capitalização à esquerda, e um mês sem linha nenhuma daria valor de mercado vazio a todas as companhias sem erro. O comando exige `--mes-cobertura` (o mês da formação, sem padrão) e para quando esse mês não tem nenhuma linha mensal, e lista em `cobertura.json`, sem parar, a companhia que tinha linha no mês anterior e não tem no novo. De 25 a 32 companhias por data sem linha é normal. Ainda falta o script que configura a formação viva chamar a mesma função (`capitalizacao.cobertura`); está em PENDENCIAS 0o.
- **Saídas:** o parquet, `correcoes_capitalizacao_unica.csv`, `c_nao_testadas.csv`, `revisao_b_documento_seguinte.csv`, `log_marca.csv` (o log da marca `capitalizacao_viva_corrigida` na regra b), `logs_marca.json` (os logs que `FlagSources.live_capitalization` lê, na ordem: Bloco 8, auditoria, capitalização única e o novo), `recibo.json`, `cobertura.json` e `manifest.json`, com o sha256 de cada insumo, das regras, do esperado e das saídas. Uma pasta de saída existente só é aceita com saídas iguais.
- **Reprodução de 03/12/2026:** `--base-capitalizacao versionado/research/ff3_capitalizacao_auditoria_20261128/capitalizacao_documental_contemporanea.parquet` com o esperado `capunica_20261203.json` e os insumos padrão dá o parquet de `versionado/research/ff3_capitalizacao_unica_20261203` (sha256 `360f93d5…`), o CSV de correções (`62469687…`) e o `log_marca.csv` da `base_capunica_20261204`, byte a byte (`tests/test_live_capitalizacao.py`). O sha256 do arquivo parquet depende do build do polars, gravado no campo `created_by` do rodapé: no PC (polars 2.1.0, `build <unknown>`) ele sai diferente de `360f93d5…`, com os mesmos dados. Por isso o manifest grava também `saidas_sha256_dados`, o sha256 do parquet com o `created_by` normalizado (`capitalizacao.sha256_parquet_dados`; `a9d0e11b…` na reprodução de 03/12, no PC e no contêiner). O teste confere esse sha256, a tabela célula a célula e, quando o `created_by` é o mesmo, o arquivo byte a byte. Para comparar execuções de máquinas diferentes, use `saidas_sha256_dados`; uma pasta de saída gravada em outro build não é aceita como já gravada. No mês novo, os insumos parquet levam `sha256_dados` também; um insumo que não se normaliza fica com `null` e a causa, sem parar a execução.

#### Mês novo

Quando o FF3 entrega uma linha-base nova (a tabela inteira refeita, com os meses novos), ela não substitui a tabela vigente: só os meses novos entram. O FF3 refaz o passado a cada rodada, e um mês antigo pode sair diferente por documento reapresentado ou preço revisto; as correções antigas foram feitas sobre a tabela antiga. Por isso o passado fica congelado, e o que mudou nele vira lista para a curadoria (decisões D1, D2, D3 e D5 do pesquisador, 07/12/2026).

```powershell
python -I -X utf8 -m marketdata atualizar fre-capital <rotulo> --saida C:/motor_execucoes/fre_capital_<data>    # o FRE de 2010 ao ano corrente
python -m marketdata atualizar capitalizacao <rotulo> --base-capitalizacao <linha-base nova do FF3> `
    --anterior <tabela vigente> --regras versionado/live/capitalizacao --saida C:/motor_execucoes/capitalizacao_<rotulo> `
    --mes-cobertura AAAA-MM --fre-capital C:/motor_execucoes/fre_capital_<data> --patrimonio <release> [--ultimo-mes-congelado AAAA-MM]
```

- **Mês completo (D2):** o mês é completo quando a data do preço (`d`) é o último pregão da B3 no mês, regra igual para todas as linhas. O 2026-10 da tabela vigente tem `d` = 01/10/2026: não é completo, e a linha nova o substitui.
- **Congelar e emendar (D1):** os meses até o último mês completo da vigente (ou `--ultimo-mes-congelado`, que tem de ser completo) ficam iguais a ela, célula a célula. Só entram as linhas posteriores da linha-base nova. `diferencas_passado.csv` lista, sem aplicar, cada linha dos meses congelados em que a linha-base nova difere da linha-base da vigente (o valor antes da correção mais antiga daquela linha), e as linhas substituídas depois do congelado (`aplicado` verdadeiro). A linha vigente posterior ao congelado que a linha-base nova não traz sai da tabela e é listada como `retirada_sem_linha_nova` (lista, não para, como a companhia que some da trava de cobertura); o manifest a conta em `retiradas_sem_linha_nova`. Depois do congelamento, a companhia fica sem linha naquele mês.
- **Data de conhecimento:** a linha nova cuja data do preço (`d`) ou entrega de documento lido (`pub_ON`, `pub_PN`) é posterior à data de conhecimento `a` faz a execução parar: as regras do mês novo confiam que a linha só lê o que já fora entregue.
- **Mês da formação completo:** o mês de `--mes-cobertura` tem de ser completo na tabela de saída. Uma linha-base rodada no meio do mês traz o preço do primeiro dia, e a execução para; rode o FF3 depois do fim do mês.
- **Correções de estrutura (D3):** `estruturais.json` (a Schulz, com a PN fora da soma) vale nas linhas novas enquanto o documento que a linha lê mostra a mesma estrutura; se ele contradiz, a execução para e o caso vai à curadoria. A pendente (a Tenda) fica NA com a causa `pendente_triagem` até a triagem.
- **Erro provado (D5):** `erro_provado.csv` é o registro único das correções com documento; uma linha de mês novo nele é aplicada se o "antes" bate com a linha nova. Correção nova entra só por revisão com documento. Nos meses congelados nada é aplicado (D1): a última linha do registro de cada companhia e mês tem de ser o valor da tabela; a que não bate, ou que não tem linha mensal, vai para `casos_para_curadoria.csv` (`erro_provado_congelado_nao_aplicado` ou `erro_provado_congelado_sem_linha`), e o manifest a conta.
- **Data da prova (decisão "Corrige, com a data da prova", 13/12/2026):** cada linha de `erro_provado.csv` e de `erro_provado_dezembro.csv` tem a data da prova em `erro_provado_datas.csv`; a base inteira para sem ela e grava `erro_provado_data_prova` e `erro_provado_prova_posterior` nas linhas corrigidas. A correção não muda de mês: o estudo que quiser pode excluir as linhas com prova posterior.
- **Correção de mês congelado (decisão "Só quando a base for refeita", 07/12/2026):** o mês novo nunca muda o passado. A correção provada de um mês congelado entra no fim de `erro_provado.csv`, com documento, sha256, motivo e camada própria, e fica listada em `casos_para_curadoria.csv` a cada execução. Ela só vale quando o pesquisador decide refazer a base inteira; quem a aplica é a rodada dessa base nova, de uma vez, para todas as companhias e todos os meses. Toda linha do registro tem sha256, também a que vira NA (decisão "Exigir sempre"). Um documento de quebra sem quantidade nos dados abertos só é trocado por outro com um atestado `.csv` que traga o documento, o zip e o sha256 na mesma linha; sem ele, a troca fica `pendente` e o motivo diz isso (hoje, a Enjoei: ver o item 0o de `docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md`).
- **Detector:** `casos_para_curadoria.csv` aponta as linhas novas cujo valor difere da série de mercado mais de duas vezes e as que têm classe PN fora do conjunto do FF3 sem regra. Ele nunca muda valor.
- **Parte C nas linhas novas (D7):** depois do erro provado e da estrutura, a linha nova cujo valor passa de `LIMITE_C` (1000) vezes o capital social e de 1000 vezes o patrimônio líquido fica NA (`C:NA:escala_contradiz_capital`), salvo fator provado em `conferidos.json`. O capital é o do último FRE entregue até `a`, lido dos pacotes de `--fre-capital`; o patrimônio, o `equity_total` do release `--patrimonio` conhecido até `a`, pela camada de leitura. Sem capital, sem patrimônio ou com patrimônio não positivo, a linha fica fora do alcance: o valor não muda e a causa vai para `teste_c_mes_novo.csv`. A execução para quando a pasta do FRE não tem algum ano de 2010 ao anterior ao da última data `a` (o ano dessa data pode estar ausente, como em janeiro, quando o FRE do ano novo ainda não existe: vale o último documento entregue até `a`, e o manifest lista o ano em `anos_ausentes_aceitos`), quando foi baixada até essa data (faltariam os documentos entregues entre o download e `a`), quando um pacote não tem o sha256 do registro e quando C reprovaria uma linha que o erro provado ou a estrutura já decidiram (vai à curadoria). Rodar sem C só com `--sem-teste-c`, que o manifest registra.
- **Download do FRE:** `atualizar fre-capital` baixa os pacotes dos dados abertos da CVM para uma pasta nova, com o sha256 de cada um em `fre_baixados.json`; uma pasta existente é recusada, porque o pacote do ano corrente muda a cada dia. Em janeiro, o ano novo ainda sem pacote fica registrado como ausente; outro ano ausente para o download. Os pacotes são dados não confiáveis: pasta fora do projeto (uma `--saida` dentro dele é recusada), leitura só com `zipfile` e `csv` e download com `python -I -X utf8`. O `-I` ignora `PYTHONPATH` e a pasta corrente, então pede o pacote instalado no ambiente (`pip install -e .`; confira com `python -I -c "import marketdata"`), e ignora `PYTHONUTF8` e `PYTHONHASHSEED`, por isso o `-X utf8`; o download não depende da semente. O mês novo roda no ambiente padrão do projeto, com as variáveis do CLAUDE.md: ele lê os ZIPs só com `zipfile` e `csv`, de dentro do pacote, e nada da pasta baixada entra no caminho de importação.
- **Meses congelados (D8):** de 2021 ao último mês completo da vigente (2026-09 na tabela de 03/12/2026), o teste C continua o de 03/12/2026, com o capital dos FREs até 2020. O 2026-10 dela, incompleto, é substituído pela linha nova (D2) e passa pelo teste C com as fontes novas; o 2026-10 antigo não tinha correção nem NA de C. A desigualdade com o mês novo é errata para a próxima base (PENDENCIAS 0o).
- **Congelar antes do último mês completo:** `--ultimo-mes-congelado` anterior ao último mês completo da vigente troca as linhas completas posteriores pela linha-base nova. As decisões de B e de C dessas linhas não estão no registro do erro provado e se perderiam, então a execução para se alguma delas tem correção (`correcao_unica` ou `correcao_mes_novo`).
- **Ainda fora:** a parte B tem escopo fixo no passado (D6) e não alcança mês novo.
- **Saídas:** o parquet (com `entrou_apos_congelado` e as colunas `_mes_novo` de registro), `diferencas_passado.csv`, `correcoes_mes_novo.csv`, `casos_para_curadoria.csv`, `teste_c_mes_novo.csv` (as fontes e a causa de cada linha nova), `log_marca.csv` (só as linhas novas cujo valor mudou), `logs_marca.json` (os logs da vigente e o novo), `cobertura.json` e `manifest.json` (com o sha256 do registro do FRE e do painel do patrimônio e as contagens do teste C). Sem `--anterior`, o comando é a reprodução de 03/12/2026, como acima.

#### Base inteira

Quando a base é refeita inteira (decisão do pesquisador de 07/12/2026: "Nada do passado precisa ficar congelado"), a linha-base nova do FF3 entra em todos os meses e as regras valem em todos eles, de uma vez, iguais para todas as companhias. Nada fica congelado e não há tabela vigente como insumo; ela só entra, opcionalmente, para listar o que muda.

```powershell
python -m marketdata atualizar capitalizacao <rotulo> --base-inteira --base-capitalizacao <linha-base nova do FF3> `
    --regras versionado/live/capitalizacao --saida C:/motor_execucoes/capitalizacao_<rotulo> --mes-cobertura AAAA-MM `
    --fre-capital C:/motor_execucoes/fre_capital_<data> --patrimonio <release> `
    --cotahist <cotações diárias da B3 em parquet> [<outro parquet> ...] [--comparar <tabela vigente>]
```

- **Ordem:** (1) o erro provado de `erro_provado.csv`; (2) a estrutura de `estruturais.json`; (2a) a liquidez da classe de `liquidez_classe.json` (abaixo); (3) a parte B nos meses de `ESCOPO_B`, com os FREs lidos em 03/12/2026 (os mesmos insumos padrão da reprodução); (4) a parte C em todas as linhas com valor, com as fontes do mês novo (`--fre-capital` e `--patrimonio`). Cada passo vê o resultado dos anteriores, e uma linha é decidida uma vez só. A parte C reprovando uma linha já decidida para a execução (vai à curadoria).
- **Erro provado:** a linha do registro cujo "antes" é o valor da linha-base é aplicada. Se a linha-base já traz o "depois" (o FF3 corrigiu o erro), nada muda e a linha vai para `erro_provado_ja_na_base.csv`. Se traz um terceiro valor, ou se a companhia e o mês não estão na linha-base, a execução grava `<saida>.erro_provado_divergente.csv` e para, sem criar a pasta de saída (decisão do pesquisador de 08/12/2026, "Parar e listar para curadoria"; `capitalizacao.ERRO_PROVADO_DIVERGENTE`). A linha de mês posterior ao fim da linha-base ainda não se aplica e é listada no manifest.
- **Estrutura:** cada entrada de `estruturais.json` tem a `entrega` do documento mais antigo que a prova, e só vale nas linhas com data de conhecimento `a` igual ou posterior a ela, sem informação do futuro. A Schulz vale desde 04/04/2013 (FRE 25917), e a Tenda pendente desde 05/08/2026 (ITR 2T26). A linha anterior à entrega que já mostra a estrutura não muda e vai para `casos_para_curadoria.csv` (`estrutura_antes_da_prova`; na Schulz, 2011-05 a 2013-03).
- **Liquidez da classe** (decisões do pesquisador de 08/12/2026; `marketdata/live/liquidez_classe.py`, constantes em `versionado/live/capitalizacao/liquidez_classe.json`): numa companhia com duas classes ou mais, a classe só vale pelo próprio preço se teve negócio em pelo menos 9 dos 11 meses anteriores ao mês da linha. Abaixo disso ela vale pelo preço da classe mais líquida, mesmo com negócio no mês ou com preço próprio carregado de mês anterior. Esse preço é o que a regra mede na B3 para a classe de maior volume nos doze meses (o do mês, igual ao centavo ao da linha, ou o último da janela sem mudança de quantidade), e não a coluna `preco_mais_liquida` da linha, que podia ser o de outra classe (correção de 09/12/2026); sem ele, a classe fica como está (`abaixo_do_limite_sem_preco_de_referencia`). Não se exige liquidez mínima da classe de referência (decisão do pesquisador, 09/12/2026, cartão "Aceitar como está"). O último preço, próprio ou de referência, anterior a um pregão do emissor com marcador de grupamento, bonificação, desdobramento ou cisão (ESPECI com EG, EB ou EC, ou EX com salto de preço de mais de 20%) não é usado; a mais líquida sem negócio no mês só é referência se a linha a traz ao último preço dela na B3; isso só é conferido quando as cotações trazem a coluna `especi`, que `ler_cotahist` grava. Quando a unit do emissor negocia na janela mais que a classe mais líquida, a classe abaixo do limite fica como está e a linha vai aos casos (`liquidez_classe_unit_e_o_papel_liquido`), porque a composição da unit ainda não está registrada com documento. "Negócio no mês" é o da B3, e a classe sem preço na linha e sem a marca de estimada não é trocada; a que atinge o limite e não negociou no mês vale pelo último preço próprio da janela. A classe mais líquida da linha nunca muda; ela é medida pela chave `MAIS_LIQUIDA_POR` da regra: `volume_sem_o_maior_pregao` (o volume em reais dos doze meses sem o maior pregão da classe, para que um bloco isolado não dê o título a uma classe que quase não negocia) ou `dias_com_negocio`, com desempate pelo volume inteiro. A série da B3 de cada classe é achada pelo preço: a série de ação (`ACN`) do emissor cujo último preço do mês coincide com o preço da classe na tabela, em pelo menos 2 meses e metade dos meses comparáveis, e cujo tipo de ISIN é o da classe (`OR` para a ON, `P*` para as preferenciais); a série que casa mais meses em outra companhia é dessa outra. A regra só muda `me_documental`, e só em linha que o erro provado e a estrutura não decidiram. Ficam como estão, e são contadas no manifest: a classe sem série identificada (`nao_medida`), a linha cujos 11 meses anteriores as cotações não cobrem (`janela_sem_cotacao`, os primeiros meses da tabela) e a classe que não negociou no mês e mudou de quantidade desde o último preço. Vão para `casos_para_curadoria.csv`, sem mudar: a linha já decidida, a linha sem valor, a classe sem preço, a linha em que ações vezes preço não fecha com `me_documental` e a linha que subiria mais que `ALTA_MAXIMA` (20%) ou cairia mais que `QUEDA_MAXIMA` (50%). Essa trava é decisão do pesquisador de 09/12/2026: o preço da classe mais líquida pode estar em outra base por ação, depois de grupamento, desdobramento ou conversão de uma classe com a quantidade da outra ainda antiga. A linha da trava fica como está até uma pessoa conferir; liberada em `versionado/live/capitalizacao/liquidez_conferida.json` (`conferidas`: `company_id`, `ano_mes`, `documento`, `sha256` e `motivo`), ela segue a regra como as outras, e o registro da linha cita o documento.
  - `--cotahist`: o parquet das cotações diárias do mercado à vista, com `data`, `codneg`, `codisi`, `preult`, `totneg` e `voltot` (`liquidez_classe.ler_cotahist` monta esse parquet a partir dos zips anuais da B3), ou no formato de `versionado/research/cotahist_b3_20261002/cotacoes.parquet`. Pode ser mais de um parquet (por exemplo o extrato de 2010 em diante e o de 2009, `versionado/research/cotahist_b3_2009_20261210/cotacoes.parquet`); um pregão repetido entre eles para. As cotações têm de ir até o último mês da tabela e cobrir os onze meses anteriores à primeira linha (a de 2010-01 olha desde 2009-02; decisão de 10/12/2026), senão a execução para. Sem elas, só com `--sem-liquidez-classe` dito, e o manifest registra.
  - Saídas a mais: `liquidez_classe.csv` (cada classe que muda de preço, com a contagem de meses, o volume e a série) e `liquidez_classe_series.csv` (o mapa das séries, aceitas e rejeitadas).
  - **Conferência (teste):** sobre a linha-base da v15.3 com o extrato do repositório (só as 454 séries das formações; 14.466 de 45.088 classes ficam sem medida): 3.307 classes passam ao preço da mais líquida e 325 ao próprio, em 2.909 linhas de 57 companhias; 83 classes ficam sem preço de referência e 56 com a unit; sem a lista de liberação, 60 linhas ficam na trava da alta, 70 na da queda e 4 já estavam decididas. O erro provado, a estrutura e B dão o mesmo com e sem a regra. Com a COTAHIST inteira (no PC) as contagens crescem.
- **Linha-base crua:** a linha-base tem de ser a saída do FF3, sem colunas de correção das camadas antigas (`correcao_v17`, `correcao_unica`, `correcao_mes_novo` e as demais), e passa pela trava de data de conhecimento em todos os meses.
- **Saídas:** o parquet (com `me_documental_linha_base`, `correcao_base_inteira` e `documento_base_inteira`), `correcoes_base_inteira.csv`, `erro_provado_ja_na_base.csv`, `casos_para_curadoria.csv` (o detector em todos os meses e a estrutura antes da prova; só aponta), `teste_c_base_inteira.csv`, `diferencas_vigente.csv` (com `--comparar`), `log_marca.csv` (toda linha cujo valor mudou, com a origem `base_inteira:`), `cobertura.json` e `manifest.json`.
- **Conferência (teste):** sobre a linha-base da v15.3 (a saída do FF3 com as correções anteriores à v17), com o registro nas camadas copiadas, a base inteira dá a tabela de 03/12/2026 com A 119/5/2 e B 107/124 iguais, e só difere dela onde a regra passa a valer em todo mês: a Schulz em 110 meses fora da formação (errata da 0o), a Tenda em 2026-08 e 2026-10 e, sem C, as 6 linhas da 015369 que C põe em NA.
- **Ainda fora:** as correções anteriores à v15.3 (v12.3, v12.4 e v15). O pesquisador decidiu em 08/12/2026 ("Regras no pacote, com documento") que units e direitos econômicos virem regras de estrutura (tipos `direitos_economicos`, `classes_pela_unit` e `classe_pela_unit`, já no código), e as 41 linhas isoladas, registro com cadeia. Faltam os documentos com sha256, levantados no PC ([versionado/audits/capitalizacao_base_inteira_20261208](../../versionado/audits/capitalizacao_base_inteira_20261208/LEIA_ME.md)); até lá, uma linha-base nova do FF3 volta a ter o valor cru nessas linhas, e a base inteira não deve rodar para valer.


### Regras da segunda bateria de estresse (08/12/2026)

Decisões do pesquisador de 08/12/2026 ([PENDENCIAS 0q](../pesquisa/PENDENCIAS_PROXIMA_VERSAO.md)), programadas para a rodada inteira nova. Sem as opções abaixo, o motor sai igual.

- **B4, retorno do dia-ex:** `total_return(..., cash_formula="canonical")` em `marketdata/services/b3_total_return.py` (e `extend_b3_series` em `marketdata/live/market.py`) calcula o dia em que a ação fica ex-provento como (P + D) / P anterior: o acionista tem a ação a P e recebeu D. O padrão (`reinvest`, o do Yahoo) é P / (P anterior − D), que trata o provento como reinvestido no preço teórico e exagera o retorno de provento grande. As séries da B3 da rodada nova são refeitas com a opção (`construir.py` das pastas `serie_b3_*`).
- **B3 e B4, fonte da janela:** `return_rules.b3_window_corrections(janelas, barras_b3)` devolve as correções `b3_series` das janelas do Yahoo que divergem da B3 mais de 1 p.p. ou têm provento acima de 5% do preço, quando a série da B3 está completa na janela (os dois extremos com fechamento e volume, um segmento, nenhuma quebra). As que a B3 não consegue precificar ficam no Yahoo e saem numa segunda tabela, com o motivo, para marcar na base. As correções entram em `inputs.return_corrections` da formação, junto com as curadas.
- **B1, saída da bolsa:** `return_rules.delisting_corrections(registro, retornos, barras_b3)` lê o registro dos valores terminais (fila em [versionado/audits/deslistagem_20261208](../../versionado/audits/deslistagem_20261208/LEIA_ME.md)) e devolve correções `opa_cash_exit` (dinheiro), `delisting_exchange` (troca de ações), `delisting_last_trade` (último negócio, sem valor documentado) ou `suspend` (sem documento: NA com causa). Na base, `extra_row_scenarios.delisting.last_trade_returns_pct: [-100]` cria o cenário `deslistagem_ultimo_negocio_menos_100`, que troca o retorno dessas janelas.
- **B2, dívida sobre ativo:** `base.debt_without_leases(cfg)` em `marketdata/live/base.py` põe `debt_assets_pct` sobre `gross_debt_without_leases` nas features e nos cenários. Na cadeia da base viva, a opção `--sem-arrendamento` de `configurar.py` e de `montar.py` (a linhagem precisa ler a mesma variável).

### Base viva

> **Desde 13/12/2026 (tarefa C1 do plano):** os scripts de `versionado/audits/bloco8_20261126` citados abaixo saíram do master e ficam na tag `arquivo-pre-c1` (`git checkout arquivo-pre-c1 -- versionado/audits/bloco8_20261126`). A parte da base e da formação é feita pelo comando `python -m marketdata cadeia-base` ([cadeia da base](../../versionado/audits/cadeia_base_20261212/LEIA_ME.md)); a fila de curadoria do mercado (`formacao/fila.py`) e a sobreposição ainda não estão no pacote e entram na fase D do plano, antes da rodada inteira nova. Os insumos que esses scripts liam estão em `versionado/insumos/`, e o caminho antigo continua valendo pela leitura.

```powershell
python versionado/audits/bloco8_20261126/base/controle_camadas.py       # as camadas de marketdata/live/base.py dão as da v17 sobre as entradas da v17
python versionado/research/base_viva_bloco8_20261126/montar.py          # linhagem, revisões, regra B3 e marcas sobre a trilha do release vivo
python versionado/audits/bloco8_20261126/base/configurar.py <1|2|3>     # rodadas 1, 2 e 3 em C:/motor_execucoes/bloco8_base_2, uma de cada vez
python -m marketdata prepare-estimation C:/motor_execucoes/bloco8_base_2/3/base.json
python versionado/audits/bloco8_20261126/base/trava.py                  # trava-mestra em três passos: v17 -> 1 -> 2 -> 3
python versionado/audits/bloco8_20261126/base/copiar.py                 # a rodada 3 em data/live/bases/viva_<último pregão>
python -m marketdata atualizar base bloco8_2 --base data/live/bases/viva_20261125 --anterior bloco8_1 [--so-montar]
```

- **Camadas:** as regras são refeitas em toda linha; as tabelas curadas da v17 marcam só as chaves que listam. As chaves que elas nunca examinaram saem com `curadoria_pendente`.
- **Trilha:** as rotas de TTM e a regra B3 leem o `calculation_json` da trilha completa da rodada contábil (o release não o publica). Essa rodada não é apagada enquanto for a trilha da base viva.
- **Três rodadas:** a 1 isola as causas da formação, a 2 as camadas vivas, a 3 a emenda do mercado e as datas do corte. A linhagem viva entra já na 1, porque a preparação recusa valor do painel sem linhagem igual.
- **Linhas da última data:** só em `observacoes_auditadas`, com `horizon_not_matured`; entram na amostra na atualização seguinte do mercado.
- **Janeiro (31/12/2026):** as linhas de 31/12 leem o ITR do 3T26, de referência 2026-09-30. `reference_end` da configuração tem de ir a 2026-09-30, ou elas saem por `outside_reference_period`; `configurar.py` hoje só move `market_coverage_end` e `assessment_date`.
- **Trava:** além dos três passos em `base_principal`, `trava.py` compara `observacoes_auditadas` (o que o release publica) com o da v17, célula a célula, contra as células da formação já classificadas.
- **Release com a base:** `atualizar base` copia o release anterior byte a byte e acrescenta `formation_rows` (as linhas auditadas da base, que os múltiplos leem). Um release contábil ou de mercado novo não herda a base, que pertence ao painel e ao mercado em que foi preparada.
- **Correção da capitalização (auditoria de 28/11/2026):** a `viva_20261125_auditoria` (release `bloco8_3`) refaz a `viva_20261125` trocando só a capitalização de 22 linhas. A cadeia, de `configurar_formacao.py` a `copiar.py`, está em [versionado/audits/auditoria_20261128/base_viva](../../versionado/audits/auditoria_20261128/base_viva/LEIA_ME.md), com uma trava em cada passo contra a rodada do Bloco 8.
- **Múltiplos:** `conferir_catalogo.py` confere o P/VP e o `ln_me` contra a base que o próprio release publica (`formation_rows`), não contra a da v17. Na v17 é o mesmo arquivo.

## Versão Base X.Y

Cada release viva tem um número de versão, Base X.Y, no catálogo (`versoes`) e no `release.json` (`versao`). O número diz a um estudo se duas releases podem ser comparadas sem rever o método: com o mesmo X, o cálculo é o mesmo e só entraram documentos, provas de linha ou mercado novos (Y); com X diferente, alguma regra ou método mudou. A v17 é a Base 1.0 (tag `v17-final`). O código está em `marketdata/live/versao.py`.

- **Regra do X (cartão de 13/12/2026, "Automático e conservador"):** o X sobe sempre que muda o código do cálculo, um arquivo de regra ou o método da base; refatoração também sobe. O programa compara a impressão digital do método da release nova com a da anterior, por partes: no painel, a assinatura compartilhada da rodada (a mesma que decide o reaproveitamento do incremental), as regras curadas que o preparo aplicou, a política dos controles, a trava das quebras da receita, o conteúdo das regras de contrato de `versionado/live` (veículo, identidade do lucro, conflito de rotas, rota da DRE, versão substituída, acumulado contraditado, obra de concessão, regras curadas) e a versão de cada uma por contrato, e o código de `marketdata/live` no preparo e na publicação; na base, a configuração sem os caminhos, o código do `prepare-estimation` e da formação (liquidez, retornos, instrumentos, calendário, eventos) e, com `--cadeia`, as escolhas de método da configuração da cadeia, a configuração da linhagem e as das formações A e B, sem caminhos, e o código de `cadeia_base`; no mercado, o código que monta os símbolos. Uma parte que não se conhece conta como mudança. Uma regra passada em `publicar --regra` sobe o X sempre. Ficam fora de propósito, porque são prova de linha ou dado: `quebras_excecoes.json`, `versoes_fora.json`, `politica_controles_provas.json`, `curadoria_decisoes.json`, o registro da capitalização e as correções das fontes de marcas.
- **O Y vai ser raro.** Qualquer edição no fecho de `marketdata/live` (113 arquivos, o motor inteiro) e qualquer regra curada nova, mesmo de um documento só, sobem o X.
- **A versão é do par painel e base.** A release só de painel recebe o número com `completa: false` (tag `base-X.Y-painel`); a primeira base sobre esse painel completa a mesma versão (tag `base-X.Y`), salvo quando o método da base mudou e o painel não tinha subido o X. Um número completo nunca se repete: outra base sobre o mesmo painel sobe o Y ou o X. Mercado novo sobe o Y (o X, se o código do mercado mudou) e deixa a release sem base até a próxima. Um painel publicado com `--anterior` numa release antiga sobe o Y do X dela (2.1 depois de existir a 3.0): o número segue o método, não o tempo.
- **Commit e tag:** o registro grava o commit do checkout do código (não o da raiz dos dados) e se ele estava limpo (um `.py` novo não rastreado em `marketdata/` conta como sujo). `--marcar` recusa versão registrada com checkout sujo. A tag sai à parte, e a release que a pesquisa cita precisa dela:

```bash
python -m marketdata atualizar base <rotulo> --base data/live/bases/<pasta> --cadeia config/cadeia_base/<rotulo>.json
python -m marketdata atualizar versao <rotulo>                    # mostra a versão (aceita latest e o número: 3.0, base-3.0)
python -m marketdata atualizar versao <rotulo> --marcar           # tag anotada no commit registrado; depois git push origin <tag>
python -m marketdata atualizar versao todas --reclassificar       # uma vez: as releases anteriores ao esquema, pelo registro curado
```

- **Reclassificação (13/12/2026):** `versionado/live/versoes_base.json` numera as releases que já estavam no catálogo: rodada4 e rodada4_base são a Base 2.0, rodada5 e rodada5_base a Base 3.0. O commit de cada uma é o HEAD do checkout principal do PC no instante da publicação, lido do reflog (as da rodada4 estão só no repositório privado); a revisão independente conferiu que o código do motor gravado na assinatura de cada rodada bate arquivo por arquivo com esse commit. A cadeia da rodada5_base rodou do worktree privado: o registro leva `commit_da_cadeia` (privado bed99965), que ganha a tag `base-3.0-cadeia` no privado. O código daquela época não se conhece, então a primeira release publicada depois sobe o X. Uma release do catálogo sem versão faz a publicação seguinte parar até a reclassificação.
- **Leitura:** `Fundamentals("3.0")`, `Fundamentals("base-3.0")` e `Fundamentals("Base 3.0")` abrem a release completa com esse número; `release_version(nome)` devolve a versão registrada.

## O que foi provado

Conferências em `versionado/audits/atualizacao_20261031/`:

- **Rodada completa:** igual à v17 em valor e situação, em 3.057.411 células do PIT e 3.324.531 do reapresentado, nas 429 companhias. Essa prova é anterior à comparação de origem, e a rodada já foi apagada. A origem só foi provada na cadeia de dois incrementos, que parte da rodada completa do estado de corte.
- **Um incremento:** do estado até 2026-07-31, igual à v17 em valor e situação, nas mesmas células. Essa prova é anterior à comparação de origem.
- **Dois incrementos:** de 2026-07-31 a 2026-08-14 e dali às entradas da v17, igual à v17 em valor, situação e origem, com `pit_no_rewrite` limpo nos dois passos. No estado intermediário, as 418 companhias sem documento retido não tiveram nenhuma diferença. Ver `conferencia_dois_incrementos.json`.
- **Safra real:** nas 429 companhias, 3.404 células diferem da v17 em valor, situação ou origem, sendo 1.590 no PIT e 1.814 no reapresentado. Em valor, são 59 no PIT e 77 no reapresentado; em situação, 14 e 87. As demais mudam só a origem, na maior parte a data de conhecimento ou o documento do 2T26 nas 10 companhias com versão 1 do RAD. Todas têm causa registrada em `conferencia_safra_inteira.json`. A prova de que as entradas das 10 companhias são iguais às da v17 comparou 8 colunas das contas candidatas; a conferência agora compara todas, mas a rodada já foi apagada e não foi refeita.
- **Primeira safra real (02/11/2026):** 34 documentos novos sobre `replay_final`, entre eles 26 ITR do 3T26 entregues cedo. O gate `pit_no_rewrite` deu 0 célula reescrita em 3.057.411. Montado sobre a v17, sem registrar, o release tem 19.262 linhas, 33 delas novas. As mudanças ficaram em 10 companhias com entrada nova e em 5 vistas só pelo corte, todas em colunas do reapresentado. Os detectores olharam os 34 documentos e não acharam nada, e as duas conferências passaram. Essa safra foi baixada antes de o cadastro entrar no download, então as companhias propostas vieram do cadastro guardado em `data/raw/cvm/cad`, o caminho de reserva.
- **Release:** `deliver` com a configuração da v17 e as rodadas de `replay_final` refaz a entrega da v17. São 33 dos 37 arquivos iguais, e os 4 restantes diferem por causa registrada. Publicado sobre a v17, o mesmo `replay_final` dá 0 chave nova, fila vazia, as tabelas da leitura iguais às da v17 e as duas conferências com os números da v17. Ver `conferencia_release_vivo.json`. As 4 causas foram registradas sem conferência; o script agora confere cada uma, mas a prova não foi refeita, porque `replay_final` já foi apagada.
