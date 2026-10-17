# Cenários de sensibilidade pendentes (E14, direito no preço mínimo, Azul)

Pendência de [PENDENCIAS_PROXIMA_VERSAO](../../../../../docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md): "regra completa COTAHIST × Yahoo do E14 (8.886 linhas contra 8.827), direito no piso com banda até 1 pp (12 casos) e Azul 30/09/2025 a −92,62%". O item está no [plano v12](../../../v12_20261016/PLANO_FASES_2_A_6.md), fase 3, item 3.

Esta pasta só monta as listas de chaves e indica o mecanismo de configuração que cada cenário usa. Nenhuma configuração foi alterada. As contagens são sobre a formação v11.2 e a base v11.4 (9.211 linhas).

## Resumo

| Cenário | Chaves | Na base v11.4 | Mecanismo |
|---|---|---|---|
| E14, regra completa | +44 linhas, −0 (marca em 79 janelas) | 0 das 44 | `inputs.row_flags` (`ponta_sem_negocio_cotahist`) + `sensitivity_scenarios` |
| Direito no preço mínimo, banda até 1 pp | 12 | 12 | `inputs.row_flags` (`direito_no_preco_minimo_ate_1pp`) + `scenario_flags` |
| Azul 30/09/2025 | 1 | 0 (suspensa) | não existe; exige extensão de `extra_row_scenarios` |

## 1. E14, regra completa

**De onde vêm 8.886 e 8.827.** As duas contagens foram medidas contra a formação **v9** (8.679 linhas), com BDI v2.
- **8.827:** só a parte (a), em que a presença da liquidez é medida pela COTAHIST. A v11 adotou essa parte (`inputs.liquidity_volumes`).
- **8.886:** as partes (a) e (b). Na (b), o negócio nas pontas da janela também é medido pela COTAHIST, e não pelo volume do Yahoo.

A diferença, +59, vem de (b). Ela atua sobre as linhas que (a) acrescenta e soma 9 linhas que (b) traz sozinha. O E14 não gravou a lista por linha dessa variante, e uma lista relativa à v9 também não serviria à v12.

**Na formação atual.** A parte (a) já está na formação. Falta só a (b), que não muda a escolha do papel, porque a ponta é avaliada depois da seleção. Por isso a regra completa cabe como cenário sobre a base, sem uma formação alternativa.

Regra aplicada a cada ponta:
- **Janela do Yahoo sem correção:** a ponta é negociada quando a quantidade na COTAHIST é maior que 0 no pregão. A fonte é a mesma tabela de volumes da liquidez (mercado 010, BDI v2, linhagem).
- **Janela da série B3 ou corrigida:** a ponta fica como está, porque o volume dela já é da B3.

**Resultado na v11.2.** São 111 janelas do Yahoo sem volume numa ponta. Em 55 delas a COTAHIST tem negócio nas duas pontas. Das 97 linhas que hoje ficam fora só pela ponta, **44 entram** e **nenhuma sai**, e a base vai a 9.255 linhas.
- As 44 são de 4 companhias: PDGR3 (38, de 2013 a 2022), VIVR3 (3), FIEI3 (2) e INEP3 (1).
- O E14 já notava que, no PDG, falta só o volume do Yahoo e o preço confere.

**Conferência.** O cenário `sem_exigencia_negociacao_nos_extremos` da v11.4 tem 9.308 linhas, ou seja, 9.211 + 97. As 97 são as linhas fora só pela ponta. Toda linha que falha só na ponta entra, portanto, quando a exigência cai, e as 44 estão contidas nas 97.

Os passos de deduplicação (`repeated_investment_window` e `another_signal_in_quarter`) não removem nenhuma linha na v11.4, então o cenário não tem efeito em cascata.

**Mecanismo.**
1. A coluna `ponta_sem_negocio_cotahist` (de `marcas_cenarios.csv`) entra em `inputs.row_flags`. São 79 janelas com retorno e alguma ponta sem negócio pela regra completa.
2. Entra também este cenário em `sensitivity_scenarios`:

```json
["regra_completa_cotahist", {"require_endpoints_observed": false,
  "exclusion_flags": [{"column": "ponta_sem_negocio_cotahist", "code": "ponta_sem_negocio_cotahist", "return_dependent": true,
                       "explanation": "Ponta da janela sem negócio na COTAHIST (regra completa do E14)"}]}]
```

A v11.4 não tem `exclusion_flags` no topo da configuração, então o patch não apaga nenhuma exclusão.

Há uma alternativa equivalente: `endpoint_observed_columns` com colunas completas de entrada e saída. Ela exige um arquivo denso.

**Ressalva.** O retorno das linhas que entram usa o fechamento do Yahoo num pregão em que o volume do Yahoo é 0. Segundo o E14, esse preço fica parado em parte desses pregões. Para um cenário de sensibilidade, isso basta.

## 2. Direito no preço mínimo com banda até 1 pp (`direito_no_piso.csv`)

