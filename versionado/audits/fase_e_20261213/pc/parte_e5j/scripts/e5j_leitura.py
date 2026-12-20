"""E5j: a lista de leitura da tesouraria do FRE (acoes_docs_tesouraria_fre_para_leitura) e as linhas que ela trava.
Uma linha (classe) está travada pela lista quando existe posição retirada, entregue até a, com data posterior à da posição usada (ou sem posição usada), até 200 dias depois de d,
e com quantidade diferente (> 0,5%) da usada nas duas hipóteses de base (com e sem os fatores de evento entre a data da posição e d).
Na causa fre_contraditorio_entre_versoes separa o que já se via em a: se as versões entregues até a já divergiam (> 0,5%), a contradição era conhecida;
se não, quem tirou a posição foi uma versão entregue DEPOIS de a (informação futura).
Uso: e5j_leitura.py <pacote r3> <pacote e5i> <pacote e5j> <staging>"""
import json, math, sys
from collections import defaultdict
from pathlib import Path
import polars as pl

R, I, N, E = [Path(x) for x in sys.argv[1:5]]
S = E / 'leitura'; S.mkdir(parents=True, exist_ok=True)
c = pl.col
K = ['company_id', 'finalidade', 'ano_mes']
P = pl.read_parquet(N / 'dados/acoes_docs_tesouraria_fre_para_leitura.parquet').with_columns(c('doc_id').cast(pl.String))
P.write_csv(S / 'posicoes_para_leitura.csv')
P.group_by('causa_leitura', 'company_id', 'especie').agg(posicoes=pl.len(), documentos=c('doc_id').n_unique(), de=c('data_ref').min(), ate=c('data_ref').max()) \
    .sort('causa_leitura', 'company_id', 'especie').write_csv(S / 'posicoes_por_causa_e_companhia.csv')
ev = defaultdict(list)
for e in pl.read_parquet(N / 'dados/eventos_composicao.parquet').iter_rows(named=True):
    if e['razao_composta']:
        ev[(e['company_id'], e['classe'])].append((e['data_ex'], e['razao_composta']))


def fator(cid, k, de, ate):
    f = 1.0
    for dx, r in ev.get((cid, k)) or (ev.get((cid, 'PNA'), []) if k == 'PN' else []):
        if de < dx <= ate:
            f *= r
    return f


def dif(a, b): return abs(a - b) > 0.005 * max(abs(a), abs(b), 1.0)


# versões de cada posição, com a entrega (para saber o que se via em a)
vers = defaultdict(list)
for r in P.iter_rows(named=True):
    vers[(r['company_id'], r['especie'])].append(r)
cols = lambda t: t.select(K + ['d', 'a'] + [f'{p}_{k}' for k in ('ON', 'PN') for p in ('tes', 'tes_doc', 'tes_ref_original', 'emitidas', 'q')] + ['me_documental'])
C = cols(pl.read_parquet(N / 'dados/capitalizacao_documental.parquet'))
for nome, pac in (('r3', R), ('e5i', I)):
    t = pl.read_parquet(pac / 'dados/capitalizacao_documental.parquet').select(K + ['me_documental', 'tes_ON', 'tes_PN', 'tes_doc_ON', 'tes_doc_PN'])
    C = C.join(t.rename({x: f'{x}_{nome}' for x in t.columns if x not in K}), on=K, how='left')
