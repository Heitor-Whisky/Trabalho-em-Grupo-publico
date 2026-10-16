# Usar o extrator genérico

Leitura sugerida:

1. [Guia de instalação, seleção e exportação](../EXTRACTOR_GUIDE.md).
2. [Contratos dos dados, versões e cobertura](../DATA_CONTRACTS.md).
3. [Referência externa e reconciliação](../EXTERNAL_REFERENCE.md).
4. [Fundamentos reportados](../REPORTED_FUNDAMENTALS.md).
5. [Preços, liquidez e produtos de mercado](../MARKET_PRODUCTS.md).
6. [Eventos e ajustes](../PRICE_ADJUSTMENTS.md).
7. [Exportação documentada](../DOCUMENTED_DELIVERY.md).

Exemplos independentes do mestrado: [examples](../../examples/README.md).

Na raiz, com o ambiente já disponível:

```powershell
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -m marketdata --help
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -m streamlit run ui/app.py
```

`abrir_interface.cmd` escolhe `.venv`, quando existente, ou o Anaconda principal; `MARKETDATA_PYTHON` permite escolha explícita. O comando acima usa o ambiente P314 (o antigo `.test_runs/round11_env` saiu em 16/10/2026). Use um interpretador com as dependências declaradas. Não mover o ambiente virtual: seus caminhos de instalação podem ser absolutos.

CVM, B3 e Yahoo são fontes distintas. A presença de cadastro não comprova cobertura; preços Yahoo não são automaticamente equivalentes ao COTAHIST. Veja os contratos antes de combinar produtos.
