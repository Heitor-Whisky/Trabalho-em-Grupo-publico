"""E5av (3): capitalização da regra nova de vizinhança contra o controle. Só leitura. Adaptado do e5au_comparar.py (seções 1 a 4).
1) tabelas parquet de dados/ e camada_dados/dados/: iguais ou não (ordenadas) entre <pacote_a> e <pacote_b>;
2) capitalizacao_documental: linhas que mudam, com documento (tipo, doc, versão, entrega) e emitidas por espécie, me_documental antes e depois e a razão novo/antigo;
3) NA novas e NA que somem, com causa_sem_valor;
4) alertas (me_documental contra mktcap_serie_v2, limite 2,0), antes e depois, e os que somem e os novos.
Uso: e5av_comparar.py <pacote_a> <pacote_b> <saida> <rótulo> [so_tabelas]"""
import sys, os, hashlib
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(400); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(320); pl.Config.set_fmt_str_lengths(80); pl.Config.set_fmt_float("full")
c = pl.col
PA, PB, OUT, ROT = sys.argv[1:5]; os.makedirs(OUT, exist_ok=True)
K = ['company_id', 'ano_mes', 'finalidade']; LIM = 2.0
print('comparação', ROT, '|', PA, '->', PB)
print('\n### 1. tabelas')
n_ig = n_dif = 0
for sub in ('dados', 'camada_dados/dados'):
    for f in sorted(Path(PA, sub).glob('*.parquet')):
        g = Path(PB, sub, f.name)
        if not g.exists(): print(f'  {sub}/{f.name}: só em a'); continue
        if hashlib.sha256(f.read_bytes()).digest() == hashlib.sha256(g.read_bytes()).digest(): n_ig += 1; continue
        if f.stat().st_size > 20e6: print(f'  {sub}/{f.name}: bytes diferentes ({f.stat().st_size/1e6:.0f} MB, grande: não ordenado aqui)'); n_dif += 1; continue
        a, b = pl.read_parquet(f), pl.read_parquet(g)
        if a.columns != b.columns or a.height != b.height:
            print(f'  {sub}/{f.name}: DIFERE (linhas {a.height} -> {b.height}, colunas iguais {a.columns == b.columns})'); n_dif += 1; continue
        try:
            eq = a.sort(pl.all(), nulls_last=True).equals(b.sort(pl.all(), nulls_last=True))
        except Exception:
            eq = a.equals(b)
        if eq: n_ig += 1
        else: print(f'  {sub}/{f.name}: DIFERE ({a.height} linhas)'); n_dif += 1
print('tabelas iguais:', n_ig, '| diferentes:', n_dif)
if len(sys.argv) > 5 and sys.argv[5] == 'so_tabelas': sys.exit(0)

A = pl.read_parquet(PA + '/dados/capitalizacao_documental.parquet'); B = pl.read_parquet(PB + '/dados/capitalizacao_documental.parquet')
print('\n### 2. capitalizacao_documental: linhas', A.height, B.height, '| colunas iguais:', A.columns == B.columns)
j = A.join(B, on=K, how='full', coalesce=True, suffix='_t', validate='1:1')
dif = {col: n for col in A.columns if col not in K and (n := j.select((~c(col).eq_missing(c(col + '_t'))).sum()).item())}
print('colunas com célula diferente:', dif)
ch = j.filter(pl.any_horizontal(~c(col).eq_missing(c(col + '_t')) for col in dif)).sort(K) if dif else j.clear()
ch = ch.with_columns((c('me_documental_t') / c('me_documental')).alias('razao_novo_antigo'))
print('linhas que mudam:', ch.height, '| mensais:', ch.filter(c('finalidade') == 'mensal').height, '| formação:', ch.filter(c('finalidade') != 'mensal').height,
      '| mudam me_documental:', ch.filter(~c('me_documental').eq_missing(c('me_documental_t'))).height)
for r in ch.iter_rows(named=True):
    print(f"\n-- {r['company_id']} {r['ano_mes']} {r['finalidade']}: me_documental {r['me_documental']} -> {r['me_documental_t']} | razão {r['razao_novo_antigo']} | série {r['mktcap_serie_v2_t']}"
          f" | causa {r['causa_sem_valor']} -> {r['causa_sem_valor_t']}")
    for e in ('ON', 'PN', 'PNA', 'PNB'):
        if f'doc_{e}' in r and (r.get(f'emitidas_{e}') is not None or r.get(f'emitidas_{e}_t') is not None):
            print(f"   {e}: emitidas {r[f'emitidas_{e}']} ({r[f'tipo_doc_{e}']} {r[f'doc_{e}']} v{r[f'versao_{e}']}, entrega {r[f'pub_{e}']}) -> {r[f'emitidas_{e}_t']} ({r[f'tipo_doc_{e}_t']} {r[f'doc_{e}_t']} v{r[f'versao_{e}_t']}, entrega {r[f'pub_{e}_t']})"
                  f" | tes {r.get(f'tes_{e}')} -> {r.get(f'tes_{e}_t')} | q {r.get(f'q_{e}')} -> {r.get(f'q_{e}_t')}")
    outras = [f'{col}: {r[col]} -> {r[col + "_t"]}' for col in dif if not (r[col] == r[col + '_t'] or (r[col] is None and r[col + '_t'] is None))
              and not any(col.endswith('_' + e) and col.split('_')[0] in ('doc', 'tipo', 'versao', 'pub', 'emitidas', 'q', 'tes') for e in ('ON', 'PN', 'PNA', 'PNB'))
              and col not in ('me_documental', 'causa_sem_valor')]
    for x in outras: print('   ', x)
ch.select(*K, 'razao_novo_antigo', *[x for col in dif for x in (col, col + '_t')]).write_csv(OUT + f'/{ROT}_linhas_que_mudam.csv')

print('\n### 3. NA')
na_novas = ch.filter(c('me_documental').is_not_null(), c('me_documental_t').is_null())
na_somem = ch.filter(c('me_documental').is_null(), c('me_documental_t').is_not_null())
print('NA novas:', na_novas.height); print(na_novas.select(*K, 'me_documental', 'causa_sem_valor', 'causa_sem_valor_t'))
print('NA que somem:', na_somem.height); print(na_somem.select(*K, 'causa_sem_valor', 'me_documental_t'))

print('\n### 4. alertas, limite', LIM)
def al(df, me, s): return df.filter((c(me) > 0) & (c(s) > 0) & ((c(me) / c(s) > LIM) | (c(s) / c(me) > LIM))).select(K)
for nome, f in (('mensal', c('finalidade') == 'mensal'), ('formação', c('finalidade') != 'mensal')):
    z = j.filter(f); a0, b0 = al(z, 'me_documental', 'mktcap_serie_v2'), al(z, 'me_documental_t', 'mktcap_serie_v2_t')
    so, no = a0.join(b0, on=K, how='anti'), b0.join(a0, on=K, how='anti')
    print(f'{nome}: antes {a0.height} | depois {b0.height} | somem {so.sort(K).rows()} | novos {no.sort(K).rows()}')
print('\nalerta por linha que muda (razão me_documental / série, antes -> depois):')
for r in ch.iter_rows(named=True):
    f = lambda me, s: None if me is None or s is None or s == 0 else round(me / s, 4)
    print(f"  {r['company_id']} {r['ano_mes']} {r['finalidade']}: {f(r['me_documental'], r['mktcap_serie_v2'])} -> {f(r['me_documental_t'], r['mktcap_serie_v2_t'])}")
