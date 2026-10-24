# Liquidez, eventos e produtos opcionais

Os serviços não dependem de uma lista de companhias, ticker permanente ou Excel específico. A identidade e os intervalos são entradas externas. Nenhum serviço emenda instrumentos, descobre sucessões ou altera os preços brutos.

## Conjunto de entrada

Um diretório estruturado (`BUNDLE` nos comandos abaixo) contém:

- `market_bundle.json`: `coverage_start`, `coverage_end` e `allowed_bdi`.
- `instruments.parquet`: `instrument_id` único por ocorrência, `company_id`, `ticker`, `isin`, `valid_from`, `valid_to`, `association_status`. Somente `validated` permite seleção.
- `observations.parquet`: `company_id`, `reference_date`, `knowledge_date`.
- `calendar.parquet`: `date` e `source_complete`; os arquivos da pesquisa incluem fonte, hash, contagens e validação do trailer.
- `raw_quotes.parquet`: `instrument_id`, `date`, `bdi_code`, `market_type_code`, `volume`, `trades_count`; ajustes também exigem `close_per_unit` e preços brutos. Preserve `isin`, `reference_company_id`, `source_sha256` e `source_line` quando disponíveis.

Datas usam ISO 8601; montantes monetários da pesquisa são BRL. Uma associação ou vigência desconhecida não é extrapolada. Um calendário observado do mercado completo não é uma previsão de feriados futuros. A falta de arquivo impede confirmar zeros; registros observados válidos continuam sendo evidência de negócio.

## Liquidez

```powershell
C:/Users/hcarr/anaconda3/envs/P314/python.exe -B -m marketdata.services.market_tools liquidity BUNDLE SAIDA_LIQUIDEZ --company BR_CVM_009512 --presence 0.8 --coverage 1 --volume 0 --history-days 365
```

`--max-no-trade N` aplica limite opcional de sequência sem negócio. A janela principal começa na mesma data do ano anterior (29/02 é limitado a 28/02 quando necessário), termina na véspera do recebimento e exige 12 meses completos. Recebimento é a data registrada na fonte, sem garantia de horário de publicação pública. Não há dados futuros na seleção.

O denominador usa sessões da bolsa na janela. Volume médio e mediana incluem zeros apenas quando a fonte e a associação permitem comprovar ausência de negócio. Totais e razões ficam nulos quando a janela não é integralmente calculável; reduzir `--coverage` não autoriza imputar observações desconhecidas. Registros distintos para uma ocorrência no mesmo dia são ambíguos, não somados. Cópias integralmente idênticas da mesma linha de origem são deduplicadas.

A maior soma de volume ganha; empates usam negócios, pregões negociados e `instrument_id` em ordem lexicográfica. Exportam-se todos os candidatos e uma decisão por observação. A escolha é fixa para a observação. O serviço Python admite `allow_partial=True` com histórico mínimo explicitamente menor, mas isso é alternativa, não a regra principal.

## Eventos: coleta e importação distintas

```powershell
C:/Users/hcarr/anaconda3/envs/P314/python.exe -B -m marketdata.services.market_tools collect source_config.json SAIDA_COLETA
C:/Users/hcarr/anaconda3/envs/P314/python.exe -B -m marketdata.services.market_tools import-events BUNDLE eventos.json SAIDA_EVENTOS
```

O coletor acessa HTML público, preserva tabelas, URL, instante e hash e usa timeout/tentativas limitadas. `source_config.json` exige `url`. Para normalizar, acrescente `table`, `columns` (campo → posição), `binding` (ocorrência/companhia/ISIN), `source_sha256` e `row_scope` (início inclusivo/fim exclusivo, índices zero). A normalização só roda com hash e escopo de linhas revisados. Isso impede atribuir indiscriminadamente uma tabela com várias classes ao mesmo instrumento. Mudança da página exige revisão do adaptador; a coleta bruta permanece preservada. Eventos normalizados são candidatos pendentes, não cobertura certificada.

A importação JSON exige `event_id`, `version`, `instrument_id`, `company_id`, `isin`, `type`, `status`, `source_url`, `source_sha256`, `collection_mode`. Campos adicionais e nulos são preservados. Datas: `announcement_date`, `record_date`, `ex_date`, `payment_date`; não são inferidas. Retificação precisa de versão anterior e `supersedes_version`. Mesmo ID/versão divergente é erro; importação repetida idêntica é idempotente. O vínculo precisa coincidir com companhia, ISIN e intervalo do instrumento, nunca apenas ticker.

Tipos suportados no motor: `split`, `reverse_split`, `dividend`, `jcp`. Outros tipos podem ser armazenados, mas permanecem não suportados no ajuste. Bonificações, direitos, frações, conversões, incorporações e encerramentos não são automaticamente resolvidos.

