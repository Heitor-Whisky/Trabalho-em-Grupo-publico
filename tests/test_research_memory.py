import polars as pl
from marketdata.services.advanced_research import AdvancedResearch
from marketdata.services.research_conventions import ResearchConventions


def test_preserved_variants_are_filtered_before_materialization(tmp_path, monkeypatch):
    source=tmp_path/'variants.parquet'
    pl.DataFrame({'company_id':['C','C','C'],'reference_date':['2023-12-31']*3,
                  'variable':['roic','roic_proxy','revenue_ttm'],'value':[None,-.02,120.0]}).write_parquet(source)
    raw=source.read_bytes()
    def initialize(self,config):
        self.cfg={'preserve_from':str(source),'preserve_variables':['roic','roic_proxy']}
        self.code={}
    monkeypatch.setattr(AdvancedResearch,'__init__',initialize)
    monkeypatch.setattr(pl,'read_parquet',lambda *a,**k:(_ for _ in ()).throw(AssertionError('eager full lineage load')))
    service=ResearchConventions('unused')
    assert set(k[2] for k in service.preserved)=={'roic','roic_proxy'}
    assert service.preserved[('C','2023-12-31','roic')]['value'] is None
    assert service.preserved[('C','2023-12-31','roic_proxy')]['value']==-.02
    assert source.read_bytes()==raw


def test_company_partition_does_not_load_full_preserved_dataset(tmp_path, monkeypatch):
    source=tmp_path/'company.parquet'
    pl.DataFrame({'company_id':['C'],'reference_date':['2023-12-31'],
                  'variable':['roic_proxy'],'value':[-.02]}).write_parquet(source)
    def initialize(self,config):
        self.cfg={'preserve_from':str(tmp_path/'must_not_be_opened.parquet'),'preserve_variables':['roic_proxy']}
        self.code={}
    monkeypatch.setattr(AdvancedResearch,'__init__',initialize)
    service=ResearchConventions('unused',preserve_source=source)
    assert list(service.preserved)==[('C','2023-12-31','roic_proxy')]