**Deduplicação: 22 contra 12.** As duas contagens não se repetem: são populações diferentes, sem nenhuma chave em comum.
- **As 22** são as linhas do [resultado.json do E10](../../../revisao_v11_20261004/evidencias/E10_subscricoes_direitos/resultado.json) marcadas "mantido com alerta: direito no piso".
  - Todas têm banda maior que 1 pp, que é o piso censurado.
  - A verificação do E10 as refutou (ressalva a), e a v11 as suspendeu.
  - Hoje as 22 estão `suspended_by_review` e nenhuma está na base. Ver `direito_no_piso_22_resultado_e10.csv`.
- **Os 12** são a ressalva (b) da verificação, em que o direito fecha no preço mínimo (R$ 0,01) com banda de até 1 pp, o que a regra aceita como preço observado:
  - 9 janelas `corrigir` do E10: OIBR3 2018-09, PDTC3 2015-03, GOL 2014-03, 2022-03 e 2023-06, TESA3 2014-09, PRML3 2013-09, BPHA3 2014-03 e DMMO3 2021-09;
  - 3 do [E17c](../../../revisao_v11_1_20261004/evidencias/E17c_subscricoes_auditoria/LEIA_ME.md): E17c-09, -10 e -11, com `direito_no_preco_minimo`.

**Os 12 na base.** Os 12 estão na base v11.4. Em 10, o tique entra no retorno usado (correção `documental`). Em 2, IFCM3 2025-12 e ONCO3 2024-03, a reconstrução só confirmou o valor do Yahoo.

A coluna `direito_no_piso` vale false nos 12, como nas tabelas de origem, porque ela só marca a cotação censurada.

**Fica para decidir.** O E10 tem cerca de 30 janelas `manter`, reconstruídas com o direito a R$ 0,01 e banda de até 1 pp, que nenhum tema pôs em cenário. Nelas o valor usado é o do Yahoo. A lista ficou nos 12 documentados. Incluir essas janelas mudaria o escopo da pendência.

**Mecanismo.** A coluna `direito_no_preco_minimo_ate_1pp` (de `marcas_cenarios.csv`) entra em `inputs.row_flags`. O cenário é declarado em `scenario_flags`, como o `sem_subscricoes_incertas`:

```json
["sem_direito_no_preco_minimo", "direito_no_preco_minimo_ate_1pp", "Sem as janelas de subscrição em que o direito fecha no preço mínimo com banda de um tique até 1 pp (ressalva b do E10 e E17c)"]
```

Por que `row_flags`, e não `window_alerts`:
- uma marca booleana nos alertas de janela também entraria em `janela_com_alerta`;
- o `return_crosscheck.build` descarta as colunas que os alertas anteriores não têm.

## 3. Azul 30/09/2025 (`azul_20250930.csv`)

A chave é `BR_CVM_024112|2025-09-30`: AZUL3.B3, de 01/10/2025 a 02/01/2026, com fechamento de 1,22 na entrada e 0,09 na saída. O retorno só de preço é **−92,6230%**.

A janela está `suspended_by_review` pelo E09:
- a oferta tinha prioridade não negociável;
- a junção AZUL4→AZUL54 tem ln −0,868, acima do limiar de 0,3.

Os motivos na v11.4 são todos de retorno, então a linha **não está na base**. A B3 tem negócio nas duas pontas (BDI 58).

A sensibilidade registrada no E09, por decisão do usuário, é **incluir** a linha com −92,62%. Um cenário que a retirasse não mudaria nada.

**Mecanismo.** Nenhum mecanismo atual serve:
- `extra_row_scenarios` só conhece `delisting` e `e10_bounds`;
- `e10_rows` exige uma suspensão com evidência "E10" e uma linha em `reconstrucoes.csv`, e a da Azul é "E09".

Para a fase 5 há duas saídas:
- estender `extra_row_scenarios` com linhas de retorno fixo (`company_id`, `formation_date`, `return_pct`, nota);
- reverter o E09 com uma correção documental e retirar a linha em `scenario_flags` (`sem_azul_20250930`, como o `sem_gol_20250630`). Isso muda a base principal, contra a decisão registrada.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `montar_cenarios.py` | Gera tudo; argumentos opcionais: formação, volumes e entrega |
| `e14_regra_completa_linhas.csv` | Linhas que entram ou saem pela regra completa, com volumes das pontas e retorno |
| `marcas_cenarios.csv` | Marcas esparsas por linha (`ponta_sem_negocio_cotahist`, `direito_no_preco_minimo_ate_1pp`); linha ausente = false |
| `direito_no_piso.csv` | Os 12 casos |
| `direito_no_piso_22_resultado_e10.csv` | As 22 do resultado.json do E10, para a deduplicação |
| `azul_20250930.csv` | A chave da Azul e o motivo |
| `resultado.json` | Números, mecanismos e sha256 dos insumos |

**Como rodar.** Da raiz, no P314: `PYTHONUTF8=1 python data/audits/formacao_v12_20261017/pendencias/cenarios_sensibilidade/montar_cenarios.py`.

**Para a v12.** Rode de novo depois da formação e da entrega v12, passando os três caminhos. As marcas do E14 dependem da formação.

**Para a fase 5.** `inputs.row_flags` aceita um arquivo só. As duas colunas novas têm de ser juntadas às marcas de hipóteses da v12, e toda chave precisa existir no painel de formação. O script não usa a rede, lê só as colunas necessárias e grava só nesta pasta.
