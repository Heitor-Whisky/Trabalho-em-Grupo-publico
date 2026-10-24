# Scripts auxiliares

O programa é executado por `python -m marketdata`, usando os serviços em `marketdata/`. Os scripts da cadeia de cada versão (preparação, rodadas, cópias, travas, formação, base e estimação) ficam nas pastas da própria versão em `data/audits` e `data/research`. Esta pasta guarda só utilitários do projeto. Execute-os da raiz, com o Python do P314.

| Arquivo | Uso |
|---|---|
| [validate_local_data.py](validate_local_data.py) | Reconcilia as amostras locais CVM/B3 com a API, a exportação e os serviços da interface; grava `docs/validation_results.json`. `python scripts/validate_local_data.py` |
| [gerar_lock.py](gerar_lock.py) | Regenera `requirements.lock` a partir dos metadados instalados de `marketdata-mestrado` (ver [dependências do P314](../docs/operacao/DEPENDENCIAS_P314.md)). `python scripts/gerar_lock.py` |
| [conferir_pyarrow.py](conferir_pyarrow.py) | Conferência depois de qualquer troca de pyarrow: leitura e gravação de Parquet e uso por Polars, pandas, DuckDB e Streamlit. `python scripts/conferir_pyarrow.py` |
| [capturar_telas.py](capturar_telas.py) | Capturas da interface em execução, em tema claro e escuro, pelo Chrome sem janela. `python scripts/capturar_telas.py <url> <pasta> light\|dark <página> ...` |
| [build_round5_report.py](build_round5_report.py) | Gerador das tabelas e do manifesto de entrega das contas tratadas do `data/research/round5`; o sha256 dele está registrado nos manifestos de `round5` e `round18`. Não é rotina: não execute sem revisar os caminhos. |
