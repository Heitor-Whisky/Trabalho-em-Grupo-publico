import json
import pytest
from marketdata.exporting.metadata import load_catalog,explain_restrictions,export_preview,FIELDS
from marketdata.exporting.documented import build_payload

def test_readable_catalog_is_external_and_reused_in_documented_export(tmp_path):
    row={k:'Texto revisado' for k in FIELDS};row.update(technical='my_variable',label='Minha variável')
    catalog={'indicators':[row],'restrictions':{'missing':{'explanation_pt':'Componente necessário não localizado no recorte.','category':'evidencia_insuficiente'}}}
    p=tmp_path/'catalog.json';p.write_text(json.dumps(catalog),encoding='utf8')
    assert export_preview(p,tmp_path/'preview')['indicators']==1
    config={'workbook':'preview.xlsx','metadata_catalog':'catalog.json','sheets':[{'name':'Dicionário','source':'@metadata','columns':[{'field':'label','label':'Indicador'},{'field':'formula_pt','label':'Fórmula'}]}]}
    c=tmp_path/'config.json';c.write_text(json.dumps(config),encoding='utf8')
    _,payload,sources=build_payload(c)
    assert payload['sheets'][0]['rows']==[['Minha variável','Texto revisado']]
    assert str(p.resolve()) in sources
    explained=explain_restrictions(['missing:account','missing:account','unknown'],catalog)
    assert len(explained)==2 and explained[0]['explanation_reviewed'] and not explained[1]['explanation_reviewed']
    assert explained[0]['code']=='missing:account'

def test_incomplete_human_metadata_is_not_silently_filled_by_error_code(tmp_path):
    p=tmp_path/'c.json';p.write_text(json.dumps({'indicators':[{'technical':'x'}]}),encoding='utf8')
    with pytest.raises(ValueError,match='readable'):load_catalog(p)
