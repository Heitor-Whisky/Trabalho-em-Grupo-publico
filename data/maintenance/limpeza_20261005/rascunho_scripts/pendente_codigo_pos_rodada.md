# Mudanças de código para depois da rodada contábil v11 (marketdata congelado durante a rodada)

1. formation_panel.py (E14, regra recomendada):
   - b3_liquidity_prices(prices, volumes): volume = financial_volume da COTAHIST (0 sem negócio), close = 1, só para yahoo_liquidity;
   - assemble(..., liquidity_volumes=None); execute lê inputs.liquidity_volumes (opcional; chave desligada por padrão);
   - summary: liquidity_volume_source;
   - teste: candidato com volume 0 no Yahoo e negócio na B3 passa a ter presença; sem a chave, nada muda.
   - insumo pronto: data/audits/formacao_v11_20261004/liquidez_cotahist/volumes_liquidez_v11.parquet.
2. estimation_preparation.py (E12-07, regra geral): company_periods[].sector opcional (setor do FCA vigente no período, documentado);
   substitui o setor da companhia nas linhas do período (antes do macrossetor). PRIO Forte: Petróleo e Gás (igual). Fictor:
   "Sem Setor Principal" (FCA do período). Teste: setor por período e sem a chave nada muda.
3. Depois: formação v11 (painel v11 + candidatos_formacao_v11 + correções + liquidity_volumes), sensibilidade sem a chave,
   alertas v11, comparabilidade v11, config v11, base v11, trava v11 x v11a.
