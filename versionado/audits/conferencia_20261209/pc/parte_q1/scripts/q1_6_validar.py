"""Q1 passo 6: valida as propostas dos passos 1 e 2 com os leitores do master (e1ca0abb, motor_q1m), numa pasta de rascunho, sem tocar em
data/live, e mede o efeito na liquidez da classe nas duas tabelas (COTAHIST inteira, 2009 a 2026):
- liquidez_conferida: as 9 da 008427 e as 4 da Renova, sozinhas e somadas ao registro (ler_conferidas); quais linhas saem da trava;
- erro provado da Renova (camada conferencia_q1_20261211): antes = me_documental; depois = soma, por classe, da quantidade do documento
  vezes o preço por ação da unit RNEW11 que liquidez_classe.medir dá à classe (como na P12b); a linha dezembro_formacao de 2015-12 vai a
  erro_provado_dezembro.csv com o preço da mensal do mesmo mês; validar_erro_provado sozinho e somado; quais linhas saem da trava;
- composicao_units: as 6 units novas (CTAX11 à parte) somadas ao registro (validar_units), cada uma no controle pelos preços
  (conferir_units, sozinha), os casos que mudam; a CTAX11 sozinha no controle, e o desvio dela ano a ano.
Uso: q1_6_validar.py."""
import copy, hashlib, json, shutil, sys
from pathlib import Path
import polars as pl, psutil
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = pl.col
B = Path('C:/motor_execucoes/pendencias_quantidade_20261211'); M = B / 'motor_q1m'; S = B / 'saida' / 'q1_6'; R = S / 'rascunho'
sys.path.insert(0, str(M))
import marketdata  # noqa: E402
assert Path(marketdata.__file__).resolve().is_relative_to(M.resolve())
from marketdata.live import capitalizacao as cap  # noqa: E402
from marketdata.live import liquidez_classe as lc  # noqa: E402
S.mkdir(parents=True, exist_ok=True)
REG = M / 'data/live/capitalizacao'; CAMADA = 'conferencia_q1_20261211'; K = ['company_id', 'ano_mes']
TRAVA = ('liquidez_classe_alta_acima_do_limite', 'liquidez_classe_queda_acima_do_limite')
TAB = {'v15_3': 'C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet',
       'v2_24_bruta': 'C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet'}
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
cot = lc.ler_cotacoes(['C:/motor_execucoes/cotahist_20261208/cotahist_vista_2010_2026.parquet', 'C:/motor_execucoes/trava_provas_20261210/saida_p17b/cotahist_vista_2009.parquet'])
regra, units0, conf0 = lc.ler_regra(REG), lc.ler_units(REG), lc.ler_conferidas(REG)
mestre, mestre_dez = cap.ler_erro_provado(REG), cap.ler_erro_provado_dezembro(REG)
tabs = {n: pl.read_parquet(p) for n, p in TAB.items()}
res = {'codigo': 'master e1ca0abb (motor_q1m)', 'camada': CAMADA}
if R.exists(): shutil.rmtree(R)

# ---------- composição das units ----------
prop_u = json.loads((B / 'saida/q1_2/proposta_composicao_units_q1_2.json').read_text('utf8'))['units']
novas = [e for e in prop_u if e['unit'] != 'CTAX11']; ctax = [e for e in prop_u if e['unit'] == 'CTAX11']
def com(entradas):
    u = copy.deepcopy(units0); ids = {e['company_id'] for e in entradas}
    u['units'] = u['units'] + entradas; u['pendentes'] = [p for p in u['pendentes'] if p['company_id'] not in ids]
    return lc.validar_units(u)
units1 = com(novas)
res['units'] = {'novas': [e['unit'] for e in novas], 'validar_units': 'ok', 'controle_sozinha': {}, 'tabelas': {}}
mapas = {n: lc.mapa_series(t, cot, regra) for n, t in tabs.items()}
for e in prop_u:
    so = com([e]); so['units'] = [e]
    for n in tabs:
        try:
            cf = lc.conferir_units(so, mapas[n], cot)
            res['units']['controle_sozinha'][f"{e['unit']} {n}"] = cf.to_dicts()
        except SystemExit as x:
            res['units']['controle_sozinha'][f"{e['unit']} {n}"] = f'reprovada: {x}'
# CTAX11: o desvio de 1 ON + 4 PN contra a unit, por ano, nos pregões em que as três negociam
v = lc._vista(cot) if hasattr(lc, '_vista') else cot
px = (v.filter(c('codneg').is_in(['CTAX11', 'CTAX3', 'CTAX4']) & (c('totneg') > 0)).select('data', 'codneg', 'preult')
      .pivot(on='codneg', index='data', values='preult').drop_nulls().with_columns(desvio=(c('CTAX3') + 4 * c('CTAX4')) / c('CTAX11') - 1))
