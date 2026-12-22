"""E5ai item E: quadros 17.1, 17.2 e 17.3 de FRE baixados do RAD (trechos em fre_versoes_rad_20261207), um registro por linha; sha256 do XML conferido contra trechos.csv.
Só lê XML. Uso: python -I e5ai_fre_rad.py <rad_dir> <saida_csv> <doc_id> [<doc_id> ...]"""
import sys, csv, json, hashlib
import xml.etree.ElementTree as ET
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
RAD, OUT, DOCS = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
tre = {r['id_rad']: r for r in csv.DictReader(open(RAD / 'trechos.csv', encoding='utf-8'))}
QUAD = {'fre__CapitalSocial.xml': '17.1', 'fre__AumentoCapitalEmissor.xml': '17.2', 'fre__DesdobramentoGrupamentoBonificacao.xml': '17.3', 'InformacoesCapitalSocial_1': '17.1'}
rows = []
for doc in DOCS:
    t = tre.get(doc); pasta = RAD / 'trechos' / doc
    if not t or not pasta.exists():
        print(doc, 'NAO_LOCALIZADO'); continue
    for f in sorted(pasta.iterdir()):
        q = next((v for k, v in QUAD.items() if f.name.endswith(k)), None)
        if not q: continue
        b = f.read_bytes(); s = hashlib.sha256(b).hexdigest()
        assert json.loads(t['trechos_sha256']).get(f.name) == s, (doc, f.name)
        for el in ET.fromstring(b).iter():
            kv = {ch.tag: (ch.text or '').strip() for ch in el if len(ch) == 0}
            if any(k.startswith(('Quantidade', 'Qtd')) for k in kv) and any(k in kv for k in ('CodigoTipoCapital', 'TipoCapital', 'DataAprovacao', 'DataEmissao', 'DataDeliberacao')):
                lit = '; '.join(f'{k}={v}' for k, v in kv.items() if v and not k.startswith(('Numero', 'Indicador', 'CodigoTipoUtilizador')))
                rows.append({'doc_id': doc, 'entrega': t['data_entrega_lista'], 'quadro': q, 'arquivo': f.name, 'sha256_xml': s, 'trecho_literal': lit})
                print(doc, t['data_entrega_lista'], q, lit[:300])
with open(OUT, 'w', newline='', encoding='utf-8') as fo:
    w = csv.DictWriter(fo, ['doc_id', 'entrega', 'quadro', 'arquivo', 'sha256_xml', 'trecho_literal']); w.writeheader(); w.writerows(rows)