out = []
for r in C.filter(c('company_id').is_in(P['company_id'].unique().to_list())).iter_rows(named=True):
    for k in ('ON', 'PN'):
        usado, ref = r[f'tes_{k}'], r[f'tes_ref_original_{k}']
        cand = []
        for p in vers.get((r['company_id'], k), []):
            if p['data_pub'] > r['a'] or p['tesouraria'] is None or (ref is not None and p['data_ref'] <= ref) or (p['data_ref'] - r['d']).days > 200:
                continue
            q2 = p['tesouraria'] * fator(r['company_id'], k, p['data_ref'], r['d'])
            if dif(usado or 0.0, p['tesouraria']) and dif(usado or 0.0, q2):
                cand.append(p)
        if not cand:
            continue
        p = max(cand, key=lambda x: (x['data_ref'], x['data_pub'], x['versao'] or 0))
        conhecida = None
        if p['causa_leitura'] == 'fre_contraditorio_entre_versoes':
            v = [x['tesouraria'] for x in vers[(r['company_id'], k)] if x['data_ref'] == p['data_ref'] and x['ano_fre'] == p['ano_fre'] and x['data_pub'] <= r['a'] and x['tesouraria'] is not None]
            conhecida = (max(v) - min(v)) > 0.005 * abs(max(v))
        out.append({**{x: r[x] for x in K}, 'classe': k, 'causa_leitura': p['causa_leitura'], 'contradicao_ja_visivel_em_a': conhecida, 'doc_retirado': p['doc_id'], 'ref_retirada': p['data_ref'],
                    'pub_retirada': p['data_pub'], 'q_retirada': p['tesouraria'], 'emitidas_no_fre': p['emitidas_no_fre'], 'tes_usada': usado, 'doc_usado': r[f'tes_doc_{k}'], 'ref_usada': ref,
                    'tes_r3': r[f'tes_{k}_r3'], 'tes_e5i': r[f'tes_{k}_e5i'], 'me_r3': r['me_documental_r3'], 'me_e5i': r['me_documental_e5i'], 'me_e5j': r['me_documental']})
T = pl.DataFrame(out, infer_schema_length=None).sort(K + ['classe'])
T.write_csv(S / 'linhas_travadas_pela_lista.csv')
T.group_by('finalidade', 'causa_leitura', 'contradicao_ja_visivel_em_a', 'company_id', 'classe').agg(linhas=pl.len(), de=c('ano_mes').min(), ate=c('ano_mes').max(), tes_usada=c('tes_usada').first(), q_retirada=c('q_retirada').first()) \
    .sort('finalidade', 'causa_leitura', 'company_id', 'classe').write_csv(S / 'linhas_travadas_por_companhia.csv')
lin = T.select(K).unique()
Z = C.with_columns(me=c('me_documental'))
nul = Z.filter((c('me').is_null() != c('me_documental_r3').is_null()) | ((c('me') == 0) != (c('me_documental_r3') == 0)))
nul.write_csv(S / 'ganham_ou_perdem_valor_vs_r3.csv')
res = {'posicoes_por_causa': P.group_by('causa_leitura').agg(posicoes=pl.len(), companhias=c('company_id').n_unique(), documentos=c('doc_id').n_unique()).sort('causa_leitura').to_dicts(),
       'companhias_na_lista': P['company_id'].n_unique(),
       'linhas_travadas': lin.group_by('finalidade').len().sort('finalidade').to_dicts(), 'companhias_travadas': T['company_id'].n_unique(),
       'por_causa': T.group_by('finalidade', 'causa_leitura', 'contradicao_ja_visivel_em_a').agg(linhas=pl.struct(K).n_unique(), companhias=c('company_id').n_unique()).sort('finalidade', 'causa_leitura', 'contradicao_ja_visivel_em_a').to_dicts(),
       'formacoes': T.filter(c('finalidade') == 'dezembro_formacao').select('company_id', 'ano_mes', 'classe', 'causa_leitura', 'contradicao_ja_visivel_em_a', 'doc_retirado', 'q_retirada', 'tes_usada', 'doc_usado').to_dicts(),
       'ganham_ou_perdem_valor_vs_r3': nul.select(K + ['me_documental_r3', 'me_documental_e5i', 'me']).to_dicts(),
       'tes_maior_ou_igual_emitidas': {n: {f'{f}|{z}': m for f, z, m in Z.filter((c('tes_ON') >= c('emitidas_ON')) & (c('emitidas_ON') > 0)).group_by('company_id', 'finalidade').len().iter_rows()} for n in ('e5j',)},
       'tes_negativa_e5j': Z.filter((c('tes_ON') < 0) | (c('tes_PN') < 0)).group_by('company_id', 'finalidade').len().sort('company_id', 'finalidade').to_dicts()}
(S / 'resumo_leitura.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
print(json.dumps({k: v for k, v in res.items()}, ensure_ascii=False, indent=None, default=str))
