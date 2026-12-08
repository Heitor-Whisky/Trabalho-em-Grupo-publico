"""Constants and small helpers shared by the preparation steps."""
import numpy as np
import pandas as pd


KEY = ['company_id', 'reference_date']


GAP_MODES = {'flag', 'exclude'}


# Steps that depend on the realized return; every other step uses information known at formation.
RETURN_STEPS = {'instrument_or_return_unavailable','benchmark_unavailable','invalid_prices_or_dates','endpoint_not_observed','b3_endpoint_not_observed','return_suspended'}


KNOWLEDGE_RULES = {'cutoff_and_signal','available_by_signal'}


RETURN_SOURCES = {'b3_cotahist_total_return':'B3 COTAHIST close with B3 cash and share events (total return)',
                  'documental_reconstruction':'Documented reconstruction: B3 COTAHIST closes and observed value of distributed assets or rights (total return)',
                  'opa_cash_exit':'Cash tender offer (OPA) price paid at delisting, held to the window exit; B3 COTAHIST entry',
                  'documental_code_succession':'Documented code succession inside the window: B3 COTAHIST entry on the old code, exit on the new code times the documented ratio, cash events added',
                  'documental_share_exchange':'Delisting by share exchange: B3 COTAHIST entry, exit = documented exchange ratio times the acquirer total return to the window exit',
                  'last_trade_marked':'Delisting without a documented value: last B3 trade held to the window exit (marked; delisting scenario gives the assumed returns)'}


LIQUIDITY_STEPS = {'invalid_liquidity_timing','liquidity_unavailable_or_below_threshold','no_listed_candidate',
                   'no_provider_price_series','liquidity_history_incomplete','liquidity_below_threshold'}


MATURITY_STEP = 'insufficient_prior_history'


BRIDGE_MONTHS = (3,6,9)  # v17: reference months of a fiscal year ending in December with a TTM that crosses the year-end


MATURITY_BASES = {'usable_rows','formation_eligible'}


GROWTH_DEFAULTS = dict(current='revenue_ytd_same_doc',prior='revenue_ytd_same_doc_prior_year',growth='revenue_ytd_yoy_same_doc',assets='assets',
                       feature='revenue_growth_pct',small_base_annual_pct=1.0,extreme_high_pct=300.0,extreme_low_pct=-80.0,review_starts=False)


GROWTH_COLUMNS = ['revenue_growth_document','revenue_growth_months','revenue_growth_comparative_months','revenue_growth_expected_months',
                  'revenue_growth_period_irregular','revenue_growth_prior_base_assets_pct','revenue_growth_small_base','revenue_current_zero',
                  'revenue_growth_correction','same_statement_as_previous_date']


TIMING_COLUMNS = ['return_known_date','previous_window_exit_date','previous_window_known_at_formation','formation_is_trading_day']


COMPARABILITY_COLUMNS=['quebra_comparabilidade_crescimento','quebra_comparabilidade_nivel']


def _date(values):
    return pd.to_datetime(values,errors='coerce')


def _finite(values):
    return np.isfinite(pd.to_numeric(values,errors='coerce'))


def feature_dependencies(feature):
    return list(dict.fromkeys([feature['source']]+([feature['denominator']] if 'denominator' in feature else [])+feature.get('dependencies',[])))


def lineage_dependencies(feature,cfg):
    """Dependencies that carry accounting lineage (v12: market_columns are read from the panel only)."""
    market=cfg.get('market_columns') or {}
    return [v for v in feature_dependencies(feature) if v not in market]


def _scopes(row):
    values=row.get('accepted_series_source_scopes')
    values=set(str(v) for v in values if v is not None) if isinstance(values,(list,np.ndarray)) else set()
    if not values:
        for col in ['source_consolidated','consolidated']:
            value=row.get(col)
            if pd.notna(value):
                values.add(str(bool(value)));break
    return values


def _scope_column(m):
    """``m.apply(_scopes,axis=1)`` as a list, read column by column (same values, without building a row per line)."""
    missing=[None]*len(m)
    accepted=list(m['accepted_series_source_scopes']) if 'accepted_series_source_scopes' in m else missing
    fallbacks=[list(m[c]) for c in ['source_consolidated','consolidated'] if c in m]
    out=[]
    for i,values in enumerate(accepted):
        values=set(str(v) for v in values if v is not None) if isinstance(values,(list,np.ndarray)) else set()
        if not values:
            for column in fallbacks:
                value=column[i]
                if pd.notna(value):
                    values.add(str(bool(value)));break
        out.append(values)
    return out


def return_steps(cfg):
    """Exclusion steps that depend on the realized return, including flags marked ``return_dependent``."""
    return RETURN_STEPS|{f['code'] for f in cfg.get('exclusion_flags',[]) if f.get('return_dependent')}


def needs_formation_mask(cfg):
    return (cfg.get('winsorization') or {}).get('population')=='formation_eligible' or cfg.get('maturity_basis')=='formation_eligible' or bool(cfg.get('company_coverage'))


def _is_boolean(s):
    if pd.api.types.is_bool_dtype(s.dtype):return True
    values=s.dropna()
    return s.dtype==object and len(values)>0 and values.map(lambda x:isinstance(x,(bool,np.bool_))).all()


def _day(values):
    return _date(values).dt.strftime('%Y-%m-%d')
