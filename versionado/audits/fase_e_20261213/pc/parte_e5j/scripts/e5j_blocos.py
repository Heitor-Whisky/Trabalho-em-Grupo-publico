"""E5j: (a) as linhas do RAD com mais de um bloco da mesma espécie e exercício (E5i: 70 em cadeia, 266 somadas sem cadeia): classes diferentes ou repetição, e o que a E5j gravou;
(b) a mesma pergunta nos dados abertos (fre_tesouraria, agrupamento de tesouraria_fre por classe_texto e descrição), e o alcance na tabela r3;
(c) ações sem espécie nos dados abertos, que tesouraria_fre conta como PN; (d) os casos pedidos, linha a linha (r3, e5i, e5j).
Uso: e5j_blocos.py <pacote r3> <pacote e5i> <pacote e5j> <fre_tesouraria.parquet> <trechos do RAD> <rad_blocos_repetidos.csv da E5i> <staging>"""
import json, re, sys
from pathlib import Path
import polars as pl

R, I, N, FT, TR, BR, E = [Path(x) for x in sys.argv[1:8]]
S = E / 'blocos'; S.mkdir(parents=True, exist_ok=True)
c = pl.col
res = {}
TAGS = ('DataFimExercicioSocial', 'CodigoEspecieAcao', 'CodigoClasseAcaoPreferencial', 'CodigoValorMobiliario', 'QuantidadeFisicaSaldoInicial', 'QuantidadeFisicaSaldoFinal')


def blocos(doc):
    out = []
    for p in sorted((TR / str(doc)).glob('*MovimentacaoValoresMobiliariosMantidosTesouraria*')):
        b = p.read_bytes().decode('utf8', 'replace')
        for bl in re.split(r'<MovimentacaoValoresMobiliariosMantidosTesouraria\w*>', b)[1:]:
            out.append({t: (m.group(1).strip() if (m := re.search(rf'<{t}>([^<]*)<', bl)) else None) for t in TAGS})
    return [x for x in out if x['CodigoValorMobiliario'] == '1']


def classifica(bs):
    """bs: lista de (classe, inicial, final)"""
    cadeia = any(a[0] == b[0] and b[1] is not None and b[1] == a[2] for i, a in enumerate(bs) for b in bs[i + 1:])
    inversa = any(a[0] == b[0] and a[2] != b[2] and b[1] is not None and b[2] == a[1] for i, a in enumerate(bs) for b in bs[i + 1:])
    cl = [x[0] for x in bs]
    if len(set(cl)) == len(cl):
        return 'classes_diferentes'
    if len(set(bs)) < len(bs):
        return 'bloco_repetido_igual'
    return 'cadeia_na_ordem' if cadeia else 'cadeia_na_ordem_inversa' if inversa else 'mesma_classe_sem_cadeia'


