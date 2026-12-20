"""E5q (c): os pacotes que já estão no PC com o número de uma DFP do grupo b trazem a composição do capital? Abre só arquivo presente no disco (os que estão só na nuvem são contados,
não abertos). O leitor é o do e02 (_xml_capital e _capital_de_xml), extraído do código sem alteração.
Uso: e5q_conteudo.py <e02_documentos_acoes.py> <saída da e5q> <nomes_no_disco.txt>"""
import ast, os, re, sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col; src = open(sys.argv[1], encoding='utf-8').read(); O = Path(sys.argv[2])
ns = {}; exec('\n'.join(ast.get_source_segment(src, f) for f in ast.parse(src).body if isinstance(f, ast.FunctionDef) and f.name in ('_xml_capital', '_capital_de_xml')), ns)
class Le: ler_bytes = staticmethod(lambda p: open(p, 'rb').read())
D = pl.read_csv(O / 'documentos_a_buscar.csv', infer_schema_length=0); ids = {r['ID_DOC']: r for r in D.iter_rows(named=True)}; cam = {}
for ln in open(sys.argv[3], encoding='utf-8'):
    s = ln.strip(); n = s.rstrip('/').split('/')[-1]
    for i in re.findall(r'(?<!\d)(\d{4,6})(?=$|\.zip$|_)', n):
        if i in ids: cam.setdefault(i, []).append(s)
out = []
for i, ps in cam.items():
    r = ids[i]; b = {'company_id': r['company_id'], 'ano': r['ano'], 'versao': r['versao'], 'ID_DOC': i, 'n_copias': len(ps)}; st = 'só na nuvem'
    for p in ps:
        if p.endswith('/'): vs = list(Path(p).glob('*.xml')); nuv = any(os.stat(v).st_file_attributes & 0x441000 for v in vs) or not vs
        else: nuv = os.stat(p).st_file_attributes & 0x441000
        if nuv: continue
        try: x = ns['_xml_capital'](Le, Path(p))
        except Exception as e: st = f'erro {type(e).__name__}'; continue
        if not x['codigo_cvm'] or int(x['codigo_cvm']) != int(r['company_id'][-6:]) or x['data_ref'] != r['DT_REFER']: st = 'só demonstrações, sem código nem quadro de capital (formato InfoFinaDFin)' if not x['codigo_cvm'] else f"outro documento ({x['codigo_cvm']}, {x['data_ref']})"; continue
        on = x.get('QuantidadeAcaoOrdinariaCapitalIntegralizado'); st = 'com composição' if on is not None else 'sem composição'
        b |= {'arquivo': p, 'escala': x['escala_declarada'], 'on': on, 'pn': x.get('QuantidadeAcaoPreferencialCapitalIntegralizado'), 'on_tes': x.get('QuantidadeAcaoOrdinariaTesouraria'), 'pn_tes': x.get('QuantidadeAcaoPreferencialTesouraria')}
        if on is not None: break
    out.append(b | {'conteudo': st})
R = pl.DataFrame(out, infer_schema_length=None).sort('company_id', 'ano', 'versao'); R.write_csv(O / 'c_ja_no_pc.csv')
print('documentos com cópia', R.height, '| por conteúdo', R['conteudo'].value_counts().rows()); k = R.filter(c('conteudo') == 'com composição')
print('com composição: documentos', k.height, 'companhia-anos', k.select('company_id', 'ano').n_unique(), 'com tesouraria nas duas espécies', k.filter(c('on_tes').is_not_null() & c('pn_tes').is_not_null()).height)
print('origem', k.with_columns(o=c('arquivo').str.contains('itr_dfp_versao1').replace_strict({True: 'RAD versão 1', False: 'outras pastas'}))['o'].value_counts().rows())
u = k.join(D.select('ID_DOC', 'usada', 'afeta_linha_na'), on='ID_DOC'); print('com linha na capitalização', u.filter(c('usada') == 'true').select('company_id', 'ano').n_unique(), '| afeta linha NA', u.filter(c('afeta_linha_na') == 'true').height)
vt = D.group_by('company_id', 'ano').agg(c('versao').cast(pl.Int64).max().alias('ultima')); print('companhia-anos com todas as versões já no PC', k.group_by('company_id', 'ano').len().join(D.group_by('company_id', 'ano').len(name='tot'), on=['company_id', 'ano']).filter(c('len') == c('tot')).height)
