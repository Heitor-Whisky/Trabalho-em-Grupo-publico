"""Bounded, local CLI/UI verification. Does not execute source extraction."""
import json,sys,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import polars as pl
from streamlit.testing.v1 import AppTest
from marketdata.services.analytical_export import read_analytical


def run(root):
    checks=[]
    for policy in ['A','B']:
        source=root/f'{policy}_release/analytical_long.parquet';dest=root/f'cli_{policy}.parquet'
        subprocess.run([sys.executable,'-B','-X','utf8','-m','marketdata.services.analytical_export',str(source),str(dest),
            '--policy',policy,'--company','BR_CVM_005410','--variable','revenue_ttm','--variable','ebit_ttm',
            '--start','2023-01-01','--end','2023-12-31'],check=True)
        app=AppTest.from_file(str(ROOT/'ui/app_pages/5_exportacao.py'),default_timeout=60)
        app.session_state['export_kind']='Pesquisa: indicadores e componentes'
        app.session_state['analytical_path']=str(source)
        app.run();assert not app.exception
        assert app.selectbox(key='analytical_policy').value==policy
        app.multiselect(key='analytical_companies').set_value(['BR_CVM_005410'])
        app.multiselect(key='analytical_variables').set_value(['revenue_ttm','ebit_ttm'])
        app.text_input(key='analytical_start').set_value('2023-01-01')
        app.text_input(key='analytical_end').set_value('2023-12-31')
        app.button(key='analytical_generate').click().run();assert not app.exception
        result=app.session_state['analytical_result'];actual=pl.read_parquet(dest)
        assert result[2]==8 and result[1].equals(actual)
        checks.append({'policy':policy,'cli_ui_same_rows':8,'policy_explicit':True,'passed':True})
    app=AppTest.from_file(str(ROOT/'ui/app_pages/5_exportacao.py'),default_timeout=60)
    app.session_state['export_kind']='Base documentada (Excel)'
    app.session_state['documented_config']=str(root/'comparison/compartilhamento_config.json')
    app.run();assert not app.exception
    for sheet in ['Cobertura','Restrições','Dicionário','Seleção']:
        app.selectbox(key='documented_sheet').select(sheet).run();assert not app.exception
        assert len(app.dataframe)==1
    checks.append({'documented_ui_preview_sheets':['Cobertura','Restrições','Dicionário','Seleção'],
        'excel_creation':'real CLI shared exporter; UI button delegation tested synthetically',
        'visual_browser_inspection':False,'passed':True})
    (root/'interface_validation.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf8')


if __name__=='__main__':run(Path(sys.argv[1]))
