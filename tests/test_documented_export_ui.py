import json
from pathlib import Path
from streamlit.testing.v1 import AppTest
from marketdata.utils.files import compute_file_sha256


def test_ui_documented_preview_uses_shared_exporter_and_invalidates_download(tmp_path, monkeypatch):
    import ui.documented_export as page
    source=tmp_path/'rows.json';source.write_text(json.dumps([{'policy':'A','value':None},{'policy':'B','value':1}]))
    config=tmp_path/'config.json';config.write_text(json.dumps({'workbook':'out.xlsx','sheets':[{
        'name':'Cobertura','source':'rows.json','columns':[{'field':'policy','label':'Política'}, {'field':'value','label':'Valor'}]}]}))
    calls=[]
    def export(path, **kwargs):
        calls.append((path,kwargs));dest=Path(kwargs['destination']);dest.write_bytes(b'test only')
        return {'output_hash':compute_file_sha256(dest)}
    monkeypatch.setattr(page,'export_documented',export)
    at=AppTest.from_string('from ui.documented_export import render_documented_export\nrender_documented_export()',default_timeout=20).run()
    at.text_input(key='documented_config').set_value(str(config)).run()
    assert not at.exception and len(at.dataframe)==1
    assert at.dataframe[0].value['Valor'].isna().sum()==1
    at.button(key='documented_generate').click().run()
    assert len(calls)==1 and calls[0][0]==str(config)
    assert len(at.get('download_button'))==1
    at.text_input(key='documented_destination').set_value(str(tmp_path/'new.xlsx')).run()
    assert len(at.get('download_button'))==0


def test_ui_documented_invalid_config_is_explicit(tmp_path):
    config=tmp_path/'bad.json';config.write_text('{}')
    at=AppTest.from_string('from ui.documented_export import render_documented_export\nrender_documented_export()',default_timeout=20).run()
    at.text_input(key='documented_config').set_value(str(config)).run()
    assert not at.exception and len(at.error)==1
