# Referência externa e exportação de pesquisa

Fluxo opcional, independente do cadastro e da geração ativa: uma planilha de
referência externa fornece a seleção e as evidências. Não há constantes de quantidade
de empresas, período, ticker, nome de arquivo ou critério financeiro de elegibilidade.
Nenhuma importação ou dry run inicia download; só a execução de pesquisa
(`research`, ao final) baixa arquivos.

## Interface

Abra **Ferramentas da pesquisa → Referência externa**. Informe o caminho do XLSX, as datas
da pesquisa e clique **Importar e executar dry run**. Confira companhias,
instrumentos, pendências e tarefas. Depois escolha o modo de versão e o formato
e use **Exportar dados locais da referência**.

Por padrão, a extração consulta os Parquets da geração ativa. A opção **Extrair dos
ZIPs locais** lê somente os anos solicitados dos arquivos brutos já baixados. Ela
aplica seleção financeira por código CVM e cotações por ticker, ISIN e intervalo.
Isso recupera, por exemplo, classes presentes no COTAHIST bruto que não entraram
numa geração construída com `--sample-only`. Não publica uma nova geração.

O arquivo pronto permanece disponível entre reruns. Alterações de caminho,
conteúdo da referência, período, versão, corte, fonte ou formato invalidam o download.

## CLI

Exemplos PowerShell, executados na raiz do projeto:

```powershell
# Apenas diagnóstico; não escreve banco, cache, logs ou arquivo de exportação.
python -B -m marketdata reference "C:/caminho/referencia.xlsx" --start 2023-01-01 --end 2023-12-31

# Inclui identificadores, intervalos e tarefas completos no JSON do diagnóstico.
python -B -m marketdata reference "C:/caminho/referencia.xlsx" --start 2023-01-01 --end 2023-12-31 --details

# Dados locais: todas as versões e comparativos, tabelas Parquet separadas em ZIP.
python -B -m marketdata reference "C:/caminho/referencia.xlsx" --start 2023-01-01 --end 2023-12-31 --versions all --output pesquisa.zip

# Ler arquivos brutos locais; datas e universo permanecem os fornecidos pelo usuário.
python -B -m marketdata reference "C:/caminho/referencia.xlsx" --start 2023-01-01 --end 2023-12-31 --from-raw --versions all --output pesquisa_raw.zip

# Última versão disponível em uma data de conhecimento.
python -B -m marketdata reference "C:/caminho/referencia.xlsx" --start 2023-01-01 --end 2023-12-31 --versions as_of --as-of-date 2024-03-10 --output pesquisa_corte.zip
```

Use o Python do ambiente em que o projeto está instalado; nesta máquina,
`C:/Users/hcarr/anaconda3/envs/P314/python.exe` (ou `python` com o P314 ativo).
`--format` aceita `Parquet`, `CSV internacional` ou `Excel`.
Para Excel, indique saída `.xlsx`; os demais pacotes usam `.zip`.
Arquivos de saída existentes são recusados. A pasta de saída deve existir.
`--selection-column` permite trocar o nome da coluna booleana de seleção
(padrão `incluir_amostra_principal`). `--documents` limita a ITR ou DFP;
`--treated` inclui valores analíticos canônicos, restrições e linhagem de origem.
Os demais comandos do programa não dependem de referência externa.

As tarefas planejadas usam os endpoints anuais da configuração, agrupados por ano
e documento; não criam um download por empresa. O comando `reference` não as
executa. Para ampliar arquivos brutos, use a execução de pesquisa (seção final) ou
os downloaders do programa; depois a extração seletiva pode usar `--from-raw`.
`--raw-manifest CAMINHO/manifest.json` acrescenta ao inventário do dry run e à leitura
`--from-raw` os arquivos válidos de uma execução `research` cuja partição completa
consta do manifesto.

## Contrato do XLSX

| Aba | Campos obrigatórios | Campos opcionais |
|---|---|---|
| Empresas | `company_id`, coluna de seleção; pelo menos um cabeçalho entre `codigo_cvm`, `cnpj_digits`, `cnpj` | Nome, status, demais identificadores e metadados |
| Tickers | `company_id`, `ticker`, `primeiro_pregao`, `ultimo_pregao`, coluna de seleção | `codigo_cvm`, `cnpj_digits`, `isin`, `classe_b3` e demais campos |
| Eventos | `event_id` | Tipo, listas de companhias/tickers por lado, datas, flags, tratamento, observações, fonte e outros campos |
| Vinculos_Eventos (aba opcional) | `event_id`, `papel`, `company_id`, `ticker`, `isin`, `primeiro_pregao`, `ultimo_pregao`, `regra_no_evento`, `fator_acoes`, `fonte_id` | Outros metadados; `fator_acoes` pode ser vazio |
| Dicionario (aba opcional) | `aba`, `campo`, `tipo`, `descricao`, `uso_programa` | Outros metadados |
| Revisao (aba opcional) | `registro`, `alteracao`, `valor_anterior`, `valor_revisado`, `fonte_id` | Valores históricos são preservados, inclusive seriais Excel em texto |
| Fontes (aba opcional) | `fonte` | URL, período, observações |

