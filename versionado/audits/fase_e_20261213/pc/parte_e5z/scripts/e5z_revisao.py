"""E5z, revisão do complemento. Uso: e5z_revisao.py <pacote> <saída>
(a) as três cláusulas propostas como detector, no corte (só o que já estava entregue); resultado para os casos citados e contagem.
(b) detector em cadeia: a espécie corrigida do documento anterior é a referência; posições trocadas e linhas.
(a') emitidas dos primeiros FRE de 020028, 021180 e 022365: fluxos, quantidade impossível, descartados.
(d) as 83 posições por companhia, e as versões RAD dos documentos que as linhas usam."""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
P = Path(sys.argv[1]); B, O = P / 'dados', Path(sys.argv[2]); O.mkdir(parents=True, exist_ok=True)
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(320); pl.Config.set_tbl_rows(150); pl.Config.set_fmt_str_lengths(40)
def p(t, x): print('\n###', t); print(x)
CAP = pl.read_parquet(B / 'capitalizacao_documental.parquet'); T = pl.read_parquet(B / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String)); E = pl.read_parquet(B / 'acoes_docs_emitidas.parquet').with_columns(c('doc_id').cast(pl.String))
# ---------- (a)
I = T.filter(c('tipo_doc').is_in(['ITR', 'DFP']), c('tesouraria').is_not_null()).join(E.select('company_id', 'especie', 'doc_id', 'data_ref', c('emitidas').alias('emit')), on=['company_id', 'especie', 'doc_id', 'data_ref'], how='left')
Tk = T.filter(c('tesouraria').is_not_null()).select('company_id', 'especie', 'doc_id', 'tipo_doc', 'data_ref', 'data_pub', 'tesouraria')
out = []
def ok(a, b): return a is not None and b is not None and b != 0 and abs(a / b - 1) < 0.01
for r in I.iter_rows(named=True):
    known = Tk.filter(c('company_id') == r['company_id'], c('especie') == r['especie'], c('data_pub') <= r['data_pub'], c('doc_id') != r['doc_id'])
    same = known.filter(c('data_ref') == r['data_ref'])['tesouraria'].to_list()
    prev = known.filter(c('data_ref') < r['data_ref']).sort('data_ref', 'data_pub').tail(1).to_dicts()
    pv = prev[0]['tesouraria'] if prev else None
    q = r['tesouraria']; bruto = q / 1000 if r['escala_corrigida_x1000'] else q
    frac = q / r['emit'] if r['emit'] else None
    c1 = bool(r['escala_corrigida_x1000']) and any(ok(bruto, s) for s in same) and not any(ok(q, s) for s in same)
    c2 = bool(r['escala_corrigida_x1000']) and not c1 and pv not in (None, 0) and q / pv > 10 and ok(bruto, pv)
    concilia = any(ok(q, s) for s in same) or ok(q, pv)
    novo = pv is None or q > pv * 1.01
    c3 = not (c1 or c2) and frac is not None and frac > 0.10 and novo and not concilia
    out.append({'company_id': r['company_id'], 'especie': r['especie'], 'tipo_doc': r['tipo_doc'], 'doc_id': r['doc_id'], 'data_ref': r['data_ref'], 'data_pub': r['data_pub'], 'tes': q, 'bruto': bruto,
                'x1000': r['escala_corrigida_x1000'], 'emit': r['emit'], 'frac': frac, 'anterior': pv, 'mesma_data': same[:3] if same else None, 'c1': c1, 'c2': c2, 'c3_na': c3})
