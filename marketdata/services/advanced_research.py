"""Resumable configured advanced indicators; generic extraction stays unchanged."""
import argparse
import hashlib
import json
from pathlib import Path
import polars as pl
from marketdata.analytics import balance_evidence
from marketdata.analytics.account_labels import normalized_label, normalized_label_expression, enabled, scope_account_names
from marketdata.analytics.advanced_indicators import AdvancedIndicators
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.services.quarterly_research import QuarterlyResearch, dump, save_table, document_key_expr, drop_superseded_warmup, restated_fields
from marketdata.utils.files import compute_file_sha256


def absence_probes(dictionary):
    """Enabled absence policies (labeled zero when no matching line exists), and the concession works rule (capex_concession_works,
    marketdata/analytics/concession_works.py), which reads its lines by a pattern of the name and not by a list of names."""
    policies = [dictionary.get('capex_intangible_absence'), dictionary.get('lease_outside_absence'), dictionary.get('capex_concession_works'),
                (dictionary.get('capex_extended') or {}).get('absence') if (dictionary.get('capex_extended') or {}).get('enabled') else None]
    return [p for p in policies if p and p.get('enabled')]


class AdvancedResearch(QuarterlyResearch):
    engine_class = KnowledgeQuarters
    calculator_class = AdvancedIndicators
    def prepare(self):
        paths=sorted((self.source/'accounting_released').glob('*.parquet'))
        inputs={str(p):compute_file_sha256(p) for p in paths}
        for p in [self.path,self.dictionary_path,Path(self.cfg['documents']),self.source/'included_companies.parquet',Path(self.cfg['accounting_breaks'])]:
            inputs[str(p)]=compute_file_sha256(p)
        for p in [Path(__file__),Path('marketdata/analytics/advanced_indicators.py'),Path('marketdata/services/quarterly_research.py')]:
            self.code[str(p)]=compute_file_sha256(p)
        self.signature=hashlib.sha256(json.dumps(dict(inputs=inputs,code=self.code),sort_keys=True).encode()).hexdigest()
        cache=self.root/'candidate_accounts.parquet'
        if self.state.get('cache_signature')!=self.signature or not cache.exists() or self.state.get('cache_hash')!=compute_file_sha256(cache):
            pieces=[]
            for path in paths:
                s=pl.scan_parquet(path)
                # Full source remains intact. This cache is only an analytical projection.
                predicate=pl.lit(False)
                rules=list(self.dictionary['components'].values())
                rules += [self.dictionary['components'][o['component']]|o['rule'] for o in self.dictionary.get('overrides',[])]
                members=self.dictionary.get('semantic_mappings',[])
                if members:
                    # A cheap superset projection; exact tuple/company/period
                    # validation remains in the semantic engine, not this cache.
                    predicate |= (pl.col('statement_type').is_in(sorted({m['statement'] for m in members}))
                        & pl.col('account_code').is_in(sorted({m['code'] for m in members}))
                        & pl.col('account_name').is_in(sorted({m['description'] for m in members})))
                    for mode in {r['description_normalization'] for r in rules if enabled(r)}:
                        predicate |= (pl.col('statement_type').is_in(sorted({m['statement'] for m in members}))
                            & pl.col('account_code').is_in(sorted({m['code'] for m in members}))
                            & normalized_label_expression(pl.col('account_name'), mode).is_in(sorted({normalized_label(m['description'], mode) for m in members})))
                for rule in rules:
                    for v in rule.get('source_variants', []):
                        predicate |= ((pl.col('statement_type') == v['statement']) &
                            (pl.col('account_code') == v['code']) & pl.col('account_name').is_in(v['names']))
                    label=pl.col('account_name')
                    # Projection is a superset. Exact effective scope is still
                    # selected later, before account mapping or derivation.
                    labels=sorted(scope_account_names(rule,False))
                    if enabled(rule):
                        mode=rule['description_normalization']
                        label=normalized_label_expression(label, mode)
                        labels=[normalized_label(s, mode) for s in labels]
                    term=pl.col('statement_type').is_in(rule['statements']) & label.is_in(labels)
                    if rule.get('code'):term &= pl.col('account_code')==rule['code']
                    if rule.get('prefix'):term &= pl.col('account_code').str.starts_with(rule['prefix'])
                    predicate |= term
                # Keep restricted-cash candidates to prevent silently deducting them.
                predicate |= (pl.col('statement_type')=='BPA') & pl.col('account_name').str.to_lowercase().str.contains('|'.join(self.dictionary['restricted_cash_words']))
                # Absence policies must see every line that could contradict them.
                for probe in absence_probes(self.dictionary):
                    predicate |= (pl.col('statement_type').is_in(probe['statements']) & pl.col('account_code').str.starts_with(probe['prefix'])
                        & normalized_label_expression(pl.col('account_name'),'nfd_lower_accent_whitespace_v2').str.contains(probe['pattern']))
                # Opt-in balance readings (balance_evidence) prove themselves on other lines of the same document.
                for statements,prefix in balance_evidence.projection(self.dictionary):
                    code=pl.col('account_code')
                    predicate |= pl.col('statement_type').is_in(list(statements)) & ((code==prefix) | code.str.starts_with(prefix+'.'))
                pieces.append(s.filter(predicate & pl.col('equity_column').fill_null('').eq('')).with_columns(document_key_expr()).collect())
                print('Componentes',path.name,flush=True)
            save_table(cache,pl.concat(pieces).unique('canonical_id'))
            self.state.update(cache_signature=self.signature,cache_hash=compute_file_sha256(cache))
        self.state.update(signature=self.signature,inputs=inputs,code=self.code,config=self.cfg,dictionary=self.dictionary['version'])
        dump(self.manifest_path,self.state)
        return pl.read_parquet(cache),pl.read_parquet(self.cfg['documents'])

    def transform(self,rows,docs,obs):
        rows=self.controlled_rows(rows)
        docs=self.documentary_accounts.augment_documents(docs,obs['company_id'],obs['filing_date'])
        allow_fallback = self.cfg.get('allow_individual_fallback', False)
        def factory(rows,docs,obs):
            rows=drop_superseded_warmup(rows,obs.get('filing_date'),self.cfg.get('observation_start'),self.cfg.get('contradicted_zero_comparative_rules') or ())
            engine=self.engine_class(rows,docs,obs,self.cfg.get('consolidated',True),self.cfg.get('tolerance_brl','0.01'),
                [b['date'] for b in self.breaks if b['company_id']==obs['company_id']],self.cfg.get('precision_evidence',{}),self.documentary_evidence,self.comparability_policy,allow_individual_fallback=allow_fallback,scope_policy=getattr(self,'scope_policy',None),method_invariant=self.cfg.get('method_invariant_cash_flow_totals',False),
                contradicted_zero_rules=self.cfg.get('contradicted_zero_comparative_rules') or ())
            engine.disclosed_judge=getattr(self,'disclosed_judge',None)
            return engine
        def compute(engine):
            cells=self.calculator_class(engine,self.dictionary).calculate(obs['reference_date'])
            cells.update(self.disclosed_values.for_observation(engine, cells))
            return cells
        engine=factory(rows,docs,obs);cells=compute(engine);output=[]
        from marketdata.analytics.deferred_knowledge import recover, record_fields
        deferred=self.cfg.get('deferred_knowledge') or {}
        recovered,_=recover(factory,compute,rows,docs,obs,engine,cells,deferred)
        for name,(cell,_,_) in recovered.items():
            cells[name]=cell
        for name,c in cells.items():
            cell_engine=recovered[name][1] if name in recovered else engine
            c=cell_engine.apply_observation_restriction(c)
            available=c.value is not None
            if available:status='proxy' if 'proxy' in name else 'principal'
            elif any('mapping' in r for r in c.reasons):status='unavailable_mapping_or_source'
            elif any('disclosed' in r for r in c.reasons):status='unavailable_disclosure'
            else:status='restricted_quality_or_temporal'
            output.append(dict(company_id=obs['company_id'],reference_date=obs['reference_date'],knowledge_date=obs['filing_date'],
                observation_document=obs['document_key'],document_type=obs['document_type'],filing_version=obs['filing_version'],
                first_version_missing=obs['first_version_missing'],variable=name,value=float(c.value) if available else None,
                value_decimal=str(c.value) if available else None,status=status,reasons=sorted(c.reasons),
                formula=c.formula,canonical_components=sorted(c.origins),calculation_json=json.dumps(c.calculation,default=str),
                consolidated=cell_engine.consolidated,unit='ratio' if name.startswith(('roic','tax_rate','net_debt_ebitda','ebitda_margin')) else 'BRL',
                dictionary_version=self.dictionary['version'],lease_policy=self.dictionary['principal_debt_variant'],
                lease_comparability_flag='reported_accounting_basis_no_pre_IFRS16_reconstruction',
                tax_assumption='effective_total_tax_rate_not_operating_tax' if 'proxy' in name else None,
                **record_fields(recovered,name,bool(deferred.get('enabled')))))
        from marketdata.analytics.comparability_policy import result_metadata
        for record in output:
            name=record['variable']
            record.update(result_metadata(cells[name], recovered[name][1] if name in recovered else engine))
            record.update(restated_fields(record, engine))
        return output


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('config');parser.add_argument('--companies',nargs='+')
    args=parser.parse_args();AdvancedResearch(args.config).execute(args.companies)


if __name__=='__main__':main()
