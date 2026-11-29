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

A preencher depois da rodada.
