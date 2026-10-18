# Base v12.4 (18/10/2026)

A base v12.4 é a [base v12.3](../mestrado_didatico_v12_3_20261018/LEIA_ME_BASE_DIDATICA_V12_3.md) com as correções de retornos e de variáveis de mercado da revisão de 18/10/2026. A revisão partiu do relatório de ausências e do catálogo de pendências da v12.3 (`data/audits/ausencias_v12_3_20261018`).
- Usa a configuração [prepare_didactic_panel_v12_4.json](../../../examples/prepare_didactic_panel_v12_4.json), que herda da v12.3.
- O painel contábil continua o v12; a formação passa a ser a [v12.4](../../audits/formacao_v12_4_20261018/LEIA_ME.md).
- As correções contábeis da mesma revisão (FCO, lucro, ROA e crescimento) exigem uma rodada contábil e vão para a v13.
- A v12.3 fica preservada.

**9.361 observações de 320 companhias.** São as 9.317 da v12.3, todas mantidas, mais 44 recuperadas.

As regras de seleção não mudam:
- lucro obrigatório;
- financeiras excluídas;
- companhias em recuperação judicial incluídas;
- histórico mínimo, liquidez e disponibilidade temporal vigentes.

| Amostra | v12.3 | v12.4 | Linhas novas |
|---|---:|---:|---:|
| Modelo básico | 9.317 | 9.361 | 44 |
| Modelo ampliado (amostra comum) | 9.132 | 9.176 | 44 |
| Conjunto mercado | 8.005 | 8.090 | 85 (2 novas + 83 que entram pelos sinais e pelas units) |
| Companhias | 320 | 320 | 0 |

## Correções necessárias

### 1. Retornos com ponta comprovada pela B3 (44 linhas recuperadas)

**O erro:** a v12.3 descartava a formação quando o Yahoo mostrava volume zero numa ponta do retorno. Mas o Yahoo arredonda o volume ajustado pelos grupamentos posteriores, e a COTAHIST registra negócios nesses pregões.

**A regra:** a ponta vale com negócio do mesmo papel, no mesmo pregão, nos volumes da B3. O retorno continua o da série ajustada do Yahoo. Ver a regra completa na [formação v12.4](../../audits/formacao_v12_4_20261018/LEIA_ME.md), item 1.

Cada linha recuperada tinha na v12.3 um único motivo de exclusão, `endpoint_not_observed`, e cumpre todos os outros critérios: histórico mínimo, liquidez e lucro. A [trava](../../audits/didatico_v12_4_20261018/trava_v12_4.json) confere isso linha a linha ([recuperacoes_v12_4.csv](../../audits/didatico_v12_4_20261018/recuperacoes_v12_4.csv)).

| Companhia | Linhas | Formações | Ponta comprovada pela B3 | No conjunto mercado | Preço bruto < R$ 1 |
|---|---:|---|---|---:|---:|
| PDG Realty | 38 | 06/2013 a 09/2022 | entrada em 38, saída em 37 | 0 (PL negativo ou capitalização) | 8 |
| Viver | 3 | 09/2015 a 06/2016 | entrada em 2, saída em 1 | 0 | 2 |
| FICA | 2 | 03 e 06/2014 | entrada em 1, saída em 1 | 2 | 0 |
| Inepar (em recuperação judicial) | 1 | 09/2014 | entrada | 0 | 1 |

**Por que 44, e não as 36 da auditoria:** a auditoria contou 32 linhas da PDG, 3 da Viver e 1 da Inepar.
- Ela supôs que 6 formações da PDG não tinham histórico mínimo. Na base, elas o têm (`prior_eligible_formations` igual ao da v12.3, acima do mínimo).
- Ela não incluiu as 2 linhas da FICA, que têm o mesmo motivo.

### 2. Sinais de mercado só com janelas encerradas na formação

Cada formação usa só janelas de evento já encerradas na data. Ver a [formação v12.4](../../audits/formacao_v12_4_20261018/LEIA_ME.md), item 2.

### 3. Valor de mercado pelas units

Taesa, Alupar, Santos Brasil e Somos passam a ter valor de mercado nos meses em que só a unit negocia. Ver a formação, item 3.

