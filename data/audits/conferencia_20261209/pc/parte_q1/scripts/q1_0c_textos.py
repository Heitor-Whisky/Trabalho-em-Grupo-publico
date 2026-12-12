"""Q1 0c: texto dos pacotes do FRE baixados (dados não confiáveis: zip lido em memória, PDFs dos anexos decodificados em memória e lidos com pypdf,
nada executado). Grava saida/textos/<id_rad>.txt: os XML de capital/direitos/eventos (só o texto) e o texto de cada anexo, com quadro e grupo.
Uso: python -I q1_0c_textos.py <pasta_baixados> <pasta_saida>"""
import base64, html, io, re, sys, zipfile, hashlib
from pathlib import Path
import pypdf
B, S = Path(sys.argv[1]), Path(sys.argv[2]); S.mkdir(parents=True, exist_ok=True)
XML = ['CapitalSocial.xml', 'DireitoClasseEspecieAcao.xml', 'DesdobramentoGrupamentoBonificacao.xml', 'AumentoCapitalEmissor.xml', 'ReducaoCapitalEmissor.xml',
       'OutrosValoresMobiliariosEmitidos.xml', 'DistribuicaoCapitalSocial.xml', 'CotacaoValoresMobiliarios.xml', 'FormularioReferencia.xml']
def dec(b):
    for e in ('utf-8', 'cp1252'):
        try: return b.decode(e)
        except UnicodeDecodeError: pass
    return b.decode('latin-1')
def limpa(t):
    t = html.unescape(html.unescape(t)); t = re.sub(r'<([A-Za-z]+)>([^<]*)</\1>', lambda m: f'{m.group(1)}={m.group(2).strip()}' if m.group(2).strip() not in ('', '0', 'false', '0001-01-01T00:00:00', '0.000000') else '', t)
    t = re.sub(r'<[^>]{0,300}>', ' ', t); t = re.sub(r'[ \t\r\f\v]+', ' ', t); return re.sub(r'\n\s*\n+', '\n', t)
for f in sorted(B.glob('*.zip'), key=lambda p: int(p.stem)):
    out = [f'### pacote {f.stem} sha256 {hashlib.sha256(f.read_bytes()).hexdigest()}']
    z = zipfile.ZipFile(f)
    for n in z.namelist():
        if not n.lower().endswith('.fre'): continue
        fz = zipfile.ZipFile(io.BytesIO(z.read(n)))
        nomes = fz.namelist()
        for x in XML:
            if x in nomes: out.append(f'\n===== {n}!{x}\n' + limpa(dec(fz.read(x))))
        if 'AnexoDocumento.xml' in nomes:
            t = fz.read('AnexoDocumento.xml')
            for m in re.finditer(rb'<AnexoDocumento>(.*?)</AnexoDocumento>', t, re.S):
                a = m.group(1); g = lambda k: (re.search(rb'<' + k + rb'>([^<]*)<', a) or [b'', b''])[1].decode('latin-1')
                pdf = re.search(rb'<ImagemObjetoArquivoPdf>([^<]*)<', a)
                txt = ''
                if pdf and pdf.group(1).strip():
                    try:
                        r = pypdf.PdfReader(io.BytesIO(base64.b64decode(pdf.group(1))))
                        txt = '\n'.join((p.extract_text() or '') for p in r.pages)
                    except Exception as e:
                        txt = f'[erro ao ler o PDF: {type(e).__name__}]'
                out.append(f"\n===== anexo grupo={g(b'NumeroGrupoRelacionado')} quadro={g(b'NumeroQuadroRelacionado')} campo={g(b'NumeroCampoRelacionado')} arquivo={g(b'NomeArquivoPdf').split(chr(92))[-1]}\n{txt}")
    (S / f'{f.stem}.txt').write_text('\n'.join(out), encoding='utf-8')
    print(f.stem, sum(len(o) for o in out), flush=True)