A = pl.DataFrame(out, infer_schema_length=None).with_columns(c('mesma_data').cast(pl.List(pl.String)).list.join(';'))
A.write_csv(O / 'a_regras_simuladas.csv')
casos = ['BR_CVM_006505', 'BR_CVM_019615', 'BR_CVM_027910', 'BR_CVM_013986', 'BR_CVM_011312', 'BR_CVM_002429', 'BR_CVM_006173', 'BR_CVM_004170', 'BR_CVM_008451', 'BR_CVM_022365']
p('(a) casos citados: posições com alguma cláusula ou fração > 10%', A.filter(c('company_id').is_in(casos), c('c1') | c('c2') | c('c3_na') | (c('frac') > 0.10)).drop('emit').sort('company_id', 'data_ref'))
p('(a) contagem por cláusula', A.select(c('c1').sum(), c('c2').sum(), c('c3_na').sum(), (c('frac') > 0.10).sum().alias('frac_acima_10')))
lin = pl.concat([CAP.select('company_id', 'finalidade', 'ano_mes', pl.lit(k).alias('especie'), c(f'tes_doc_{k}').cast(pl.String).alias('doc_id'), c(f'tes_ref_{k}').alias('data_ref')) for k in ('ON', 'PN')])
AL = A.filter(c('c1') | c('c2') | c('c3_na')).join(lin, on=['company_id', 'especie', 'doc_id', 'data_ref'])
p('(a) posições marcadas, com linhas', A.filter(c('c1') | c('c2') | c('c3_na')).join(AL.group_by('company_id', 'especie', 'doc_id').agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')), on=['company_id', 'especie', 'doc_id'], how='left').drop('emit', 'mesma_data').sort('company_id', 'data_ref'))
# ---------- (b) cadeia
W = I.select('company_id', 'doc_id', 'data_ref', 'data_pub', 'especie', 'tesouraria').pivot(on='especie', index=['company_id', 'doc_id', 'data_ref', 'data_pub'], values='tesouraria', aggregate_function='first').sort('company_id', 'data_pub', 'data_ref', 'doc_id')
def casa(a, b, tol): return a and b and any(abs(a / (b * k) - 1) < tol for k in (1, 1000, 0.001))
res = []
for tol in (0.01, 0.02):
    for cid, g in W.group_by('company_id', maintain_order=True):
        ant = None
        for r in g.iter_rows(named=True):
            on, pn = r.get('ON') or 0, r.get('PN') or 0; troca = None
            if ant is not None:
                if on > 0 and pn == 0 and ant[1] > 0 and ant[0] == 0 and casa(on, ant[1], tol): troca = 'ON->PN'
                elif pn > 0 and on == 0 and ant[0] > 0 and ant[1] == 0 and casa(pn, ant[0], tol): troca = 'PN->ON'
            cor = (0, on) if troca == 'ON->PN' else (pn, 0) if troca == 'PN->ON' else (on, pn)
            if troca: res.append({'tol': tol, 'company_id': cid[0], 'doc_id': r['doc_id'], 'data_ref': r['data_ref'], 'data_pub': r['data_pub'], 'ON_bruto': on, 'PN_bruto': pn, 'troca': troca, 'ON_cor': cor[0], 'PN_cor': cor[1]})
            ant = cor
R = pl.DataFrame(res)
lin2 = pl.concat([CAP.select('company_id', 'finalidade', 'ano_mes', c(f'tes_doc_{k}').cast(pl.String).alias('doc_id'), c(f'tes_{k}').alias('tes'), c(f'emitidas_{k}').alias('emit'), pl.lit(k).alias('esp')) for k in ('ON', 'PN')])
RL = R.join(lin2, on=['company_id', 'doc_id'])
p('(b) cadeia: posições trocadas', R.sort('tol', 'company_id', 'data_pub'))
p('(b) cadeia: contagem', R.group_by('tol').agg(pl.len().alias('posicoes'), c('company_id').n_unique().alias('cias')).join(RL.group_by('tol').agg(pl.struct('company_id', 'finalidade', 'ano_mes').n_unique().alias('linhas')), on='tol').sort('tol'))
R.write_csv(O / 'b_cadeia.csv')
# ---------- (a') emitidas antigas
cias = ['BR_CVM_020028', 'BR_CVM_021180', 'BR_CVM_022365']
for nome in ('acoes_docs_fluxos', 'acoes_docs_quantidade_impossivel', 'acoes_docs_descartados', 'acoes_docs_arquivados', 'escala_arbitrada', 'reconciliacao_quantidades'):
    X = pl.read_parquet(B / f'{nome}.parquet')
    if 'company_id' in X.columns:
        X = X.filter(c('company_id').is_in(cias))
        for dc in ('data_ref', 'data', 'data_evento', 'data_pub'):
            if dc in X.columns and X[dc].dtype in (pl.Date, pl.Datetime): X = X.filter(c(dc) <= pl.date(2013, 12, 31)); break
        p(f"(a') {nome}: {X.height} linhas; colunas {X.columns[:25]}", X.head(40))
# ---------- (d)
F = pl.read_parquet(P / 'camada_dados/dados/fre_tesouraria.parquet').filter(c('Valor_Mobiliario') == 'Ações').with_columns(c('ID_Documento').cast(pl.String).alias('doc_id'), fim=c('Data_Fim_Exercicio_Social').str.to_date(strict=False), ent=c('data_entrega').str.to_date(strict=False), ano=c('ano_fre').cast(pl.Int64))
u = F.group_by('doc_id').agg(c('fim').max().alias('ult'))
C83 = F.join(u, on='doc_id').filter((c('fim').dt.year() == c('ano')) | (c('fim') > c('ent')))
C83.write_csv(O / 'd_83_posicoes.csv')
p('(d) 83 por companhia', C83.group_by('company_id').agg(pl.len().alias('linhas'), c('doc_id').unique().sort().alias('docs'), c('ano').unique().sort().alias('anos')).sort('company_id'))
V = pl.read_parquet(B / 'acoes_docs_versoes_rad.parquet'); print('colunas versoes_rad', V.columns, V.height)
d = pl.read_csv(sys.argv[3], infer_schema_length=0) if len(sys.argv) > 3 else None
if d is not None:
    pos = d.select('company_id', 'doc_id', 'outro_doc').unique()
    ids = set(pos['doc_id'].to_list()) | set(x for x in pos['outro_doc'].to_list() if x)
    idc = [x for x in V.columns if 'doc' in x.lower() or 'id' in x.lower()]
    print('colunas candidatas', idc)
    for col in idc:
        try: m = V.filter(c(col).cast(pl.String).is_in(list(ids)))
        except Exception: continue
        if m.height: p(f'(d) versoes_rad por {col}: {m.height}', m.head(60))
    p('(d) versoes_rad das companhias das linhas', V.filter(c('company_id').is_in(pos['company_id'].unique().to_list())).head(80) if 'company_id' in V.columns else V.head(5))
