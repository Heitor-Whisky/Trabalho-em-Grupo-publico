"""E5av: medição da triagem por vizinhos (e02, triagem()) sobre a _e5au, sem mexer em código. Só leitura do pacote; grava só na pasta de saída dada.

Reprodução: em cada corte em que a companhia tem estado novo (estado_desde distintos da acoes_docs_emitidas_temporal), os documentos vigentes da companhia e espécie
que entram na triagem (evidencia_exclusao em nenhuma / contemporanea / posterior, emitidas > 0) são ordenados como no e02 (ORDEM_DOCS) e julgados pela mesma regra
(x5 de ambos com vizinhos concordantes em x2; x50 do único vizinho; B2 com data_autorizacao_17_1 da acoes_docs_emitidas; B2_VIZINHO_CONCORDANTE). A normalização por
eventos usa eventos_especie do pacote (soma dos ln das razões até a referência, contra o total). O quadro 17.1 desatualizado (VIZINHO_COM_QUADRO_DESATUALIZADO) não
está gravado no pacote: não é reproduzido (as divergências do controle mostram onde pesa).

Regra medida: a reapresentação de balanço (ITR/DFP com versao > 1; o FRE reapresentado é outro caso: versões mensais do mesmo formulário) com data_ref_efetiva anterior à do documento julgado não conta como vizinha dele. Variante 'pular' (principal): o vizinho
passa a ser o próximo documento elegível na ordem de entrega; variante 'ausente': aquele lado fica sem vizinho.
Laço em Python puro (a 1ª versão, com um filtro do polars por corte, passou de 4 GB). Guarda só os julgamentos descartados em alguma regra ou com reapresentação vizinha.
Saídas: o controle (regra atual contra o pacote), a contagem (1), as mudanças (2) e os estados temporais e a tabela final de emitidas refeitos (para o e04 na cópia).
Uso: e5av_triagem.py <pacote> <saida>"""
import sys, math, bisect
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(320); pl.Config.set_fmt_str_lengths(60)
P, OUT = Path(sys.argv[1]), Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
c = pl.col
CH = ["company_id", "especie", "tipo_doc", "doc_id", "versao"]
TRI = {"nenhuma", "contemporanea", "posterior"}
L5, L50, L2 = math.log(5), math.log(50), math.log(2)
import os
RG = os.environ.get('E5AV_REGRA', 'pular'); SUF = '' if RG == 'pular' else '_' + RG   # variante gravada para o e04 (pular = principal)

t = pl.read_parquet(P / 'dados/acoes_docs_emitidas_temporal.parquet')
e = pl.read_parquet(P / 'dados/acoes_docs_emitidas.parquet')
ev = pl.read_parquet(P / 'dados/eventos_especie.parquet').sort('data_ex')
AUT = {tuple(r[:5]): r[5] for r in e.select(*CH, 'data_autorizacao_17_1').iter_rows()}
CUM = {}
for cid, esp, dx, rz in ev.select('company_id', 'especie', 'data_ex', 'razao').iter_rows():
    l_ = CUM.setdefault((cid, esp), ([], []))
    l_[0].append(dx); l_[1].append((l_[1][-1] if l_[1] else 0.0) + math.log(rz))
TOT = {k: v[1][-1] for k, v in CUM.items()}

def qn(cid, esp, ref, q):
    k = (cid, esp)
    if k not in CUM or ref is None: return q
    ds, cs = CUM[k]; j = bisect.bisect_right(ds, ref) - 1
    return q * math.exp(TOT[k] - (cs[j] if j >= 0 else 0.0))

def ordem(d):
    return (d['data_pub'], d['data_ref'], d['tipo_doc'], str(d['doc_id']), d['versao'])

