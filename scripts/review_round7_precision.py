"""Exact-decimal diagnosis of frozen disagreements; no inferred rounding grants."""
from decimal import Decimal
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import polars as pl
from marketdata.services.quarterly_research import save_table,dump

root=Path('data/research/round7');source=Path('data/research/round6')
accounts={r['canonical_id']:r for r in pl.read_parquet(source/'candidate_accounts.parquet').to_dicts()}
origins={}
for r in pl.read_parquet(source/'component_origins.parquet').to_dicts():origins.setdefault(r['canonical_id'],[]).append(r)
rows=[];lineage=[]
for n,r in enumerate(pl.read_parquet(source/'direct_derived_disagreements.parquet').to_dicts()):
    components=[accounts[c] for c in r['components']];signatures={tuple(c[k] for k in ('statement_type','account_code','account_name','consolidated','currency','scale')) for c in components}
    raw=[];lexical_bounds=[]
    for c in components:
        for origin in origins.get(c['canonical_id'],[]):
            token=origin['value_original_text'];raw.append(token)
            # Lexical resolution describes serialization, NOT accounting precision.
            number=Decimal(token.replace(',','.'));unit=Decimal(1000) if c['scale']=='MIL' else Decimal(1)
            lexical_bounds.append(Decimal(10)**number.as_tuple().exponent*unit/2)
            lineage.append(dict(comparison_id=n,company_id=r['company_id'],reference_date=r['reference_date'],variable=r['variable'],**origin))
    difference=abs(Decimal(r['reported_brl'])-Decimal(r['derived_brl']))
    status='incompatible_definition_regime_method_currency_or_scale' if len(signatures)>1 else 'effective_difference_unexplained_precision_unknown'
    # Exact decimals were used both before and now: no floating-point artifact.
    rows.append(r|dict(comparison_id=n,classification=status,decimal_representation_explains=False,
        raw_tokens=raw,serialization_half_quantum_sum=str(sum(lexical_bounds,Decimal(0))),
        documented_tolerance_brl=None,accepted=False,precision_evidence_status='not_established_for_all_components',
        minimum_component_receipt=min(c['filing_date'] for c in components),maximum_component_receipt=max(c['filing_date'] for c in components),
        versions=sorted({c['filing_version'] for c in components}),absolute_difference=float(difference)))
df=pl.DataFrame(rows,infer_schema_length=None);save_table(root/'precision_review.parquet',df);save_table(root/'precision_review_origins.parquet',pl.DataFrame(lineage,infer_schema_length=None))
examples=pl.concat([df.sort('absolute_difference').head(8),df.filter(pl.col('absolute_difference')==1000).head(5),df.filter(pl.col('absolute_difference')>1500).sort('absolute_difference').head(5)]).unique('comparison_id')
save_table(root/'precision_real_examples.parquet',examples)
examples.select('comparison_id','company_id','reference_date','variable','reported_brl','derived_brl','difference_brl','classification','accepted').write_csv(root/'precision_real_examples.csv')
dump(root/'precision_summary.json',dict(disagreements=df.height,up_to_1000=df.filter(pl.col('absolute_difference')<=1000).height,
    decimal_artifacts=0,documented_rounding_acceptances=0,unresolved=df.height,
    classifications=df.group_by('classification').len().to_dicts(),evidence_limit='No original component-specific nearest-rounding disclosure established at its knowledge cutoff; MIL and padded CSV decimals are insufficient. The 2021 Aeris comparative cannot backdate precision evidence to the 2020 signal.'))
print(df.group_by('classification').len().to_dicts())
