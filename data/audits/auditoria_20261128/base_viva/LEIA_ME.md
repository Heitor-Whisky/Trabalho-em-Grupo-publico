# Base viva com a capitalização da auditoria de 28/11/2026

A auditoria corrigiu a quantidade de ações de 22 linhas do valor de mercado, pelo documento da CVM entregue até a data ([LEIA_ME da auditoria](../LEIA_ME.md)). Por decisão do pesquisador (28/11/2026), a v17 fica como está e a correção entra só na base viva. Esta pasta refaz a base viva `viva_20261125` (release `bloco8_2`) mudando só isso.

## O mecanismo

O valor de mercado de uma linha da base é o `me_documental` da capitalização no mês da formação. A formação o lê como `market_value`, e a preparação da base deriva dele `ln_me`, `bm`, `ln_bm` e `bm_pl_total`. A formação não tem quebra por tamanho, carteira nem ranque, então trocar o valor de 22 linhas não mexe em nenhuma outra linha da formação. Na base, `bm`, `ln_bm` e `bm_pl_total` são winsorizados por data: o limite de uma das 21 datas pode andar, e com ele a cópia winsorizada de outras companhias da mesma data. `ln_me` não é winsorizado.

A capitalização da auditoria (`data/research/ff3_capitalizacao_auditoria_20261128`) difere da do Bloco 8 só em `me_documental` dessas 22 linhas. A marca `capitalizacao_viva_corrigida` passa a valer nelas.

## A cadeia

Da raiz, no Windows, uma etapa de cada vez e sem testes durante as rodadas:

```powershell
python data/audits/auditoria_20261128/base_viva/configurar_formacao.py
python -m marketdata formation C:/motor_execucoes/auditoria_20261128_formacao/A/formacao.json
python -m marketdata formation C:/motor_execucoes/auditoria_20261128_formacao/B/formacao.json
python data/audits/auditoria_20261128/base_viva/comparar_formacao.py
python data/research/base_viva_auditoria_20261128/montar.py
python data/audits/auditoria_20261128/base_viva/configurar_base.py
python -m marketdata prepare-estimation C:/motor_execucoes/auditoria_20261128_base/base.json
python data/audits/auditoria_20261128/base_viva/trava.py
python data/audits/auditoria_20261128/base_viva/copiar.py
python -m marketdata atualizar base bloco8_3 --base data/live/bases/viva_20261125_auditoria --anterior bloco8_2 --so-montar
python -m marketdata atualizar base bloco8_3 --base data/live/bases/viva_20261125_auditoria --anterior bloco8_2
python data/audits/instrumento_20261031/conferir_kit.py --base data/live/bases/viva_20261125_auditoria --release bloco8_1 --so-colunas --saida data/audits/auditoria_20261128/base_viva/conferencia_kit.json
```

- **[configurar_formacao.py](configurar_formacao.py):** copia as configurações das formações A e B do Bloco 8 e troca só a capitalização e a pasta de saída. Cada insumo que não muda tem de ter o sha256 registrado na rodada do Bloco 8.
- **[comparar_formacao.py](comparar_formacao.py):** compara cada formação nova com a do Bloco 8, arquivo por arquivo e sem tolerância. Só pode mudar `market_value`, nas 22 linhas, do valor antigo para o do log. No manifesto, só a capitalização e a saída.
- **[montar.py](../../../research/base_viva_auditoria_20261128/montar.py):** refaz as marcas com o log da auditoria em `live_capitalization`. Contra as marcas do Bloco 8, só `capitalizacao_viva_corrigida` muda, de falso para verdadeiro, nas 22 linhas. As outras camadas não leem a formação e ficam as do Bloco 8.
- **[configurar_base.py](configurar_base.py):** copia a configuração da rodada 3 do Bloco 8 e troca só a formação B, as marcas e a saída.
- **[trava.py](trava.py):** a trava-mestra contra a `viva_20261125`. As causas valem só nas 22 linhas: as células de `market_value` da formação e a marca. As cópias winsorizadas são recalculadas; um limite por data que muda mais de 10% só passa com exceção nominal e motivo. Depois, `observacoes_auditadas`, o arquivo que o release publica, célula a célula.
- **[copiar.py](copiar.py):** copia a base aprovada para `data/live/bases/viva_20261125_auditoria`, conferida pelo sha256 que a trava registrou.
- **Release `bloco8_3`:** é o `bloco8_2` byte a byte com a base nova. As conferências da leitura e do catálogo rodam na montagem.

