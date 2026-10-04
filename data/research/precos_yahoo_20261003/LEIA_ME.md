# Preços diários do Yahoo: coleta das 58 companhias recuperadas, consolidada com a v6 (03/10/2026)

Etapa 7c do [plano da base v9](../../../docs/pesquisa/PLANO_BASE_V9_ADIADO.md).

- **Pedido:** [pedido_yahoo.json](pedido_yahoo.json), gerado por [gerar_pedido.py](gerar_pedido.py). Contém 95 símbolos `.SA`, os dos candidatos das recuperadas ([candidatos_recuperadas_base.csv](../../audits/formacao_v9_20261003/candidatos/candidatos_recuperadas_base.csv)), com o ISIN como associação e o mesmo período da v6 (01/01/2010 a 01/10/2026). Não entram o Ibovespa nem os 413 símbolos do pedido v6, cujas capturas não foram refeitas.
- **Comando (da raiz):** `python -m marketdata extract data/research/precos_yahoo_20261003/pedido_yahoo.json --workspace data/research/precos_yahoo_20261003/workspace --output data/research/precos_yahoo_20261003/extracao.zip`, sem `--refresh`, com yfinance 1.7.0 (a mesma versão da v6).
- **Resultado:** 53 símbolos observados e 42 não encontrados; 209.582 barras novas.
- **Consolidação** ([consolidar.py](consolidar.py)): `precos.parquet`, `fontes.csv` e `cobertura.csv` reúnem as linhas da v6, sem alteração, seguidas das novas.
- **Conferências** ([verificacao.json](verificacao.json)):
  - as linhas da v6 são idênticas às originais;
  - o hash de cada captura nova confere com o `fontes.csv`;
  - o calendário de pregões (`market_calendar` sem o Ibovespa, com pelo menos 20 símbolos) tem as mesmas 4.146 datas da formação v8.
- **Primeira e última barra** de cada símbolo novo: [primeira_ultima_barra_novos.csv](primeira_ultima_barra_novos.csv). Pela regra da v8, a fonte é o Yahoo sempre que o símbolo tem barras. A PDG Realty (PDGR3) tem série no Yahoo só a partir de 17/01/2017, embora o papel negocie desde 2011, e por isso perde as datas anteriores, como RAIL3 e VBBR3 nas 277.
- **Fora do repositório:** `workspace/` e `extracao.zip` ficam só na máquina local.
