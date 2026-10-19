# Base didática v4 sobre o painel v10d (02/10/2026)

**Substituída em 02/10/2026 pela [v5, com datas de formação comuns](../mestrado_didatico_v5_datas_comuns_20261002/LEIA_ME_BASE_DIDATICA_V5.md).** Foi a base oficial por algumas horas nesse dia. A anterior é a [v3 sobre a v10b](../mestrado_didatico_v3_sobre_v10b_20261001/LEIA_ME_BASE_DIDATICA_V3.md), que tem a mesma amostra principal.

Abra [base_gretl.csv](base_gretl.csv) no Gretl ou execute [abrir_no_gretl.inp](abrir_no_gretl.inp) a partir desta pasta. O script foi testado no gretlcli: 5.336 linhas lidas e painel montado.

## O que é

O modelo é o mesmo da v3:
- **Variável dependente:** retorno futuro de 3 meses.
- **Regressoras:** ROA, dívida/ativo, log do ativo, crescimento da receita entre observações (`growth_w`) e FCO/ativo médio.

Mudou o painel de origem, que agora é o [v10d](../v10d_20261001/LEIA_ME_V10D.md). Há também colunas informativas novas: os crescimentos em base única de receita, EBIT, lucro total e FCO, cada um com a data em que o valor era conhecido.

## A amostra principal não mudou

- **Tamanho:** 5.336 observações de 178 companhias, iguais às da v3.
- **Conferência célula a célula:** 109 colunas comuns e as 55 colunas do Gretl são idênticas às da v3.
- **Única diferença:** a coluna informativa `last_component_available_from`, em uma linha (BR_CVM_020915, 30/06/2023). A regra de EBITDA da v10d recuperou o EBITDA dessa linha com disponibilidade em 06/11/2023. O EBITDA não é regressora.

Isso era esperado. A v10d mudou EBITDA, Capex, FCL e arrendamentos e não mexeu nas variáveis do modelo.

## Crescimento em base única: o que ele acrescenta numa regressão de retorno

**Resposta curta:** nada que já fosse conhecido na data do sinal, além do crescimento no corte.

**Por que:** o crescimento em base única (`<var>_ttm_yoy_single_basis`, da v10d) usa a base reapresentada quando ela existe. A reapresentação, porém, quase sempre é publicada depois do sinal da observação.

**Regra de disponibilidade, linha a linha:**
- **Valor igual ao crescimento no corte** (`<var>_ttm_yoy`, diferença ≤ 1e-6): vale a data deste, porque o mesmo número já era público no sinal.
- **Caso contrário:** vale a data dos documentos reapresentados.

Os metadados estão em [data/audits/didatico_v4_20261002](../../audits/didatico_v4_20261002/preparar_metadados.py).

**Na amostra principal (5.336 linhas):**

| Variável | Com valor | Conhecido no sinal | Desses, igual ao crescimento no corte |
|---|---:|---:|---:|
| Receita | 4.705 | 4.410 | 4.410 |
| EBIT | 4.188 | 3.894 | 3.894 |
| Lucro líquido total | 3.958 | 3.775 | 3.775 |
| FCO | 3.796 | 3.364 | 3.364 |

**No painel inteiro (14.106 linhas):**
- **Receita:** dos 11.036 valores, 629 dependem de reapresentação.
  - Só 35 desses 629 diferem de um crescimento no corte existente; nos demais, o crescimento no corte é nulo.
  - Só 3 dos 629 eram conhecidos no sinal.
- **EBIT, lucro e FCO:** o padrão se repete (contagens em [resumo.json](../../audits/didatico_v4_20261002/resumo.json)).

**Como cenário de regressão:** "crescimento em base única no sinal" tem 4.520 observações.
- Com a mesma política de lacunas, é a amostra do cenário "crescimento no corte" (v2) menos 3 observações, sem nenhuma a mais.
- As 29 observações a mais em relação aos 4.491 da v2 vêm só da política de lacunas. O cenário v2 herda da v3 a exclusão por lacuna interna do crescimento entre observações, mesmo sem usá-lo; o de base única exclui só lacunas de lucro e FCO.

