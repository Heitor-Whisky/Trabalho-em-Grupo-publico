# Preços diários do Yahoo: coleta das 32 companhias novas da v11, consolidada com a v9 (04/10/2026)

Fase 4 do [plano v11](../../../docs/pesquisa/PLANO_V11.md). Os scripts são cópias adaptadas dos da [coleta da v9](../precos_yahoo_20261003/LEIA_ME.md).

- **Pedidos** ([gerar_pedido.py](gerar_pedido.py)): só símbolos `.SA` novos, com o ISIN como associação e o mesmo período do pedido v6 (01/01/2010 a 01/10/2026). Ficam de fora o Ibovespa e todos os símbolos dos pedidos da v6 e da v9, cujas capturas não foram refeitas.
  - [pedido_yahoo.json](pedido_yahoo.json): 34 símbolos, os dos [candidatos de base das 32](../../audits/formacao_v11_20261004/candidatos/LEIA_ME.md).
  - [pedido_yahoo_complementar_1.json](pedido_yahoo_complementar_1.json): ECOM3.SA, a renomeação TRAD3 → ECOM3 aceita pela busca do ISIN.
- **Comando** (da raiz, sem `--refresh`, yfinance 1.7.0, a mesma versão da v6 e da v9):

  `python -m marketdata extract <pedido> --workspace data/research/precos_yahoo_v11_20261004/workspace --output data/research/precos_yahoo_v11_20261004/<extracao>.zip`

  Logs em `extracao.log` e `extracao_complementar_1.log`. Não houve limite de taxa.
- **Resultado:** 35 símbolos novos, 19 observados e 16 não encontrados; 24.971 barras novas, nenhuma depois de 01/10/2026.
  - **Observados:** ARML3, AURE3, CBAV3, DESK3, DOTZ3, ECOM3, FIQE3, GGPS3, IFCM3, JALL3, LAND3, MATD3, ONCO3, PLPL3, RAIZ4, RECV3, TTEN3, VVEO3 e WDCN3.
  - **Não encontrados:** AESB3, BISA3, BMTO3, BMTO4, BOAS3, CLSA3, KRSA3, PORT3, PTPA3, PTPA4, SMLS3, SOMA3, SRNA3, TEMP3, TRAD3 e VIGR3.
  - **Histórico migrado:** WDCN3.SA e ECOM3.SA trazem o histórico desde 2021, sob o código novo.
- **Consolidação** ([consolidar.py](consolidar.py), com os dois snapshots): `precos.parquet`, `fontes.csv` e `cobertura.csv` são as linhas de [precos_yahoo_20261003](../precos_yahoo_20261003/) intactas e primeiro, seguidas das novas.
- **Conferências** ([verificacao.json](verificacao.json), com o sha256 de insumos e saídas): todas passaram.
  - As linhas da v9 de preços, fontes (com o `chart_sha256` de cada captura antiga) e cobertura são idênticas.
  - O hash de cada captura nova confere com o `fontes.csv`.
  - O calendário de pregões (`market_calendar` sem o Ibovespa, 20 símbolos) tem as mesmas 4.146 datas da formação v9.
- **Primeira e última barra** dos símbolos novos: [primeira_ultima_barra_novos.csv](primeira_ultima_barra_novos.csv).
  - **Limitação:** o ONCO3.SA começa em 21/09/2021, 42 dias depois do primeiro pregão na B3 (10/08/2021).
- **Só na máquina local:** `workspace/` e os `.zip`.
