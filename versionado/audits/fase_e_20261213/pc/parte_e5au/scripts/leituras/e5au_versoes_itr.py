"""016705: PL e tesouraria em cada versão dos ITR/DFP de 2023 que existem no PC (coleta do RAD: DadosDocumento.xlsx, XML e trechos; zips da versão 1). Só leitura."""
import sys, re, zipfile, hashlib, io
from pathlib import Path
import openpyxl
sys.stdout.reconfigure(encoding='utf-8')
TR, V1 = Path(sys.argv[1]), Path(sys.argv[2])
sha = lambda b: hashlib.sha256(b).hexdigest()
ALVO = re.compile(r'^(2\.03(\.01|\.02|\.02\.05|\.02\.06|\.04\.09|\.05)?)$')
def xlsx(b, rot):
    wb = openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True)
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            cel = [str(x) if x is not None else '' for x in row]
            if not cel: continue
            if ALVO.match(cel[0].strip()) or any('esourar' in x for x in cel) or any(re.search(r'(?i)a[çc][õo]es.*(preferenciais|ordin)', x) for x in cel[:2]):
                print(f'   [{rot} :: {ws.title}]', ' | '.join(x for x in cel if x)[:260])
for d in ('130585', '130588', '133129', '133130', '133131', '135601'):
    p = TR / d
    if p.exists():
        for f in sorted(p.iterdir()):
            if f.name == 'DadosDocumento.xlsx':
                b = f.read_bytes(); print(f'\n== trechos/{d}/{f.name} sha256 {sha(b)}'); xlsx(b, f.name)
            elif f.name.endswith('ComposicaoCapital_trecho.xml') or f.name.endswith('__cabecalho'):
                b = f.read_bytes(); print(f'== trechos/{d}/{f.name} sha256 {sha(b)[:16]}…:', re.sub(r'\s+', ' ', b.decode('utf-8', 'replace'))[:700])
            elif f.name.endswith('.xml') and f.stat().st_size > 100000:
                b = f.read_bytes(); t = b.decode('utf-8', 'replace'); print(f'== trechos/{d}/{f.name} sha256 {sha(b)}')
                for m in re.finditer(r'(?i)tesour', t):
                    print('   xml …', re.sub(r'\s+', ' ', t[max(0, m.start() - 250): m.end() + 250]))
                    break
                print('   ocorrências de "Tesour":', len(re.findall(r'(?i)tesour', t)), '| 34968050:', t.count('34968050'), '| 34.968.050:', t.count('34.968.050'))
        tes = sorted(p.glob('*ReservasCapitalOpcoesOutorgAcoesTesour_*'))
        if tes:
            vals = [re.sub(r'\s+', ' ', f.read_text('utf-8', 'replace')) for f in tes]
            nz = [v for v in vals if re.search(r'[1-9]', re.sub(r'<[^>]+>', '', v))]
            print(f'   {len(tes)} trechos ReservasCapitalOpcoesOutorgAcoesTesour; com algarismo ≠ 0: {len(nz)}'); [print('     ', v[:200]) for v in nz[:12]]
    z = V1 / f'{d}.zip'
    if z.exists():
        b = z.read_bytes(); print(f'\n== {z.name} sha256 {sha(b)}')
        with zipfile.ZipFile(io.BytesIO(b)) as zz:
            print('   membros:', zz.namelist()[:15])
            for n in zz.namelist():
                if n.lower().endswith('.xlsx'): xlsx(zz.read(n), n)