## Escolhas metodológicas

### 4. Sucessões documentadas no beta e no momento

O retorno do papel antecessor entra na janela da sucessora. A coluna `beta_months_predecessor` mostra os meses emprestados.

Somados os itens 2 e 4, 57 momentos e 50 betas da formação deixam de ser nulos, e nenhum valor passa a ser nulo.

### 5. Safra NEFIN de 18/10/2026

Mudam os betas e os retornos ajustados por fatores em quase todas as linhas.

## O que fica igual (trava contra a v12.3)

Nas 9.317 linhas comuns, todas as colunas são idênticas, exceto:
- os sinais de mercado;
- `market_value`, `ln_me` e B/M nos meses das units;
- os limites de winsorização do B/M e dos retornos nas datas com linhas novas;
- `complete_mercado`;
- as contagens das quatro companhias com linhas novas.

Os retornos e os fundamentos do básico e do ampliado das linhas comuns são idênticos.

**Colunas novas:**
- `preco_bruto_abaixo_1`: fechamento bruto da COTAHIST abaixo de R$ 1 na entrada; 330 linhas;
- `entry_traded_b3_3m` e `exit_traded_b3_3m`;
- `beta_months_predecessor`.

**Cenário novo:** `sem_preco_bruto_abaixo_1`. A marca `preco_abaixo_1` da v12.3 lia o fechamento ajustado do Yahoo, que é baixo também por grupamentos posteriores.

## Estimação ([estimacao_v12_4_20261018](../../audits/estimacao_v12_4_20261018/estimar_v12_4.py))

As conclusões da v12.3 se mantêm.

**Básico e ampliado:**
- o ROA continua positivo em Fama-MacBeth: t 2,55 no básico (2,54 na v12.3) e 2,58 no ampliado (2,57);
- com efeitos fixos de companhia e data, o tamanho continua negativo: t −4,08 no básico.

**Conjunto mercado:**
- momento: t 2,25 (Fama-MacBeth) e 2,39 (efeitos fixos);
- `ln_me`: t −2,02 e −4,98;
- B/M: t −1,95 (Fama-MacBeth) e 1,79 (efeitos fixos).

A maior mudança de t em qualquer coeficiente é 0,48 (ampliado com efeitos fixos).

Fora da amostra, nenhum modelo bate a média histórica. O R² fora da amostra fica entre −0,003 e −0,17, como na v12.3.

## Pendências que permanecem

**Vão para a v13 (rodada contábil):**
- FCO de Allpark e Auren (DFC por métodos diferentes no DFP e nos ITRs);
- crescimento da Camil;
- lucro e ROA de Santos Brasil, Engie, BrasilAgro, Jalles e PetroRecôncavo;
- ativos comparativos de Fleury e Vittia.

**Ficam sem cobertura, por falta de dado:**
- as 208 linhas com saída em 30/09/2026 não têm fatores NEFIN, porque a safra termina em 08/09/2026. O retorno bruto existe, e os retornos ajustados ficam nulos;
- as formações sem negócio comprovado em nenhuma fonte continuam fora.

## Como rodar (da raiz)

```
python data/research/ff3_capitalizacao_v12_4_20261018/corrigir.py
python data/audits/formacao_v12_4_20261018/preparar_formacao_v12_4.py
cd data/audits/formacao_v12_4_20261018 && python -m marketdata formation formacao_v12_4.json && cd -
python data/audits/formacao_v12_4_20261018/comparar_formacao_v12_4.py
python data/audits/didatico_v12_4_20261018/montar_marcas_v12_4.py
python data/audits/didatico_v12_4_20261018/gerar_config_v12_4.py
python -m marketdata prepare-estimation examples/prepare_didactic_panel_v12_4.json
python data/audits/didatico_v12_4_20261018/trava_v12_4.py
python data/audits/didatico_v12_4_20261018/gerar_abrir_no_gretl_v12_4.py
python data/audits/estimacao_v12_4_20261018/estimar_v12_4.py data/exports/mestrado_didatico_v12_4_20261018 data/audits/estimacao_v12_4_20261018/v12_4
```

Use `MKL_THREADING_LAYER=sequential` no ambiente (P314).
