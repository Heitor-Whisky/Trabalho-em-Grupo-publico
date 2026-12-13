"""Chance de cada linha sair titular, repetindo o sorteio de 1_amostra.py com outras sementes (parecer independente, opcao 1a).
Uso: python -I -X utf8 3_probabilidades.py <raiz> <sementes>. Nao muda a amostra, nao abre documento e nao usa EBITDA divulgado.
Os estratos vem do codigo do proprio 1_amostra.py. Com a semente original, o resultado tem de ser igual a amostra.csv, senao para.
Saidas: pesos_titulares.csv, pesos_reservas.csv, inclusao_por_estrato.csv e insumos_sorteio.json. Nenhuma traz valor de EBITDA."""
import contextlib, hashlib, io, json, platform, sys, time
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd, pyarrow

S = Path(__file__).resolve().parent; RAIZ = Path(sys.argv[1]); N = int(sys.argv[2])
fonte = (S/'1_amostra.py').read_text('utf-8')
marca = 'rng = np.random.default_rng(SEMENTE)'
assert fonte.count(marca) == 1
ns = {'__file__': str(S/'1_amostra.py'), '__name__': 'amostra'}
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile(fonte.split(marca)[0], '1_amostra.py', 'exec'), ns)  # monta 'a' com estrato e na_base, sem sortear
a, COTAS, SEMENTE = ns['a'], ns['COTAS'], ns['SEMENTE']
n = len(a)
comp = pd.factorize(a.company_id)[0]
base = a.na_base.to_numpy()
tam = a.estrato.value_counts()
ordem_estratos = [e for e, _ in sorted(COTAS.items(), key=lambda t: tam[t[0]])]  # igual ao 1_amostra.py
pos_estrato = {e: np.flatnonzero((a.estrato == e).to_numpy()) for e in ordem_estratos}


