# Scripts auxiliares

O programa é executado por `python -m marketdata`, usando os serviços em `marketdata/`. Os scripts da cadeia de cada versão (preparação, rodadas, cópias, travas, formação, base e estimação) ficam nas pastas da própria versão em `versionado/audits` e `versionado/research`. Esta pasta guarda só utilitários do projeto. Execute-os da raiz, com o Python do P314.

| Arquivo | Uso |
|---|---|
| [validate_local_data.py](validate_local_data.py) | Reconcilia as amostras locais CVM/B3 com a API, a exportação e os serviços da interface; grava `docs/validation_results.json`. `python scripts/validate_local_data.py` |
| [gerar_lock.py](gerar_lock.py) | Regenera `requirements.lock` a partir dos metadados instalados de `marketdata-mestrado` (ver [dependências do P314](../docs/operacao/DEPENDENCIAS_P314.md)). `python scripts/gerar_lock.py` |
| [conferir_pyarrow.py](conferir_pyarrow.py) | Conferência depois de qualquer troca de pyarrow: leitura e gravação de Parquet e uso por Polars, pandas, DuckDB e Streamlit. `python scripts/conferir_pyarrow.py` |
| [gerar_referencia_cli.py](gerar_referencia_cli.py) | Gera [docs/operacao/CLI.md](../docs/operacao/CLI.md) do `argparse` de `marketdata/cli.py`, sem importar o pacote. `--conferir` sai com erro se o arquivo estiver desatualizado. `python scripts/gerar_referencia_cli.py` |
| [nova_versao.py](nova_versao.py) | Copia configurações e cadeia de uma versão para a seguinte, com cada troca conferida por `assert`, e lista o que falta fazer à mão. Sem `--executar`, só simula. `python scripts/nova_versao.py --anterior v16_1 --atual v16_2 --nova v17 --data 20261101` |
| [conferir_rodada.py](conferir_rodada.py) | As conferências de uma rodada, com a rodada como parâmetro: `inicial`, antes dela; `leitura` e `catalogo`, sobre o release ([como usar](../docs/operacao/ORGANIZACAO.md)). `python -m marketdata conferir scripts/conferir_rodada.py leitura rodada6 --release rodada6 --saida <arquivo.json>` |
| [conferir_fase_f.py](conferir_fase_f.py) | Chamada antiga de `conferir_rodada.py inicial rodada6`, com a mesma saída. Conferência leve da preparação da rodada inteira da fase F (insumos do registro, regras com arquivo de release, FF3 2.25, bloqueios B1 a B3; com `--pc`, disco e sha256), pelo [roteiro](../docs/pesquisa/FASE_F_RODADA_INTEIRA.md). Só lê. `python scripts/conferir_fase_f.py [--pc --sha256] [--saida <json>]` |
| [documentar_base.py](documentar_base.py) | Preenche os números pendentes da [documentação da Base 4.0](../docs/pesquisa/base_4_0/LEIA_ME.md) e resume o que mudou contra a base anterior. Só lê as bases. `python scripts/documentar_base.py --nova <base> --anterior <base> --saida <pasta>` |
| [capturar_telas.py](capturar_telas.py) | Capturas da interface em execução, em tema claro e escuro, pelo Chrome sem janela. `python scripts/capturar_telas.py <url> <pasta> light\|dark <página> ...` |
| [build_round5_report.py](../versionado/research/round5/build_round5_report.py) | Gerador das tabelas e do manifesto de entrega das contas tratadas do `versionado/research/round5`; o sha256 dele está registrado nos manifestos de `round5` e `round18`. Não é rotina: não execute sem revisar os caminhos. |