Todos os campos de origem são preservados em `original_json`; campos adicionais
também acompanham as tabelas. Ausência de campos de vínculo em Eventos deixa
limitada a possibilidade de determinar relevância; esses eventos são mantidos na
importação em `Eventos_fora_selecao`, não inventados como vínculos resolvidos.
Eventos ligados à seleção, inclusive com contraparte excluída, entram no pacote.

Identificadores são texto. CVM recebe seis dígitos e CNPJ catorze. Inteiros Excel
exatos são aceitos; identificadores fracionários são recusados. O CNPJ formatado
é normalizado sem passar por float. Discordância entre `cnpj` e `cnpj_digits`
é um conflito explícito. Não se valida a elegibilidade científica nem o mínimo de anos.

Booleanos aceitos: TRUE/FALSE, 1/0, sim/não e verdadeiro/falso, sem distinção de
maiúsculas. Vazio é falso. Qualquer outro texto gera erro; não se usa `bool(texto)`.
Datas aceitam células Excel tipadas como data, ISO `AAAA-MM-DD` e `DD/MM/AAAA`.
Datas seriais sem formato e datas inválidas são recusadas. Intervalos vazios ou
invertidos são preservados como conflito e não orientam extração de preços.
Listas de IDs/tickers dos eventos aceitam vírgula, ponto e vírgula, barra vertical
ou quebra de linha. Fórmulas no XLSX são recusadas para evitar depender de caches.

## Identidade e reconciliação

O ID externo nunca substitui o interno. `external_company_id`,
`internal_company_id`, `codigo_cvm`, `cnpj_digits` e `resolved_cvm_code` documentam
a correspondência. A resolução usa exclusivamente identificadores oficiais.
Nome e ticker não são critérios definitivos de identidade de companhia.

| Status | Significado |
|---|---|
| `confirmed` | Correspondência oficial ou cadastral confirmada |
| `historical_complement` | Registro histórico da referência sem alias compatível no cadastro atual |
| `definition_difference` | Alias compatível, mas pregões observados e validade FCA têm limites diferentes |
| `conflict` | Evidências contraditórias; vínculo afetado fica bloqueado |
| `unresolved` | Evidência insuficiente para resolver o vínculo |

Cada linha conserva arquivo, aba, linha, hash, ID da importação, instante, regra,
status e observação. Instrumentos preservam `registry_evidence_json`, sem alterar
a tabela `securities`. A mesma empresa continua apta à extração financeira mesmo
quando um instrumento está bloqueado. A extração de preços conserva os campos
originais e acrescenta `reference_company_id`, `reference_security_id` e os IDs
dos intervalos usados. Identidades internas conflitantes das cotações são excluídas
e contabilizadas no dry run.

Tickers sobrepostos com companhias ou ISINs diferentes são bloqueados. Intervalos
disjuntos podem compartilhar ticker. Evidências sobrepostas da mesma identidade
não multiplicam cotações: todos os IDs de intervalo ficam em `reference_interval_ids`.
Instrumentos sem ISIN dependem da identidade oficial da companhia e da ausência
de ambiguidade temporal; a falta de ISIN não é apresentada como confirmação de ISIN.

Eventos nunca emendam preços ou contas. As flags e `fator_acoes` são metadados externos,
não fatores de ajuste aplicados. Uma quebra econômica ou contábil não muda a identidade
jurídica. Não há exceções por companhia, ticker ou ID de evento.

`Vinculos_Eventos` deve localizar exatamente uma ocorrência em Tickers pela chave
`company_id + ticker + isin + primeiro_pregao + ultimo_pregao`. O papel deve ser
`predecessor` ou `sucessor`, e companhia/ticker devem pertencer ao respectivo lado
do evento. A validação usa `data_referencia_b3` como data de efeito e o contrato
documentado no Dicionario:

- `encerra`: o fim é estritamente anterior à data de efeito;
- `inicia` ou `retoma`: o início coincide com a data de efeito;
- `continua`: o intervalo inclui a data de efeito.

Assim, receptores preexistentes e predecessores remanescentes após cisão parcial
são válidos. Não se usam extremos globais do ticker. Chaves inexistentes, ambíguas,
regras inválidas, participantes/ISIN contraditórios e vínculos duplicados são
diagnosticados com campos e linhas. Quando a ocorrência contraditória é identificada,
ela fica bloqueada. Uma contradição em evento legado sem ocorrência identificável
não bloqueia indiscriminadamente todos os usos históricos do ticker.

