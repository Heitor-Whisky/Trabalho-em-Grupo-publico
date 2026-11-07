# MarketData — CVM e B3

> **Navegação:** [Comece aqui](COMECE_AQUI.md) · [Entrega atual](ENTREGA_FINAL/ATUAL/LEIA_ME.md) · [Documentação por tema](docs/README.md) · [Mapa de pastas](docs/operacao/ORGANIZACAO.md).
> Chegou com uma pergunta? Vá para [Comece aqui](COMECE_AQUI.md). Sessões do Claude têm a skill `fundamentos` e o [CLAUDE.md](CLAUDE.md).
> Este README descreve o programa genérico. Relatórios de rodadas e variantes de pesquisa têm escopo próprio e não substituem seus contratos.

Aplicação local em Python para consultar demonstrações CVM, cotações brutas da B3 e indicadores com rastreabilidade até o arquivo de origem. Inclui uma interface Streamlit, API Python e exportações CSV, Excel e Parquet.

A aplicação trabalha com **a cobertura efetivamente baixada**. Ter um ticker no cadastro não significa ter todas as suas cotações, demonstrações ou versões históricas. Não é uma base certificada para backtesting.

## Consultar fundamentos

```python
from marketdata.fundamentals import Fundamentals
Fundamentals().value("PETR4", "roe_total_ttm", as_of="2024-06-30")
```

[Guia da consulta](docs/operacao/CONSULTA.md): valor, série, corte, ficha, origem da célula e razões livres, sem look-ahead. [Guia de estudos](docs/operacao/ESTUDOS.md): uma hipótese nova sobre a base congelada, com a declaração travada antes do resultado. Na interface, o grupo Consultar tem a Ficha da companhia e a Triagem.

## Instalação e execução

Python 3.12 ou superior. Ambiente de referência: Windows, Anaconda **P314 / Python 3.14.9**, Polars 2.0.0, DuckDB 2.0.0, pandas 3.1.0, NumPy 2.5.4, PyArrow 26.0.0, Streamlit 1.66.1 e Plotly 7.1.0 ([registro](docs/operacao/DEPENDENCIAS_P314.md)).

No PowerShell, na pasta do projeto, instale as versões registradas:

```powershell
$projectPython = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
& $projectPython -m pip install -r requirements.lock
& $projectPython -m pip install -e '.[dev,yahoo]' --no-deps
& $projectPython -m marketdata gui
```

Se o ambiente ainda não tiver pip, execute `conda install -n P314 pip` primeiro. No VS Code, use **Python: Select Interpreter** e selecione esse mesmo executável; terminais antigos precisam ser reabertos.

No Windows, `abrir_interface.cmd` abre a interface no navegador. O inicializador respeita `MARKETDATA_PYTHON`, depois uma `.venv` local, e usa o P314 como padrão quando não há essas substituições. Mantenha a janela aberta durante o uso.

`requirements.lock` fixa as 65 dependências de execução, testes, Yahoo e coletores do projeto (gerado por `scripts/gerar_lock.py`). Não inclui pacotes alheios ao projeto presentes no ambiente Conda. O arquivo foi resolvido no Windows, com o Python 3.14 do P314 (a versão exata está no cabeçalho); em outro sistema ou versão do Python, instale pelo `pyproject.toml` e valide a suíte.

Para atualizar futuramente dentro das faixas de compatibilidade declaradas:

```powershell
& $projectPython -m pip install --upgrade --upgrade-strategy eager -e '.[dev,yahoo]'
& $projectPython -m pip check
& $projectPython -m pytest
```