res['units']['ctax11_desvio_por_ano'] = {str(a): {'pregoes': n, 'mediana': m, 'media': me} for a, n, m, me in
    px.group_by(c('data').dt.year()).agg(pl.len(), c('desvio').median().alias('mediana'), c('desvio').mean().alias('media')).sort('data').iter_rows()}
px.write_csv(S / 'ctax11_precos_diarios.csv')

# ---------- liquidez_conferida ----------
pc = (json.loads((B / 'saida/q1_1/proposta_liquidez_conferida_q1_1.json').read_text('utf8'))['conferidas']
      + json.loads((B / 'saida/q1_2/proposta_liquidez_conferida_renova_q1_2.json').read_text('utf8'))['conferidas'])
base_conf = json.loads((REG / lc.CONFERIDAS).read_text('utf8'))
for x, lista in (('conferidas_sozinha', pc), ('conferidas_somada', base_conf['conferidas'] + pc)):
    (R / x).mkdir(parents=True); d = copy.deepcopy(base_conf); d['conferidas'] = lista
    (R / x / lc.CONFERIDAS).write_text(json.dumps(d, ensure_ascii=False, indent=1), 'utf8')
conf1 = lc.ler_conferidas(R / 'conferidas_somada')
res['conferidas'] = {'propostas': len(pc), 'leitor_sozinha': len(lc.ler_conferidas(R / 'conferidas_sozinha')), 'leitor_somada': len(conf1), 'registro_master': len(conf0)}

# ---------- erro provado da Renova ----------
renova = json.loads((B / 'saida/q1_2/renova_erro_provado_sem_valor_q1_2.json').read_text('utf8'))
classes0 = {n: lc.medir(t, cot, regra, units0)[0] for n, t in tabs.items()}
zips = {a: Path(f'C:/motor_execucoes/cotahist_20261208/COTAHIST_A{a}.ZIP') for a in ('2013', '2015', '2016')}
zsha = {a: sha(z) for a, z in zips.items()}
linhas, linhas_dez, quadro = [], [], []
for e in renova:
    am = e['ano_mes']; dep, det = {}, {}
    for n in tabs:
        k = classes0[n].filter((c('company_id') == e['company_id']) & (c('ano_mes') == am))
        tot, cl = 0.0, []
        for x in k.sort('classe').iter_rows(named=True):
            assert x['origem'] == 'passa_a_preco_por_acao_da_unit', x
            q = e['q_on'] if x['classe'] == 'ON' else e['q_pn']
            tot += q * x['preco_novo']; cl.append({'classe': x['classe'], 'q_linha': x['q'], 'q_documento': q, 'preco': x['preco_novo'], 'preco_unit': x['preco_unit'], 'pregao_unit': str(x['pregao_unit'])})
        assert len(cl) == 2, (am, n, cl)
        dep[n], det[n] = tot, cl
    assert abs(dep['v15_3'] / dep['v2_24_bruta'] - 1) < 1e-12
    for fin in ('mensal', 'dezembro_formacao'):
        ant = {n: t.filter((c('company_id') == e['company_id']) & (c('ano_mes') == am) & (c('finalidade') == fin))['me_documental'] for n, t in tabs.items()}
        if not ant['v15_3'].len(): continue
        a = {n: v[0] for n, v in ant.items()}; assert abs(a['v15_3'] / a['v2_24_bruta'] - 1) < cap.TOL
        cl = det['v2_24_bruta']; d = dep['v2_24_bruta']; aa = a['v2_24_bruta']
        precos = '; '.join(f"{x['classe']}: {x['q_documento']:,.0f} (linha {x['q_linha']:,.0f}) a {x['preco']:.6g}".replace(',', '.') for x in cl)
        mot = (f"quantidade_desmentida_pelo_documento (conferência Q1, regra A do pesquisador de 11/12/2026): {e['motivo']}. Preço de cada classe: o preço por ação da unit RNEW11 "
               f"(1 ON + 2 PNA; fechamento {cl[0]['preco_unit']} no pregão de {cl[0]['pregao_unit']} da COTAHIST, dividido por 3), o mesmo que a liquidez da classe dá à linha; "
               f"a linha registrada não recebe a troca da liquidez. {precos}. Variação {d / aa - 1:+.4%}."
               + (' Linha dezembro_formacao: mesma posição de fim de mês da mensal.' if fin == 'dezembro_formacao' else ''))
        zc = f'COTAHIST_A{am[:4]}.ZIP'
        lin = {'company_id': e['company_id'], 'ano_mes': am, 'antes': repr(aa), 'depois': repr(d),
               'documento': e['documento'] + f' | {zc} (C:/motor_execucoes/cotahist_20261208), pregão da RNEW11',
               'sha256': e['sha256'] + ' | ' + zsha[am[:4]], 'motivo': mot, 'camada': CAMADA}
        (linhas if fin == 'mensal' else linhas_dez).append(lin)
        quadro.append({'company_id': e['company_id'], 'ano_mes': am, 'finalidade': fin, 'antes': aa, 'depois': d, 'efeito_pct': d / aa - 1, 'classes': json.dumps(cl, ensure_ascii=False)})