Referências sem a aba `Vinculos_Eventos` continuam aceitas. Eventos sem vínculo explícito recebem
`link_coverage=not_provided`; vínculos incompletos recebem `partial`. Candidatos
legados são apenas diagnóstico em `legacy_candidates_json`, nunca associações
confirmadas em `instrument_reference_ids`. Ausência de vínculo não comprova
inexistência, correção ou continuidade do evento. Dicionario é documentação externa
preservada, não código executável capaz de redefinir as quatro regras suportadas.

## Versões e chaves das saídas

O pacote de pesquisa contém:

| Saída | Unidade/chave |
|---|---|
| Empresas | Uma linha da referência, identificada por `reference_row_id`; inclui contexto com `selected=False` |
| Instrumentos | Companhia externa + ticker + ISIN + intervalo observado; preserva também a linha de evidência |
| Eventos | `event_id` + linha/hash de referência; duplicidade divergente de ID é conflito |
| Vinculos_Eventos | Evento + papel + chave completa da ocorrência; inclui IDs das linhas do evento e instrumento, fonte e diagnóstico |
| Dicionario / Revisao / Fontes | Linhas externas com hash, aba, linha e `original_json`, sem reinterpretação da curadoria |
| Estatisticas_Intervalos | Uma ocorrência `curated_event_interval`; estatísticas observadas separadas dos valores da referência |
| Demonstracoes | Companhia + documento/tipo de período + versão + demonstração + regime + conta + início/fim + ordem do exercício; origem e eventuais conflitos distinguem linhas de fonte |
| Cotacoes | Data + ticker + mercado + ISIN + número de distribuição, com vínculo explícito ao intervalo |
| Reconciliacao | Uma ocorrência de diagnóstico por linha/regra; uma linha pode ter mais de uma ocorrência |
| Manifesto | JSON ordenado por `chunk_index`; concatenar `json` para ler o documento completo |

O manifesto registra hash/caminho e versão por conteúdo da referência, seleção,
contagens, fonte local, geração, modo de versão, corte e tarefas. Em leitura raw,
também lista arquivos, hashes e arquivos faltantes. Os chunks evitam truncamento
silencioso pelo limite de tamanho de célula do Excel.

- `all`: todas as versões efetivamente armazenadas, ambos os regimes, comparativos
  e períodos originais. É o padrão da exportação de pesquisa.
- `latest`: maior versão de cada companhia/data de referência/tipo de período.
- `as_of`: primeiro filtra recebimento até a data informada, depois escolhe a maior
  versão disponível. Datas de recebimento ausentes não passam pelo corte.

A tabela de pesquisa **não deriva trimestres**: preserva os acumulados e períodos
originais para transformação externa sem inventar combinações de versões. Para
trimestres derivados em um corte global explícito, continua disponível
`MarketData.statements(..., frequency='quarterly', as_of_date=...)`, com a linhagem
dos predecessores já existente. Não existe painel com corte diferente por observação.

O serviço também permite exportar versões sem referência:

```python
from marketdata import MarketData
from marketdata.services.export_service import ExportService

md = MarketData()
try:
    df = ExportService(md).export_research_statements(
        company_ids=None, start="2023-12-31", end="2023-12-31", version_mode="all"
    )
finally:
    md.close()
```

`company_ids=None` significa todas; `[]` significa nenhuma. Não há join com ticker.
As exportações gerais de demonstrações/fundamentos usam no máximo um rótulo
de ticker por companhia, sem multiplicação por classe. Esse rótulo serve apenas
à compatibilidade; não é uma escolha econômica de instrumento.

## Idempotência, limites e testes

A importação é um snapshot em memória identificado pelo SHA-256 do arquivo. Ler
novamente o mesmo conteúdo gera os mesmos IDs, sem append em banco. Conteúdo novo
tem outro hash. A referência ativa é o caminho/conteúdo escolhido na chamada ou
na sessão da GUI; não existe alteração silenciosa de referência global.

O dry run projeta evidências locais e não certifica todo o histórico. Exportações
e parsing de CVM ainda consomem memória proporcional aos arquivos anuais e ao recorte
exportado; o parser filtra companhias e datas antes da normalização. COTAHIST é
percorrido em streaming, retendo apenas linhas selecionadas em lotes. Parquet é
recomendado para volumes grandes; não se impõe Excel.

Os testes sintéticos estão em `tests/test_reference_service.py`, com integração
da página em `tests/test_ui.py`, e os da execução de pesquisa em
`tests/test_research_run.py`. Não contêm a planilha real da pesquisa.

## Cobertura temporal

