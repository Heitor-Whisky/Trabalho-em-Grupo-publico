"""Small real-data CLI/UI equivalence test, without network or global config."""
from pathlib import Path
import io,json,subprocess
from unittest.mock import patch
import polars as pl
from streamlit.testing.v1 import AppTest
from marketdata.services.accounting_controls import export_bundle

OUT=Path('data/exports/mestrado_20260916_200025/painel_validado_v3')
def main():
    source=OUT/('documentos_piloto_originais.parquet' if (OUT/'documentos_piloto_originais.parquet').exists() else 'documentos_originais.parquet');rules=OUT/('correcoes_documentadas_v2.json' if (OUT/'correcoes_documentadas_v2.json').exists() else 'correcoes_documentadas_v1.json');target=OUT/'validacao_cli'
    import sys
    subprocess.run([sys.executable,'-m','marketdata.services.accounting_controls',str(source),str(target),'--rules',str(rules)],check=True)
    raw=source.read_bytes();rulebytes=rules.read_bytes()
    def uploaded(*args,**kwargs):
        return io.BytesIO(raw) if kwargs.get('key')=='controls_source' else io.BytesIO(rulebytes) if kwargs.get('key')=='controls_rules' else None
    with patch('streamlit.file_uploader',side_effect=uploaded):
        app=AppTest.from_file(str(Path('ui/app_pages/9_controles_contabeis.py').resolve())).run(timeout=60)
        app.button(key='controls_run').click().run(timeout=60)
        assert not app.exception and not app.error
        result=app.session_state['controls_result']
        for name in ['accounts','controls','corrections','scale_alerts']:
            assert result[name].equals(pl.read_parquet(target/(name+'.parquet'))),name
        app.selectbox(key='controls_mode').select('latest').run(timeout=60)
        assert not app.get('download_button')
    before={p.name:p.read_bytes() for p in target.glob('*.parquet')}
    export_bundle(source,target,json.loads(rulebytes))
    assert all(p.read_bytes()==before[p.name] for p in target.glob('*.parquet'))
    (OUT/'validacao_interface_cli.json').write_text(json.dumps({'passed':True,'method':'Streamlit AppTest with uploaded real Parquet; no browser visual test','tables_equal':True,'changed_filter_invalidates_download':True,'repeat_export_byte_identical':True},indent=2),encoding='utf8')
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=OUT)
    OUT=parser.parse_args().output;main()