def julgar(g, regra):
    """g: documentos de uma companhia e espécie (dicts), na ORDEM do e02. regra: 'atual', 'pular' ou 'ausente'."""
    n = len(g); out = []
    for i in range(n):
        ri = g[i]['data_ref_efetiva']
        def exclui(j):
            rj = g[j]['data_ref_efetiva']
            return regra != 'atual' and g[j]['tipo_doc'] in ('ITR', 'DFP') and g[j]['versao'] > 1 and rj is not None and ri is not None and rj < ri
        ia, reap_a = i - 1, False
        while ia >= 0 and exclui(ia):
            reap_a = True
            if regra == 'ausente': ia = -1; break
            ia -= 1
        isg, reap_s = i + 1, False
        while isg < n and exclui(isg):
            reap_s = True
            if regra == 'ausente': isg = n; break
            isg += 1
        ia = ia if ia >= 0 else None; isg = isg if isg < n else None
        q = lambda j: g[j]['_q']
        rp = math.log(q(i) / q(ia)) if ia is not None and q(ia) > 0 else None
        rn = math.log(q(i) / q(isg)) if isg is not None and q(isg) > 0 else None
        rn_b2 = None
        ap = g[i]['_aut']
        if rn is not None and g[i]['tipo_doc'] == 'FRE' and ap is not None and g[isg]['data_ref_efetiva'] < ap:
            rn_b2, rn = rn, None
        flag, evt = False, 'nenhuma'
        if rp is not None and rn is not None:
            viz = abs(math.log(q(ia) / q(isg))) if q(ia) > 0 and q(isg) > 0 else 99
            flag = abs(rp) > L5 and abs(rn) > L5 and viz <= L2
            if flag: evt = 'contemporanea' if abs(rp) >= L50 else 'posterior'
        elif rp is not None:
            flag = abs(rp) > L50; evt = 'contemporanea' if flag else 'nenhuma'
        elif rn is not None:
            flag = abs(rn) > L50; evt = 'posterior' if flag else 'nenhuma'
        if flag and rn_b2 is not None and abs(rn_b2) <= L2:
            flag, evt = False, 'nenhuma'
        out.append((flag, evt, rp, rn, ia, isg, reap_a, reap_s))
    return out

def desc(g, j):
    if j is None: return None
    d = g[j]; return f"{d['tipo_doc']} {d['doc_id']} v{d['versao']} ref {d['data_ref_efetiva']} pub {d['data_pub']} q {d['emitidas']:.0f}"

def eh_reap(g, j, i):
    return j is not None and g[j]['tipo_doc'] in ('ITR', 'DFP') and g[j]['versao'] > 1 and g[j]['data_ref_efetiva'] is not None and g[i]['data_ref_efetiva'] is not None and g[j]['data_ref_efetiva'] < g[i]['data_ref_efetiva']

COLS = CH + ['estado_desde', 'estado_ate', 'data_pub', 'data_ref', 'data_ref_efetiva', 'emitidas', 'descartado_por_inconsistencia', 'evidencia_exclusao']
POR = {}
for r in t.select(COLS).iter_rows(named=True):
    POR.setdefault(r['company_id'], []).append(r)
n_cortes = 0; n_julg = 0
reg, ctrl = [], []
import os
LIM = int(os.environ.get('E5AV_LIM', '0')) or None
n_ctrl = 0
for cid in sorted(POR)[:LIM]:
    rows = POR[cid]
    for a in sorted({r['estado_desde'] for r in rows}):
        n_cortes += 1
        por_esp = {}
        for r in rows:
            if r['estado_desde'] <= a and (r['estado_ate'] is None or r['estado_ate'] > a) and r['evidencia_exclusao'] in TRI and r['emitidas'] is not None and r['emitidas'] > 0:
                por_esp.setdefault(r['especie'], []).append(r)
        for esp, g in por_esp.items():
            g = sorted([dict(r, _q=qn(cid, esp, r['data_ref_efetiva'], r['emitidas']), _aut=AUT.get(tuple(r[k] for k in CH))) for r in g], key=ordem)
            res = {rg: julgar(g, rg) for rg in ('atual', 'pular', 'ausente')}
            for i, d in enumerate(g):
                n_julg += 1
                at = res['atual'][i]
                if (at[0], at[1]) != (d['descartado_por_inconsistencia'], d['evidencia_exclusao']):
                    n_ctrl += 1
                    if len(ctrl) < 20000: ctrl.append({'corte': a, **{k: d[k] for k in CH}, 'pacote': f"{d['descartado_por_inconsistencia']}/{d['evidencia_exclusao']}", 'reproducao': f'{at[0]}/{at[1]}',
                                 'viz_ant': desc(g, at[4]), 'viz_seg': desc(g, at[5])})
                if not (at[0] or any(res[rg][i][0] for rg in ('pular', 'ausente')) or eh_reap(g, at[4], i) or eh_reap(g, at[5], i)): continue
                for rg in ('pular', 'ausente'):
                    r_ = res[rg][i]
                    reg.append({'corte': a, **{k: d[k] for k in CH}, 'regra': rg, 'data_ref_efetiva': d['data_ref_efetiva'], 'data_pub': d['data_pub'], 'emitidas': d['emitidas'],
                                'flag_atual': at[0], 'ev_atual': at[1], 'flag_nova': r_[0], 'ev_nova': r_[1],
                                'viz_ant_atual': desc(g, at[4]), 'viz_seg_atual': desc(g, at[5]), 'viz_ant_nova': desc(g, r_[4]), 'viz_seg_nova': desc(g, r_[5]),
                                'reap_ant_atual': eh_reap(g, at[4], i), 'reap_seg_atual': eh_reap(g, at[5], i), 'exclui_ant': r_[6], 'exclui_seg': r_[7]})