O dry run separa companhias reconciliadas, companhias com qualquer instrumento
interno e companhias com instrumento solicitado correspondente, além de pares,
intervalos, vínculos explícitos, conflitos e cotações efetivamente encontradas na
geração local. `available_local_raw_years` apenas inventaria arquivos presentes;
`unverified_missing_raw_years` explicita lacunas. Presença de arquivo não comprova
que todas as companhias ou datas estão cobertas.

A seleção externa permanece intacta. Na referência da pesquisa, o crivo é presença
em pelo menos cinco arquivos anuais ITR e cinco DFP. Isso não significa vinte
trimestres completos nem cinco anos consecutivos. O código não fixa esse critério,
as contagens da pesquisa ou seu período.

Os campos estatísticos vazios dos intervalos documentais permanecem nulos.
`Estatisticas_Intervalos` calcula somente sobre cotações locais encontradas, mercado
à vista (`010`), no recorte solicitado. Registra extremos observados, pregões,
negócios, volume, arquivos/hash quando disponíveis e cobertura `partial`,
`not_verified` ou `full_interval_scanned`. Este último exige varredura dos arquivos
brutos de todos os anos do intervalo e recorte que o contenha por inteiro. Não se
rateiam nem se copiam totais de outro intervalo. Os limites documentais e o Excel
não são alterados.

O diagnóstico separa a interseção da consulta e o histórico completo: um intervalo
fora da consulta é `not_applicable`, sem arquivos faltantes para aquele recorte.

## Execução de pesquisa retomável, com downloads

`research` é a única rota deste fluxo que baixa arquivos. Recebe a referência, o
período, um diretório de saída próprio e um piloto externo:

```powershell
python -B -m marketdata research "C:/caminho/referencia.xlsx" `
  --start 2011-01-01 --end 2025-12-31 `
  --output PASTA_DA_EXECUCAO --pilot piloto.json
```

`--no-download` executa somente com os arquivos já existentes;
`--historical-identifiers` acrescenta aliases CVM históricos validados (JSON externo),
como em `reference`. O comando roda no ambiente documentado de pesquisa
(`PYTHONHASHSEED=0`, `MKL_THREADING_LAYER=sequential`): se essas variáveis não
estiverem definidas, ele se reexecuta com elas.

O piloto é um JSON com os casos a conferir antes da extração completa:

```json
{
  "cases": [
    {"name": "Caso A", "company_ids": ["ID_EXTERNO"], "years": [2023], "events": ["ID_DO_EVENTO"]}
  ],
  "transition_window_calendar_days": 14
}
```

`company_ids` e `events` são identificadores da própria referência (`company_id` da
aba Empresas e `event_id` da aba Eventos). A janela de transição tem 14 dias corridos
antes e depois da `data_referencia_b3` do evento quando não for informada. O serviço
baixa e processa primeiro os anos dos casos, grava `pilot_validation.json` e só
prossegue para os demais anos do período se o piloto não tiver falha sistêmica; caso
contrário, para sem iniciar a extração completa. Os casos ficam no JSON externo, não
no serviço.

Regras de execução e retomada:

- A saída precisa ficar fora do armazenamento ativo (`raw`, `bronze`, `silver`,
  `gold`); a geração ativa não é publicada nem alterada.
- A mesma saída exige os mesmos parâmetros (hash da referência, início, fim e
  identificadores históricos). Referência ou período novo exige outro diretório.
- Arquivos anuais válidos já existentes são reutilizados sem sobrescrita; downloads
  novos ficam em `raw/` da execução, passam por validação de ZIP/CRC (e, nos pacotes
  CVM, de conteúdo) e recebem hash, tamanho e data de obtenção. Uma falha fica
  registrada no manifesto (`download_failed` ou, com HTTP 404, `not_found_at_source`);
  não é convertida em ausência da companhia.
- Partições íntegras com o mesmo processamento são retomadas sem append. Leia os
  caminhos das partições `complete` no manifesto, sem juntar por glob resultados de
  tentativas falhas. Não execute duas instâncias sobre a mesma pasta.

Saídas, na pasta da execução: `manifest.json` (parâmetros, referência, fontes, erros,
hashes, código e checkpoints), `pilot_validation.json` e as pastas `pilot/` e `full/`,
cada uma com `demonstracoes/`, `cotacoes/` e `cotacoes_fora_intervalo/` em Parquet,
as tabelas de cobertura (`cobertura_financeira_periodos`, `cobertura_financeira_anos`,
`cobertura_precos`, `cobertura_arquivos`, `elegibilidade_observada`,
`estatisticas_por_bdi`, `comparacao_referencia`, `duplicidades_contabeis_origem`) e
as tabelas da referência, em Parquet e CSV. Os períodos financeiros são filtrados por
`DT_REFER`, não pela data de entrega. A execução usa o modo `all` (todas as versões
presentes nos arquivos), sem preços ajustados nem derivação trimestral.
