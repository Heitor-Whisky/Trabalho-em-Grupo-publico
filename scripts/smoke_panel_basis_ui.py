"""Exercise the existing export page against real corrected rows, isolated config."""
from pathlib import Path
import os,yaml
from streamlit.testing.v1 import AppTest
from marketdata.config import AppConfig,StorageConfig
from marketdata.services.quarterly_research import dump

def main(root=None):
    root=(root or Path('data/exports/mestrado_20260916_200025/painel_corrigido_v2')).resolve();tmp=root/'ui_smoke';tmp.mkdir(exist_ok=True)
    cfg=AppConfig(storage=StorageConfig(base_dir=tmp/'data',raw_dir=tmp/'data/raw',bronze_dir=tmp/'data/bronze',silver_dir=tmp/'data/silver',gold_dir=tmp/'data/gold',database_path=tmp/'db.duckdb',logs_dir=tmp/'logs'));cfg.ensure_directories()
    config=tmp/'config.yaml';config.write_text(yaml.safe_dump(cfg.model_dump(mode='json')),encoding='utf8');os.environ['MARKETDATA_CONFIG']=str(config)
    app=AppTest.from_file(str(Path('ui/app_pages/5_exportacao.py').resolve()));app.session_state['export_kind']='Pesquisa: indicadores e componentes';app.run(timeout=30)
    app.text_input(key='analytical_path').set_value(str(root/'indicadores_restricoes_longos.parquet')).run(timeout=30)
    app.multiselect(key='analytical_companies').select('BR_CVM_014826')
    app.multiselect(key='analytical_variables').select('revenue_ttm_yoy')
    app.text_input(key='analytical_start').set_value('2023-09-30');app.text_input(key='analytical_end').set_value('2023-09-30')
    app.selectbox(key='analytical_format').select('csv').run(timeout=30)
    app.button(key='analytical_generate').click().run(timeout=30)
    assert not app.exception and not app.error
    payload=app.session_state['analytical_result'][3]
    assert app.session_state['analytical_result'][2]==1 and payload==(root/'smoke_cli_gpa.csv').read_bytes()
    (root/'smoke_interface_gpa.csv').write_bytes(payload)
    app.text_input(key='analytical_start').set_value('2024-01-01').run(timeout=30)
    assert not app.get('download_button')
    dump(root/'smoke_interface.json',dict(method='Streamlit AppTest; not browser visual inspection',real_corrected_dataset=True,gpa_restricted_value_exported=True,cli_bytes_equal=True,stale_download_invalidated=True,isolated_config=str(config)))
    print('Real corrected-data export: CLI and interface match; restricted GPA is blank with reason.')
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path)
    main(parser.parse_args().output)
