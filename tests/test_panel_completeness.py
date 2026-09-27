import polars as pl
import pytest
from marketdata.services.panel_completeness import diagnose_completeness


def test_single_panel_keeps_null_zero_negative_and_unknown_scenario():
    frame = pl.DataFrame({'company':['a','a','b','c'], 'period':[1,2,1,1],
        'x':[0.,-1.,None,float('inf')], 'y':[1.,2.,3.,4.],
        'presence95':[True,None,True,False]})
    detail, summary = diagnose_completeness(frame,[{'name':'joint','fields':['x','y']}],
                                             ['company','period'],'presence95')
    assert detail.height == 4
    assert detail['missing_count'].to_list() == [0,0,1,1]
    assert summary['available'].to_list() == [2,1]
    assert frame['x'].to_list()[:3] == [0.,-1.,None]


def test_duplicates_and_unknown_fields_fail_closed():
    f=pl.DataFrame({'company':['a','a'],'period':[1,1],'x':[1.,2.]})
    with pytest.raises(ValueError,match='Duplicate'):
        diagnose_completeness(f,[{'name':'x','fields':['x']}],['company','period'])
    with pytest.raises(ValueError,match='absent'):
        diagnose_completeness(f.head(1),[{'name':'x','fields':['unknown']}],['company','period'])
