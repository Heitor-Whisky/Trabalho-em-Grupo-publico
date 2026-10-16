"""E08 - passo 1: levanta as janelas da formação v9 perdidas por saída de bolsa e faz a triagem mecânica.

Universo: linhas de observacoes_auditadas (base v9) com return_status_3m == 'adjusted_close_missing_at_endpoint'
(é exatamente a contagem losses_delisting de cobertura_empresas, 62 linhas) + as janelas da GOL de 2025-2026
(GOLL54, sucessora da GOLL4, negociada até 27/03/2026).

Para cada janela, lê a COTAHIST do mercado à vista (todos os papéis) só nos anos da janela, filtrada pela raiz do
código (4 letras) e pelos códigos do mesmo company_id no catálogo de candidatos, e registra:
  - último pregão do papel escolhido (qualquer BDI) e se ele é anterior à saída da janela;
  - papéis da mesma raiz/companhia negociados nos 15 pregões seguintes ao último pregão (sucessão de código);
  - fechamento bruto na entrada (close_per_unit) para uso posterior.
Somente leitura; grava apenas em sua pasta. Rodar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/levantar_janelas.py
"""
from pathlib import Path
import polars as pl

ROOT = Path('.')
OUT = ROOT / 'data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa'
OBS = ROOT / 'data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet'
CAND = ROOT / 'data/audits/formacao_v9_20261003/candidatos/candidatos.csv'
COT = ROOT / 'data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{}.parquet'

cols = ['company_id', 'name', 'cvm_code', 'formation_date', 'next_formation_date', 'ticker', 'isin', 'share_class',
        'provider_symbol', 'price_source', 'entry_3m', 'exit_3m', 'entry_close_3m', 'yahoo_last_bar',
        'return_status_3m', 'primary_exclusion', 'exclusion_reasons', 'formation_eligible', 'selection_reason']
lf = pl.scan_parquet(OBS)
base = (lf.filter((pl.col('return_status_3m') == 'adjusted_close_missing_at_endpoint')
                  | ((pl.col('company_id') == 'BR_CVM_019569') & (pl.col('formation_date') >= pl.datetime(2025, 6, 30))))
        .select(cols).collect())
base = base.with_columns(pl.col('exclusion_reasons').cast(pl.List(pl.Utf8)).list.join(';')
                         if base.schema['exclusion_reasons'] != pl.Utf8 else pl.col('exclusion_reasons'))

RETURN_STEPS = {'instrument_or_return_unavailable', 'invalid_prices_or_dates', 'endpoint_not_observed',
                'invalid_liquidity_timing', 'liquidity_unavailable_or_below_threshold'}

cand = pl.read_csv(CAND, infer_schema_length=0)
cal = None


def cot_years(y0, y1, roots, tickers):
    frames = []
    for y in range(y0, y1 + 1):
        p = Path(str(COT).format(y))
        if not p.exists():
            continue
        f = (pl.scan_parquet(p)
             .filter(pl.col('ticker').str.slice(0, 4).is_in(list(roots)) | pl.col('ticker').is_in(list(tickers)))
             .select('date', 'bdi_code', 'ticker', 'isin', 'share_spec', 'close_raw', 'close_per_unit', 'quote_factor',
                     'quantity', 'trades_count', 'volume').collect())
        frames.append(f)
    d = pl.concat(frames) if frames else pl.DataFrame()
    return d.with_columns(pl.col('date').str.to_date()) if len(d) and d.schema['date'] == pl.Utf8 else d


# calendário de pregões a partir do próprio COTAHIST (datas com qualquer negócio)
def trading_calendar(y0, y1):
    frames = []
    for y in range(y0, y1 + 1):
        p = Path(str(COT).format(y))
        if p.exists():
            frames.append(pl.scan_parquet(p).select(pl.col('date').unique()).collect())
    c = pl.concat(frames).unique().sort('date')
    return c.with_columns(pl.col('date').str.to_date()) if c.schema['date'] == pl.Utf8 else c


CAL = trading_calendar(2010, 2026)['date'].to_list()

