"""Research variants with explicit definitions and immutable legacy comparators."""
import argparse,json
from pathlib import Path
import polars as pl
from marketdata.services.advanced_research import AdvancedResearch
from marketdata.analytics.semantic_accounts import SemanticKnowledgeQuarters
from marketdata.analytics.research_indicators import ResearchIndicators
from marketdata.utils.files import compute_file_sha256


class ResearchConventions(AdvancedResearch):
    engine_class=SemanticKnowledgeQuarters
    calculator_class=ResearchIndicators

    def __init__(self,config,*,preserve_source=None):
        super().__init__(config)
        for p in [Path(__file__),Path('marketdata/analytics/semantic_accounts.py'),Path('marketdata/analytics/research_indicators.py'),Path('marketdata/analytics/estimated_ebitda.py')]:
            self.code[str(p)]=compute_file_sha256(p)
        self.load_preserved(preserve_source)

    def load_preserved(self,preserve_source=None):
        """(Re)load the preserved legacy variants: a worker keeps one service per stage and
        swaps only this per company (building the service re-reads every rule catalog)."""
        self.code={k:v for k,v in self.code.items() if not k.startswith('preserved_dataset:')}
        self.preserved={}
        if self.cfg.get('preserve_from'):
            source=Path(preserve_source or self.cfg['preserve_from']);self.code['preserved_dataset:'+str(source)]=compute_file_sha256(source)
            # Push the variant predicate into Parquet scanning. Materializing
            # every company's complete analytical lineage before this filter
            # can exhaust memory even when only a few variants are retained.
            frame=pl.scan_parquet(source).filter(pl.col('variable').is_in(self.cfg['preserve_variables'])).collect()
            if frame.select('company_id','reference_date','variable').is_duplicated().any():raise ValueError('Legacy analytical key is not unique')
            self.preserved={(r['company_id'],r['reference_date'],r['variable']):r for r in frame.to_dicts()}

    def transform(self,rows,docs,obs):
        result=super().transform(rows,docs,obs)
        for n,r in enumerate(result):
            key=(r['company_id'],r['reference_date'],r['variable'])
            preserved=self.preserved.get(key)
            if preserved:
                result[n]=r=preserved.copy()
                r['definition_kind']='preserved_legacy'
                r['definition_id']='round9_strict' if r['variable']=='roic' else 'round9_effective_total_proxy'
            else:
                r['definition_kind']=('externally_reported' if r['formula']=='externally_disclosed_exact_period' else
                    'research_estimate' if r['variable'] in ('roic_research','nopat_research','research_tax_rate') else 'calculated')
                r['definition_id']=self.dictionary['version']+':'+r['variable']
            r['research_tax_method']=self.dictionary['research_tax_policy']['method'] if r['variable'] in ('roic_research','nopat_research','research_tax_rate') else None
            r['debt_definition']='identified_financial_parents' if r['variable'] in ('financial_debt_identified','net_debt_identified','roic_research','nopat_research','invested_capital_research','invested_capital_research_average','net_debt_ebitda_identified') or (r['variable']=='net_debt_ebitda' and self.dictionary['features'].get('independent_financial_debt')) else r.get('lease_policy')
            r['mapping_version']=r['dictionary_version'] if preserved else self.dictionary['version'];r['curation_retrospective']=True
            r['definition_limitation']='Reported financial debt parents; lease completeness may be unknown' if r['debt_definition']=='identified_financial_parents' else None
            if r['debt_definition']=='identified_financial_parents':
                r['lease_policy']='identified_financial_parents_lease_scope_unresolved'
            if r['definition_kind']=='research_estimate':
                r['tax_assumption']='effective_total_rate_applied_to_operating_income' if r['research_tax_method']=='effective_total' else r['research_tax_method']
                if r['value'] is not None:r['status']='research_estimate'
            if r['variable'] in ('research_tax_rate','roic_research'):r['unit']='ratio'
            if r['variable'].startswith(('dda_estimated_','ebitda_estimated_','net_debt_ebitda_estimated_')) or r['variable']=='ebitda_margin_estimated':
                r['definition_kind']='separate_DDA_scope_estimate'
                r['definition_limitation']='Separate estimate; D&A scope may be unproven unless evidence_class indicates a validated component. Does not replace validated EBITDA.'
                if r['variable']=='net_debt_ebitda_estimated_identified':
                    r['debt_definition']='identified_financial_parents'
                    r['lease_policy']='identified_financial_parents_lease_scope_unresolved'
                if r['value'] is not None:
                    r['status']='estimated_DDA_scope' if r['evidence_class']=='estimated_DDA_scope' else 'estimated_variant_uses_validated_DDA'
            if r['variable'].startswith('ebitda_with_disclosed_'):
                # D9 revisited (08/12/2026): calculated EBITDA, else the disclosed one, else (by order) the estimate; source per cell
                source=json.loads(r['calculation_json'] or '{}').get('ebitda_last_resort',{}).get('source')
                r['definition_kind']='last_resort_combination'
                r['definition_limitation']=('First available of calculated, disclosed and estimated EBITDA (ebitda_last_resort.order); '
                    'source of this cell: '+str(source)+'. Does not replace calculated EBITDA.')
            # A scenario's default lease convention does not describe every
            # explicitly named variant. Preserve the actual field definition.
            if r['variable'].endswith('_without_leases'):
                r['debt_definition']='without_leases';r['lease_policy']='without_leases'
            elif r['variable'].endswith('_with_leases'):
                r['debt_definition']='with_leases';r['lease_policy']='with_leases'
        return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('config');p.add_argument('--companies',nargs='+');a=p.parse_args()
    ResearchConventions(a.config).execute(a.companies)


if __name__=='__main__':main()
