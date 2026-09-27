"""Availability diagnostics for one canonical panel and external specifications.

This service never fills values, changes a definition or filters the delivery.
Zero and negative finite values are available; economic restrictions belong to
the upstream analytical service, not this presentation layer.
"""
import polars as pl


def diagnose_completeness(frame, specifications, keys, scenario_column=None):
    if frame.select(keys).is_duplicated().any():
        raise ValueError('Duplicate observation key in canonical panel')
    if frame.select(pl.any_horizontal(pl.col(k).is_null() for k in keys)).to_series().any():
        raise ValueError('Null observation key in canonical panel')
    names = [s['name'] for s in specifications]
    if len(names) != len(set(names)):
        raise ValueError('Specification names must be unique')
    details, summaries = [], []
    for spec in specifications:
        fields = spec['fields']
        if not fields or len(fields) != len(set(fields)):
            raise ValueError('Specification needs distinct fields')
        if set(fields) - set(frame.columns):
            raise ValueError('Specification field absent from panel')
        missing = pl.concat_list([
            pl.when(pl.col(c).is_null() | ~pl.col(c).is_finite())
            .then(pl.lit(c)).otherwise(None) for c in fields
        ]).list.drop_nulls()
        d = frame.select(*keys, *([scenario_column] if scenario_column else []),
                         missing.alias('missing_fields'))
        d = d.with_columns(pl.lit(spec['name']).alias('specification'),
                           pl.col('missing_fields').list.len().alias('missing_count'))
        details.append(d)
        scenarios = [('All observations', d)]
        if scenario_column:
            scenarios.append((scenario_column, d.filter(pl.col(scenario_column) == True)))
        for scenario, subset in scenarios:
            good = subset.filter(pl.col('missing_count') == 0)
            summaries.append(dict(specification=spec['name'], scenario=scenario,
                observations=subset.height, available=good.height,
                companies=good[keys[0]].n_unique()))
    return pl.concat(details), pl.DataFrame(summaries)
