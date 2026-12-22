"""Confere as linhas da 016705 aplicadas no head (quantidades e descartes) contra os arquivos: sha256 e trecho (literal; tolerância a acentos e espaços onde o PDF os troca; no XML, sem os espaços entre as tags). Só leitura."""
import sys, csv, re, zipfile, hashlib
from pathlib import Path
from pypdf import PdfReader
sys.stdout.reconfigure(encoding='utf-8')
INS, IPE, RAD = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
asc = lambda s: re.sub(r'[^a-z0-9]', '', ''.join(ch for ch in s.lower() if ord(ch) < 128))
def txt_pdf(p): return ' '.join((pg.extract_text() or '') for pg in PdfReader(str(p)).pages)
for r in csv.DictReader(open(INS / 'quantidades_curadas_2_25.csv', encoding='utf-8', newline='')):
    if r['company_id'] != 'BR_CVM_016705': continue
    p = IPE / f"{r['doc_id']}.pdf"; sh = hashlib.sha256(p.read_bytes()).hexdigest()
    t = re.sub(r'\s+', ' ', txt_pdf(p)); tr = r['trecho_literal']
    t2 = re.sub(r'\s+', ' ', txt_pdf(IPE / '1154367.pdf'))
    print(r['caso'], '| sha256 confere:', sh == r['sha256'], '| url protocolo:', f"numProtocolo={r['doc_id']}&" in r['url'],
          '| trecho literal no 1087964:', tr in t, '| sem acentos e espaços no 1087964:', asc(tr) in asc(t), '| literal no 1154367:', tr in t2)
for r in csv.DictReader(open(INS / 'descartes_curados_2_25.csv', encoding='utf-8', newline='')):
    if r['company_id'] != 'BR_CVM_016705': continue
    m = re.match(r'ITR (\d+) \((\S+?)::(\S+?),', r['evidencia_doc']); z = RAD / m.group(2)
    sh = hashlib.sha256(z.read_bytes()).hexdigest(); x = zipfile.ZipFile(z).read(m.group(3)).decode('utf-8')
    xs = re.sub(r'>\s+<', '><', x)
    print(r['caso'], '| doc', r['doc_id'], '| prova', r['evidencia_disponivel_desde'], '| sha256 do zip confere:', sh == r['sha256'], '| trecho no XML sem espaços entre tags:', r['trecho_literal'] in xs,
          '| literal com espaços:', r['trecho_literal'] in x)
    for k, v in (('1091281', '39e2406f60e7fe4b9a687b51e3fa8359c00b9813523a99372412d2e5e5b3751a'), ('1090853', 'cc30566ae54bfa473f06e7c577f6710191374ae68feedd4ba60c7b359bc9b014')):
        if v in r['motivo'] + r['nota']: print('    sha256 citado de', k, 'confere:', hashlib.sha256((IPE / f'{k}.pdf').read_bytes()).hexdigest() == v)