def sortear(semente):
    """Mesma regra de 1_amostra.py: base primeiro, depois o sorteio; companhia usada (titular ou reserva) nao volta."""
    u = np.random.default_rng(semente).random(n)
    usadas, sel = set(), []
    for e in ordem_estratos:
        q = COTAS[e]; alvo = q + max(3, q//3)
        p = pos_estrato[e]
        p = p[np.lexsort((u[p], ~base[p]))]
        k = 0
        for i in p:
            c = comp[i]
            if c in usadas:
                continue
            usadas.add(c); k += 1
            sel.append((i, k <= q, k))
            if k == alvo:
                break
    return sel


# 1. a semente original precisa repetir a amostra gravada, na ordem e no papel
am = pd.read_csv(S/'amostra.csv', encoding='utf-8-sig', usecols=['company_id', 'reference_date', 'estrato', 'papel', 'ordem_no_estrato'])
orig = sortear(SEMENTE)
feito = pd.DataFrame([(a.company_id.iloc[i], str(a.reference_date.iloc[i])[:10], a.estrato.iloc[i], 'titular' if t else 'reserva', k) for i, t, k in orig], columns=am.columns)
am['reference_date'] = am.reference_date.astype(str).str[:10]
if not feito.equals(am.astype(feito.dtypes.to_dict())):
    dif = feito.merge(am, how='outer', indicator=True)
    raise SystemExit(f'PAREI: a semente original nao repete amostra.csv. Linhas diferentes: {(dif._merge != "both").sum()}')
print('semente original repete amostra.csv:', len(feito), 'linhas,', sum(feito.papel == 'titular'), 'titulares')

# 2. simulacao
t0 = time.time(); cont = np.zeros(n, dtype=np.int64)
for s in range(1, N + 1):
    for i, titular, _ in sortear([SEMENTE, s]):
        if titular:
            cont[i] += 1
print('sementes', N, 'em', round(time.time() - t0), 's')
pi = cont/N
assert abs(pi.sum() - sum(COTAS.values())) < 1e-9, 'a soma das chances tem de ser o total de titulares'

# 3. saidas
tit = [i for i, t, _ in orig if t]
pesos = a.iloc[tit][['company_id', 'reference_date', 'estrato', 'na_base']].copy()
pesos['reference_date'] = pesos.reference_date.astype(str).str[:10]
pesos['vezes_titular'] = cont[tit]; pesos['sementes'] = N
pesos['prob_inclusao'] = pi[tit]
pesos['peso'] = 1/pi[tit]
pesos['erro_relativo_simulacao'] = np.sqrt((1 - pi[tit])/(N*pi[tit]))
pesos.to_csv(S/'pesos_titulares.csv', index=False, encoding='utf-8-sig')
# reservas: chance de a linha da reserva sair TITULAR (nao a de ser lida, que depende das faltas). So para o resultado ao lado
ir = [i for i, t, _ in orig if not t]
res_r = a.iloc[ir][['company_id', 'reference_date', 'estrato']].copy()
res_r['reference_date'] = res_r.reference_date.astype(str).str[:10]
res_r['ordem_no_estrato'] = [k for _, t, k in orig if not t]
res_r['vezes_titular'] = cont[ir]; res_r['sementes'] = N; res_r['prob_titular'] = pi[ir]; res_r['peso_proprio'] = 1/pi[ir]
res_r['erro_relativo_simulacao'] = np.sqrt((1 - pi[ir])/(N*pi[ir]))
res_r.to_csv(S/'pesos_reservas.csv', index=False, encoding='utf-8-sig')
print('reservas: maior erro relativo', round(res_r.erro_relativo_simulacao.max(), 3), '| peso proprio de', round(res_r.peso_proprio.min(), 1), 'a', round(res_r.peso_proprio.max(), 1))
linhas = []
for e in COTAS:
    m = (a.estrato == e).to_numpy(); mb = m & base
    w = pesos[pesos.estrato == e].peso
    linhas.append(dict(estrato=e, populacao_base=int(mb.sum()), populacao_painel=int(m.sum()), titulares=COTAS[e],
        base_com_chance_zero=int((cont[mb] == 0).sum()), fora_da_base_com_chance=int((cont[m & ~base] > 0).sum()),
        prob_min=pi[mb].min(), prob_mediana=float(np.median(pi[mb])), prob_max=pi[mb].max(),
        soma_dos_pesos=w.sum(), peso_min=w.min(), peso_mediano=w.median(), peso_max=w.max(),
        n_efetivo=w.sum()**2/(w**2).sum(), peso_simples=mb.sum()/COTAS[e]))
res = pd.DataFrame(linhas); res.to_csv(S/'inclusao_por_estrato.csv', index=False, encoding='utf-8-sig')
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
print(res.round(4).to_string(index=False))
print('maior erro relativo da simulacao nos titulares:', round(pesos.erro_relativo_simulacao.max(), 3))

# 4. insumos e linha 'fora'
fora = a[a.estrato == 'fora'][['company_id', 'reference_date', 'nivel_bloco8_3', 'nivel_dfc2', 'na_base']]
print('fora:'); print(fora.to_string(index=False))


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


arquivos = [RAIZ/'data/live/bloco8_3/painel_fundamentos.parquet', Path('C:/motor_execucoes/vivo_ebitda_dfc2/pit/reintegrado/analytical_wide.parquet'),
            RAIZ/'data/live/bases/viva_20261125_auditoria/base_principal.parquet', S/'1_amostra.py', S/'amostra.csv', S/'documentos_candidatos.csv', S/'3_probabilidades.py']
json.dump(dict(insumos={p.as_posix().replace(RAIZ.as_posix() + '/', ''): sha(p) for p in arquivos},
               versoes=dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__, pyarrow=pyarrow.__version__),
               semente_da_amostra=SEMENTE, sementes_da_simulacao=N, semente_da_simulacao='[SEMENTE, s], s = 1..N',
               observacao='Calculado depois do sorteio e antes de abrir titulares. Os hashes sao dos arquivos de agora; a igualdade com amostra.csv mostra que eles ainda geram o mesmo sorteio.',
               linha_fora=json.loads(fora.assign(reference_date=fora.reference_date.astype(str)).to_json(orient='records'))),
          open(S/'insumos_sorteio.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
