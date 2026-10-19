# Painel contábil v14 (19/10/2026)

A rodada contábil da [avaliação dos gaps da v13](../avaliacao_gaps_v13_20261019/RELATORIO_GAPS_V13.md): PIT, reapresentado e ICPC 09 das 428 companhias da seleção v12. O painel entregue fica em [data/exports/v14_20261019](../../exports/v14_20261019), com 19.211 observações e 428 companhias, as mesmas chaves da v13. A v13 fica preservada.

Os insumos de documentos, controles, metadados e regras são os da v13. Mudam só duas chaves do motor (commits f7acd62 e 05175fc, com testes), ambas desligadas por padrão ([preparar_v14.py](preparar_v14.py), recibo [anexos_v14.json](anexos_v14.json)).

## Correção necessária: linha restrita do mesmo período

`restricted_context_action = ignore_when_operands_valid` na política B v14 ([policy_B_v14.json](policy_B_v14.json)).

- **O que bloqueava:** uma linha restrita (inválida ou nula) do mesmo período bloqueava a rota inteira (`restricted_overlapping_context`), mesmo com operandos válidos.
- **Regra nova:** a linha restrita deixa de bloquear quando os operandos selecionados são válidos e vêm do mesmo documento ou de um posterior.
- **Marca:** a célula leva o aviso `restricted_context_superseded`. No PIT, 1.163 células em 81 companhias.
- **Exemplo do diagnóstico:** CELGPAR, lucro de 03/2024 = 48,66 milhões.
- **Efeito colateral, conferido:** a rota liberada pode divergir de outra rota válida.
  - Nesses casos o motor devolve NA, em vez de escolher um valor. No PIT, 17 células passam de valor a NA, todas fora das variáveis dos modelos (TTM do ano anterior e `revenue_ttm_yoy`).
  - Algumas células mudam de valor. A rota nova usa sempre ITRs posteriores do mesmo período, nunca anteriores.
  - A maioria das diferenças é de arredondamento de mil reais. Duas são materiais e não entram nos modelos: BR_CVM_011398, EBIT e receita TTM de 06/2016; BR_CVM_011975, receita TTM de 06/2021 (37,1 → 26,6 milhões).

## Escolha metodológica: ativo do ano anterior no escopo individual

`prior_year_balance_after_scope_transition = individual_hypothesis` na etapa básica, por decisão do pesquisador em 19/10/2026.

- **Quando vale:** na passagem do individual ao consolidado, quando o saldo consolidado do ano anterior não existe ou veio como zero no comparativo (o zero-marcador), sem valor consolidado da mesma janela, mas há saldo individual.
- **O que faz:** o ativo médio usa o saldo individual do ano anterior. Nada é preenchido com zero.
- **Marca:** aviso `prior_year_balance_individual_scope`. No PIT, 163 ativos médios em 54 companhias.
- **Exemplos:** Sabesp, ativo médio de 12/2023 = 59,34 bilhões; BIOMA, ativo do ano anterior de 03/2017 = 36,64 milhões.
- **O que fica como está:** os zeros comparativos da receita acumulada. O crescimento é uma definição do mesmo documento, então essa ausência é justificada.

## Piloto ([piloto/](piloto))

Rodou com 16 companhias e o portão, nas versões A0 (código da v13, 5aef424), A (código novo com os insumos da v13) e B (v14):
- A é idêntico a A0 nas 78 tabelas;
- os valores esperados aparecem em B ([comparacao_piloto_v14.json](piloto/comparacao_piloto_v14.json));
- nenhuma célula fica sem causa.

## Rodada completa ([rodar_v14.sh](rodar_v14.sh), [log](rodar_v14.log))

- **Duração:** 2 h 09 min (10:36 a 12:46), sem interrupção, com `REGEN_WORKERS=2`. A cópia foi conferida por sha256 ([copia_para_o_projeto.json](copia_para_o_projeto.json)).
- **Comparador** ([comparar_v14_v13.py](comparar_v14_v13.py), causas em [causas_v14.py](causas_v14.py), [comparacao_v14_v13.json](comparacao_v14_v13.json)): nenhuma célula sem causa.
  - PIT: 1.617 células de variável em 112 companhias. 1.456 passam de NA a valor, 144 mudam de valor e 17 passam de valor a NA.
  - Reapresentado: 2.154 células em 119 companhias.
  - Causas: contexto_restrito, escopo_ano_anterior, derivada (outra célula da mesma observação) e trimestre aceito. Na BR_CVM_024058, o lucro dos controladores TTM de 2024 passa à rota dos trimestres aceitos, porque o trimestre 2023-T4 muda por contexto restrito.
  - Variáveis dos modelos no PIT, todas de NA a valor: ROA +165, ativo médio +163, FCO/ativo +126, lucro TTM +5, FCO TTM +3.
- **ICPC 09:** a rodada individual também usa a política B v14. Na BR_CVM_025585, o lucro TTM de 09/2022 passa de NA a 2,78 bilhões, com a mesma marca. Está documentado no gerador do release.
- **Lacunas internas do PIT:** de 28.366 para 28.302.
- **Painel:** sai pelo `release-panel` ([painel/release_panel_v14.json](painel/release_panel_v14.json)). As 120 companhias com mudança documentada levam suas causas.
  - Não há mudança inesperada.
  - O portão de qualidade passa. As falhas listadas (4 `revenue_ttm_yoy` que passam a lacuna) são de companhias com mudança documentada.

## Como rodar (da raiz)

```
python data/audits/v14_20261019/preparar_v14.py anexos
sh data/audits/v14_20261019/rodar_v14.sh > data/audits/v14_20261019/rodar_v14.log 2>&1
python -m marketdata audit-gaps data/audits/v14_20261019/configs/lacunas_pit_v14_final.json C:/motor_execucoes/v14_20261019/pit/lacunas_final
python data/audits/v14_20261019/copiar_para_o_projeto.py
python data/audits/v14_20261019/comparar_v14_v13.py pit restated --b data/audits/v14_20261019
python data/audits/v14_20261019/painel/gerar_config_release_v14.py
python -m marketdata release-panel data/audits/v14_20261019/painel/release_panel_v14.json
```
