# Curadoria de comparabilidade (AI2), Fase 2 da v17

Nenhum dado foi alterado. `alertas_novos.csv` tem **30 linhas**, no formato exato de `alertas_comparabilidade_v16.csv`: 28 na base, 28 no ampliado e 22 no mercado. A Fase 5 deve acrescentá-las às 483 da v16.

| Evento | Formações | Crescimento | Nível |
|---|---:|---:|---:|
| `V17-RADL-2015` Raia, 4Bio | 2016-03-31 a 2017-03-31 (5) | 5 | 4 |
| `V17-FCO-MGLU-2024` | 2025-03-31 a 2025-12-31 (4) | 0 | 4 |
| `V17-FCO-BHIA-2024` | 2025-03-31 a 2025-12-31 (4) | 0 | 4 |
| `V17-FCO-ALLD-2022` | 2022-06-30 a 2023-03-31 (4) | 0 | 4 |
| `V17-FCO-VAMO-2024` | 2025-03-31 a 2025-12-31 (4) | 0 | 4 |
| `V17-FCO-VAMO-2025` | 2026-03-31 e 2026-06-30 (2) | 0 | 2 |
| `V17-FCO-JHSF-2017` | 2018-06-30 a 2018-12-31 (3) | 0 | 3 |
| `V17-FCO-WHRL-2018` | 2019-03-31 a 2019-12-31 (4, 2 na base) | 0 | 4 |

## Raia e 4Bio

- **Crescimento: 5 formações**, as que a auditoria apontou. `event_breaks` daria 7, porque sua janela de 24 meses vale para TTM. `revenue_growth_pct` é YTD contra o comparativo do mesmo documento, e a partir de 1T17 o comparativo já está todo depois do evento. O desenho coincide com EVT037 e E13b-MATD-2021, que também param no quinto documento.
- **Nível: 4 formações, sim.** O dicionário define a marca como mistura de base por quatro documentos a partir do evento, sem limiar de tamanho. **O efeito é pequeno:** no 1T16 o consolidado tem receita 2,8% maior que o individual e ativo 1,8% maior. Registro isso para a leitura do cenário; não uso como motivo para deixar sem marca.
- **Evidência:** pacote 55338, nota 2 (aquisição de 55% em 01/10/2015, consolidação a partir do 4T15), `data/audits/auditoria_independente_v16_2_20261030/fontes_raia/`, PDF sha256 `44a2fed3e0ccb3354de79c8edad501ae222327e20b38d4aa68497266899a4b47`.

## Raia 2012 e Mater Dei

**Não precisam de linha nova.** As cinco formações de cada caso já têm alerta na v16 e têm linha no painel:
- Raia, 2012-03-31 a 2013-03-31: EVT037.
- Mater Dei, 2022-03-31 a 2023-03-31: E13b-MATD-2021.

Se as linhas voltarem pela curadoria de escopo, o alerta já vale. Por isso não há `alertas_condicionais.csv`.

## Quebras de apresentação do FCO

Critério: `reclassificacao_real` com linha identificada na fonte e efeito repetido ou de pelo menos 10 pp do ativo. Os alertas têm só `quebra_comparabilidade_nivel`, porque a receita não muda. `data_evento_economico` é o primeiro documento na base nova; `data_conhecimento_evento` é a disponibilidade dele na base, quando a linha está lá.

A marca fala do FCO, mas `quebra_comparabilidade` vale para a linha inteira: o cenário que exclui alertas tira também ROA e os demais indicadores dessas linhas.

- **JHSF:** a formação 2018-03-31 usa a demonstração de 2017-09, então o alerta tem 3 linhas, não 4.
- **Vamos:** a conta sai do FCO na DFP 2025, daí o segundo evento.
- **Fora da lista:** Pettenati (correção pontual em um ITR, não mudança de apresentação) e casos antigos em que o TTM confere na mesma base, como Yduqs 2014.

## Conferência de `join_window_alerts`

Rodei a própria função sobre o painel da formação v16.2 com o arquivo combinado (v16 + novos):
- **Chave repetida:** nenhuma entre os novos, e nenhuma contra a v16. Combinado: 513 linhas, 513 chaves.
- **Alerta sem linha no painel:** nenhum, nem nos novos, nem nos 483 da v16.

## Arquivos

- `alertas_novos.csv`.
- `scripts/gerar_alertas.py`: gera o arquivo e faz as conferências.
