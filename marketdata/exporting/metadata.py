"""Readable, externally curated metadata and restriction explanations for exports."""
import argparse,json,html
from pathlib import Path
import polars as pl

FIELDS=('technical','label','definition_pt','formula_pt','unit_pt','period_pt','components_pt','scope_pt','unavailable_pt')

def load_catalog(path):
    obj=json.loads(Path(path).read_text(encoding='utf8'))
    rows=obj['indicators'];seen=set();labels=set()
    for row in rows:
        if any(not isinstance(row.get(k),str) or not row[k].strip() for k in FIELDS):
            raise ValueError('Every indicator requires explicit readable definition, formula, units, period, components, scope and restrictions')
        if row['technical'] in seen or row['label'] in labels:raise ValueError('Duplicate technical name or readable label')
        seen.add(row['technical']);labels.add(row['label'])
    return obj

def explain_restrictions(codes,catalog):
    """Keep codes separate; do not claim absent components are proven source absence."""
    rules=catalog.get('restrictions',{})
    result=[]
    for code in sorted(set(codes or [])):
        entry=rules.get(code) or rules.get(code.split(':',1)[0])
        result.append({'code':code,'explanation_pt':entry['explanation_pt'] if entry else
            'O controle registrado ainda não possui explicação revisada neste catálogo. O valor permanece indisponível; consultar a evidência técnica associada.',
            'category':entry.get('category','evidencia_insuficiente') if entry else 'explicacao_pendente','explanation_reviewed':bool(entry)})
    return result

def export_preview(catalog_path,output):
    catalog=load_catalog(catalog_path);output=Path(output);output.mkdir(parents=True,exist_ok=True)
    frame=pl.DataFrame(catalog['indicators'],infer_schema_length=None)
    frame.write_parquet(output/'dicionario_previa.parquet')
    frame.write_csv(output/'dicionario_previa.csv')
    sections=[]
    for r in catalog['indicators']:
        items=[('Definição',r['definition_pt']),('Fórmula',r['formula_pt']),('Unidade',r['unit_pt']),('Período',r['period_pt']),
               ('Componentes',r['components_pt']),('Abrangência',r['scope_pt']),('Por que pode estar indisponível',r['unavailable_pt'])]
        sections.append('<details><summary>'+html.escape(r['label'])+'</summary><dl>'+''.join('<dt>'+html.escape(k)+'</dt><dd>'+html.escape(v)+'</dd>' for k,v in items)+
            '</dl><p class="technical">Identificador técnico: '+html.escape(r['technical'])+'</p></details>')
    text='''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Dicionário de indicadores — prévia</title>
<style>body{font:16px/1.5 system-ui;max-width:1040px;margin:36px auto;padding:0 24px;color:#20384c;background:#fafbfc}details{background:white;border:1px solid #dce3ea;border-radius:6px;margin:10px 0;padding:14px}summary{font-weight:650;cursor:pointer}dt{font-weight:650;margin-top:12px}dd{margin:3px 0}.technical{color:#546577;font-size:13px}input{padding:10px;width:95%;margin:16px 0}</style>
<h1>Dicionário de indicadores</h1><p>Prévia de metadados. Não altera valores nem o Excel v5. As variantes permanecem separadas; ausência não significa zero.</p>
<input id="query" placeholder="Buscar indicador ou componente" aria-label="Buscar indicador"><main>'''+''.join(sections)+'''</main>
<script>document.querySelector('#query').addEventListener('input',e=>{let q=e.target.value.toLocaleLowerCase('pt-BR');for(let d of document.querySelectorAll('details'))d.hidden=!d.textContent.toLocaleLowerCase('pt-BR').includes(q)});</script></html>'''
    (output/'DICIONARIO_PREVIA.html').write_text(text,encoding='utf8')
    return {'indicators':len(frame),'files':['dicionario_previa.parquet','dicionario_previa.csv','DICIONARIO_PREVIA.html']}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('catalog');p.add_argument('--output',required=True)
    a=p.parse_args();print(json.dumps(export_preview(a.catalog,a.output),ensure_ascii=False))
if __name__=='__main__':main()