## Produtos

```powershell
C:/Users/hcarr/anaconda3/envs/P314/python.exe -B -m marketdata.services.market_tools adjust BUNDLE eventos.json INSTRUMENT_ID 2021-04-20 2021-05-05 SAIDA_PRODUTOS --convention gross
```

O resultado contém preço bruto por unidade, preço ajustado **somente por quantidade** e índice experimental de retorno total. Nunca aplique o motor sobre preço previamente ajustado por proventos.

- Quantidade: `quantity_ratio = ações novas / antigas`, `ratio_orientation = new_per_old`. Preços anteriores à data ex são divididos pelo produto dos fatores posteriores dentro da janela; a base é seu último pregão observado. Volume financeiro e negócios permanecem intactos.
- Proventos: `cash_per_unit`, `cash_basis = old_share|new_share`, `cash_convention = gross|net`, `currency = BRL`. Valor por ação nova é convertido para a unidade antiga quando há mudança simultânea de quantidade. Eventos independentes de dinheiro são somados; múltiplos fatores simultâneos de quantidade exigem composição documental externa.
- Índice: começa em 100. Na data ex, o fator é `(preço bruto atual × fator de quantidade + provento por ação antiga) / preço bruto anterior`.
- Reinvestimento: recebível reconhecido e reinvestido ao fechamento ex; não simula o caixa disponível apenas na data de pagamento, impostos individuais ou juros até pagamento. JCP bruto é uma convenção explícita; líquido exige valor líquido documentado, sem alíquota presumida.
- Falta de preço, evento sem data ex ou evento não suportado impede um índice completo. Não há preenchimento de preços. Cobertura de eventos não comprovada produz `experimental_incomplete`, mesmo quando os eventos aplicados e a aritmética foram conferidos.

## Interface

Em **Ferramentas da pesquisa → Liquidez e eventos**, aba **Liquidez e seleção**, informe o diretório, escolha a companhia e os parâmetros e clique em **Calcular liquidez**. Exporte candidatos e seleção em Parquet. Na aba **Eventos e produtos de preços**, informe o JSON de eventos estruturados para importá-los e consultar os produtos de preço de um instrumento; o status experimental fica visível. CLI e interface usam `marketdata.services.market_tools`.

## Precisão contábil

`KnowledgeQuarters` recebe opcionalmente `precision_evidence`, por `canonical_id` (portanto, versão específica). Cada entrada requer quantum em BRL, `rounding=nearest`, URL, hash e data de disponibilidade não posterior ao corte. Três componentes compatíveis fornecem limite `(q_reportado + q_acumulado_atual + q_acumulado_anterior)/2`. Os valores precisam estar alinhados aos quanta documentados. O valor aceito é sempre o diretamente reportado; derivado, diferença, limite e fontes ficam na árvore de cálculo. Sem evidência suficiente, a divergência permanece nula. Escala MIL, zeros decimais do CSV e diferença pequena não bastam.

Essa verificação não supera conflitos de valores/metadados, períodos, definições, regime, DFC direto/indireto, moeda ou escala. As demais regras e os modos de exportação `all`, `latest`, `as_of` permanecem disponíveis; versões ausentes não são reconstruídas.

## Catálogo documental CVM (IPE)

O catálogo IPE complementa a coleta/importação existente; não é uma tabela pronta de eventos corporativos nem uma comprovação de cobertura por data ex.

```powershell
C:/Users/hcarr/anaconda3/envs/P314/python.exe -B -m marketdata.services.market_tools ipe-fetch 2021 PASTA_CACHE_IPE
C:/Users/hcarr/anaconda3/envs/P314/python.exe -B -m marketdata.services.market_tools ipe-catalog CAMINHO_DO_ZIP 005410 SAIDA_CONSULTA_IPE --cnpj 84429695000111 --start 2021-01-01 --end 2021-12-31
```

O download escreve respostas validadas por hash e conserva snapshots; repetição reutiliza o cache. `--refresh` consulta uma nova versão sem apagar a anterior. O ano é **de entrega**, e `--date-field` aceita `Data_Entrega` (padrão) ou `Data_Referencia`, nunca uma data ex inferida. Todas as versões são preservadas; duplicatas exatas mantêm as linhas de origem, conflitos no mesmo protocolo/versão são explícitos. Datas ex, associação ao instrumento, cancelamentos e continuidade exigem revisão documental/importação pelo esquema de eventos existente. O relatório de consulta sempre conserva a limitação de cobertura.

Controle COTAHIST: `cotahist_audit.corroborate_sessions` permite corroborar somente as datas cujos registros coincidam, campo a campo, com outro arquivo oficial estruturalmente válido. Não aceita automaticamente diferença de duas linhas no trailer nem uma exceção por ano. Vazios numéricos permanecem distintos de zero.
