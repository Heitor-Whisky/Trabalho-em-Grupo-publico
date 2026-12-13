"""Populacao da BASE por rodada, estrato e nivel, para o W2 (REGRA_PONDERACAO.md). Grava so chaves de grupo e contagens.

  python -I -X utf8 populacao_estrato_nivel.py <raiz do repositorio>

Usa o proprio codigo de 1_amostra.py ate a linha do sorteio (estratos e niveis identicos; nao sorteia e nao abre amostra.csv).
As colunas de valor ficam em memoria, so para formar os niveis. Nada alem de contagens e impresso ou gravado.
Para se algum insumo mudou ou se as contagens nao batem com inclusao_por_estrato.csv. A linha 'fora' nao entra.
"""
import contextlib, csv, hashlib, io, json, sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
S = AQUI.parent
RAIZ = Path(sys.argv[1]).resolve()


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


reg = json.loads((S / 'insumos_sorteio.json').read_text('utf-8'))
usados = [n for n in reg['insumos'] if n.endswith('.parquet') or n.endswith('/1_amostra.py')]
if len(usados) != 4:
    raise SystemExit(f'PAREI: esperava 3 parquets e 1_amostra.py em insumos_sorteio.json, achei {usados}')
for n in usados:
    if sha(Path(n) if Path(n).is_absolute() else RAIZ / n) != reg['insumos'][n]:
        raise SystemExit(f'PAREI: o insumo mudou desde o sorteio: {n}')
inclusao = S / 'inclusao_por_estrato.csv'
if sha(inclusao) != reg['pesos_do_medidor'][inclusao.name]:
    raise SystemExit('PAREI: inclusao_por_estrato.csv diferente do hash registrado')

fonte = (S / '1_amostra.py').read_text('utf-8')
marca = 'rng = np.random.default_rng(SEMENTE)'
if fonte.count(marca) != 1:
    raise SystemExit('PAREI: nao achei a linha do sorteio em 1_amostra.py')
ns = {'__file__': str(S / '1_amostra.py'), '__name__': 'amostra'}
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile(fonte.split(marca)[0], '1_amostra.py', 'exec'), ns)
a = ns['a']
a = a.loc[a.na_base & (a.estrato != 'fora'), ['estrato', 'nivel_bloco8_3', 'nivel_dfc2']]

with open(inclusao, encoding='utf-8-sig', newline='') as f:
    esperado = {r['estrato']: int(r['populacao_base']) for r in csv.DictReader(f)}
linhas = []
for rodada in ('bloco8_3', 'dfc2'):
    g = a.groupby(['estrato', 'nivel_' + rodada]).size()
    obtido = g.groupby(level=0).sum().to_dict()
    if obtido != esperado:
        raise SystemExit(f'PAREI: {rodada} nao bate com inclusao_por_estrato.csv: {obtido} x {esperado}')
    linhas += [{'rodada': rodada, 'estrato': e, 'nivel': n, 'populacao_base': int(q)} for (e, n), q in g.items()]
saida = AQUI / 'populacao_estrato_nivel.csv'
with open(saida, 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, list(linhas[0]))
    w.writeheader()
    w.writerows(linhas)
man = AQUI / 'insumos_ponderacao.json'
j = json.loads(man.read_text('utf-8')) if man.exists() else {}
j.setdefault('arquivos', {})[saida.name] = sha(saida)
j.setdefault('origem', {})[saida.name] = {n: reg['insumos'][n] for n in usados}
man.write_text(json.dumps(j, ensure_ascii=False, indent=1), 'utf-8')
for r in linhas:
    print(r)
print('total por rodada:', sum(r['populacao_base'] for r in linhas) // 2, '| bate com inclusao_por_estrato.csv nas duas rodadas')