R = pl.DataFrame(reg, infer_schema_length=None)
C = pl.DataFrame(ctrl, infer_schema_length=None) if ctrl else pl.DataFrame({'pacote': [], 'reproducao': []})
print('companhias:', len(POR), '| cortes com mudança (companhia, corte):', n_cortes)
print('\n### controle: regra atual reproduzida contra o pacote (estados por corte)')
print('julgamentos (corte, documento, espécie):', n_julg, '| guardados:', R.filter(c('regra') == 'pular').height, '| divergentes:', n_ctrl, '(guardados', C.height, ')')
if C.height:
    print(C.group_by('pacote', 'reproducao').len().sort('len', descending=True))
    print('documentos divergentes:', C.select(CH).unique().height, '| companhias:', C['company_id'].n_unique())
    C.write_csv(OUT / 'controle_divergencias.csv')

print('\n### (1) descartes da triagem com uma reapresentação de referência anterior como vizinha')
A = R.filter(c('regra') == 'pular')
d = A.filter(c('flag_atual'))
d1 = d.filter(c('reap_ant_atual') | c('reap_seg_atual'))
print('estados descartados (corte, documento):', d.height, '| com reapresentação anterior vizinha:', d1.height)
print('documentos distintos descartados em algum corte:', d.select(CH).unique().height, '| com essa vizinha em algum corte:', d1.select(CH).unique().height,
      '| companhias:', d1['company_id'].n_unique())
print('por evidência (estados):', d1.group_by('ev_atual').len().sort('ev_atual').rows(), '| vizinha anterior / seguinte:', d1['reap_ant_atual'].sum(), '/', d1['reap_seg_atual'].sum())
q1 = d1.group_by(CH).agg(c('corte').min().alias('primeiro_corte'), c('corte').max().alias('ultimo_corte'), c('corte').len().alias('n_cortes'), c('emitidas').first(),
                         c('data_ref_efetiva').first(), c('data_pub').first(), c('ev_atual').first(), c('viz_ant_atual').first(), c('viz_seg_atual').first()).sort(CH)