Após uma atualização, regenere o lock das dependências do projeto (`python scripts/gerar_lock.py`) e execute os testes antes de adotá-lo. Em atualizações em massa, exclua o próprio projeto da lista: o PyPI tem um pacote homônimo sem relação ([dependências do P314](docs/operacao/DEPENDENCIAS_P314.md)). Não use `pip freeze` de todo o Conda como lock do projeto. Novas versões principais exigem revisão das faixas em `pyproject.toml`. O adaptador Yahoo exige exatamente a versão do yfinance validada contra ele (`YFINANCE` em `marketdata/sources/yahoo.py`, hoje 1.8.0), por usar detalhes internos dessa biblioteca: com outra, a coleta não baixa nada. Exclua o yfinance de uma atualização em massa e troque a versão só depois de comparar as duas, como em [dependências do P314](docs/operacao/DEPENDENCIAS_P314.md#yfinance).

A GUI também pode ser iniciada com:

```powershell
& $projectPython -m streamlit run ui/app.py --server.address 127.0.0.1
```

### Interface

A interface tem dois modos, escolhidos pela presença do catálogo da pesquisa (`ENTREGA_FINAL/catalogo.json`):

- **Com o catálogo** (o pesquisador): a página inicial, **Entrega atual**, resume a entrega vigente; seguem os grupos **Pesquisa** (explorar a base e o painel, resultados do estudo, tarefas em segundo plano), **Ferramentas da pesquisa** (exportação, cenários de comparabilidade, liquidez e eventos, referência externa), **Extrator de dados** e **Dados locais** (geração local, empresa, demonstrações e cotações).
- **Sem o catálogo** (instalação isolada do extrator): a página inicial é a entrada do extrator, o grupo **Extrator de dados** vem primeiro e as páginas de pesquisa saem do menu. A pesquisa não é requisito para usar o extrator.

O tema claro ou escuro segue o do sistema (o menu ⋮ › Settings, no canto superior direito, permite fixar um deles) e vem de `.streamlit/config.toml`, com as fontes do sistema: a interface não depende de internet. Os campos de arquivo listam os arquivos do projeto e aceitam qualquer outro caminho em **Outro caminho**. As tarefas longas mostram o andamento ao vivo na própria página. `python -m marketdata gui` e `abrir_interface.cmd` rodam a partir da raiz do projeto, em 127.0.0.1, para aplicar essa configuração.

Para validar o ambiente, rode a suíte completa (`python -m pytest`). Versões, reparos e riscos do ambiente estão em [dependências do P314](docs/operacao/DEPENDENCIAS_P314.md).

**Neste computador, defina `MKL_THREADING_LAYER=sequential`** antes da suíte, das estimações e das rodadas (`$env:MKL_THREADING_LAYER = "sequential"`). Sem ela, o `lstsq` do numpy aborta (Windows fatal 0xc06d007f, código 127). O CI e as tarefas da interface já a definem.

## Configuração

`config.yaml` centraliza diretórios, endpoints, timeout, retries, backoff, concorrência, período e tickers de amostra. Caminhos relativos são resolvidos a partir da localização desse arquivo. `MARKETDATA_CONFIG` permite selecionar outra configuração, inclusive nos testes. Os mapeamentos financeiros configuráveis ficam em `config/account_mappings.yaml`; a distribuição Python inclui um recurso equivalente para instalações sem essa pasta.

O carregamento da configuração não cria diretórios. A leitura de dados usa um catálogo DuckDB em memória e não exige reescrever o banco persistente.

## Atualizar ou reconstruir

A [referência da CLI](docs/operacao/CLI.md) lista todos os comandos, e o [roteiro de uma versão](docs/operacao/COMO_FAZER_UMA_VERSAO.md) mostra a ordem das etapas da pesquisa.

```powershell
# Reprocessar os arquivos brutos já existentes, sem download:
python -m marketdata rebuild-local --sample-only

# Baixar/revalidar fontes e reconstruir uma geração completa:
python -m marketdata update --start-year 2020 --end-year 2023 --sample-only

python -m marketdata status
python -m marketdata validate
```

`--sample-only` restringe **as cotações B3** aos tickers configurados. Os pacotes CVM continuam abrangendo as companhias presentes nos arquivos. Retire a opção para processar todas as cotações dos ZIPs locais. Períodos sem arquivos oficiais disponíveis são reportados; não são sintetizados. Um erro de download aborta a publicação da atualização.

Downloads usam streaming, timeout, tentativas com backoff, validação HTTP, checagem de ZIP/CRC e escrita temporária. ETag/Last-Modified permitem revalidar conteúdo já baixado. Quando o conteúdo muda, a cópia anterior válida é preservada em `history/<sha256>/`. Isso começa a preservar snapshots **a partir desta implementação** e não recupera versões anteriores já perdidas.

Cada reconstrução cria `data/generations/<id>/`, com Bronze, Silver, Gold, catálogo e `manifest.json`. O manifesto registra hashes dos insumos e do código, mapeamento, escopo, contagens e validações. `data/current.json` só aponta para a nova geração após conclusão e verificações. Uma falha mantém a geração anterior ativa. `data/update.lock` evita reconstruções simultâneas; depois de uma interrupção abrupta, só remova esse lock após confirmar que não há reconstrução em execução. Gerações anteriores não são apagadas automaticamente.

Os comandos antigos `build-financials`, `build-prices` e `build-fundamentals` também publicam gerações completas, para evitar misturar camadas de execuções diferentes.

## Arquitetura e fluxo

```text
CVM CAD/FCA/DFP/ITR ─┐
                     ├─ downloads/raw + snapshots/hash
B3 COTAHIST ─────────┘
                            │
                            ▼
                    Bronze por arquivo
                            │
                            ▼
           Silver: cadastro, aliases temporais,
           preços, demonstrações, ações e conflitos
                            │
                            ▼
          Gold: períodos selecionados e fundamentos
                            │
                            ▼
           DuckDB → API → services → Streamlit/exports
```

O parser e a extração de contas preservam BPA, BPP, DRE, DRA, DFC_MI, DFC_MD, DMPL e DVA disponíveis, tanto consolidados quanto individuais, incluindo comparativos, contas customizadas e coluna DMPL. Isso não significa que cada demonstração tenha uma fórmula ou visualização analítica própria. Metadados auxiliares e formatos históricos fora desse contrato não são automaticamente incorporados.

O COTAHIST é lido em lotes; Silver usa consultas/lazy scans, e o cálculo de fundamentos projeta somente as contas candidatas. Contagens e validação de preços não carregam todo o histórico em DataFrames. Exportações grandes ainda precisam de memória proporcional ao arquivo solicitado; prefira Parquet e filtros restritos. Excel permite até 1.048.575 registros de dados por aba.

## Metodologia financeira

Há três produtos distintos: **contas reportadas**, **derivações genéricas** e **indicadores/variantes da pesquisa**. As fórmulas anuais de CAPEX, dívida, ROE/ROA e ROIC descritas abaixo pertencem ao módulo genérico legado; não definem as variantes trimestrais/TTM de pesquisa. Estas preservam dicionário, método tributário, mapeamentos e restrições próprios. Consulte os [contratos de dados e comparabilidade](docs/DATA_CONTRACTS.md) antes de combinar produtos.

O [cenário flexível de fundamentos](docs/FLEXIBLE_FUNDAMENTALS.md) documenta as opções externas de tolerância proporcional à escala, normalização de acentos e EBITDA estimado separado. As opções são explícitas, integram a assinatura da execução e não substituem os campos validados nem os preços e retornos. CLI e interface usam os mesmos serviços.

- A versão é selecionada no nível do **documento/companhia/data/tipo de período**, antes da preferência por consolidado. Uma conta ou demonstração removida na versão mais recente não é recuperada de uma versão antiga.
- Somente `ORDEM_EXERC = ÚLTIMO`, com fim do exercício igual à data de referência, entra nas análises correntes. Comparativos permanecem em Silver para auditoria.
- Anuais de fluxo exigem duração compatível com um exercício completo. Balanços são estoques na data, não somas anuais.
- Trimestres usam o valor explicitamente apresentado para o trimestre quando disponível. Caso contrário, Q2 = H1 − Q1; Q3 = 9M − H1; Q4 = FY − 9M. Além do predecessor adjacente e das dimensões compatíveis, a derivação entre documentos exige evidência positiva: períodos exatos reportados que reconciliem seus componentes, sem sobreposições conflitantes. Ausência de revisão observada ou muitos anos de histórico não demonstram continuidade. Contexto insuficiente e incompatibilidade têm motivos distintos; o resultado derivado fica nulo, preservando as contas reportadas. Contexto local adicional respeita a data de conhecimento.
- Saldos finais de caixa são estoques. O saldo inicial de um trimestre derivado usa o saldo final anterior, quando disponível. Não se subtraem dois saldos finais para apresentar um saldo de caixa.
- `MIL` multiplica valores monetários por 1.000. Valores por ação (`3.99.*`) permanecem em R$/ação e não são somados/subtraídos para inventar EPS trimestral ou Q4.
- Zero permanece zero. Ausência permanece nula/N/D, inclusive nas fórmulas e gráficos.
- Mapeamentos usam código **e descrição**. Instituições financeiras têm tratamento conservador: passivos bancários não se tornam patrimônio nem resultado antes dos tributos vira EBIT. Receita de intermediação não é diretamente comparável à receita de venda de uma empresa industrial.
- CAPEX soma linhas distintas de aquisição/adição de imobilizado e intangível identificadas por descrição, evitando dupla contagem pai/filho. Não considera automaticamente aplicações financeiras, aquisições societárias ou todas as possíveis definições gerenciais de investimento. Fórmula FCF = CFO − abs(CAPEX).
- Dívida bruta = empréstimos/financiamentos de curto + longo prazo identificados; dívida líquida = dívida bruta − caixa identificado. Arrendamentos e outras obrigações não são incluídos automaticamente. Se um insumo estiver ausente, a métrica fica nula.
- ROE/ROA usam lucro anual e saldos de encerramento, não saldos médios. ROIC é uma aproximação anual, com alíquota assumida de 34% configurável e capital investido de encerramento. Não é calculado para bancos. Não há anualização implícita de fluxos trimestrais.
- YoY compara o mesmo período do ano imediatamente anterior. Não compara 2023 com 2020 quando faltam 2021/2022.
- Valores conflitantes para a mesma chave de conta/versão são preservados e sinalizados em Silver. Demonstrativos correntes afetados são excluídos das análises, com diagnóstico em `financial_conflicts` e na tela de saúde.

## Identidade e integridade temporal

FCA fornece o código CVM pelo documento original; isso evita escolher arbitrariamente entre dois registros com o mesmo CNPJ. Aliases mantêm intervalos de negociação. Preços são associados apenas quando há uma identidade não ambígua compatível com data/ISIN. Pendências ficam explicitamente sem companhia. ISIN é usado quando disponível; identificadores baseados em ticker/classe sem evidência suficiente são provisórios.

O cadastro e os snapshots existentes não certificam uma história completa de mudanças de ticker, classes, fusões ou universo investível. A API resolve tickers para companhia sem depender de um ticker principal; aliases ambíguos exigem `company_id`.

`as_of_date` limita a consulta a entregas CVM com `filing_date` conhecida e menor ou igual ao corte, e seleciona a versão disponível nesse corte. Vale para DRE, BP, DFC e fundamentos. A data não tem precisão intradiária. Versões antigas ausentes dos arquivos não podem ser reconstruídas. O cadastro atual não é um universo investível point-in-time: permanecem limitações de sobrevivência, disponibilidade histórica e eventos.

## Cotações

`open`, `high`, `low`, `close_raw`, `volume`, `quantity`, `quote_factor` e campos originais vêm do layout fixo oficial de 245 posições. `PTOEXE` usa seis casas decimais. `close_per_unit = close_raw / quote_factor` é uma conversão da unidade de cotação, **não** ajuste por split ou dividendos. Linha e hash do arquivo acompanham os registros.

Gráficos e exportações permitem escolher preços originais, ajustados por eventos em ações ou também por dividendos/JCP brutos. O ajuste é retroativo à data-ex e limitado aos eventos cadastrados; ativos sem eventos têm valores ajustados nulos. A cobertura atual é parcial. Veja a [metodologia e importação de eventos](docs/PRICE_ADJUSTMENTS.md). O retorno do intervalo usa o primeiro/último fechamento observado, independentemente da frequência visual. Barras semanais/mensais recebem a última data de negociação observada, não uma data futura de calendário. Médias móveis exigem a janela completa de 21/50/200 barras da frequência selecionada.

## Uso da API

```python
from marketdata import MarketData

md = MarketData()
try:
    annual = md.income_statement('PETR4').to_polars()
    quarterly = md.income_statement('PETR4', frequency='quarterly').to_polars()
    known = md.cash_flow('PETR4', as_of_date='2024-03-24').to_polars()
    metrics = md.fundamentals('ITUB4', period_type='ANNUAL').to_polars()
    prices = md.prices('VALE3', start='2023-01-01', end='2023-12-31').to_polars()
finally:
    md.close()
```

`selected_value` é o valor para análise/apresentação; `value_normalized` preserva a normalização da linha original e pode ser acumulado YTD. Trimestres explicitamente reportados incluem `reported_quarter_origin`; derivados incluem o predecessor e a transformação. Não use `value_normalized` como sinônimo automático de trimestre standalone.

Consultas recebem parâmetros e a API SQL aceita somente um SELECT. Identificadores de tabela e fórmulas não são executados a partir de texto livre. Fórmulas YAML aceitam apenas nomes de métricas, soma, subtração e `abs`.

A página **Exportação de dados** (Ferramentas da pesquisa) distingue contas contábeis, indicadores calculados, cotações e pacote completo. Mostra apenas os filtros aplicáveis. Excel usa uma aba por tabela; múltiplas tabelas CSV/Parquet são entregues em ZIP, sem misturar esquemas.

Na exportação, `tickers=None` significa todas as empresas; `tickers=[]` significa nenhuma. A GUI valida seleções vazias, mantém o arquivo pronto entre reruns e exige gerar novamente quando os filtros mudam. Tabelas contábeis exportam números na escala escolhida, e não strings formatadas como moeda. Excel preserva rótulos começando com `=` como texto.

## Validação e limitações

### Referência histórica externa e exportação de pesquisa

O fluxo opcional **Referência externa** (Ferramentas da pesquisa) importa um XLSX parametrizável com
Empresas, Tickers e Eventos, reconcilia identificadores oficiais e mostra um dry run.
Exporta tabelas separadas, sem multiplicar contas por ticker, com modos explícitos
`all`, `latest` e `as_of`. Também permite extrair o recorte dos ZIPs locais sem
alterar a geração ativa. Não emenda séries nem coleta eventos ou proventos.
Consulte [contrato, CLI, interface e chaves das saídas](docs/EXTERNAL_REFERENCE.md).

```powershell
python -m pytest
python scripts/validate_local_data.py
```

A suíte usa dados isolados e inclui parser, versões, trimestre/Q4, regime, EPS, identidade, corte temporal, valores nulos, CAPEX, exportações, downloads interrompidos/inválidos, publicação de gerações e interações Streamlit. O script complementar requer os arquivos locais de amostra e reconcilia valores originais, API, exportação e serviço utilizado pela GUI.

O script grava as evidências da reconciliação em `docs/validation_results.json`.

**Limitações remanescentes:** ingestão histórica legada completa, Market Cap/valuation histórico, universo histórico investível e coleta automática completa de eventos corporativos. TTM e variantes de EBITDA/ROIC já existem na camada analítica de pesquisa, com cobertura condicionada aos componentes e controles; não são contas reportadas nem fórmulas universais do extrator. O motor de preços ajustados depende de eventos documentados; produtos ajustados Yahoo são separados. Não use nulos como zero nem cobertura técnica como certificação econômica.

## Extração independente e Yahoo opcional

Use **Extrair e exportar** (grupo **Extrator de dados**; sem o catálogo da pesquisa, a página inicial
leva a ela) para CVM, B3 ou Yahoo sem uma planilha de pesquisa. Consulte o [guia de instalação, interface e CLI](docs/EXTRACTOR_GUIDE.md)
e as consultas parametrizadas de `examples/extract_*.json`.
Yahoo é opcional (`pip install -e ".[yahoo]"`); as fontes e os tratamentos de preço
permanecem separados. Todas as contas CVM e os modos `all/latest/as_of` estão disponíveis.

## Fontes oficiais

- [Dados abertos CVM — DFP](https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp)
- [Arquivos DFP CVM](https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/)
- [Layout oficial COTAHIST B3](https://b3.com.br/data/files/C8/F3/08/B4/297BE410F816C9E492D828A8/SeriesHistoricas_Layout.pdf)

A metodologia da aplicação e sua validação local não substituem a leitura das demonstrações e notas explicativas para decisões financeiras.
