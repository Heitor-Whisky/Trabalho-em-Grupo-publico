"""Leitura e simulacao em memoria de UMA companhia; nada e gravado no repositorio."""
import polars as pl, json, sys, os, copy
sys.dont_write_bytecode=True
sys.stdout.reconfigure(encoding='utf-8')
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
os.chdir(R); sys.path.insert(0,R)
A=R+"/data/audits/v16_20261028"
from marketdata.analytics.semantic_accounts import SemanticKnowledgeQuarters
from marketdata.analytics.research_indicators import ResearchIndicators
from marketdata.analytics.scope_policy import ScopePolicy
from marketdata.analytics.comparability_policy import ComparabilityPolicy
from marketdata.analytics.documentary_evidence import DocumentaryEvidence
from marketdata.services.documentary_accounts import DocumentaryAccounts
from marketdata.services.documentary_metadata import DocumentaryMetadata
from marketdata.services.quarterly_research import drop_superseded_warmup, QuarterlyResearch
cfg=json.load(open(A+"/current_config_v16.json",encoding='utf8'))
run=json.load(open(R+"/data/audits/v16_2_20261030/configs/run_pit_v16_2.json",encoding='utf8'))
dictionary=json.load(open(cfg['dictionary'],encoding='utf8'))
POL=json.load(open(run['scope_policy'],encoding='utf8'))
policy=ComparabilityPolicy.load(run['comparability_policy'])
docev=DocumentaryEvidence.load(cfg['documentary_evidence']) if cfg.get('documentary_evidence') else None
da=DocumentaryAccounts(cfg.get('documentary_accounts')); dm=DocumentaryMetadata(cfg.get('documentary_metadata_catalog'))
breaks_all=json.load(open(cfg['accounting_breaks'],encoding='utf8'))
def load(c):
    acc=pl.scan_parquet(A+"/current_candidate_accounts_v16.parquet").filter(pl.col('company_id')==c).collect()
    ctrl=pl.scan_parquet(cfg['account_controls']).select('canonical_id','raw_analytic_value','raw_quality_status','treatment_timeline').join(acc.lazy().select('canonical_id'),on='canonical_id',how='semi').collect()
    ci={r['canonical_id']:r for r in ctrl.to_dicts()}
    rows=[r|ci.get(r['canonical_id'],{}) for r in acc.to_dicts()]
    rows=dm.attach(da.augment(rows))
    docs=pl.scan_parquet(A+"/documents_v16.parquet").filter(pl.col('company_id')==c).collect().to_dicts()
    return rows,docs
def observation(docs,ref):
    obs=[o for o in QuarterlyResearch.observations(docs) if o['reference_date']==ref]
    return obs[0]
def engine(rows,docs,obs,sp):
    rr=[r.copy() for r in rows]
    d2=da.augment_documents(docs,obs['company_id'],obs['filing_date'])
    rr=drop_superseded_warmup(rr,obs.get('filing_date'),run.get('observation_start'))
    br=[b['date'] for b in breaks_all if b['company_id']==obs['company_id']]
    return SemanticKnowledgeQuarters(rr,d2,obs,True,'0.01',br,cfg.get('precision_evidence',{}),docev,policy,allow_individual_fallback=False,scope_policy=sp,method_invariant=cfg.get('method_invariant_cash_flow_totals',False))
