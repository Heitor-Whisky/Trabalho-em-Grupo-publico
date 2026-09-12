# MarketData — Infraestrutura Histórica de Mercado Brasileiro (B3 & CVM)

Infraestrutura local confiável, reprodutível e de alto desempenho para consulta, análise fundamentalista e modelagem quantitativa de ativos brasileiros listados na B3, baseada estritamente em **fontes oficiais primárias**.

---

## 1. Objetivo do Projeto

Construir uma base de dados histórica robusta e auditável para o mercado acionário brasileiro, permitindo:
- **Cotações históricas diárias oficiais (COTAHIST B3)** de 1986 até o presente;
- **Demonstrações financeiras padronizadas (CVM DFP e ITR)** no formato contábil longo original;
- **Cálculo rigoroso de trimestres isolados (*standalone*)** a partir de demonstrações acumuladas (*YTD*);
- **Eliminação de *look-ahead bias*** através de consultas *point-in-time* (`as_reported` vs `latest_restated`);
- **Preservação estrita dos preços brutos originais** (`close_raw`), respeitando fatores de cotação (`FATCOT`);
- **Resolução temporal de identidades** (relação entre companhias, tickers, classes de ações e ISINs);
- **Mapeamento declarativo e auditável de fundamentos** (Receita, EBITDA, EBIT, Lucro Líquido, Dívida Líquida, ROE, ROIC, etc.);
- **Catálogo analítico em DuckDB sobre arquivos colunares Parquet**, pronto para uso em Python, R, SQL e Power BI.

---

## 2. Arquitetura em Camadas (Medallion Architecture)

```
data/
├── raw/                      # Imutável. Arquivos originais baixados dos servidores oficiais.
│   ├── cvm/
│   │   ├── cad/              # cad_cia_aberta.csv
│   │   ├── fca/              # fca_cia_aberta_{ano}.zip
│   │   ├── dfp/              # dfp_cia_aberta_{ano}.zip
│   │   ├── itr/              # itr_cia_aberta_{ano}.zip
│   │   └── legacy/           # Arquivos CVMWIN / IAN / RAD (2006-2009)
│   └── b3/
│       └── cotahist/         # COTAHIST_A{ano}.ZIP (1986-2026)
├── bronze/                   # Extração tabular bruta 1:1 particionada em Parquet (zero perda de dados).
│   ├── cvm_cad.parquet
│   ├── cvm_fca/
│   ├── cvm_statements/
│   ├── cvm_shares/
│   └── b3_cotahist/
├── silver/                   # Dados normalizados, tipados e com resolução de chaves canônicas.
│   ├── companies.parquet     # company_id, cnpj, cd_cvm, nome, setor, status
│   ├── securities.parquet    # security_id, company_id, ticker, isin, share_class, segmento
│   ├── prices_daily.parquet  # Cotações limpas com close_raw intocado e volume
│   ├── financial_statements.parquet # DRE, BPA, BPP, DFC em formato longo com filing_date
│   ├── shares_outstanding.parquet   # Quantidade histórica de ações ON, PN e Total
│   └── corporate_actions.parquet    # Eventos corporativos oficiais
├── gold/                     # Camada analítica quantitativa e fundamentalista.
│   ├── financial_statements_quarterly.parquet # Demonstrações com value_quarter e value_ytd
│   └── fundamentals.parquet  # Indicadores padronizados (EBIT, FCF, Dívida Líquida, etc.)
├── database/
│   └── market.duckdb         # Catálogo DuckDB com tabelas e views analíticas
└── logs/                     # Registros de execução, auditoria e downloads
```

---

## 3. Fontes Primárias Oficiais e Endpoints Validados

