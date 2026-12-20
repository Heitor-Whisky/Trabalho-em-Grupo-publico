"""E5i (passos 2 e 5): compara a saída da cadeia com TESOURARIA_POSICAO_MAIS_RECENTE (cópia ff3_pacote_v2_25_e5i_r3, --desde e02) com a referência (a r3, a 2.25 final do PR 103, mesmo código sem a chave).
(a) toda tabela de dados/ regravada pela rodada: igual ou não à definitiva (controle: o que a chave não toca não pode mudar);
(b) capitalizacao_documental linha a linha (chave company_id, ano_mes, finalidade): colunas que mudam, agrupadas em tesouraria / derivadas da quantidade / outras;
    efeito em me_documental por faixa e agregado;
(c) linhas de tesouraria que o e02 gerou do RAD (versões, companhias, classes, referências).
Uso: python -I e5i_comparar.py <dados definitiva> <dados e5i> <lista.csv do RAD> <pasta de saída>"""
import hashlib, json, sys
from pathlib import Path
import polars as pl
c = pl.col
O, N, LISTA, S = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
S.mkdir(parents=True, exist_ok=True)
res = {}

# (a) tabelas
tab = []
for f in sorted(N.glob('*.parquet')):
    o = O / f.name
    if not o.exists():   # E5j: tabela que só a rodada nova grava (acoes_docs_tesouraria_fre_para_leitura)
        tab.append({'tabela': f.stem, 'linhas_def': None, 'linhas_e5i': pl.scan_parquet(f).select(pl.len()).collect().item(), 'igual': False, 'so_na_e5i': None, 'so_na_definitiva': None, 'regravada': True})
        continue
    # bytes iguais dispensam a leitura (as tabelas diárias, lidas e ordenadas, passam do teto de 4 GB)
    if hashlib.sha256(o.read_bytes()).digest() == hashlib.sha256(f.read_bytes()).digest():
        n_ = pl.scan_parquet(f).select(pl.len()).collect().item()
        tab.append({'tabela': f.stem, 'linhas_def': n_, 'linhas_e5i': n_, 'igual': True, 'so_na_e5i': None, 'so_na_definitiva': None,
                    'regravada': f.stat().st_mtime > o.stat().st_mtime + 1})
        continue
    a, b = pl.read_parquet(o), pl.read_parquet(f)
    igual = a.equals(b) or (a.columns == b.columns and a.height == b.height and a.sort(a.columns, nulls_last=True).equals(b.sort(b.columns, nulls_last=True)))
    so_n = so_o = None
    if not igual and a.columns == b.columns:
        so_n = b.join(a, on=a.columns, how='anti', nulls_equal=True).height
        so_o = a.join(b, on=a.columns, how='anti', nulls_equal=True).height
    tab.append({'tabela': f.stem, 'linhas_def': a.height, 'linhas_e5i': b.height, 'igual': igual, 'so_na_e5i': so_n, 'so_na_definitiva': so_o,
                'regravada': f.stat().st_mtime > o.stat().st_mtime + 1})
T = pl.DataFrame(tab, infer_schema_length=None)
T.write_csv(S / 'tabelas_comparadas.csv')
res['tabelas'] = {'total': T.height, 'iguais': T.filter(c('igual')).height, 'diferentes': T.filter(~c('igual'))['tabela'].to_list()}

# (b) capitalizacao_documental
K = ['company_id', 'ano_mes', 'finalidade']
a = pl.read_parquet(O / 'capitalizacao_documental.parquet')
b = pl.read_parquet(N / 'capitalizacao_documental.parquet')
res['capitalizacao_linhas'] = {'definitiva': a.height, 'e5i': b.height, 'so_na_e5i': b.join(a, on=K, how='anti').height, 'so_na_definitiva': a.join(b, on=K, how='anti').height}
j = a.join(b, on=K, how='inner', suffix='__n')
cols = [x for x in a.columns if x not in K]


def difere(x):
    o_, n_ = c(x), c(x + '__n')
    if a.schema[x] in (pl.Float64, pl.Float32):
        return (o_.is_null() != n_.is_null()) | ((o_ - n_).abs() > 1e-9 * pl.max_horizontal(o_.abs(), n_.abs(), pl.lit(1.0))).fill_null(False)
    return (o_.is_null() != n_.is_null()) | (o_.cast(pl.String) != n_.cast(pl.String)).fill_null(False)


def grupo(x):
    if x.startswith(('tes_', 'tesouraria_', 'sem_tes', 'circ_', 'n_mov_nao_comprovados', 'mov_nao_comprovado', 'tipos_mov_nao_comprovados')) or x in ('sem_tesouraria_publicada', 'motivo_incerteza_tesouraria'):
        return 'tesouraria'
    if x.startswith(('q_', 'me_', 'estado_', 'estimada_')) or x in ('me_documental', 'me_reconstruida', 'quantidade_comprovada_completa', 'classe_sem_preco_valida', 'pn_sem_divisao_publicada'):
        return 'derivada_da_quantidade'
    return 'outra'