p, pd_ = pl.DataFrame(linhas), pl.DataFrame(linhas_dez)
p.write_csv(S / 'erro_provado_proposto_q1.csv'); pd_.write_csv(S / 'erro_provado_dezembro_proposto_q1.csv'); pl.DataFrame(quadro).write_csv(S / 'quadro_erro_provado_q1.csv')
cap.validar_erro_provado(pl.read_csv(S / 'erro_provado_proposto_q1.csv', infer_schema_length=0))
for x in ('ep_sozinha', 'ep_somada'): (R / x).mkdir(parents=True)
p.write_csv(R / 'ep_sozinha' / cap.ERRO_PROVADO); pd_.write_csv(R / 'ep_sozinha' / cap.ERRO_PROVADO_DEZEMBRO)
pl.concat([mestre, p]).write_csv(R / 'ep_somada' / cap.ERRO_PROVADO); pl.concat([mestre_dez, pd_]).write_csv(R / 'ep_somada' / cap.ERRO_PROVADO_DEZEMBRO)
reg, reg_dez = cap.ler_erro_provado(R / 'ep_somada'), cap.ler_erro_provado_dezembro(R / 'ep_somada')
res['erro_provado'] = {'mensal': p.height, 'dezembro': pd_.height, 'leitor_sozinha': [cap.ler_erro_provado(R / 'ep_sozinha').height, cap.ler_erro_provado_dezembro(R / 'ep_sozinha').height],
                       'leitor_somada': [reg.height, reg_dez.height], 'registro_master': [mestre.height, mestre_dez.height],
                       'ja_no_registro': mestre.join(p.select(K), on=K, how='semi').height + mestre_dez.join(pd_.select(K), on=K, how='semi').height}

# ---------- efeito na trava, por tabela ----------
nossas_conf = {(e['company_id'], e['ano_mes']) for e in pc}; nossas_ep = set(p.select(K).iter_rows())
res['tabelas'] = {}
for n, t in tabs.items():
    fix_m, _, div_m, _ = cap.erro_provado_base_inteira(t, mestre); fix, _, div, _ = cap.erro_provado_base_inteira(t, reg)
    dec0, dec1 = set(fix_m.select(K).iter_rows()), set(fix.select(K).iter_rows())
    _, cs0 = lc.decisoes(classes0[n], regra, frozenset(dec0), conf0)
    _, cs1 = lc.decisoes(classes0[n], regra, frozenset(dec1), conf1)
    t0, t1 = set(cs0.filter(c('caso').is_in(TRAVA)).select(K).iter_rows()), set(cs1.filter(c('caso').is_in(TRAVA)).select(K).iter_rows())
    k1, _ = lc.medir(t, cot, regra, units1)
    _, cu = lc.decisoes(k1, regra, frozenset(dec0), conf0)
    mud_u = cs0.join(cu, on=K, how='full', coalesce=True, suffix='_u').filter(~c('caso').eq_missing(c('caso_u')))
    mud_u.write_csv(S / f'units_casos_mudam_{n}.csv')
    ids_u = {e['company_id'] for e in novas}
    res['tabelas'][n] = {'divergentes': [div_m.height, div.height], 'trava_master': len(t0), 'trava_com_q1': len(t1),
                         'saem_da_trava': sorted(t0 - t1), 'entram_na_trava': sorted(t1 - t0),
                         'conferidas_propostas_fora_da_trava_no_master': sorted(nossas_conf - t0), 'erro_provado_fora_da_trava_no_master': sorted(nossas_ep - t0),
                         'saem_e_nao_sao_nossas': sorted((t0 - t1) - nossas_conf - nossas_ep),
                         'units_casos_que_mudam': mud_u.height, 'units_fora_das_seis': mud_u.filter(~c('company_id').is_in(list(ids_u))).height,
                         'units_por_companhia': {f'{a} {b} -> {d}': m for a, b, d, m in mud_u.group_by('company_id', 'caso', 'caso_u').len().sort('company_id').iter_rows()}}
    print(n, json.dumps(res['tabelas'][n], ensure_ascii=False, default=str)[:2500], flush=True)
res['pico_mb'] = psutil.Process().memory_info().peak_wset // 2**20
(S / 'validacao_q1.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), 'utf8')
print(json.dumps({k: res[k] for k in ('conferidas', 'erro_provado', 'pico_mb')}, ensure_ascii=False))
print(json.dumps(res['units']['ctax11_desvio_por_ano'], ensure_ascii=False))
print({k: (v if isinstance(v, str) else [{kk: r[kk] for kk in ('unit', 'pregoes', 'desvio_mediano', 'conferida')} for r in v]) for k, v in res['units']['controle_sozinha'].items()})
