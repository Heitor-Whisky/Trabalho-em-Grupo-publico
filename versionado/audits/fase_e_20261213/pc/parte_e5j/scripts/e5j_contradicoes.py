"""E5j: por que cada posição saiu como fre_contraditorio_entre_versoes, e se a trava da posição superada (medição E5g na E5j) segura as linhas da lista.
Causa da contradição, por grupo (companhia, espécie, data, ano do FRE), na primeira que vale:
  soma_nos_dados_abertos     a entrega dos dados abertos está com movimentações em cadeia ou bloco repetido somados; com o último saldo da cadeia, o grupo deixa de divergir
  evento_de_acoes            as quantidades só diferem pelo fator dos eventos (desdobramento, grupamento, bonificação) com data ex entre as entregas, ou entre a referência e a última entrega
  escala_1000                diferem por 1000
  quantidade_diferente       o resto: FRE reapresentado com outro saldo
Uso: e5j_contradicoes.py <pacote e5j> <staging>"""
import json, sys
from collections import defaultdict
from pathlib import Path
import polars as pl
N, E = Path(sys.argv[1]), Path(sys.argv[2]); c = pl.col; S = E / 'leitura'
P = pl.read_parquet(N / 'dados/acoes_docs_tesouraria_fre_para_leitura.parquet').with_columns(c('doc_id').cast(pl.String))
AB = pl.read_csv(E / 'blocos/dados_abertos_blocos_repetidos.csv', infer_schema_length=None)
def ult(b):
    v = [(x.split(': ')[0], *[None if z == 'None' else float(z) for z in x.split(': ')[1].split(' -> ')]) for x in b.split('; ')]
    v = list(dict.fromkeys(v))
    return sum(f or 0 for i, (k, _a, f) in enumerate(v) if not any(k2 == k and a2 == f for k2, a2, _ in v[i + 1:]))
certo = {(r['company_id'], r['especie'], r['ref'], str(r['doc_id'])): ult(r['blocos']) for r in AB.filter(c('tipo') != 'classes_diferentes').iter_rows(named=True)}
ev = defaultdict(list)
for e in pl.read_parquet(N / 'dados/eventos_composicao.parquet').iter_rows(named=True):
    if e['razao_composta']: ev[(e['company_id'], e['classe'])].append((e['data_ex'], e['razao_composta']))
dv = lambda v: (max(v) - min(v)) > 0.005 * abs(max(v))
g = []
for k, d in P.filter(c('causa_leitura') == 'fre_contraditorio_entre_versoes').group_by('company_id', 'especie', 'data_ref', 'ano_fre', maintain_order=True):
    cid, esp, ref, ano = k
    rs = d.sort('data_pub').to_dicts(); q = [r['tesouraria'] for r in rs]
    q2 = [certo.get((cid, esp, str(ref), r['doc_id']), r['tesouraria']) for r in rs]
    fs = [f for dx, f in (ev.get((cid, esp)) or ev.get((cid, 'PNA'), [])) if ref < dx <= rs[-1]['data_pub']]
    def evento(v):
        b = min(x for x in v); 
        return bool(fs) and b > 0 and all(min(abs(x / b - t) / t for t in [1.0] + [m for f in fs for m in (f, 1 / f)]) < 0.005 for x in v)
    caso = 'soma_nos_dados_abertos' if not dv(q2) else 'evento_de_acoes' if evento(q2) else 'escala_1000' if min(q) > 0 and abs(max(q) / min(q) - 1000) < 5 else 'quantidade_diferente'
    g.append({'company_id': cid, 'especie': esp, 'data_ref': str(ref), 'ano_fre': ano, 'versoes': len(rs), 'caso': caso, 'quantidades': ' | '.join(f"{r['doc_id']} {r['data_pub']}: {r['tesouraria']:.0f}" for i, r in enumerate(rs) if i == 0 or r['tesouraria'] != rs[i - 1]['tesouraria'])})
