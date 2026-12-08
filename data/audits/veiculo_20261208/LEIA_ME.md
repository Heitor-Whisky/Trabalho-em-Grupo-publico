# Ativo da companhia-veículo: conferência no painel v17 (08/12/2026)

Achado A1 do estresse de 08/12/2026 (`docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md`, seção 0p). A regra está em `marketdata/services/vehicle_stock.py` e em `data/live/veiculo.json`.

## O mecanismo

Numa reorganização, a companhia nova (o veículo) é uma casca até a incorporação. O ROA divide o lucro de doze meses pela média do ativo de hoje e do ativo de doze meses antes. Se o ativo de antes é o da casca, a média cai pela metade e o ROA dobra. O PL médio e o capital investido médio da mesma linha têm o mesmo defeito.

## As decisões do pesquisador (08/12/2026, três cartões)

1. Ativo de doze meses antes menor que 1/20 do atual, sem sucessão documentada utilizável: NA com causa.
2. Quando o ativo dispara a regra, todas as médias de estoque da linha (ativo, PL, PL de controladores e de não controladores, capital investido nas duas definições) ficam NA com a mesma causa, e também o que se lê delas: ROA, ROE, giro, FCO/ativo e ROIC.
3. Com sucessão documentada (as seis de `data/live/veiculo.json`, com o sha256 da evidência), entra o estoque da antecessora no trimestre de doze meses antes. Isso só vale se a janela de doze meses começa na data de eficácia da incorporação ou depois. Antes disso, o lucro de doze meses ainda soma trimestres da casca (AES Brasil 2021-03 tem receita de doze meses zero), e a linha fica NA. A antecessora tem de ser conhecida no corte da sucessora.

4. Quarto cartão (08/12/2026): nas linhas em que a regra dispara sem sucessão utilizável, os fluxos de doze meses (receita, lucro, EBIT, FCO, EBITDA, capex e o que se lê deles) ficam NA com a causa `twelve_month_flow_of_vehicle_company`, porque somam trimestres da casca (AES Brasil 2021-03: receita de doze meses zero). Um ano depois, o crescimento de doze meses que toma essa linha como base também fica NA, com a causa `growth_base_of_vehicle_company`. O crescimento entre linhas (`*_yoy_panel`) lê o TTM da linha-veículo, já NA, e herda a causa. A linha com antecessora documentada e doze meses depois da eficácia mantém os fluxos.

O PL sozinho não dispara a regra: há 27 linhas do painel v17 com PL saltando mais de 20 vezes sem salto do ativo, que são aumentos de capital de companhias com PL quase zero.

## O que a conferência mostra

`conferir.py` monta um painel longo a partir do painel largo da v17 (as companhias dos casos e as das sucessões) e aplica o contrato de integração da v17 com a chave nova. Resultado em [casos_painel_v17.csv](casos_painel_v17.csv):

- 39 linhas de 17 companhias disparam a regra; 38 ficam NA com a causa `prior_year_stock_of_vehicle_company`.
- Uma usa a antecessora: Smiles Fidelidade 2018-06 (eficácia em 01/07/2017). O ativo de doze meses antes passa de R$ 22,3 milhões, o da casca, para R$ 1,775 bilhão, o da Smiles S.A. em 30/06/2017. O ROA cai de 70,3% para 38,2%. O ROIC estrito dessa linha fica NA (`vehicle_predecessor_dependent_not_recomputed`), porque não é receita do contrato e não pode ser recalculado ali.
- Os fluxos de doze meses ficam NA nas mesmas 38 linhas; a Smiles Fidelidade 2018-06 mantém os seus.
- Um ano depois, 180 células de 26 linhas mudam: o TTM de um ano antes no corte (`*_ttm_prior_year_at_current_cutoff`) e o crescimento de doze meses (`*_ttm_yoy`) passam a NA com causa.
- Nenhuma outra célula das mesmas companhias muda.
- Ficam de fora o trimestre isolado e os crescimentos do mesmo documento (trimestre e acumulado do ano contra o do ano anterior), que não são de doze meses.

Limite: o painel largo não guarda os motivos nem a linhagem das células. Por isso a conferência mostra valores e causas, não o texto do cálculo. A conferência completa é a da rodada inteira nova, com a regra `data/live/regras_release/veiculo_20261208.json`.

```
python data/audits/veiculo_20261208/conferir.py . data/audits/veiculo_20261208/casos_painel_v17.csv
```
