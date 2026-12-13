# Mesma rota para os quatro TTM do lucro (08/12/2026)

Achado A3 do estresse de 08/12/2026, decisão do pesquisador no mesmo dia (cartão): lucro líquido, LAIR, IR e descontinuadas TTM de uma linha vêm da primeira rota que vale para os quatro e fecha a identidade. A ordem é R (doze meses publicados), A (anual anterior + acumulado atual − acumulado anterior), Q (soma no corte atual) e S (soma dos trimestres aceitos). Sem rota comum, os quatro ficam NA com causa `profit_identity_routes_disagree`.

- [quebras_com_rotas.csv](quebras_com_rotas.csv): as 35 linhas da rodada4 (`vivo_rodada4/pit/reintegrado`) em que a identidade passa de R$ 1 mil, com a rota de cada termo.
- [efeito_regra_rodada4.csv](efeito_regra_rodada4.csv): `profit_identity.apply` sobre as células da trilha dessas companhias (sem o lucro dos controladores, que não estava no extrato). São 20 linhas com rota comum e nenhuma NA.

A regra está em `data/live/identidade_lucro.json` e no código em `marketdata/services/profit_identity.py`.

- [efeito_duas_regras_11cias.csv](efeito_duas_regras_11cias.csv): a regra das rotas em conflito (preferir o acumulado, decisão de 08/12/2026) seguida da regra da mesma rota, sobre todas as linhas das 11 companhias do extrato. Toda linha que muda aparece; as 20 do A3 fecham.

A regra das rotas em conflito está em `data/live/conflito_rotas.json` e em `accepted_quarters.py` (chave `route_conflict_accumulated`).