rows = []
for r in base.iter_rows(named=True):
    company = r['company_id']
    f = r['formation_date'].date()
    nf = r['next_formation_date'].date() if r['next_formation_date'] else None
    tk = r['ticker']
    if tk is None and company == 'BR_CVM_019569':
        tk, isin, share = 'GOLL54', 'BRGOLLA01PR5', 'PN'
    else:
        isin, share = r['isin'], r['share_class']
    entry = r['entry_3m'].date() if r['entry_3m'] else next(d for d in CAL if d > f)
    exitd = r['exit_3m'].date() if r['exit_3m'] else (next((d for d in CAL if d >= nf), None) if nf else None)
    comp_tk = set(cand.filter(pl.col('company_id') == company)['ticker'].to_list())
    roots = {tk[:4]} | {t[:4] for t in comp_tk}
    d = cot_years(entry.year, min(exitd.year + 1, 2026) if exitd else 2026, roots, comp_tk | {tk})
    own = d.filter(pl.col('ticker') == tk).sort('date')
    traded = own.filter(pl.col('quantity') > 0)
    last_trade = traded['date'].max() if len(traded) else None
    entry_row = own.filter(pl.col('date') == entry)
    entry_close = entry_row['close_per_unit'][0] if len(entry_row) else None
    last_bdi = traded.filter(pl.col('date') == last_trade)['bdi_code'][0] if last_trade else None
    last_close = traded.filter(pl.col('date') == last_trade)['close_per_unit'][0] if last_trade else None
    # sucessores: outros códigos da mesma raiz/companhia negociados nos 15 pregões após o último pregão
    succ = []
    if last_trade:
        idx = CAL.index(last_trade) if last_trade in CAL else None
        lim = CAL[min(idx + 15, len(CAL) - 1)] if idx is not None else last_trade
        others = d.filter((pl.col('ticker') != tk) & (pl.col('date') > last_trade) & (pl.col('date') <= lim)
                          & (pl.col('quantity') > 0) & pl.col('bdi_code').is_in(['02', '96', '12', '05', '06', '07', '08', '58']))
        # só conta como sucessor se o código não negociava antes (código novo) ou se é de mesma raiz e
        # absorve a negociação; registra ambos
        for t, g in others.group_by('ticker'):
            t = t[0]
            before = d.filter((pl.col('ticker') == t) & (pl.col('date') <= last_trade) & (pl.col('quantity') > 0))
            succ.append(dict(ticker=t, isin=g['isin'][0], first_after=str(g['date'].min()),
                             new_code=len(before) == 0, sessions=len(g)))
    new_succ = [s for s in succ if s['new_code']]
    reasons = set((r['exclusion_reasons'] or '').split(';')) - {''}
    rows.append(dict(
        company_id=company, empresa=r['name'], cvm_code=r['cvm_code'], formation_date=str(f),
        ticker=tk, isin=isin, share_class=share, price_source=r['price_source'],
        entry_date=str(entry), exit_date=str(exitd) if exitd else None,
        entry_close_per_unit_cotahist=entry_close, entry_close_3m_v9=r['entry_close_3m'],
        last_trade_cotahist=str(last_trade) if last_trade else None, last_trade_bdi=last_bdi,
        last_close_per_unit=last_close,
        yahoo_last_bar=str(r['yahoo_last_bar'].date()) if r['yahoo_last_bar'] else None,
        last_trade_before_exit=(last_trade is not None and exitd is not None and last_trade < exitd),
        new_codes_after=';'.join(f"{s['ticker']}({s['isin']},{s['first_after']})" for s in new_succ),
        other_codes_after=';'.join(f"{s['ticker']}" for s in succ if not s['new_code']),
        succession_same_root=any(s['ticker'][:4] == tk[:4] for s in new_succ),
        return_status_3m=r['return_status_3m'], primary_exclusion=r['primary_exclusion'],
        formation_eligible=r['formation_eligible'], exclusion_reasons=';'.join(sorted(reasons)),
        only_return_reasons=bool(reasons) and reasons <= RETURN_STEPS,
        in_losses_delisting=r['return_status_3m'] == 'adjusted_close_missing_at_endpoint'))

out = pl.DataFrame(rows, infer_schema_length=None).sort('company_id', 'formation_date')
out.write_csv(OUT / 'janelas_saida.csv')
print(out.select('company_id', 'formation_date', 'ticker', 'entry_date', 'exit_date', 'last_trade_cotahist',
                 'last_trade_bdi', 'last_trade_before_exit', 'new_codes_after', 'other_codes_after',
                 'formation_eligible', 'only_return_reasons'))
print('linhas', len(out), 'em losses_delisting', out['in_losses_delisting'].sum(),
      'só motivos de retorno', out.filter(pl.col('in_losses_delisting'))['only_return_reasons'].sum())