## A conferência dos múltiplos

`conferir_catalogo.py` conferia os múltiplos de qualquer release contra a base da v17. Com a base nova, a identidade `ln(market_value) = ln_me` de 30/06/2024 reprovaria na linha corrigida, porque a v17 tem o valor antigo. A conferência passa a usar a base que o próprio release publica (`formation_rows`). Na v17 é o mesmo arquivo de antes, então nada muda. O teste está em `tests/test_conferir_catalogo_base.py`.

## Resultado

Rodada de 29/11/2026, no Windows, do commit 379e5fe (fase 1) e do 0c19d1e (fase 2, só com as exceções de limite).

- **Formação:** as rodadas A e B, de 32 segundos cada, têm 62 datas, 18.936 linhas e 430 companhias. Contra o Bloco 8, 8 arquivos saíram iguais byte a byte, e no painel mudaram só as 22 células de `market_value` do log, sem ruído ([comparacao.json](formacao/comparacao.json)).
- **Marcas:** `capitalizacao_viva_corrigida` passa de falso para verdadeiro nas 22 linhas, e nada mais muda ([relatorio.json](../../../research/base_viva_auditoria_20261128/relatorio.json)).
- **Base:** a trava passou ([trava.json](trava.json)). Nenhuma linha nova ou retirada. Em `base_principal`, mudaram 110 células pela capitalização e 22 pela marca, todas nas 22 linhas. Mudaram também 153 cópias winsorizadas, recalculadas pelos limites novos: 124 nas próprias linhas corrigidas e 29 em 10 linhas de outras companhias, em 31/12/2015, 31/03/2016 e 30/09/2025. Em `observacoes_auditadas`, o arquivo que o release publica e que não tem as cópias winsorizadas, mudaram 132 células, todas nas 22 linhas: `market_value`, `ln_me`, `bm`, `ln_bm`, `bm_pl_total` e a marca.
- **Cinco limites que andam mais de 10%:** a winsorização corta cada variável nos percentis de cada data. Em cinco casos, a linha corrigida era a observação da cauda que fixava o corte, e com o valor certo o corte muda para todas as companhias daquela data. Quatro são da GOAU3 (BR_CVM_008656) em 31/12/2015 e 31/03/2016, cujo `bm` caía de 19,68 para 8,82 e de 12,00 para 5,38. O quinto é a BR_CVM_020788 em 30/09/2025, cujo `bm` de 0,0664 estava abaixo do limite inferior antigo. Cada um tem exceção nominal, com o motivo, em [trava.py](trava.py).
- **Cópia:** `data/live/bases/viva_20261125_auditoria`, 76 arquivos. `base_principal.parquet` tem sha256 `02b74ab3…5743` e `observacoes_auditadas.parquet`, `acaed5e9…e3c8`, os que a trava aprovou.
- **Release `bloco8_3`:** registrado em `data/live/bloco8_3` e marcado como `latest`, com anterior `bloco8_2`. A conferência da leitura cobriu 4.447.535 células em 63 datas, sem diferença, e o oráculo de look-ahead viu 411.201 células, sem vazamento. A do catálogo passou nos 30 indicadores. Cópias do `release.json`, do manifesto e das duas conferências estão em [release_bloco8_3](release_bloco8_3/release.json), porque `data/live/bloco8_3` não é versionado.
- **Kit:** `conferir_kit --so-colunas` contra o `bloco8_1` passou em `roa_pct`, `cfo_assets_pct` e `equity_assets_pct`, com diferença máxima de 1,8e-12 ([conferencia_kit.json](conferencia_kit.json)). Essa opção não refaz a família de hipóteses.
