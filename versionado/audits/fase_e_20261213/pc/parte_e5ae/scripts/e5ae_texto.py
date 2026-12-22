"""Extrai o texto dos PDFs baixados (só leitura; python -I). Uso: e5ae_texto.py <pasta_pdfs> <saida_jsonl>"""
import sys, json, glob, os, logging
logging.disable(logging.WARNING)
import pymupdf
sys.stdout.reconfigure(encoding='utf-8')
P, OUT = sys.argv[1], sys.argv[2]
n = vaz = 0
with open(OUT, 'w', encoding='utf-8') as fo:
    for f in sorted(glob.glob(P + '/*.pdf')):
        try:
            d = pymupdf.open(f); t = "\n".join(pg.get_text() for pg in d); np_ = d.page_count; er = ""
        except Exception as ex:
            t, np_, er = '', 0, type(ex).__name__
        n += 1; vaz += len(t.strip()) < 50
        fo.write(json.dumps(dict(num_protocolo=os.path.basename(f)[:-4], paginas=np_, chars=len(t), erro=er, texto=t), ensure_ascii=False) + '\n')
print('pdfs', n, '| sem texto', vaz)