q1.write_csv(OUT / 'q1_descartes_com_reapresentacao_vizinha.csv')
print(q1.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref_efetiva', 'emitidas', 'primeiro_corte', 'ultimo_corte', 'ev_atual'))

print('\n### (2) mudanças com a regra nova')
agg = lambda df: df.group_by(CH).agg(c('corte').min().alias('primeiro_corte'), c('corte').max().alias('ultimo_corte'), c('corte').len().alias('n_cortes'), c('emitidas').first(),
                                     c('data_ref_efetiva').first(), c('data_pub').first(), c('ev_atual').first(), c('ev_nova').first(), c('viz_ant_atual').first(), c('viz_seg_atual').first(),
                                     c('viz_ant_nova').first(), c('viz_seg_nova').first()).sort(CH)
for rg in ('pular', 'ausente'):
    X = R.filter(c('regra') == rg)
    sob = X.filter(c('flag_atual'), ~c('flag_nova')); cai = X.filter(~c('flag_atual'), c('flag_nova'))
    print(f"[{rg}] passam a sobreviver: {sob.height} estados, {sob.select(CH).unique().height} documentos, {sob['company_id'].n_unique()} companhias"
          f" | passam a cair: {cai.height} estados, {cai.select(CH).unique().height} documentos, {cai['company_id'].n_unique()} companhias"
          f" | mudam só a evidência: {X.filter(c('flag_atual') & c('flag_nova') & (c('ev_atual') != c('ev_nova'))).height}")
    Z = pl.concat([agg(sob).with_columns(pl.lit('sobrevive').alias('mudanca')), agg(cai).with_columns(pl.lit('cai').alias('mudanca'))])
    Z.write_csv(OUT / f'q2_mudancas_{rg}.csv')
    print(Z.select('mudanca', 'company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref_efetiva', 'data_pub', 'emitidas', 'primeiro_corte', 'ultimo_corte', 'ev_atual', 'ev_nova'))

# estados temporais refeitos (regra 'pular'): descartado/evidência trocados onde a regra nova muda; intervalos refeitos como no e02 (só os documentos que mudam)
X = R.filter(c('regra') == RG, (c('flag_nova') != c('flag_atual')) | (c('ev_nova') != c('ev_atual')))
novo = {(r['corte'], *[r[k] for k in CH]): (r['flag_nova'], r['ev_nova']) for r in X.iter_rows(named=True)}
muda = {k[1:] for k in novo}
print('\ndocumentos com algum estado mudado (regra', RG, '):', len(muda))
CAMPOS = ["data_pub", "data_ref", "emitidas", "escala_corrigida_x1000", "escala_evidencia", "base_do_documento", "data_ref_efetiva", "descartado_por_inconsistencia", "evidencia_exclusao", "estado_emitidas"]
chave_m = pl.DataFrame([dict(zip(CH, k)) for k in muda], schema={k: t.schema[k] for k in CH}) if muda else None
manter = t.join(chave_m, on=CH, how='anti') if muda else t
linhas = []
for k in sorted(muda, key=str):
    rows = t.join(pl.DataFrame([dict(zip(CH, k))], schema={x: t.schema[x] for x in CH}), on=CH, how='semi').sort('estado_desde').to_dicts()
    cortes_ = sorted({r['estado_desde'] for r in POR[k[0]]})
    hist = []
    for a in cortes_:
        v = [r for r in rows if r['estado_desde'] <= a and (r['estado_ate'] is None or r['estado_ate'] > a)]
        if not v: continue
        vals = [v[0][x] for x in CAMPOS]
        nv = novo.get((a, *k))
        if nv is not None:
            vals[CAMPOS.index('descartado_por_inconsistencia')], vals[CAMPOS.index('evidencia_exclusao')] = nv
        if not hist or hist[-1][1] != vals: hist.append((a, vals))
    for j, (desde, vals) in enumerate(hist):
        linhas.append({**dict(zip(CH, k)), 'estado_desde': desde, 'estado_ate': hist[j + 1][0] if j + 1 < len(hist) else None, **dict(zip(CAMPOS, vals))})
T2 = pl.concat([manter, pl.DataFrame(linhas, schema=t.schema).select(t.columns)]).sort(*CH, 'estado_desde') if linhas else t
print('temporal refeito: linhas', t.height, '->', T2.height)
T2.write_parquet(OUT / f'acoes_docs_emitidas_temporal_regra_nova{SUF}.parquet')

# tabela final (acoes_docs_emitidas): triagem de todos os documentos com a regra nova
fin = {}
for r in e.select(*CH, 'data_pub', 'data_ref', 'data_ref_efetiva', 'emitidas', 'descartado_por_inconsistencia', 'evidencia_exclusao').iter_rows(named=True):
    if r['evidencia_exclusao'] in TRI and r['emitidas'] is not None and r['emitidas'] > 0:
        fin.setdefault((r['company_id'], r['especie']), []).append(r)
mud, n_ctrl_f = [], 0
for (cid, esp), g in fin.items():
    g = sorted([dict(r, _q=qn(cid, esp, r['data_ref_efetiva'], r['emitidas']), _aut=AUT.get(tuple(r[k] for k in CH))) for r in g], key=ordem)
    a0, a1 = julgar(g, 'atual'), julgar(g, RG)
    for i, d in enumerate(g):
        if (a0[i][0], a0[i][1]) != (d['descartado_por_inconsistencia'], d['evidencia_exclusao']): n_ctrl_f += 1
        if (a1[i][0], a1[i][1]) != (a0[i][0], a0[i][1]):
            mud.append({**{k: d[k] for k in CH}, 'flag_atual': a0[i][0], 'ev_atual': a0[i][1], 'flag_nova': a1[i][0], 'ev_nova': a1[i][1], 'rp_nova': a1[i][2], 'rn_nova': a1[i][3],
                        'viz_ant_nova': desc(g, a1[i][4]), 'viz_seg_nova': desc(g, a1[i][5])})
M = pl.DataFrame(mud, infer_schema_length=None) if mud else pl.DataFrame(schema={**{k: e.schema[k] for k in CH}, 'flag_nova': pl.Boolean, 'ev_nova': pl.String, 'rp_nova': pl.Float64, 'rn_nova': pl.Float64})
print('tabela final: julgados', sum(len(g) for g in fin.values()), '| controle (atual x pacote) divergentes:', n_ctrl_f, '| mudam com a regra nova:', M.height)
if M.height: print(M); M.write_csv(OUT / f'final_mudancas{SUF}.csv')
E2 = e.join(M.select(*CH, 'flag_nova', 'ev_nova', 'rp_nova', 'rn_nova').cast({k: e.schema[k] for k in CH}), on=CH, how='left').with_columns(
    pl.when(c('flag_nova').is_not_null()).then(c('flag_nova')).otherwise(c('descartado_por_inconsistencia')).alias('descartado_por_inconsistencia'),
    pl.when(c('ev_nova').is_not_null()).then(c('ev_nova')).otherwise(c('evidencia_exclusao')).alias('evidencia_exclusao'),
    pl.when(c('flag_nova').is_not_null()).then(c('rp_nova')).otherwise(c('ln_razao_anterior')).alias('ln_razao_anterior'),
    pl.when(c('flag_nova').is_not_null()).then(c('rn_nova')).otherwise(c('ln_razao_proximo')).alias('ln_razao_proximo')).select(e.columns)
E2.write_parquet(OUT / f'acoes_docs_emitidas_regra_nova{SUF}.parquet')
print('emitidas final reescrita: linhas', e.height, E2.height)
