# Rota única da DRE e lucro dos controladores

Parte das [pendências abertas](../PENDENCIAS_PROXIMA_VERSAO.md). Revisto em 24/12/2026: o relato das medições já encerradas saiu daqui e está no histórico deste arquivo (`git show bb01d0c2:docs/pesquisa/pendencias/dre_rota_unica.md`) e em [rota_dre_20261208](../../../versionado/audits/rota_dre_20261208).

## 0p. Estresse da base de 08/12/2026: o que a rodada inteira nova corrige

**Situação: feito.** As regras estão em `marketdata/services/dre_route.py` e `versionado/live/rota_dre.json`, e valem desde a rodada5 (11/12/2026). Nada aberto neste tema. Os dois achados à parte (014346 e o primeiro trimestre contraditado) estão em [dre_acumulado_e_trimestres.md](dre_acumulado_e_trimestres.md).

### Decisões do pesquisador que valem (08/12/2026, regras iguais para todas as companhias)

- **Uma rota para a DRE inteira.** Receita, EBIT, LAIR, IR e lucro líquido de doze meses de uma linha vêm da primeira rota que vale para todos; sem rota comum, ficam NA com causa. O caixa operacional segue à parte.
- **A ordem é a do motor:** doze meses publicados; soma dos quatro trimestres no corte; anual anterior + acumulado atual − acumulado anterior; soma dos trimestres aceitos.
- **Conta sem valor em nenhuma rota:** só ela fica NA, com causa, e não restringe as outras.
- **A receita posta no acumulado pela quebra de apresentação fica à parte, marcada**, e não restringe a rota das outras contas. Levar a linha inteira ao acumulado trocava, na 004448 em 2025-06, um lucro de −4,33 bilhões que bate com a DFP por −0,42 bilhão.
- **O valor provado por pessoa nos documentos** (exceções de quebra) fica como está e não restringe.
- **Lucro dos controladores sempre na rota do lucro total;** sem valor nessa rota, NA com causa.
- **Arredondamento entre dois divulgados do mesmo período:** até 0,5% do maior contam como o mesmo, e vale o do documento com mais algarismos; acima disso, conflito.

### Limite que fica

Em 25/12/2026 a regra passou a manter a conta quando os dois cálculos dão o mesmo número ([prova](../../../versionado/audits/rota_dre_acordo_20261225/LEIA_ME.md)); os números abaixo são da rodada5.

Quatro linhas do painel ficam sem rota comum (011207 em 2011-09, 014451 em 2020-03 e 2020-09, 017450 em 2014-03), uma delas na base. O lucro dos controladores fica NA em cerca de 520 células do painel e 332 da base, porque só tem candidato fora da rota do lucro total.
