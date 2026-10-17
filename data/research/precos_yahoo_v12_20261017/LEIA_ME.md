# Preços diários do Yahoo: coleta das companhias novas da v12, consolidada com a v11 (17/10/2026)

Fase 3 do [plano v12](../../audits/v12_20261016/PLANO_FASES_2_A_6.md). Os scripts são cópias adaptadas dos da [coleta da v11](../precos_yahoo_v11_20261004/LEIA_ME.md).

## Pedido ([gerar_pedido.py](gerar_pedido.py), [pedido_yahoo.json](pedido_yahoo.json))

- **Símbolos:** os `.SA` dos candidatos de base das 56 ([candidatos_novas_base.csv](../../audits/formacao_v12_20261017/candidatos/candidatos_novas_base.csv)) e os tickers das 3 antecessoras do D1 ([janelas_ticker_v12.csv](../round17/janelas_ticker_v12.csv)).
- **Período:** o do pedido v6, de 01/01/2010 a 01/10/2026.
- **Fora do pedido:** os símbolos já pedidos antes, cujas capturas não são refeitas: AMBV4.SA e GETI3.SA, ambos na v6 ([pedido_ja_coletados.csv](pedido_ja_coletados.csv)).
- **Total:** 86 símbolos novos.

## Resultado ([consolidar.py](consolidar.py), [verificacao.json](verificacao.json))

- **Observados:** 7 dos 86. São AMOB3, ATED3, AZTE3, BRST3, CCTY3, RVEE3 e VTRU3, com a primeira barra entre 06/2024 e 05/2025 ([primeira_ultima_barra_novos.csv](primeira_ultima_barra_novos.csv)).
- **Não encontrados:** 79. São papéis que saíram de bolsa, quase todos até 2016; o Yahoo não serve séries de papéis deslistados.
- **Consolidação:** `precos.parquet`, `fontes.csv` e `cobertura.csv` são os da v11 sem alteração, seguidos das 2.984 barras novas.
  - O script interrompe se alguma linha da v11 mudar, se o hash de uma captura não conferir ou se aparecer barra depois do corte.
  - O calendário de pregões tem as mesmas 4.146 datas da formação v11.2.

## Uso na formação

A regra de fonte da v8 continua: Yahoo quando o símbolo tem barras, senão a série B3 `<ticker>.B3` ([serie_b3_v12_20261017](../serie_b3_v12_20261017/LEIA_ME.md)).

Exceção da v12: o BRST3.SA só tem barras desde 16/01/2025, sem o histórico do BRIT3. O candidato da Brisanet, linhagem BRIT3 > BRST3 desde 29/07/2021, usa por isso a série B3 da linhagem ([candidatos](../../audits/formacao_v12_20261017/LEIA_ME.md)).
