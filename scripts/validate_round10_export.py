"""Real analytical data through the CLI and Streamlit page, isolated database."""
from pathlib import Path
import json,os,subprocess,sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import polars as pl
import yaml
from streamlit.testing.v1 import AppTest
from marketdata.config import AppConfig,StorageConfig
from marketdata.services.analytical_export import read_analytical,export_bytes

root=Path('data/research/round10');source=root/'analytics/full_fundamentals.parquet';dest=root/'exports';dest.mkdir(exist_ok=True)
command=[sys.executable,'-B','-m','marketdata.services.analytical_export',str(source),str(dest/'weg_roic_research.parquet'),
    '--company','BR_CVM_005410','--variable','roic_research','--start','2023-01-01','--end','2023-12-31','--tax-method','effective_total']
subprocess.run(command,check=True)
expected=read_analytical(source,['BR_CVM_005410'],['roic_research'],'2023-01-01','2023-12-31',tax_methods=['effective_total'])
assert expected.height==4
assert pl.read_parquet(dest/'weg_roic_research.parquet').equals(expected)
with tempfile.TemporaryDirectory(prefix='round10_ui_') as directory:
    base=Path(directory)
    config=AppConfig(storage=StorageConfig(base_dir=base/'data',raw_dir=base/'data/raw',bronze_dir=base/'data/bronze',
        silver_dir=base/'data/silver',gold_dir=base/'data/gold',database_path=base/'database/market.duckdb',logs_dir=base/'logs'))
    config.ensure_directories();path=base/'config.yaml';path.write_text(yaml.safe_dump(config.model_dump(mode='json')),encoding='utf8')
    pl.DataFrame(schema={**{name:pl.String for name in ['security_id','company_id','ticker','isin','share_class','security_type','listing_segment','start_date','end_date','source']},
                         'active':pl.Boolean}).write_parquet(config.storage.silver_dir/'securities.parquet')
    os.environ['MARKETDATA_CONFIG']=str(path)
    app=AppTest.from_file('ui/app_pages/5_exportacao.py').run(timeout=60)
    assert not app.exception,[e.message for e in app.exception]
    app.selectbox(key='export_kind').select('Pesquisa: indicadores e componentes').run(timeout=60)
    app.text_input(key='analytical_path').set_value(str(source)).run(timeout=60)
    app.multiselect(key='analytical_companies').set_value(['BR_CVM_005410'])
    app.multiselect(key='analytical_variables').set_value(['roic_research'])
    app.multiselect(key='analytical_tax_methods').set_value(['effective_total'])
    app.text_input(key='analytical_start').set_value('2023-01-01')
    app.text_input(key='analytical_end').set_value('2023-12-31')
    app.button(key='analytical_generate').click().run(timeout=60)
    assert not app.exception,[e.message for e in app.exception]
    result=app.session_state['analytical_result']
    assert result[2]==4 and result[3]==export_bytes(expected)
    app.multiselect(key='analytical_variables').set_value(['roic_proxy']).run(timeout=60)
    assert not app.get('download_button')
(root/'export_validation.json').write_text(json.dumps(dict(rows=4,cli=True,streamlit_full_page=True,identical_payload=True,
    stale_download_invalidated=True,isolated_database=True,visual_browser_test=False,command=command),indent=2),encoding='utf8')
print('CLI and Streamlit: four real observations, identical payload, stale result invalidated')