| Conjunto de Dados | Fonte Primária Oficial | Formato | Período Coberto |
| :--- | :--- | :--- | :--- |
| **Cadastro CVM** | `https://dados.cvm.gov.br/dados/CIA_ABERTA/CAD/DADOS/cad_cia_aberta.csv` | CSV (`;`, Latin-1) | Vigente diário |
| **Formulário Cadastral (FCA)** | `https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FCA/DADOS/fca_cia_aberta_{ano}.zip` | ZIP contendo CSVs | 2010 a 2026 |
| **DFP (Anual)** | `https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_{ano}.zip` | ZIP contendo CSVs | 2010 a 2026 |
| **ITR (Trimestral)** | `https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/itr_cia_aberta_{ano}.zip` | ZIP contendo CSVs | 2011 a 2026 |
| **COTAHIST B3** | `https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_A{ano}.ZIP` | ZIP contendo TXT (245 bytes) | 1986 a 2026 |

---

## 4. Instruções de Instalação

O projeto requer **Python 3.12+**. Recomenda-se o uso de ambiente virtual:

```bash
# Clonar ou acessar o repositório
cd "Trabalho em Grupo"

# Criar ambiente virtual
python -m venv .venv
source .venv/bin/activate  # No Windows: .venv\Scripts\activate

# Instalar dependências e o pacote em modo editável
pip install -e ".[dev]"
```

---

## 5. Como Baixar e Atualizar a Base (CLI)

A CLI `marketdata` gerencia todo o ciclo de vida:

```bash
# 1. Baixar dados da CVM para um ano específico
python -m marketdata download-cvm --year 2023

# 2. Baixar cotações COTAHIST da B3 para um ano específico
python -m marketdata download-b3 --year 2023

# 3. Executar a ingestão e atualização incremental (Bronze -> Silver -> Gold -> DuckDB)
python -m marketdata update --start-year 2023 --end-year 2023 --sample-only

# 4. Construir pipelines específicos sob demanda
python -m marketdata build-financials
python -m marketdata build-prices --sample-only
python -m marketdata build-fundamentals

# 5. Executar o motor de validação de qualidade de dados
python -m marketdata validate

# 6. Exibir o status de armazenamento e contagem de registros
python -m marketdata status
```

---

## 6. Exemplos de Consulta em Python

```python
from marketdata import MarketData

db = MarketData()

# 1. Consulta cadastral da companhia
comp = db.company("PETR4")
print(comp["corporate_name"], comp["sector"], comp["company_status"])

# 2. Cotações históricas diárias brutas (close_raw)
prices = db.prices("PETR4", start="2023-01-01", end="2023-12-31")
print(prices.head(5))

# 3. Demonstração de Resultado (DRE) Trimestral
dre = db.income_statement("PETR4", frequency="quarterly")
print(dre.head(5))

# 4. Balanço Patrimonial (BPA / BPP)
bp = db.balance_sheet("PETR4")
print(bp.head(5))

# 5. Demonstração dos Fluxos de Caixa (DFC)
fc = db.cash_flow("PETR4", method="indirect")
print(fc.head(5))

# 6. Fundamentos e Múltiplos Calculados
fund = db.fundamentals("PETR4", start="2020-01-01")
print(fund.data.select(["ticker", "reference_date", "revenue", "ebit", "net_income", "roe", "roic"]))

# 7. Comparação de Métricas entre Empresas
roic_series = db.metric(tickers=["PETR4", "VALE3", "ITUB4"], metric="roic")
print(roic_series)

# 8. Screener Fundamentalista
top_stocks = db.screen(filters={"roe": ">0.15", "gross_margin": ">0.30"})
print(top_stocks)

# 9. Exportações para múltiplos formatos
prices.to_pandas()
prices.to_polars()
prices.to_csv("petr4_prices.csv")
prices.to_excel("petr4_prices.xlsx")
prices.to_parquet("petr4_prices.parquet")

# 10. Consulta SQL direta no DuckDB
res = db.query("""
    SELECT ticker, reference_date, revenue, net_income, equity
    FROM fundamentals
    WHERE ticker = 'PETR4'
    ORDER BY reference_date;
""")
print(res)

db.close()
```

---

