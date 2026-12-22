"""E5aj: leitura dos trechos XML do FRE baixados do RAD (fre_versoes_rad_20261207), com o sha256 de cada XML conferido contra trechos.csv. Só lê."""
import csv, json, hashlib
import xml.etree.ElementTree as ET
from pathlib import Path

def trechos(rad, doc, sufixo):
    """Registros (dicts folha) do XML <doc>/*<sufixo> do RAD; devolve (arquivo, sha256, [registros]) ou None."""
    rad = Path(rad)
    tre = {r['id_rad']: r for r in csv.DictReader(open(rad / 'trechos.csv', encoding='utf-8'))}
    t, pasta = tre.get(str(doc)), rad / 'trechos' / str(doc)
    if not t or not pasta.exists():
        return None
    out = []
    for f in sorted(pasta.iterdir()):
        if not f.name.endswith(sufixo):
            continue
        b = f.read_bytes(); s = hashlib.sha256(b).hexdigest()
        assert json.loads(t['trechos_sha256']).get(f.name) == s, (doc, f.name)
        regs = []
        for el in ET.fromstring(b).iter():
            kv = {ch.tag: (ch.text or '').strip() for ch in el if len(ch) == 0}
            if len([v for v in kv.values() if v]) >= 3:
                regs.append(kv)
        out.append((f.name, s, t['data_entrega_lista'], regs))
    return out

def literal(kv, fora=('Numero', 'Indicador', 'CodigoTipoUtilizador')):
    return '; '.join(f'{k}={v}' for k, v in kv.items() if v and not k.startswith(fora))
