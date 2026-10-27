# Formação v15.3 (27/10/2026)

É o painel da [formação v15.1](../formacao_v15_1_20261026/resultado/manifest.json) com o valor de mercado lido da [capitalização v15.3](../../research/ff3_capitalizacao_v15_3_20261027/LEIA_ME.md). Nada mais muda.

Para executar, a partir da raiz e depois do `corrigir.py` da capitalização v15.3:

```
python data/audits/formacao_v15_3_20261027/formacao_v15_3.py
```

## Por que não refazer a formação inteira

A capitalização só entra na formação pelo valor de mercado do mês da formação. `formation_panel.py` lê dela `company_id`, `ano_mes`, `d`, `finalidade` e `me_documental`, e `add_market_signals` só a passa a `market_value` (`marketdata/services/market_signals.py`). A seleção do papel, os retornos, o momento, os betas e os retornos ajustados por fatores não a leem. Refazer tudo exigiria de novo os preços, as séries da B3 e os volumes, para chegar aos mesmos valores.

Por isso, o script recalcula `market_value` com a mesma função da formação (`market_signals.market_value`) e troca só essa coluna.

## Travas

O script falha (SystemExit) se:

- o painel da formação v15.1 não tiver o sha256 registrado nos insumos da base v15.2;
- alguma das duas capitalizações não tiver o sha256 do seu manifesto;
- o valor de mercado recalculado com a capitalização v15 não reproduzir exatamente o do painel v15.1;
- com a v15.3, mudar outra coluna que não `market_value`, mudar `market_value_date`, o esquema ou a ordem das linhas;
- `market_value` mudar fora dos meses de `correcoes_capitalizacao_v15_3.csv`, ou por um fator diferente do CSV (tolerância relativa de 1e-12).

Se a saída já existe com o mesmo conteúdo, nada é gravado. Se existe com outro conteúdo, o script recusa.

## Saídas, em `resultado/`

- `painel_formacao.parquet`: o painel da formação com o valor de mercado corrigido.
- `manifest.json`: as origens com sha256, as linhas alteradas (companhia, data, valor antes e depois, e a potência k) e o sha256 do código e da saída.

Os retornos (`retornos_formacao.parquet`), as demonstrações anteriores, o calendário, os candidatos de liquidez e as variantes de limiar continuam os da formação v15.1. A configuração da base v15.3 aponta para eles.

O painel e o manifesto só existem depois de rodar a cadeia no Windows, porque o painel da formação v15.1 não está no repositório.
