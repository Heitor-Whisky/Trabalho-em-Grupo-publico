# Base didática v11.3.1: dicionário corrigido (16/10/2026)

A v11.3.1 é a [base v11.3](../mestrado_didatico_v11_3_20261006/LEIA_ME_BASE_DIDATICA_V11_3.md) com o dicionário de variáveis corrigido. **Os dados são os mesmos:** 9.211 observações de 307 empresas, amostra comum de 9.023 / 304, os mesmos cenários e o mesmo arquivo do Gretl. A v11.3 continua intacta.

## O que muda

Só a tabela `dicionario` (Parquet e CSV), em três linhas:

| Variável | v11.3 | v11.3.1 |
|---|---|---|
| `asset_turnover_winsor` | unidade "pontos percentuais" | **"vezes"**, a unidade do giro do ativo original |
| `asset_turnover_winsor_w25` | unidade "pontos percentuais" | **"vezes"** |
| `new_v11` | definida como "Alerta da janela de retorno (tabela inputs.window_alerts)" | **"Companhia nova na v11 (round15: 12 por correção da contagem de DFP, 20 pela safra 2025)"** |

**Origem dos erros:** `marketdata/services/estimation_preparation.py` gravava "pontos percentuais" como unidade fixa de toda cópia winsorizada e dava às marcas por companhia (`company_flags`) o texto padrão de alerta de janela. A correção está atrás da chave `dictionary_fixes`, desligada por padrão, como as outras chaves do projeto. Assim as versões anteriores se reproduzem idênticas.

Um teste novo cobre os dois casos (`tests/test_v9_execute.py`, `test_dictionary_fixes_keep_the_original_unit_and_describe_company_flags_behind_the_key`).

## Verificações

- **[Trava v11.3 → v11.3.1](trava_v11_3_1.json):**
  - 67 tabelas comparadas (Parquet com igualdade exata; CSV e scripts do Gretl byte a byte), todas idênticas, exceto o dicionário;
  - no dicionário, a mesma ordem de variáveis e 3 linhas alteradas, todas com causa.
- **Gretl:** `abrir_no_gretl.inp` roda sem erro e todas as contagens (`*_ROWS`) são iguais às da v11.3 ([saida_gretl.txt](saida_gretl.txt)).

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"; $env:PYTHONHASHSEED = "0"
& $py data/audits/didatico_v11_3_1_20261016/gerar_config_v11_3_1.py
& $py -m marketdata.services.estimation_preparation examples/prepare_didactic_panel_v11_3_1.json
& $py data/audits/didatico_v11_3_1_20261016/trava_v11_3_1.py
& $py data/audits/didatico_v11_3_1_20261016/gerar_abrir_no_gretl_v11_3_1.py
```

A planilha de leitura [BASE_ESTUDO_MESTRADO_v11_3.xlsx](../../../BASE_ESTUDO_MESTRADO_v11_3.xlsx) já trazia essas três definições corretas e continua valendo para a v11.3.1.