**Comparação com o crescimento do modelo principal:** nas 4.410 linhas em que os dois existem, o crescimento entre observações (`growth_pct`) e o de base única conhecido no sinal são idênticos em 4.265. A correlação é 0,99999.

**Para a dissertação:**
- **Regressões de retorno:** o crescimento em base única não muda o conjunto de informação disponível no sinal.
- **Análises descritivas do crescimento dos fundamentos,** sem restrição de data: use a coluna de base única, que é a mais consistente com os números reapresentados.

## Cenários de sensibilidade

Contagens em [sensibilidade.csv](sensibilidade.csv):

| Cenário | Observações | Companhias | O que muda |
|---|---:|---:|---|
| main | 5.336 | 178 | Modelo da v3 |
| crescimento_no_corte_v2 | 4.491 | 177 | Crescimento no corte no lugar do crescimento entre observações |
| crescimento_base_unica_no_sinal | 4.520 | 177 | Crescimento em base única, só quando conhecido no sinal; lacunas de lucro e FCO |
| sem_ano_anterior_reapresentado_ex_post | 4.427 | 177 | Exclui linhas cuja receita de t−4 foi reapresentada depois (909 na amostra principal) |
| sem_escopo_individual_herdado | 5.030 | 170 | Exclui escopo individual herdado por continuidade (hipótese rotulada) |
| sem_series_aceitas_de_outra_safra | 4.407 | 177 | Exclui lucro, FCO ou receita TTM de série aceita de outra safra (hipótese rotulada) |
| sem_crescimento | 5.429 | 178 | Sem regressora de crescimento |
| sem_exigencia_negocio_b3 | 5.353 | 178 | Sem exigir negócio B3 nos extremos |
| referencias_2012_2024 | 5.039 | 177 | Referências de 2012 a 2024 |

**Cuidados na leitura:**
- **"Ex post" é seleção com informação futura:** o cenário usa valores publicados depois do sinal. Serve como robustez, não como filtro válido no ponto do tempo.
- **Séries aceitas:** o cenário olha a rota da linha t. A rota de t−4, que entra no crescimento, não é conferida.
- **Valores com conhecimento adiado** (`deferred_knowledge`) não precisam de cenário: a checagem "conhecido no sinal" já os exclui.
- **Hipótese de continuidade** (`continuity_hypothesis`) não vira cenário. É a rota padrão do TTM pela política B, em cerca de 70% das células.

## Colunas novas no Gretl

| Gretl | Origem | Observação |
|---|---|---|
| `growth_sb_pct`, `ebit_g_sb_pct`, `ni_g_sb_pct`, `cfo_g_sb_pct` | `<var>_ttm_yoy_single_basis` × 100 | Sem winsorização. Os extremos são grandes porque o denominador pode ser pequeno. |
| `growth_sb_known`, `ebit_g_sb_known`, `ni_g_sb_known`, `cfo_g_sb_known` | `*_known_at_signal` | Filtre por estas colunas antes de usar os crescimentos numa regressão de retorno. |
| `growth_sb_basis`, `ebit_g_sb_basis`, `ni_g_sb_basis`, `cfo_g_sb_basis` | `*__basis` | Valores possíveis: `reapresentada` ou `original_no_corte`. |
| `prior_restated` | `revenue_ttm_yoy_panel__prior_restated` | Informação ex post. |

A [base_principal.csv](base_principal.csv) traz também o crescimento no corte de cada variável (`<var>_ttm_yoy`) e as rotas (`*__route_class`).

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$py = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
& $py data/audits/didatico_v4_20261002/preparar_metadados.py
& $py -m marketdata prepare-estimation examples/prepare_didactic_panel_v4_on_v10d.json
```

- O primeiro passo lê as linhagens PIT e reapresentada da v10d, filtradas por variável. Desde a [limpeza de 03/10/2026](../../maintenance/limpeza_20261003/LEIA_ME.md) essas linhagens não estão mais no projeto: use o `metadados_v10d.parquet` guardado em `data/audits/didatico_v4_20261002/` e rode só o segundo passo, que continua reproduzindo a base (conferido pelas travas de regressão).
- Uma saída nova precisa ir para uma pasta nova. Rodar de novo na mesma pasta só confere os hashes.