G = pl.DataFrame(g, infer_schema_length=None).sort('caso', 'company_id', 'data_ref'); G.write_csv(S / 'contradicoes_por_grupo.csv')
T = pl.read_csv(S / 'linhas_travadas_pela_lista.csv', infer_schema_length=None).with_columns(ano=c('doc_retirado').cast(pl.String)).join(
    P.select('company_id', c('especie').alias('classe'), c('doc_id').alias('ano'), c('data_ref').cast(pl.String).alias('ref_retirada'), 'ano_fre').unique(), on=['company_id', 'classe', 'ano', 'ref_retirada'], how='left') \
    .join(G.select('company_id', c('especie').alias('classe'), c('data_ref').alias('ref_retirada'), 'ano_fre', 'caso'), on=['company_id', 'classe', 'ref_retirada', 'ano_fre'], how='left')
e5 = pl.read_csv(E / 'e5g_e5j/data/classes_e5g.csv', infer_schema_length=None).filter((c('tabela') == 'v2_25') & c('trava_ajustada'))
T = T.join(e5.select('company_id', 'ano_mes', 'classe', pl.lit(True).alias('e5g')), on=['company_id', 'ano_mes', 'classe'], how='left').with_columns(e5g=pl.when(c('finalidade') == 'mensal').then(c('e5g').fill_null(False)))  # a E5g só mede as linhas mensais; a formação tem outra data de corte
T = T.with_columns(igual_r3=c('me_e5j').ne_missing(c('me_r3')).not_())
T.write_csv(S / 'linhas_travadas_com_caso.csv')
K = ['company_id', 'ano_mes']
f = lambda x: x.group_by('finalidade', 'causa_leitura', 'caso', 'contradicao_ja_visivel_em_a').agg(linhas=pl.struct(K).n_unique(), companhias=c('company_id').n_unique(), quais=c('company_id').unique().sort().str.slice(-6).str.join(' '), seguras_pela_trava_e5g=pl.when(c('e5g').is_not_null().any()).then(c('e5g').sum()), valor_igual_r3=c('igual_r3').sum()).sort('finalidade', 'causa_leitura', 'caso', 'contradicao_ja_visivel_em_a', nulls_last=True)
res = {'grupos': G.group_by('caso').agg(grupos=pl.len(), companhias=c('company_id').n_unique(), quais=c('company_id').unique().sort().str.slice(-6).str.join(' ')).sort('caso').to_dicts(), 'linhas': f(T).to_dicts(),
       'mensais_da_lista': T.filter(c('finalidade') == 'mensal').select(K).n_unique(), 'mensais_da_lista_que_a_e5g_trava': T.filter((c('finalidade') == 'mensal') & c('e5g')).select(K).n_unique(),
       'e5g_fora_da_lista': e5.join(T.filter(c('finalidade') == 'mensal'), on=['company_id', 'ano_mes', 'classe'], how='anti').select('company_id', 'ano_mes', 'classe', 'pos_documento', 'pos_quantidade', 'tesouraria_tabela').to_dicts()}
(S / 'resumo_contradicoes.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
for k, x in res.items():
    print('###', k)
    for y in (x if isinstance(x, list) else [x]): print('  ', y)
print(G.filter(c('caso') != 'quantidade_diferente').select('company_id', 'especie', 'data_ref', 'caso', 'quantidades').rows()[:25]); print(G.filter(c('caso') == 'quantidade_diferente').unique(['company_id', 'especie'], keep='first', maintain_order=True).select('company_id', 'especie', 'data_ref', 'quantidades').rows())
A = P.filter(c('causa_leitura') == 'tesouraria_alcanca_as_emitidas').group_by('company_id', 'especie').agg(pl.len(), c('tesouraria').max().alias('tes_max'), c('emitidas_no_fre').min().alias('emit_min'), c('emitidas_no_fre').max().alias('emit_max')).sort('company_id'); print(A.rows())
print(P.filter(c('causa_leitura').is_in(['mesmo_saldo_na_outra_especie', 'tesouraria_negativa'])).group_by('causa_leitura', 'company_id', 'especie').agg(pl.len(), c('tesouraria').min(), c('tesouraria').max().alias('mx')).rows())