nm = lambda x: float(x) if x not in (None, '') else None
TN = pl.read_parquet(N / 'dados/acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String), c('data_ref').cast(pl.String))
LE = pl.read_parquet(N / 'dados/acoes_docs_tesouraria_fre_para_leitura.parquet').with_columns(c('doc_id').cast(pl.String), c('data_ref').cast(pl.String))
novo = {(r['doc_id'], r['especie'], r['data_ref']): ('na_entrada', r['tesouraria']) for r in TN.filter(c('tipo_doc') == 'FRE_tesouraria').iter_rows(named=True)}
novo.update({(r['doc_id'], r['especie'], r['data_ref']): ('leitura:' + r['causa_leitura'], r['tesouraria']) for r in LE.iter_rows(named=True)})
old = pl.read_csv(BR, infer_schema_length=None)
cache, linhas = {}, []
for r in old.iter_rows(named=True):
    bs = cache.setdefault(r['doc_id'], blocos(r['doc_id']))
    esp = '1' if r['especie'] == 'ON' else '2'
    x = [(b['CodigoClasseAcaoPreferencial'], nm(b['QuantidadeFisicaSaldoInicial']), nm(b['QuantidadeFisicaSaldoFinal'])) for b in bs
         if b['CodigoEspecieAcao'] == esp and (b['DataFimExercicioSocial'] or '')[:10] == r['data_ref']]
    dest, q = novo.get((str(r['doc_id']), r['especie'], r['data_ref']), ('ausente', None))
    linhas.append({'company_id': r['company_id'], 'doc_id': r['doc_id'], 'especie': r['especie'], 'data_ref': r['data_ref'], 'cadeia_na_e5i': r['encadeia'], 'tipo': classifica(x),
                   'blocos': '; '.join(f'cl {a}: {i} -> {f}' for a, i, f in x), 'e5i': r['tesouraria'], 'e5j': q, 'destino_e5j': dest})
B = pl.DataFrame(linhas, infer_schema_length=None).sort('company_id', 'especie', 'data_ref', 'doc_id')
B.write_csv(S / 'rad_336_linhas.csv')
res['rad'] = B.group_by('cadeia_na_e5i', 'tipo', 'destino_e5j').agg(linhas=pl.len(), companhias=c('company_id').unique().sort().str.slice(-6).str.join(' '), mudou=(c('e5i') != c('e5j')).sum()).sort('cadeia_na_e5i', 'tipo', 'destino_e5j').to_dicts()
res['rad_exemplos'] = B.unique(['company_id', 'especie', 'blocos', 'destino_e5j'], keep='first', maintain_order=True).select('company_id', 'doc_id', 'especie', 'data_ref', 'tipo', 'blocos', 'e5i', 'e5j', 'destino_e5j').to_dicts()

# dados abertos
ft = pl.read_parquet(FT).filter(c('Valor_Mobiliario') == 'Ações').with_row_index('_i')
ft = ft.with_columns(ref=pl.min_horizontal(c('Data_Fim_Exercicio_Social').str.to_date(strict=False), c('data_entrega').str.to_date(strict=False)).cast(pl.String),
                     especie=pl.when(c('Especie_Acao') == 'Ordinária').then(pl.lit('ON')).otherwise(pl.lit('PN')),
                     ini=c('Quantidade_Inicial').str.replace_all(',', '.').cast(pl.Float64, strict=False), fin=c('Quantidade_Final').str.replace_all(',', '.').cast(pl.Float64, strict=False))
g = ['company_id', 'especie', 'ref', 'ano_fre']
ab = []
for k, d in ft.filter(c('ref').is_not_null()).group_by(g, maintain_order=True):
    if d.height < 2:
        continue
    x = [((r['Tipo_Classe_Acao_Preferencial'], r['Descricao_Valor_Mobiliario'], r['Especie_Acao']), r['ini'], r['fin']) for r in d.sort('_i').iter_rows(named=True)]
    ab.append({**dict(zip(g, k)), 'doc_id': d['ID_Documento'][0], 'tipo': classifica(x), 'blocos': '; '.join(f'{a[2]}/{a[0]}/{a[1]}: {i} -> {f}' for a, i, f in x),
               'soma_usada': sum(f or 0 for _, _, f in x)})
A = pl.DataFrame(ab, infer_schema_length=None).sort('tipo', 'company_id', 'ref', 'ano_fre')
A.write_csv(S / 'dados_abertos_blocos_repetidos.csv')
res['dados_abertos'] = A.group_by('tipo').agg(linhas=pl.len(), companhias=c('company_id').unique().sort().str.slice(-6).str.join(' ')).sort('tipo').to_dicts()
res['dados_abertos_casos'] = A.filter(~c('tipo').is_in(['classes_diferentes'])).to_dicts()
caps = {n: pl.read_parquet(p / 'dados/capitalizacao_documental.parquet') for n, p in (('r3', R), ('e5i', I), ('e5j', N))}
alc = []
sus = A.filter(c('tipo').is_in(['cadeia_na_ordem', 'cadeia_na_ordem_inversa', 'bloco_repetido_igual']))
for n, t in caps.items():
    for k in ('ON', 'PN'):
        u = t.with_columns(c(f'tes_doc_{k}').cast(pl.String).alias('doc_id'), c(f'tes_ref_original_{k}').cast(pl.String).alias('ref')) \
            .join(sus.filter(c('especie') == k).select('company_id', 'doc_id', 'ref', 'tipo', 'blocos'), on=['company_id', 'doc_id', 'ref'])
        alc.append(u.select(pl.lit(n).alias('tabela'), pl.lit(k).alias('classe'), 'company_id', 'finalidade', 'ano_mes', 'doc_id', 'ref', 'tipo', c(f'tes_{k}').alias('tes'), c(f'emitidas_{k}').alias('emitidas'), 'me_documental'))
U = pl.concat(alc)
U.write_csv(S / 'dados_abertos_alcance_na_tabela.csv')
res['dados_abertos_alcance'] = U.group_by('tabela', 'company_id', 'classe', 'finalidade', 'tipo').agg(linhas=pl.len(), de=c('ano_mes').min(), ate=c('ano_mes').max(), tes=c('tes').first(), emitidas=c('emitidas').first()).sort('tabela', 'company_id').to_dicts()
se = ft.filter(c('Especie_Acao').is_null() | ~c('Especie_Acao').is_in(['Ordinária', 'Preferencial']))
res['dados_abertos_sem_especie'] = {'linhas': se.height, 'com_saldo': se.filter(c('fin') != 0).height, 'companhias': se.filter(c('fin') != 0)['company_id'].n_unique(), 'valores': se['Especie_Acao'].unique().to_list()}
se.select('company_id', 'ano_fre', 'ID_Documento', 'ref', 'Especie_Acao', 'ini', 'fin').write_csv(S / 'dados_abertos_sem_especie.csv')

# casos
K = ['company_id', 'finalidade', 'ano_mes']
cs = ['017655', '020974', '012793', '021393', '005312', '022551', '020788', '021350', '012653', '024112', '014460', '020575', '006173', '025275']
v = ['me_documental', 'tes_ON', 'tes_PN', 'tes_doc_ON', 'tes_doc_PN', 'estado_PN']
j = caps['r3'].select(K + v)
for n in ('e5i', 'e5j'):
    j = j.join(caps[n].select(K + [c(x).alias(f'{x}_{n}') for x in v]), on=K)
j = j.filter(c('company_id').str.slice(-6).is_in(cs) & pl.any_horizontal([c(x).ne_missing(c(f'{x}_{n}')) for x in v for n in ('e5i', 'e5j')])).sort(K)
j.write_csv(S / 'casos_pedidos.csv')
ig = pl.all_horizontal([c(x).ne_missing(c(f'{x}_e5j')).not_() for x in ('me_documental', 'tes_ON', 'tes_PN')])
res['casos'] = j.group_by('company_id', 'finalidade').agg(linhas_que_mudam_na_e5i_ou_e5j=pl.len(), e5j_igual_a_r3=ig.sum(), e5j_igual_a_e5i=pl.all_horizontal([c(f'{x}_e5i').ne_missing(c(f'{x}_e5j')).not_() for x in ('me_documental', 'tes_ON', 'tes_PN')]).sum(),
                                                          nulos_e5j=c('me_documental_e5j').is_null().sum(), zeros_e5j=(c('me_documental_e5j') == 0).sum()).sort('company_id', 'finalidade').to_dicts()
(S / 'resumo_blocos.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
for k, x in res.items():
    print('###', k)
    for y in (x if isinstance(x, list) else [x]):
        print('  ', json.dumps(y, ensure_ascii=False, default=str)[:420])