flags = j.select(*K, *[difere(x).alias(x) for x in cols])
porcol = [{'coluna': x, 'grupo': grupo(x), 'linhas': flags[x].sum()} for x in cols]
PC = pl.DataFrame(porcol).filter(c('linhas') > 0).sort('linhas', descending=True)
PC.write_csv(S / 'colunas_que_mudam.csv')
res['colunas_que_mudam'] = {f"{r['grupo']}:{r['coluna']}": r['linhas'] for r in PC.iter_rows(named=True)}
mud = flags.filter(pl.any_horizontal([c(x) for x in cols]))
fora = [x for x in cols if grupo(x) == 'outra']
mud = mud.with_columns(pl.concat_str([pl.when(c(x)).then(pl.lit(x)) for x in cols], separator=';', ignore_nulls=True).alias('colunas'),
                       pl.any_horizontal([c(x) for x in fora]).alias('muda_fora_da_tesouraria') if fora else pl.lit(False).alias('muda_fora_da_tesouraria'))
L = mud.select(*K, 'colunas', 'muda_fora_da_tesouraria').join(j.select(*K, *[x for x in ('me_documental', 'me_documental__n', 'tes_ON', 'tes_ON__n', 'tes_PN', 'tes_PN__n',
                                                                                              'tes_doc_ON', 'tes_doc_ON__n', 'tes_doc_PN', 'tes_doc_PN__n', 'tes_ref_original_ON',
                                                                                              'tes_ref_original_ON__n', 'tes_ref_original_PN', 'tes_ref_original_PN__n',
                                                                                              'q_ON', 'q_ON__n', 'q_PN', 'q_PN__n')]), on=K)
L = L.with_columns(pl.when(c('me_documental') > 0).then((c('me_documental__n') / c('me_documental') - 1) * 100).otherwise(None).alias('efeito_pct'), (c('me_documental__n') - c('me_documental')).alias('efeito_rs'))
L.write_csv(S / 'linhas_que_mudam.csv')
for fin in sorted(L['finalidade'].unique().to_list()):
    x = L.filter(c('finalidade') == fin)
    e = x['efeito_pct'].abs()
    res[f'mudancas_{fin}'] = {
        'linhas': x.height, 'companhias': x['company_id'].n_unique(),
        'linhas_que_mudam_fora_da_tesouraria': x.filter(c('muda_fora_da_tesouraria')).height,
        'faixas_efeito_me_documental': {'zero': int((e == 0).sum()), '<0,1%': int(((e > 0) & (e < 0.1)).sum()), '0,1-1%': int(((e >= 0.1) & (e < 1)).sum()),
                                        '1-5%': int(((e >= 1) & (e < 5)).sum()), '>5%': int((e >= 5).sum()), 'sem_valor': int(e.is_null().sum())},
        'companhias_>5%': x.filter(c('efeito_pct').abs() >= 5)['company_id'].n_unique(),
        'efeito_agregado_rs_bi': round(x['efeito_rs'].sum() / 1e9, 3), 'me_documental_dessas_linhas_rs_bi': round(x.filter(c('efeito_rs').is_not_null())['me_documental'].sum() / 1e9, 1),
        'efeito_medio_abs_pct': round(e.mean(), 3) if x.height else None,
        'por_ano': dict(x.group_by(c('ano_mes').str.slice(0, 4)).len().sort('ano_mes').iter_rows())}
    if fin == 'mensal':
        res['mensal_efeito_agregado_pct'] = round(x['efeito_rs'].sum() / x.filter(c('efeito_rs').is_not_null())['me_documental'].sum() * 100, 4)

# (c) linhas do RAD
ta, tb = pl.read_parquet(O / 'acoes_docs_tesouraria.parquet'), pl.read_parquet(N / 'acoes_docs_tesouraria.parquet')
novas = tb.join(ta, on=ta.columns, how='anti', nulls_equal=True)
lista = pl.read_csv(LISTA, infer_schema_length=0)
rad = novas.filter(c('doc_id').is_in(lista['id_rad'].to_list()))
fre_rad_lista = lista.filter(c('tipo_doc') == 'FRE')
res['linhas_de_tesouraria_do_rad'] = {
    'linhas_novas_em_acoes_docs_tesouraria': novas.height, 'linhas_que_sairam': ta.join(tb, on=ta.columns, how='anti', nulls_equal=True).height,
    'novas_por_tipo_doc': dict(novas.group_by('tipo_doc').len().iter_rows()),
    'do_rad_linhas': rad.height, 'versoes_fre_do_rad_com_linha': rad['doc_id'].n_unique(), 'fre_na_lista_do_rad': fre_rad_lista.height,
    'companhias': rad['company_id'].n_unique(), 'classes_empresa_especie': rad.select('company_id', 'especie').n_unique(),
    'referencias_distintas': rad['data_ref'].n_unique(), 'referencias_fim_de_exercicio': rad.filter((c('data_ref').dt.month() == 12) & (c('data_ref').dt.day() == 31)).height,
    'referencias_intra_ano': rad.filter(~((c('data_ref').dt.month() == 12) & (c('data_ref').dt.day() == 31))).height,
    'por_ano_da_entrega': dict(rad.group_by(c('data_pub').dt.year().cast(pl.String)).len().sort('data_pub').iter_rows())}
rad.write_csv(S / 'tesouraria_do_rad_gerada.csv')
json.dump(res, open(S / 'resumo_comparacao.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1, default=str)
print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
