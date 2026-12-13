"""Configurable, local-only preparation of an estimation sample from a frozen panel.

Does not extract accounts, repair prices, estimate return regressions or choose
features using significance. Original panel values remain in the audit table.

Optional keys of the v9 review, each absent by default (earlier configurations reproduce their
outputs): winsorization.population, maturity_basis, return_timing_columns, inputs.window_alerts
(+ window_alerts), revenue_growth_period (+ inputs.documents), company_coverage, company_periods (v11: optional documented sector of the period, used before the macro-sector)
and recovered_company.

Optional keys of the v11 review, also absent by default: feature_knowledge ("available_by_signal":
a regressor counts as known when every component is available on or before the signal date, whatever
the mark at the statement's own cutoff), winsorization.admissible_only and winsorization.na_inadmissible
(bounds and exported winsorized values only from admissible values), inputs.value_corrections
(documented NA corrections, never imputation), inputs.comparability_alerts (+ comparability_alerts),
minimum_observation_scenarios and statement_fallback (inputs.fallback_panel; rules R1/R2 as scenarios).
A panel whose return corrections carry suspensions (return_suspension_<h>m) gets the return step
return_suspended.

Optional key of v11.3.1, absent by default: dictionary_fixes = true (winsorized copies take the unit of their original variable
instead of "pontos percentuais"; company_flags columns are described by their own explanation instead of the window-alert text).

Optional keys of v12, absent by default (earlier configurations reproduce their outputs):
- market_columns: {column: date column or null} panel columns measured on the market at formation (formation_panel market_signals:
  market value, momentum, betas), without accounting lineage. A feature dependency listed there is read from the panel only: its
  availability is the date column (null: known at the signal by construction, e.g. betas estimated up to the month before the
  formation) and it has no scope; it never enters the lineage metadata;
- transform "ratio": source / denominator with a positive denominator (e.g. book-to-market = equity / market value), not in percent;
  v12.3 feature key ``positive_numerator`` (false by default): the value is also missing when the source is not positive (book-to-market
  missing with equity <= 0, the Fama-French convention);
- extra_row_scenarios.fixed_rows: [{"label", "note", "rows": [{"company_id", "formation_date", "return_pct"}]}] documented
  observations added in a scenario with the scenario's return (e.g. a suspended window at its observed price-only return).
  extra_row_scenarios.replaced_rows (v17, same shape): rows that stay in the main sample with a documented alternative return; their
  table rows carry replaces_main_row and their line of sensibilidade has replaced_rows.

Optional key of v12.4, absent by default: diagnostic_labels = "v12.4": the exclusion step no_listed_candidate (no listed instrument in
the lineage at the date) is split from invalid_liquidity_timing, which it used to be counted as, and endpoint_not_observed says that the
B3 trades are checked too when the formation uses endpoint_b3_trades. The rows removed are the same; only the labels change.
diagnostic_labels = "v13" does the same and also splits liquidity_unavailable_or_below_threshold by the formation's selection reason:
no_provider_price_series (no price series of the instrument at the provider: an unavailable instrument, not an absence of trades),
liquidity_history_incomplete (the liquidity window is not complete) and liquidity_below_threshold (presence or coverage below the
minimum, or unknown). Same rows, same order of the steps. diagnostic_labels = "v14": as "v13", with liquidity_history_incomplete
taken from the formation's selection_reason (history_incomplete) instead of the best candidate's full_history flag.

Optional key of v12.3, absent by default: sector_periods = [{"company_id", "start", "end", "sector", "sector_evidence"}], the sector of
a company over periods of formation dates by the predominance (> 50% of net revenue) of a segment in its statements, for the issuers
registered as "Emp. Adm. Part. - Sem Setor Principal"; several periods per company, applied after company_periods, no row removed.

Optional keys of v11.4 (data-quality marks; the main sample does not change), absent by default:
- quality_flags: flags (boolean marks per row, each with its scenario sem_<name> and a Gretl alias; rules in
  services/quality_flags.py), fca_sector (sector and macro-sector of the FCA in force at the formation date; inputs.fca_archives),
  fca_situation (true; 13/12/2026: issuer situation, registry situation and name of the same FCA; inputs.fca_archives) and
  dividend_test_state (state of the v9 repeated-dividend test; inputs.v9_window_alerts and inputs.v9_returns). The scale flag
  reads inputs.scale_panel (painel_fundamentos.parquet);
- extra_row_scenarios: delisting (windows at the end of trading with an assumed return, needs company_coverage) and e10_bounds
  (suspended E10 subscription windows at their lower and upper bounds; inputs.e10_reconstructions), as rows added in a scenario
  (cenarios_linhas_adicionais and lines of sensibilidade with added_rows and mean_return_pct);
- dictionary_complete: dictionary rows for the metadata columns of documented regressors (suffix rules) and every exported column;
- csv_outputs: {"parquet_only": [...]} tables written only as Parquet (the large audit tables);
- quality_gate: true or {"require": true}: runs marketdata.validation.research_gate on the delivery (qualidade/), with the panel of
  inputs.scale_panel; with require, a failing check stops the delivery before it is published.

Optional key of v15.2, absent by default: dictionary_overrides ({variable: {field: text}}) replaces fields (definition, formula,
unit, limitation) of a dictionary entry already defined, by the program or the configuration, instead of adding a second entry for
the same variable; an override of an undefined variable or field fails.
Optional key of v15.5, absent by default: collinearity_sets ({set: [columns]}): colinearidade.csv with one VIF table per regressor
set, on the rows complete in that set, in levels, within the date and within the company (without it, the VIFs of every estimation
column after the dependent, the dependents of the alternative returns included).
Optional key of v15.5, absent by default: features[].inconsistent_flags (list of panel boolean columns): a finite value of the
regressor is marked not consistent with its components where any of these columns is true (revenue_growth_pct with
revenue_growth_period_irregular: a growth over periods of different lengths). As for any inconsistency, the value leaves the
complete_* sets that use the regressor and, with winsorization.na_inadmissible, its winsorized copy is NA.

Optional keys of v17, absent by default (the configuration of v16.2 reproduces its outputs):
- features[].checks with operation ttm_bridge (the TTM against its own bridge, D2): {"operation": "ttm_bridge", "target", "current", "comparative",
  "annual", "assets", "tolerance", "difference", optional "annual_input" and "flag"}. The bridge is current YTD + previous fiscal year -
  comparative YTD of the same document, so it needs the three quarters of a fiscal year ending in December (the year-end rows have no
  bridge: their TTM is the DFP, and a restated comparative would count as a divergence). ``annual`` is the panel column filled by
  execute with the column ``current`` of the company's December DFP of the previous year, read from inputs[annual_input] (without it, from the
  panel itself, which skips the statements no formation date used). ``difference`` is the column (target - bridge) / assets, a fraction
  of the assets; above ``tolerance`` in absolute value the value is not consistent with its components, as in the other checks, and
  ``flag`` names an optional boolean column with that mark. A missing operand is not a divergence;
- formation_known_date = true (needs return_timing_columns): column with the latest return_known_date of the sample rows of the same
  winsorization date, the population of the target's bounds (AI1): the date the winsorized target is known, not only its raw return;
- revenue_growth_period.review_starts = true (D10): a start typed on the eve of the fiscal year counts as its first day and a DFP is
  irregular only if the ITRs do not back it (``revenue_growth_start_reviewed`` marks the rows changed by the rule): the months of a DFP
  period take the expected value when the last ITR of the same fiscal year starts it on the fiscal start and its year-to-date revenue is
  positive and not above the DFP's. Starts confirmed by the ITRs themselves (a company formed during the year) stay irregular;
- transform log_ratio: ln(source / denominator) with both positive (ln_bm).

Optional key of v12.1, absent by default: maturity_predecessors (list of {company_id, predecessor}): with maturity_basis
formation_eligible (other maturity rules ignore it), a successor's row also counts its predecessor issuer's earlier formation-eligible dates (issuer identity, D1);
the rows that mature only that way carry maturity_via_predecessor (the scenario without them is the same configuration without the key).

Optional key of v12.2, absent by default: prior_eligible_count = true exports prior_eligible_formations, the count of earlier
formation-eligible dates of the company known at the formation (the maturity count), for history thresholds without ex post information.

Optional keys of the v11.2 review, absent by default: minimum_observation_scenarios.gretl_common (ready Gretl restrictions for the
minimum counted in the main sample and cut to the common one, and counted inside the common one) and gretl_restrictions_note
(comment lines at the top of restricoes_gretl.inp).

Optional keys of the v11.1 review, absent by default: inputs.row_flags (boolean marks per row, e.g.
documented accounting hypotheses, for scenario_flags; never exclude by themselves),
gretl_export.inadmissible_originals_as_na (inadmissible original regressor values exported as NA to
Gretl; base_principal keeps them with the admissibility mark; v15.5 gretl_export.source_columns_as_na, {raw column: regressor},
does the same for a raw source column exported next to a regressor, where the regressor is not known at the signal) and
overlap_report = "split" (shared
endpoints apart from strict overlaps of the return windows).
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import numpy as np
import pandas as pd
import polars as pl
from marketdata.services import quality_flags as qf
from marketdata.services.research_preparation import table
from marketdata.utils.code_identity import code_signature
from marketdata.utils.config_files import load_config_file
from marketdata.utils.files import begin_output, compute_file_sha256, compute_text_sha256, publish_output
from marketdata.utils.paths import localizar, portable
from marketdata.services.preparation.common import BRIDGE_MONTHS, COMPARABILITY_COLUMNS, GAP_MODES, GROWTH_COLUMNS, GROWTH_DEFAULTS, KEY, KNOWLEDGE_RULES, LIQUIDITY_STEPS, MATURITY_BASES, MATURITY_STEP, RETURN_SOURCES, RETURN_STEPS, TIMING_COLUMNS, _date, _day, _finite, _is_boolean, _scope_column, _scopes, feature_dependencies, lineage_dependencies, needs_formation_mask, return_steps  # noqa: F401
from marketdata.services.preparation.dictionary import GRETL_NAMES, LABELS, NEW_DICTIONARY, SUFFIX_DICTIONARY, V12_4_LABELS, V13_LABELS, suffix_dictionary_entry  # noqa: F401
from marketdata.services.preparation.frame import _prior_count, _successor_prior_counts, apply_sector_periods, bridge_rules, formation_known_dates, outside_company_period, predecessor_maturity, prepare_frame, prior_eligible_formations, prior_fiscal_year, return_timing, ttm_bridge_difference  # noqa: F401
from marketdata.services.preparation.winsor import _winsorize_on_population, _winsorize_on_sample, admissible, return_columns, winsorization_changes, winsorize  # noqa: F401
from marketdata.services.preparation.tables import _vifs, descriptive_tables, sample_gaps, sector_groups  # noqa: F401
from marketdata.services.preparation.panel_inputs import VALUE_CORRECTION_COLUMNS, _fiscal_start, _months, apply_value_corrections, growth_extremes, join_row_flags, join_window_alerts, recovered_flags, revenue_growth_period  # noqa: F401
from marketdata.services.preparation.scenarios import FALLBACK_RULES, auto_scenarios, company_coverage, extra_row_scenarios, fallback_panel, gretl_restrictions, minimum_observation_scenarios, quality_scenarios, statement_fallback_rows  # noqa: F401


def execute(config_path):
    config_path=Path(config_path).resolve();cfg=load_config_file(config_path);resolve=lambda p:localizar((config_path.parent/p).resolve())  # onde o arquivo está (data/ -> versionado/, pasta datada -> versionado/insumos/)
    inputs={k:([resolve(x) for x in v] if isinstance(v,list) else resolve(v)) for k,v in cfg['inputs'].items()}
    files=[p for v in inputs.values() for p in (v if isinstance(v,list) else [v])]
    hashes={portable(p):compute_file_sha256(p) for p in files}  # 12/12/2026: relative to the project, so a manifest names the same file on any machine
    code_hash=code_signature('marketdata.services.estimation_preparation');config_hash=compute_text_sha256(config_path)  # import closure, not only this file; v15.5: config hash with LF line endings
    signature=hashlib.sha256(json.dumps(dict(cfg=cfg,inputs=hashes,code=code_hash),sort_keys=True).encode()).hexdigest()
    out=resolve(cfg['output']);manifest=out/'manifest.json'
    if manifest.exists():
        old=json.loads(manifest.read_text('utf8'))
        if old['signature']!=signature:raise ValueError('Changed configuration/code/inputs; choose a new output directory')
        if all((out/p).exists() and compute_file_sha256(out/p)==v for p,v in old['outputs'].items()):
            print('Verified existing delivery; no duplication');return old
        raise ValueError('Existing delivery changed; choose a new output directory')
    if out in files:raise ValueError('Output collides with input')
    population_rule=(cfg.get('winsorization') or {}).get('population')
    if population_rule not in (None,'sample','formation_eligible'):raise ValueError('winsorization.population desconhecida: '+str(population_rule))
    final=out;out=begin_output(final);manifest=out/'manifest.json'  # written in <out>.partial, published at the end
    parquet_only=set((cfg.get('csv_outputs') or {}).get('parquet_only',[]))  # v11.4: large audit tables only in Parquet
    def save(name,df):table(out,name,pl.from_pandas(df) if isinstance(df,pd.DataFrame) else df,csv=name not in parquet_only)
    panel=pl.read_parquet(inputs['panel']).to_pandas()
    variables=list(dict.fromkeys(v for f in cfg['features'] for v in lineage_dependencies(f,cfg)))
    # Scenario feature sets need their own lineage; the main sample uses only its features.
    scenario_features=[f for _,patch in cfg.get('sensitivity_scenarios',[]) for f in patch.get('features',[])]
    lineage_variables=list(dict.fromkeys(variables+[v for f in scenario_features for v in lineage_dependencies(f,cfg)]))
    growth_spec=cfg.get('revenue_growth_period')
    if growth_spec:
        gs={**GROWTH_DEFAULTS,**(growth_spec if isinstance(growth_spec,dict) else {})}
        lineage_variables=list(dict.fromkeys(lineage_variables+[gs['current'],gs['growth']]))
    lineage=pl.scan_parquet(inputs['lineage'])
    meta= lineage.filter(pl.col('variable').is_in(lineage_variables)).select(KEY+['variable','value','result_available_from','result_known_at_observation_cutoff','accepted_series_source_scopes']+[c for c in ['unit','consolidated','source_consolidated','component_documents','calculation_route','reasons'] if c in lineage.collect_schema()]).collect().to_pandas()
    universe=pl.read_parquet(inputs['universe']).to_pandas()
    registry=pl.read_parquet(inputs['registry']).select(pl.col('internal_company_id').alias('company_id'),pl.col('setor_atividade_cvm').alias('sector'),pl.col('codigo_cvm').alias('cvm_code'),'cnpj_digits').to_pandas()
    registry=registry.drop_duplicates('company_id')
    panel=panel.merge(registry,on='company_id',validate='many_to_one',how='left')
    for p in cfg.get('company_periods') or []:  # v11: documented sector of the period (FCA in force) instead of the current registry sector
        if p.get('sector'):
            day=pd.to_datetime(panel[cfg['signal_column']]);inside=panel.company_id.eq(p['company_id'])
            if p.get('start'):inside&=day.ge(pd.Timestamp(p['start']))
            if p.get('end'):inside&=day.le(pd.Timestamp(p['end']))
            panel.loc[inside,'sector']=p['sector']
    apply_sector_periods(panel,cfg.get('sector_periods'),cfg['signal_column'])
    groups=cfg.get('sector_groups')
    if groups:panel[groups['column']]=sector_groups(panel.sector,groups)
    if cfg.get('gretl_export'):
        ids=registry.loc[registry.company_id.isin(panel.company_id),['company_id','cvm_code']].copy()
        codes=pd.to_numeric(ids.cvm_code,errors='coerce')
        valid=codes.notna().all() and codes.gt(0).all() and codes.mod(1).eq(0).all() and codes.nunique()==len(ids)
        if not valid:raise ValueError('CVM codes are not unique numeric company identifiers; supply an explicit stable mapping')
        panel['firm_id']=pd.to_numeric(panel.cvm_code).astype('int64')
        save('identificadores_empresas',ids.assign(firm_id=codes.astype('int64')))
    market=pl.read_parquet(inputs['returns']).filter(pl.col('horizon_months')==cfg['horizon_months']).to_pandas()
    okey=cfg.get('observation_key',KEY)
    mcols=okey+['instrument_id','provider_symbol','entry','exit','return_yahoo_adj','entry_snapshot','exit_snapshot','entry_chart_sha256','exit_chart_sha256','entry_price_source','exit_price_source']
    market=market[mcols].rename(columns={c:'source_'+c for c in mcols if c not in okey})
    panel=panel.merge(market,on=okey,validate='one_to_one',how='left')
    h=cfg['horizon_months'];available=panel[f'return_yahoo_adj_{h}m'].notna()
    for a,b in [(f'return_yahoo_adj_{h}m','source_return_yahoo_adj'),('instrument_id','source_instrument_id'),('provider_symbol','source_provider_symbol')]:
        if not panel.loc[available,a].eq(panel.loc[available,b]).all():raise ValueError('Frozen market join mismatch: '+a)
    for a,b in [(f'entry_{h}m','source_entry'),(f'exit_{h}m','source_exit')]:
        if not _date(panel.loc[available,a]).eq(_date(panel.loc[available,b])).all():raise ValueError('Frozen date join mismatch')
    # Optional v9 columns (each behind its own key); absent keys leave the panel untouched.
    new_columns=[];alert_columns=[]
    if cfg.get('return_timing_columns'):new_columns+=TIMING_COLUMNS
    if 'window_alerts' in inputs:
        path=inputs['window_alerts']
        panel,alert_columns=join_window_alerts(panel,(pl.read_csv(path) if path.suffix.lower()=='.csv' else pl.read_parquet(path)).to_pandas(),cfg.get('window_alerts'))
        alert_columns+=['janela_com_alerta'];new_columns+=alert_columns
    if cfg.get('recovered_company'):
        spec=cfg['recovered_company'] if isinstance(cfg['recovered_company'],dict) else {}
        source=universe if spec.get('input','universe')=='universe' else pl.read_parquet(inputs[spec['input']]).to_pandas()
        panel['recovered_company']=recovered_flags(panel,source,spec.get('column','recovered'));new_columns+=['recovered_company']
    for spec in cfg.get('company_flags',[]):  # v11: other company-level marks of the universe (e.g. companies new in v11)
        source=universe if spec.get('input','universe')=='universe' else pl.read_parquet(inputs[spec['input']]).to_pandas()
        panel[spec['name']]=recovered_flags(panel,source,spec['column']);new_columns+=[spec['name']]
    row_flag_columns=[]
    if 'row_flags' in inputs:
        path=inputs['row_flags'];panel,row_flag_columns=join_row_flags(panel,(pl.read_csv(path) if path.suffix.lower()=='.csv' else pl.read_parquet(path)).to_pandas())
        new_columns+=row_flag_columns
    comparability_columns=[]
    if 'comparability_alerts' in inputs:
        path=inputs['comparability_alerts'];table_=(pl.read_csv(path,try_parse_dates=False) if path.suffix.lower()=='.csv' else pl.read_parquet(path)).to_pandas()
        flags_=[c for c in COMPARABILITY_COLUMNS if c in table_]
        panel,comparability_columns=join_window_alerts(panel,table_,{'flag_columns':flags_,'neutral_values':[]},flag_name='quebra_comparabilidade')
        comparability_columns+=['quebra_comparabilidade'];new_columns+=comparability_columns
    documents=vc=None
    if growth_spec:
        documents=pd.concat([pl.read_parquet(p).select('document_key','company_id','document_type','reference_date','economic_starts','economic_ends').to_pandas()
                             for p in (inputs['documents'] if isinstance(inputs['documents'],list) else [inputs['documents']])],ignore_index=True)
        panel,meta=revenue_growth_period(panel,documents,meta,growth_spec);new_columns+=GROWTH_COLUMNS
        if gs['review_starts']:new_columns+=['revenue_growth_start_reviewed']  # v17
    if 'value_corrections' in inputs:
        path=inputs['value_corrections'];vc=(pl.read_csv(path,infer_schema_length=0) if path.suffix.lower()=='.csv' else pl.read_parquet(path)).to_pandas()
        panel,meta=apply_value_corrections(panel,meta,vc);new_columns+=['value_corrections']
    quality=cfg.get('quality_flags') or {}
    quality_columns=[]
    if quality.get('flags'):  # v11.4: marks only; scenarios sem_<name> exclude them
        scale_panel=pl.read_parquet(inputs['scale_panel'],columns=['company_id','reference_date','assets']) if 'scale_panel' in inputs else None
        panel=qf.flag_columns(panel,quality['flags'],cfg['horizon_months'],scale_panel)
        quality_columns+=[f['name'] for f in quality['flags']]
    if quality.get('fca_sector'):
        mapping={**((cfg.get('sector_groups') or {}).get('mapping',{})),**(quality['fca_sector'].get('mapping_extra') or {})}
        archives=inputs['fca_archives'] if isinstance(inputs['fca_archives'],list) else [inputs['fca_archives']]
        panel=qf.fca_sector_columns(panel,archives,mapping,cfg.get('signal_column','formation_date'),registry_fallback=quality['fca_sector'].get('registry_fallback') or ())
        quality_columns+=['setor_fca_na_data','macrossetor_fca_na_data']
    if quality.get('fca_situation'):  # 13/12/2026 (E9): issuer and registry situation and name of the FCA in force at the formation date
        archives=inputs['fca_archives'] if isinstance(inputs['fca_archives'],list) else [inputs['fca_archives']]
        panel=qf.fca_situation_columns(panel,archives,cfg.get('signal_column','formation_date'))
        quality_columns+=list(qf.FCA_SITUATION_COLUMNS.values())
    if quality.get('dividend_test_state'):
        panel=qf.dividend_test_state(panel,cfg['horizon_months'],pl.read_parquet(inputs['v9_window_alerts']).to_pandas(),pl.read_parquet(inputs['v9_returns']).to_pandas())
        quality_columns+=['provento_repetido_estado']
    annual_tables={}  # v17: the previous fiscal year of the ttm_bridge checks, by input and column
    def bridge_operands(p):
        for rule in bridge_rules(cfg):
            key=(rule.get('annual_input'),rule['current'])
            if key[0] and key not in annual_tables:
                annual_tables[key]=pl.read_parquet(inputs[key[0]],columns=['company_id','reference_date','document_type',key[1]]).to_pandas()
            p[rule['annual']]=prior_fiscal_year(p,annual_tables[key] if key[0] else p,key[1])
        return p
    panel=bridge_operands(panel)
    def reprocess(p,m):
        if growth_spec:p,m=revenue_growth_period(p,documents,m,growth_spec)
        if vc is not None:p,m=apply_value_corrections(p,m,vc)
        return bridge_operands(p),m
    if f"return_suspension_{cfg['horizon_months']}m" in panel:new_columns+=[f"return_suspension_{cfg['horizon_months']}m"]
    if 'scope_equivalence' in inputs:  # v15 B3: catalog (company_id, reference_date, variable) of mixed-scope variables proven equivalent
        path=inputs['scope_equivalence'];e=(pl.read_csv(path,infer_schema_length=0) if path.suffix.lower()=='.csv' else pl.read_parquet(path)).to_pandas()
        e=e[KEY+['variable']].drop_duplicates().assign(scope_equivalence_b3=True)
        e['reference_date']=_date(e.reference_date).dt.strftime('%Y-%m-%d');ref_text=_date(meta.reference_date).dt.strftime('%Y-%m-%d')
        meta=meta.assign(_ref=ref_text).merge(e.rename(columns={'reference_date':'_ref'}),on=['company_id','_ref','variable'],how='left').drop(columns='_ref')
        meta['scope_equivalence_b3']=meta.scope_equivalence_b3.fillna(False).astype(bool);new_columns+=['escopo_equivalente_b3']
    for c in ('entry_roll_sessions','exit_roll_sessions'):  # v15 endpoint roll (B2): the mark of the rule in the base
        if f"{c}_{cfg['horizon_months']}m" in panel:
            panel[c]=pd.to_numeric(panel[f"{c}_{cfg['horizon_months']}m"],errors='coerce').fillna(0).astype('int64');new_columns+=[c]
    fallback=cfg.get('statement_fallback');previous=None
    if fallback:
        previous=pl.read_parquet(inputs['fallback_panel']).to_pandas()
        if fallback.get('apply'):
            first,_,_=prepare_frame(panel,meta,cfg)
            panel,meta,_=fallback_panel(panel,meta,cfg,previous,fallback['apply'],first,reprocess)
            new_columns+=['statement_fallback_used']
        else:panel['statement_fallback_used']=False
    audit,sample,losses=prepare_frame(panel,meta,cfg)
    if cfg.get('maturity_predecessors'):new_columns+=['maturity_via_predecessor']  # v12.1
    if cfg.get('prior_eligible_count'):new_columns+=['prior_eligible_formations']  # v12.2
    if cfg.get('formation_known_date'):new_columns+=['formation_known_date']  # v17
    names=['return_future_pct']+[f['name'] for f in cfg['features']]
    population=audit.loc[audit.formation_eligible] if population_rule=='formation_eligible' else None
    bounds,winsor_notes=winsorize(sample,cfg,names,population=population)
    alternatives={}
    for alt in cfg.get('winsorization_alternatives',[]):
        b,n=winsorize(sample,{**cfg,'winsorization':{**cfg['winsorization'],'quantiles':alt['quantiles']}},names,suffix='_winsor_'+alt['label'],population=population)
        alternatives[alt['label']]=b;winsor_notes+=n
    if population is not None:save('mudancas_winsorizacao',winsorization_changes(sample,cfg,names,population))
    if growth_spec:extremes=growth_extremes(sample,growth_spec);save('crescimento_extremos',extremes)
    sample['return_extreme_review']=sample.return_raw.abs().gt(cfg['extreme_return_abs_flag'])
    minimum_rows,minimum_restrictions=[],[]
    if cfg.get('minimum_observation_scenarios'):
        minimum_rows,minimum_restrictions=minimum_observation_scenarios(sample,cfg['minimum_observation_scenarios'])
        new_columns+=[c for c in ['company_rows_main','company_rows_common'] if c in sample]
    new_columns+=quality_columns  # v11.4: after every older column, so the earlier column order is kept
    cols=['estimation_id','company_id','name','cvm_code','cnpj_digits','sector','signal_period','signal_period_id','signal_year','accounting_year','reference_date','signal_date','model_available_from','statement_age_days','non_civil_accounting_end','observation_document','document_type','filing_version','first_version_missing_alert','source_scope_label','scope_inherited','comparability_policy','instrument_id','ticker','isin','provider_symbol','occurrence_start','occurrence_end','entry_date','target_date','exit_date','entry_adjusted_close','exit_adjusted_close','horizon_months','return_source','return_direction','return_raw','return_future_pct','return_extreme_review','b3_both_endpoints','presence','expected_sessions','covered_sessions','traded_sessions','window_start','window_end','coverage_fraction','full_history','mean_daily_volume']
    cols+=list(dict.fromkeys(variables+[f['name'] for f in cfg['features']]+cfg.get('positive_denominators',[])+cfg.get('export_columns',[])))
    cols+=[c for c in sample if c.endswith(('_available_from','_known_at_signal','_mixed_scope','_small_warning','_winsor','_components_consistent','_admissible','_cutoff_mark','_routes')) or c.startswith(('source_entry_','source_exit_')) or '_winsor_' in c]
    cols+=['model_all_known_at_signal','model_any_mixed_scope',f'quality_alerts_{h}m',f'off_calendar_rows_in_path_{h}m','feature_internal_gap','feature_internal_gap_causes',
           'formation_date','next_formation_date','instrument_carried_from','endpoints_observed','split']+['complete_'+k for k in cfg.get('feature_sets',{})]
    if cfg.get('benchmark'):cols+=['benchmark_symbol','benchmark_return_pct','excess_return_pct','benchmark_available']
    cols+=[a['name'] for a in cfg.get('alternative_returns',[])]
    if groups:cols+=[groups['column']]
    cols+=new_columns
    cols=list(dict.fromkeys(c for c in cols if c in sample));sample=sample[cols]
    save('base_principal',sample);save('observacoes_auditadas',audit);save('filtros_perdas',losses)
    gretl_aliases=cfg.get('gretl_export',{}).get('columns',{});gretl_na={}
    if cfg.get('gretl_export'):
        import re
        # New columns go to Gretl under short names unless configured; booleans as 0/1.
        added={c:GRETL_NAMES.get(c,c) for c in new_columns if c in sample and c not in gretl_aliases and (c in GRETL_NAMES or c in alert_columns)}
        added|={s['name']:s['gretl'] for s in cfg.get('company_flags',[]) if s.get('gretl') and s['name'] in sample}
        added|={f['name']:f['gretl'] for f in quality.get('flags',[]) if f.get('gretl') and f['name'] in sample}
        if (quality.get('fca_sector') or {}).get('gretl') and 'macrossetor_fca_na_data' in sample:added['macrossetor_fca_na_data']=quality['fca_sector']['gretl']
        # v11: admissibility of each winsorized regressor, next to its Gretl name (<alias>_ok).
        added|={f['name']+'_admissible':gretl_aliases[f['name']][:28]+'_ok' for f in cfg['features']
                if f['name']+'_admissible' in sample and f['name'] in gretl_aliases}
        added|={c:GRETL_NAMES.get(c,c) for c in row_flag_columns if c in sample and c not in gretl_aliases}
        aliases=gretl_aliases={**gretl_aliases,**added}
        if len(set(aliases.values()))!=len(aliases) or any(not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,30}',x) for x in aliases.values()):
            from collections import Counter
            raise ValueError('Invalid or duplicate Gretl variable names: '+str(sorted({x for x,n in Counter(aliases.values()).items() if n>1}|{x for x in aliases.values() if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,30}',x)})))
        g=sample[list(aliases)].rename(columns=aliases)
        if cfg['gretl_export'].get('inadmissible_originals_as_na'):
            # v11.1: an original regressor value that is not admissible (its winsorized copy is NA) is NA in Gretl too.
            for f in cfg['features']:
                if f['name'] in aliases and f['name']+'_admissible' in sample:
                    bad=~sample[f['name']+'_admissible'].eq(True)&sample[f['name']].notna()
                    g.loc[bad.to_numpy(),aliases[f['name']]]=np.nan;gretl_na[f['name']]=int(bad.sum())
        for column,feature in (cfg['gretl_export'].get('source_columns_as_na') or {}).items():
            # v15.5: a raw source column exported next to a regressor is NA in Gretl where that regressor is not known at the signal
            if column not in aliases or feature+'_known_at_signal' not in sample:
                raise ValueError(f'gretl_export.source_columns_as_na: {column} fora do Gretl ou {feature} sem _known_at_signal')
            bad=~sample[feature+'_known_at_signal'].eq(True)&sample[column].notna()
            g.loc[bad.to_numpy(),aliases[column]]=np.nan;gretl_na[column]=int(bad.sum())
        if cfg['gretl_export'].get('booleans_as_integers'):  # Gretl codes text booleans as 1/2; export 0/1
            for c in g.columns:
                if g[c].dtype==bool:g[c]=g[c].astype('int64')
        for c in new_columns:
            if c in aliases and pd.api.types.is_bool_dtype(g[aliases[c]].dtype):g[aliases[c]]=g[aliases[c]].astype('Int64')
        if g.duplicated([aliases['firm_id'],aliases['signal_period_id']]).any():raise ValueError('Duplicate numeric panel keys')
        save('base_gretl',g)
        extra=[]
        if 'quebra_comparabilidade' in aliases:extra.append(('sem_quebra_comparabilidade',f"{aliases['quebra_comparabilidade']} == 0",'retira os indicadores com quebra de comparabilidade por evento societário'))
        if cfg.get('statement_reuse_scenario') and 'same_statement_as_previous_date' in aliases:
            extra.append(('sem_demonstracao_repetida',f"{aliases['same_statement_as_previous_date']} == 0",'retira as linhas que repetem a demonstração da data anterior'))
        for s in cfg.get('company_flags',[]):
            if s.get('gretl') and s['name'] in aliases:extra.append((s.get('scenario','sem_'+s['name']),f"{aliases[s['name']]} == 0",s.get('explanation','')))
        sets=(cfg.get('minimum_observation_scenarios') or {}).get('common_set')
        if 'company_rows_main' in aliases:
            common_ok='company_rows_common' in aliases and sets and 'complete_'+sets in aliases
            extra+=[(l,c.replace('n_firm_main',aliases['company_rows_main']).replace('n_firm_common',aliases.get('company_rows_common','n_firm_common'))
                     .replace('complete_common',aliases.get('complete_'+(sets or ''),'complete_common')),t) for l,c,t in minimum_restrictions if common_ok or 'complete_common' not in c]
        for label,column,text in (cfg.get('scenario_flags') or []):
            if column in row_flag_columns and column in aliases:extra.append((label,f"{aliases[column]} == 0",text))
        for f in quality.get('flags',[]):
            if f['name'] in aliases:extra.append((f.get('scenario','sem_'+f['name']),f"{aliases[f['name']]} == 0",f.get('explanation',f['name'])))
        restrictions=gretl_restrictions({c:aliases[c] for c in new_columns if c in aliases},extra,cfg.get('gretl_restrictions_note'))
        if restrictions:(out/'restricoes_gretl.inp').write_text(restrictions,'utf8')
    save('metadados_regressoras',meta);save('limites_winsorizacao',pd.DataFrame(bounds))
    for label,b in alternatives.items():save('limites_winsorizacao_'+label,pd.DataFrame(b))
    coverage=[]
    for f in cfg['features']:
        coverage.append(dict(variable=f['source'],observations=len(audit),available=int(_finite(audit[f['name']]).sum()),known_and_present=int((_finite(audit[f['name']])&audit[f['name']+'_known_at_signal']).sum()),selected=int(_finite(sample[f['name']]).sum())))
    save('cobertura_variaveis',pd.DataFrame(coverage))
    save('descritivas_originais',descriptive_tables(sample,cfg['features'])[0])
    for name,df in zip(['descritivas','correlacoes','variacao_interna','colinearidade'],descriptive_tables(sample,cfg['features'],cfg.get('estimation_columns'),cfg.get('collinearity_sets'))):save(name,df)
    for label in alternatives:
        if cfg.get('estimation_columns'):
            alt_cols=[c+'_'+label if c.endswith('_winsor') else c for c in cfg['estimation_columns']]
            save('descritivas_'+label,descriptive_tables(sample,cfg['features'],alt_cols)[0])
    save('por_ano',sample.groupby('accounting_year').agg(observations=('company_id','size'),companies=('company_id','nunique')).reset_index())
    save('por_ano_sinal',sample.groupby('signal_year').agg(observations=('company_id','size'),companies=('company_id','nunique')).reset_index())
    by=sample.groupby(['company_id','name'],dropna=False).agg(observations=('signal_period_id','size'),first_reference=('reference_date','min'),last_reference=('reference_date','max'),first_signal_period=('signal_period_id','min'),last_signal_period=('signal_period_id','max')).reset_index()
    by['possible_signal_quarters']=by.last_signal_period-by.first_signal_period+1;by['within_span_density']=by.observations/by.possible_signal_quarters
    save('por_empresa',by)
    sectors=universe.merge(registry,on='company_id',validate='one_to_one',how='left').groupby('sector',dropna=False).agg(original_companies=('company_id','size'),previously_released=('included','sum')).reset_index()
    sectors=sectors.merge(sample.groupby('sector',dropna=False).agg(selected_companies=('company_id','nunique'),selected_observations=('company_id','size')).reset_index(),on='sector',how='left').fillna({'selected_companies':0,'selected_observations':0})
    save('composicao_setorial',sectors)
    if groups:
        save('composicao_macrossetor',sample.groupby(groups['column'],dropna=False).agg(companies=('company_id','nunique'),observations=('company_id','size'),
             sectors=('sector','nunique')).reset_index())
    repeated=audit.loc[audit.primary_exclusion.isin(['repeated_investment_window','another_signal_in_quarter'])]
    save('janelas_removidas',repeated[KEY+['signal_date','signal_period','entry_date','exit_date','primary_exclusion']])
    overlap=sample.sort_values(['company_id','entry_date']).copy()
    overlap['previous_max_exit']=overlap.groupby('company_id').exit_date.transform(lambda s:s.cummax().shift())
    overlap['overlaps_previous_return']=overlap.entry_date.le(overlap.previous_max_exit)
    overlap_columns=['estimation_id','company_id','entry_date','exit_date','previous_max_exit','overlaps_previous_return']
    split_overlap=cfg.get('overlap_report')=='split'
    if cfg.get('overlap_report') not in (None,'split'):raise ValueError('overlap_report desconhecido: '+str(cfg.get('overlap_report')))
    if split_overlap:
        # v11.1: overlaps_previous_return counts an entry on the previous exit day; that is a shared endpoint, not an overlap.
        overlap['shares_previous_endpoint']=overlap.entry_date.eq(overlap.previous_max_exit)
        overlap['strict_overlap_previous_return']=overlap.entry_date.lt(overlap.previous_max_exit)
        overlap_columns+=['shares_previous_endpoint','strict_overlap_previous_return']
    save('sobreposicoes',overlap[overlap_columns])
    holes=sample_gaps(audit,sample);save('lacunas_amostra',holes)
    if cfg.get('company_coverage'):
        spec=cfg['company_coverage'] if isinstance(cfg['company_coverage'],dict) else {}
        source=universe if spec.get('input','universe')=='universe' else pl.read_parquet(inputs[spec['input']]).to_pandas()
        company_table,company_dates=company_coverage(audit,source,cfg)
        save('cobertura_empresas',company_table);save('estado_empresa_data',company_dates)
    # Alternatives are counts, not competing exported panels.
    sensitivity=[]
    default_scenarios=[('main',{}),('without_b3_endpoint_requirement',{'require_b3_endpoints':False}),('without_age_limit',{'maximum_statement_age_days':None}),('without_growth',{'features':[f for f in cfg['features'] if f['source'] not in {'revenue_ttm_yoy','revenue_ttm_yoy_panel'}],'positive_denominators':[x for x in cfg['positive_denominators'] if x!='revenue_ttm_prior_year_at_current_cutoff']}),('references_2012_2024',{'reference_start':'2012-01-01','reference_end':'2024-12-31'}),('references_2015_2024',{'reference_start':'2015-01-01','reference_end':'2024-12-31'})]
    scenarios=list(cfg.get('sensitivity_scenarios',default_scenarios))
    for label,patch in scenarios+auto_scenarios(cfg,{label for label,_ in scenarios}):
        _,s,_=prepare_frame(panel,meta,{**cfg,**patch});sensitivity.append(dict(scenario=label,observations=len(s),companies=s.company_id.nunique(),reference_first=s.reference_date.min(),reference_last=s.reference_date.max()))
    sensitivity+=minimum_rows
    if fallback and not fallback.get('apply'):sensitivity+=statement_fallback_rows(panel,meta,cfg,previous,audit,reprocess)
    for label,patch in quality_scenarios(cfg,{s['scenario'] for s in sensitivity}):  # v11.4: after the older lines
        _,s,_=prepare_frame(panel,meta,{**cfg,**patch});sensitivity.append(dict(scenario=label,observations=len(s),companies=s.company_id.nunique(),reference_first=s.reference_date.min(),reference_last=s.reference_date.max()))
    if cfg.get('extra_row_scenarios'):  # v11.4: windows added to the main sample in a scenario (the main sample does not change)
        extra_rows,extra_sensitivity=extra_row_scenarios(cfg['extra_row_scenarios'],audit,sample,company_dates if cfg.get('company_coverage') else None,
                                                         bounds,cfg,inputs,groups)
        save('cenarios_linhas_adicionais',extra_rows);sensitivity+=extra_sensitivity
    save('sensibilidade',pd.DataFrame(sensitivity))
    horizons=[]
    for horizon in cfg.get('horizon_alternatives',[3,6,12]):
        if f'entry_{horizon}m' not in panel:continue  # the panel carries only the configured windows
        a,s,_=prepare_frame(panel,meta,{**cfg,'horizon_months':horizon})
        save('estado_horizonte_'+str(horizon),a[KEY+['signal_date','entry_date','target_date','exit_date','horizon_state','included_main','primary_exclusion']])
        horizons.append(dict(horizon_months=horizon,available_returns=int(a.return_available.sum()),selected_rows=len(s),selected_companies=s.company_id.nunique()))
    save('cobertura_horizontes',pd.DataFrame(horizons))
    endpoint_column='endpoints_observed' if cfg.get('endpoint_observed_columns') else 'b3_both_endpoints'
    save('extremos_inspecao',audit.loc[audit.return_raw.notna()].assign(abs_return=lambda x:x.return_raw.abs()).nlargest(15,'abs_return')[KEY+['name','ticker','entry_date','exit_date','entry_adjusted_close','exit_adjusted_close','return_raw','included_main','primary_exclusion','exclusion_reasons',endpoint_column,'presence','source_entry_snapshot','source_exit_snapshot']])
    comparison=universe.merge(by[['company_id','observations']],on='company_id',how='left',validate='one_to_one');comparison['observations']=comparison.observations.fillna(0).astype(int)
    comparison['used_in_main']=comparison.observations.gt(0);save('universo_amostra',comparison)
    dictionary=[dict(variable='return_future_pct',definition='Retorno futuro percentual absoluto (não relativo a benchmark) com Adjusted Close Yahoo',formula='100 × (preço ajustado de saída / entrada − 1)',unit='pontos percentuais',limitation='Não é retorno total auditado nem garantia de execução'),
       dict(variable='signal_period_id',definition='Trimestre civil do recebimento CVM, usado como índice temporal da estimação; não altera referência fiscal',formula='ano do sinal × 4 + trimestre − 1',unit='inteiro',limitation='Sinais em dias diferentes do mesmo trimestre não têm janelas idênticas')]
    for f in cfg['features']:dictionary.append(dict(variable=f['name'],definition=f['definition'],formula=f['formula'],unit=f['unit'],limitation=f['limitation']))
    for w in winsor_notes:dictionary.append(dict(variable=w['variable']+w.get('suffix','_winsor'),definition='Versão tratada de '+w['variable'],formula=w['formula'],unit='pontos percentuais',limitation=w['limitation']))
    dictionary+=cfg.get('dictionary',[])
    defined={item['variable'] for item in dictionary}
    fixed=cfg.get('dictionary_fixes')  # v11.3.1: winsorized copies keep the original unit; company flags use their own explanation
    company_flag_text={s['name']:s.get('explanation','') for s in cfg.get('company_flags',[])}
    for c in new_columns:
        if c in sample and c not in defined:
            default=(('Marca por linha (tabela inputs.row_flags)','booleano','Não exclui; cenário em scenario_flags.') if c in row_flag_columns else
                     ('Alerta da janela de retorno (tabela inputs.window_alerts)','booleano' if c in sample and pd.api.types.is_bool_dtype(sample[c].dtype) else 'categoria',''))
            if fixed and c in company_flag_text:
                default=(company_flag_text[c] or 'Marca por companhia (company_flags)','booleano','Marca por companhia; não exclui. Cenário em company_flags.')
            quality_flag=next((f for f in quality.get('flags',[]) if f['name']==c),None)
            if quality_flag:
                default=(quality_flag.get('explanation',c),'booleano',f"Marca de qualidade; não exclui. Cenário {quality_flag.get('scenario','sem_'+c)}."+(' '+quality_flag['limitation'] if quality_flag.get('limitation') else ''))
            definition,unit,limitation=NEW_DICTIONARY.get(c,default)
            dictionary.append(dict(variable=c,definition=definition,formula='',unit=unit,limitation=limitation))
    if fixed:
        units={item['variable']:item['unit'] for item in dictionary}
        for item in dictionary:
            for w in winsor_notes:
                if item['variable']==w['variable']+w.get('suffix','_winsor') and units.get(w['variable']):
                    item['unit']=units[w['variable']]
    if cfg.get('dictionary_complete'):  # v11.4: every exported column documented (configuration entries plus suffix rules)
        defined={item['variable'] for item in dictionary}
        for c in list(sample.columns)+[c for c in gretl_aliases if c in sample]:
            entry=None if c in defined else suffix_dictionary_entry(c,defined)
            if entry:dictionary.append(entry);defined.add(c)
    overrides=cfg.get('dictionary_overrides') or {}  # v15.2: replace fields of an entry already defined
    if overrides:
        entries={item['variable']:item for item in dictionary}
        missing=sorted(set(overrides)-set(entries))
        if missing:raise ValueError(f'dictionary_overrides of undefined variables: {missing}')
        for variable,fields in overrides.items():
            unknown=sorted(set(fields)-{'definition','formula','unit','limitation'})
            if unknown:raise ValueError(f'dictionary_overrides of {variable}: unknown fields {unknown}')
            for item in dictionary:
                if item['variable']==variable:item.update(fields)
    aliases=gretl_aliases
    for item in dictionary:item['gretl_name']=aliases.get(item['variable'],'')
    save('dicionario',pd.DataFrame(dictionary))
    summary=dict(observations=len(sample),companies=sample.company_id.nunique(),reference_start=sample.reference_date.min(),reference_end=sample.reference_date.max(),signal_start=str(sample.signal_date.min().date()),signal_end=str(sample.signal_date.max().date()),original_companies=len(universe),operational_companies=panel.company_id.nunique(),additional_companies=0,operational_observations=len(panel),median_observations_per_company=float(by.observations.median()),min_observations_per_company=int(by.observations.min()),max_observations_per_company=int(by.observations.max()),single_observation_companies=int(by.observations.eq(1).sum()),overlapping_windows=int(overlap.overlaps_previous_return.sum()),inherited_individual=int(sample.scope_inherited.eq(True).sum()),first_version_missing=int(sample.first_version_missing_alert.eq(True).sum()),non_civil_references=int(sample.non_civil_accounting_end.sum()),sample_gap_companies=int(holes.company_id.nunique()),sample_gap_positions=len(holes),sample_gap_reasons=holes.reason.value_counts().to_dict(),internal_gap_policy=cfg.get('internal_gap_policy'),by_year=sample.groupby('accounting_year').size().to_dict(),sensitivity=sensitivity)
    if cfg.get('feature_sets'):summary['complete_by_feature_set']={k:int(sample['complete_'+k].sum()) for k in cfg['feature_sets']}
    if 'split' in sample:summary['split']=sample.split.value_counts().to_dict()
    if cfg.get('minimum_prior_usable_quarters'):summary['minimum_prior_usable_quarters']=cfg['minimum_prior_usable_quarters']
    if cfg.get('maturity_basis'):summary['maturity_basis']=cfg['maturity_basis']
    if population is not None:summary['winsorization_population']=population_rule
    if cfg.get('company_periods'):summary['company_periods_rows_outside']=int(audit.exclusion_reasons.map(lambda r:'fora_do_periodo_confiavel_da_companhia' in r).sum())
    if alert_columns:summary['window_alert_rows']=int(sample.janela_com_alerta.sum())
    if cfg.get('feature_knowledge'):summary['feature_knowledge']=cfg['feature_knowledge']
    if comparability_columns:summary['comparability_alert_rows']=int(sample.quebra_comparabilidade.sum())
    if split_overlap:summary['overlap_report']=dict(shared_endpoints=int(overlap.shares_previous_endpoint.sum()),strict_overlaps=int(overlap.strict_overlap_previous_return.sum()))
    if row_flag_columns:summary['row_flags']={c:int(sample[c].sum()) for c in row_flag_columns}
    if cfg.get('gretl_export',{}).get('inadmissible_originals_as_na'):summary['gretl_inadmissible_originals_na']=gretl_na
    if 'value_corrections' in inputs:summary['value_corrections_rows']=int(audit.value_corrections.notna().sum())
    if f"return_suspension_{h}m" in audit:summary['return_suspended_rows']=int(audit[f"return_suspension_{h}m"].notna().sum())
    if cfg.get('feature_knowledge') and 'price_source' in sample:summary['rows_by_price_source']=sample.price_source.value_counts().to_dict()
    for s in cfg.get('company_flags',[]):summary[s['name']]=dict(companies=int(sample.loc[sample[s['name']],'company_id'].nunique()),rows=int(sample[s['name']].sum()))
    if cfg.get('recovered_company'):summary['recovered']=dict(companies=int(sample.loc[sample.recovered_company,'company_id'].nunique()),rows=int(sample.recovered_company.sum()))
    if growth_spec:summary['revenue_growth']=dict(small_base=int(sample.revenue_growth_small_base.sum()),period_irregular=int(sample.revenue_growth_period_irregular.sum()),
                                                  current_zero=int(sample.revenue_current_zero.sum()),same_statement=int(sample.same_statement_as_previous_date.eq(True).sum()),
                                                  corrections=int(sample.revenue_growth_correction.notna().sum()),extremes=extremes.classification.value_counts().to_dict())
    if cfg.get('company_coverage'):summary['company_coverage']=dict(companies=len(company_table),without_rows=int(company_table.final_rows.eq(0).sum()))
    (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,default=str),'utf8')
    (out/'config_used.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2),'utf8')
    gate_result=None
    if cfg.get('quality_gate'):  # v11.4: checks of this delivery (and of the panel of inputs.scale_panel) in qualidade/
        from marketdata.validation.research_gate import run as run_gate
        g=run_gate(base=out,panel=Path(inputs['scale_panel']).parent if 'scale_panel' in inputs else None,output=out/'qualidade')
        gate_result={k:g[k] for k in ['situacao','falhas','alertas']}
        if isinstance(cfg['quality_gate'],dict) and cfg['quality_gate'].get('require') and g['situacao']=='falha':
            raise ValueError('Portão de qualidade falhou: '+', '.join(g['falhas']))
    for p in files:
        if compute_file_sha256(p)!=hashes[portable(p)]:raise ValueError('Protected input changed: '+portable(p))
    if compute_text_sha256(config_path)!=config_hash or code_signature('marketdata.services.estimation_preparation',)!=code_hash:raise ValueError('Configuration or code changed during preparation')
    result=dict(signature=signature,inputs=hashes,configuration_sha256=config_hash,configuration_sha256_line_endings='lf',code_sha256=code_hash,summary=summary,
                outputs={p.relative_to(out).as_posix():compute_file_sha256(p) for p in sorted(out.rglob('*')) if p.is_file() and p!=manifest})
    if gate_result is not None:result['quality_gate']=gate_result
    manifest.write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str),'utf8');publish_output(out,final);return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('config',type=Path)
    print(json.dumps(execute(parser.parse_args().config)['summary'],ensure_ascii=False,default=str))


if __name__=='__main__':main()
