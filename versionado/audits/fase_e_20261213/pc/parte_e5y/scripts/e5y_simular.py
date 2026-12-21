"""E5y: simula a regra ANTECIPADO_PELA_QUANTIDADE sobre a tabela de emitidas do CONTROLE (antes da regra), em três variantes:
  A = como o código (primeiro evento da janela; procura o anterior para trás, pulando os que não casam);
  B = só o documento anterior mais recente (o comparador do alinhar_base): se ele já tem a quantidade do documento, não marca;
  C = como B, mas testando cada evento da janela (não só o primeiro).
Não refaz a cascata (o documento marcado não vira comparador dos seguintes). Uso: e5y_simular.py <controle> <saída>"""
import sys, math; from pathlib import Path; from datetime import timedelta as td
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
B, O = Path(sys.argv[1]) / 'dados', Path(sys.argv[2])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(400); pl.Config.set_tbl_rows(200); pl.Config.set_fmt_str_lengths(40)
comp = pl.read_parquet(B / 'eventos_composicao.parquet').with_columns(pl.when(c('classe') == 'ON').then(pl.lit('ON')).otherwise(pl.lit('PN')).alias('especie'))
ev = comp.group_by('company_id', 'especie', 'data_ex').agg(c('razao_composta').sort().mean().alias('razao')).sort('data_ex')
EVS = {}
for r in ev.iter_rows(named=True): EVS.setdefault((r['company_id'], r['especie']), []).append((r['data_ex'], r['razao']))
def cum(ch, d): return sum(math.log(z) for (dx, z) in EVS.get(ch, []) if dx <= d and z)
E = pl.read_parquet(B / 'acoes_docs_emitidas.parquet').sort('data_ref', 'data_pub', maintain_order=True)
out = []
for (cid, esp), g in E.group_by('company_id', 'especie', maintain_order=True):
    ch = (cid, esp); docs = g.to_dicts()
    if ch not in EVS: continue
    for i, x in enumerate(docs):
        if x['base_do_documento'] != 'sem_evento_no_intervalo' or not x['emitidas_no_documento'] or x['emitidas_no_documento'] <= 0: continue
        lim = max(x['data_pub'], x['data_ref'])
        win = [(dx, z) for (dx, z) in EVS[ch] if lim < dx <= lim + td(days=120) and z and abs(math.log(z)) > 0.005]
        if not win: continue
        q = x['emitidas_no_documento']
        cand = [y for y in docs[:i] if x['data_ref'] - td(days=400) <= y['data_ref'] < x['data_ref'] and y['data_pub'] <= x['data_pub'] and y['emitidas'] and y['emitidas'] > 0]
        if not cand: continue
        def yv(y, dx): return y['emitidas'] * math.exp(cum(ch, dx - td(days=1)) - cum(ch, y['data_ref_efetiva'] or y['data_ref']))
        res = {}
        dx, z = win[0]
        for y in reversed(cand):
            v = yv(y, dx)
            if abs(math.log(q / (v * z))) < 0.01 and abs(math.log(q / v)) >= 0.01: res['A'] = (y, dx, z); break
        y = cand[-1]
        v = yv(y, dx)
        if abs(math.log(q / (v * z))) < 0.01 and abs(math.log(q / v)) >= 0.01: res['B'] = (y, dx, z)
        for (dx2, z2) in win:
            v = yv(y, dx2)
            if abs(math.log(q / (v * z2))) < 0.01 and abs(math.log(q / v)) >= 0.01: res['C'] = (y, dx2, z2); break
        if res:
            r0 = next(iter(res.values()))
            out.append(dict(company_id=cid, especie=esp, tipo_doc=x['tipo_doc'], doc_id=str(x['doc_id']), versao=x['versao'], data_ref=x['data_ref'], data_pub=x['data_pub'], q=q,
                            A='A' in res, B='B' in res, C='C' in res, n_eventos_janela=len(win), data_ex=r0[1], razao=r0[2],
                            anterior_A=res['A'][0]['tipo_doc'] + ' ' + str(res['A'][0]['doc_id']) if 'A' in res else None,
                            anterior_mais_recente=cand[-1]['tipo_doc'] + ' ' + str(cand[-1]['doc_id']), q_anterior_mais_recente=cand[-1]['emitidas_no_documento']))
R = pl.DataFrame(out, infer_schema_length=None).sort('company_id', 'especie', 'data_ref'); R.write_csv(O / 'simulacao_variantes.csv')
print(f"### simulação sobre o controle: A {R['A'].sum()} docs/{R.filter(c('A'))['company_id'].n_unique()} cias; B {R['B'].sum()}/{R.filter(c('B'))['company_id'].n_unique()}; C {R['C'].sum()}/{R.filter(c('C'))['company_id'].n_unique()}")
print(R)
