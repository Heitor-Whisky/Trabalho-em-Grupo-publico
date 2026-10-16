# Preços diários do Yahoo: coleta da Atom/Fictor (BR_CVM_015423) para a formação v11 (04/10/2026)

Esta é a coleta de mercado da companhia recuperada pela [E12](../../audits/revisao_v11_20261004/evidencias/E12_fictor_atom/LEIA_ME.md). Os scripts são cópias adaptadas dos da [coleta das 32](../precos_yahoo_v11_20261004/LEIA_ME.md), cuja coleta consolidada (`precos.parquet`, `fontes.csv`, `cobertura.csv`) não foi regravada.

- **Pedido** ([gerar_pedido.py](gerar_pedido.py), [pedido_yahoo.json](pedido_yahoo.json)): só símbolos `.SA` novos, com o ISIN como associação, de 01/01/2010 a 01/10/2026 (o período do pedido v6).
  - ATOM3.SA é o símbolo do [candidato](../../audits/formacao_v11_20261004/candidatos/fictor/LEIA_ME.md).
  - FICT3.SA entra **só como diagnóstico**. É o código do mesmo emissor desde 19/12/2024, e a pergunta é se o Yahoo migrou o histórico, como fez com WDCN3.SA e ECOM3.SA. Nunca é fonte do candidato.
  - O script confere que nenhum dos dois foi pedido na v6, na v9 ou na v11.
- **Comando** (da raiz, sem `--refresh`, yfinance 1.7.0, a mesma versão das coletas anteriores):

  `python -m marketdata extract data/research/precos_yahoo_fictor_v11_20261004/pedido_yahoo.json --workspace data/research/precos_yahoo_fictor_v11_20261004/workspace --output data/research/precos_yahoo_fictor_v11_20261004/extracao.zip`

  Log em `extracao.log`. Não houve limite de taxa.
- **Resultado:**
  - **ATOM3.SA:** `provider_symbol_not_found`.
  - **FICT3.SA:** 54 barras, de 17/07/2026 a 01/10/2026, e nenhum evento (dividendo ou desdobramento). O histórico do ATOM3 não está no Yahoo sob nenhum dos dois códigos, então o Yahoo não trata nenhum dos proventos de 2021-2023.
- **Consolidação** ([consolidar.py](consolidar.py)): `precos.parquet`, `fontes.csv`, `cobertura.csv` e `primeira_ultima_barra_novos.csv`, só com os símbolos desta coleta.
- **Conferências** ([verificacao.json](verificacao.json), com sha256): todas passaram.
  - O esquema das barras é igual ao da coleta da v11.
  - O hash da captura confere com o `fontes.csv`.
  - Nenhum símbolo já existe na v11.
  - Toda barra cai num pregão do calendário da formação v9, e nenhuma é posterior a 01/10/2026.
  - A conferência do calendário de 20 símbolos não se aplica a 2 símbolos.
- **Só na máquina local:** `workspace/` e `extracao.zip`.