## 7. Metodologia de Tratamento de Dados

### 7.1 Preservação de Preços Brutos (`close_raw`) e Fator de Cotação
- Preços históricos do COTAHIST não contêm ajuste retroativo de proventos.
- O preço de fechamento original é estritamente gravado na coluna `close_raw`.
- O fator de cotação `FATCOT` (1 ou 1000) é preservado. Quando uma ação histórica era cotada em lote de mil, o preço unitário efetivo é calculado mantendo `FATCOT` rastreável.

### 7.2 Standalone Trimestral vs. Acumulado (*YTD*)
- No padrão contábil CVM, as demonstrações de fluxo (DRE e DFC) são reportadas acumuladas no ano (*Year-to-Date*):
  - **Q1 standalone** = \( \text{YTD}_{3M} \)
  - **Q2 standalone** = \( \text{YTD}_{6M} - \text{YTD}_{3M} \)
  - **Q3 standalone** = \( \text{YTD}_{9M} - \text{YTD}_{6M} \)
  - **Q4 standalone** = \( \text{DFP}_{12M} - \text{YTD}_{9M} \)
- Para contas de estoque do Balanço Patrimonial (BPA e BPP), as contas representam o saldo estático no encerramento: `value_quarter = value_ytd = value`.

### 7.3 Eliminação de *Look-Ahead Bias* com Consultas *Point-in-Time*
- O banco armazena para cada documento a data oficial de protocolo de entrega na CVM (`filing_date`, extraída do campo `DT_RECEB`).
- **`latest_restated`**: Retorna a última versão reapresentada da demonstração contábil (ideal para análise fundamentalista contemporânea).
- **`as_reported(as_of_date)`**: Reconstrói exatamente a informação contábil que estava pública no mercado na data indicada, filtrando `filing_date <= as_of_date` e selecionando a versão vigente naquele instante. Evita o viés retrospectivo (*look-ahead bias*) em backtests quantitativos.

### 7.4 Mapeamento Auditável de Contas Contábeis
- O arquivo declarativo `config/account_mappings.yaml` define o vínculo auditável entre contas da CVM e métricas analíticas.
- Para métricas derivadas, as fórmulas e os insumos contábeis são registrados:
  - \( \text{Dívida Bruta} = \text{Empréstimos Curto Prazo} + \text{Empréstimos Longo Prazo} \)
  - \( \text{Dívida Líquida} = \text{Dívida Bruta} - \text{Caixa e Equivalentes} \)
  - \( \text{Capital de Giro} = \text{Ativo Circulante} - \text{Passivo Circulante} \)
  - \( \text{Capital Investido} = \text{Patrimônio Líquido} + \text{Dívida Líquida} \)
  - \( \text{FCF} = \text{CFO} - |\text{CAPEX}| \)

---

## 8. Limitações Conhecidas e Arquitetura Legada

1. **Eventos Corporativos (Proventos e Ajustes de Capital)**:
   - A B3 e a CVM não disponibilizam um arquivo público unificado em lote com todo o histórico retroativo consolidado de dividendos e bonificações. A camada `corporate_actions` está modelada de forma modular no banco para receber dados auditados sem interpolar ou inventar eventos.
2. **CVM Histórica / Legacy (2006–2009)**:
   - O antigo mecanismo de "Download Múltiplo" da Central de Sistemas da CVM foi formalmente descontinuado em fevereiro de 2022 (*Ofício Circular Conjunto 01/21*).
   - O arquivo **DFP 2010 já inclui nativamente o ano de 2009 completo** com todas as demonstrações auditadas no padrão moderno IFRS (`ORDEM_EXERC = 'PENÚLTIMO'`).
   - Para arquivos legados de 2006 a 2008 (CVMWIN / IAN / RAD), foi criado o adaptador independente `marketdata/sources/cvm/parser_legacy.py`, registrando os dados com `source = 'CVM_CVMWIN'` e mantendo o parser do Empresas.NET isolado.
