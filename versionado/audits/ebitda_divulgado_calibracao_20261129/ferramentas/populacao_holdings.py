"""Populacao da BASE por rodada, estrato, nivel e situacao de holding, para o W2 sem holdings (D1 e D2, 29/11/2026).

  python -I -X utf8 populacao_holdings.py <raiz do repositorio>

Holding = o setor do FCA NA DATA (setor_fca_na_data) comeca com 'Emp. Adm. Part.'. O cadastro atual nao e usado.
Grava so chaves e contagens. Sempre grava, e registra o hash em insumos_ponderacao.json:
  populacao_sem_setor.csv     quantas linhas da base nao tem setor do FCA na data, por rodada, estrato e nivel
  linhas_sem_setor_fca.csv    as chaves (companhia e exercicio) dessas linhas
Se houver alguma linha assim, PARA com erro (D2): elas ficam contadas a parte, populacao_estrato_nivel_holding.csv nao e
gravado (o antigo e o registro dele saem), e ponderar.py nao calcula o W2 sem holdings. Se nao houver, grava esse arquivo.

Estratos e niveis vem do proprio 1_amostra.py, ate a linha do sorteio, como em populacao_estrato_nivel.py. amostra.csv nao
e aberto. As colunas de valor ficam so na memoria, para formar os niveis. Nada alem de chaves e contagens e impresso.
"""
import contextlib, csv, hashlib, io, json, sys
from collections import Counter
from pathlib import Path

AQUI = Path(__file__).resolve().parent
S = AQUI.parent
HOLDING = 'Emp. Adm. Part.'
RODADAS = ('bloco8_3', 'dfc2')
POPULACAO, SEM_SETOR, CHAVES = 'populacao_estrato_nivel_holding.csv', 'populacao_sem_setor.csv', 'linhas_sem_setor_fca.csv'
BASE = 'data/live/bases/viva_20261125_auditoria/base_principal.parquet'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def situacao(setores):
    """setores: os textos de setor da chave na base (a chave pode se repetir). 'sim', 'nao' ou 'sem_setor'."""
    s = {'' if x is None or x != x else str(x).strip() for x in setores}
    if len(s) > 1:
        raise SystemExit(f'PAREI: a mesma chave da base tem setores diferentes: {sorted(s)}')
    s = s.pop() if s else ''
    return 'sem_setor' if s.lower() in ('', 'nan', 'none') else 'sim' if s.startswith(HOLDING) else 'nao'


def contar(linhas, setores):
    """linhas: [(chave, estrato, {rodada: nivel})]; setores: {chave: textos}. Devolve contagens e as chaves sem setor."""
    cont, sem = Counter(), []
    if len({k for k, _, _ in linhas}) != len(linhas):
        raise SystemExit('PAREI: chave repetida na populacao')
    for k, estrato, niveis in linhas:
        s = situacao(setores.get(k, ()))
        if s == 'sem_setor':
            sem.append(k)
        for rodada, nivel in niveis.items():
            cont[rodada, estrato, nivel, s] += 1
    return cont, sorted(sem)


def salvar(cont, sem, origem, pasta=AQUI):
    """Grava os arquivos e os hashes. Para com erro, depois de contar a parte, se houver linha sem setor."""
    pasta = Path(pasta)

    def gravar(nome, campos, linhas):
        with open(pasta / nome, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.writer(f)
            w.writerow(campos)
            w.writerows(linhas)

    gravar(SEM_SETOR, ['rodada', 'estrato', 'nivel', 'linhas_sem_setor'],
           sorted([*k[:3], n] for k, n in cont.items() if k[3] == 'sem_setor'))
    gravar(CHAVES, ['company_id', 'exercicio'], sem)
    if not sem:  # todas as celulas tem as duas situacoes, com zero quando nao ha nenhuma
        gravar(POPULACAO, ['rodada', 'estrato', 'nivel', 'emp_adm_part', 'populacao_base'],
               [[*c, s, cont[(*c, s)]] for c in sorted({k[:3] for k in cont}) for s in ('nao', 'sim')])
    else:
        (pasta / POPULACAO).unlink(missing_ok=True)
    man = pasta / 'insumos_ponderacao.json'
    j = json.loads(man.read_text('utf-8')) if man.exists() else {}
    arquivos, de_onde = j.setdefault('arquivos', {}), j.setdefault('origem', {})
    for nome in (SEM_SETOR, CHAVES, POPULACAO):
        arquivos.pop(nome, None)
        de_onde.pop(nome, None)
        if nome != POPULACAO or not sem:
            arquivos[nome], de_onde[nome] = sha(pasta / nome), origem
    man.write_text(json.dumps(j, ensure_ascii=False, indent=1), 'utf-8')
    if sem:
        raise SystemExit(f'PAREI (D2): {len(sem)} linha(s) da base sem setor do FCA na data, contadas a parte em {SEM_SETOR}. '
                         'O W2 sem holdings nao sera calculado.')


def ler_base(raiz):
    """Confere os hashes do sorteio e devolve linhas (sem a 'fora') e setores."""
    import pyarrow.parquet as pq
    reg = json.loads((S / 'insumos_sorteio.json').read_text('utf-8'))
    usados = [n for n in reg['insumos'] if n.endswith('.parquet') or n.endswith('/1_amostra.py')]
    if len(usados) != 4 or BASE not in usados:
        raise SystemExit(f'PAREI: esperava 3 parquets e 1_amostra.py em insumos_sorteio.json, achei {usados}')
    for n in usados:
        if sha(Path(n) if Path(n).is_absolute() else raiz / n) != reg['insumos'][n]:
            raise SystemExit(f'PAREI: o insumo mudou desde o sorteio: {n}')
    fonte = (S / '1_amostra.py').read_text('utf-8')
    marca = 'rng = np.random.default_rng(SEMENTE)'
    if fonte.count(marca) != 1:
        raise SystemExit('PAREI: nao achei a linha do sorteio em 1_amostra.py')
    ns = {'__file__': str(S / '1_amostra.py'), '__name__': 'amostra'}
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(fonte.split(marca)[0], '1_amostra.py', 'exec'), ns)
    a = ns['a']
    a = a.loc[a.na_base & (a.estrato != 'fora'), ['company_id', 'reference_date', 'estrato', *('nivel_' + r for r in RODADAS)]]
    linhas = [((c, d.strftime('%Y-%m-%d')), e, dict(zip(RODADAS, n))) for c, d, e, *n in a.itertuples(index=False)]
    setores = {}
    for r in pq.read_table(raiz / BASE, columns=['company_id', 'reference_date', 'setor_fca_na_data']).to_pylist():
        setores.setdefault((r['company_id'], str(r['reference_date'])[:10]), set()).add(r['setor_fca_na_data'])
    faltam = [k for k, _, _ in linhas if k not in setores]
    if faltam:
        raise SystemExit(f'PAREI: {len(faltam)} chave(s) da populacao nao estao na base')
    return linhas, setores, {n: reg['insumos'][n] for n in usados}


def conferir_populacao(cont, pasta=AQUI):
    """A soma das situacoes tem de repetir populacao_estrato_nivel.csv, celula por celula."""
    with open(Path(pasta) / 'populacao_estrato_nivel.csv', encoding='utf-8-sig', newline='') as f:
        esperado = {(r['rodada'], r['estrato'], r['nivel']): int(r['populacao_base']) for r in csv.DictReader(f)}
    obtido = Counter()
    for k, n in cont.items():
        obtido[k[:3]] += n
    if dict(obtido) != esperado:
        raise SystemExit('PAREI: as contagens nao batem com populacao_estrato_nivel.csv')


if __name__ == '__main__':
    raiz = Path(sys.argv[1]).resolve()
    linhas, setores, origem = ler_base(raiz)
    cont, sem = contar(linhas, setores)
    conferir_populacao(cont)
    for k, n in sorted(cont.items()):
        print(*k, n)
    print('linhas:', len(linhas), '| por situacao em cada rodada:',
          {r: {s: sum(n for k, n in cont.items() if (k[0], k[3]) == (r, s)) for s in ('nao', 'sim', 'sem_setor')} for r in RODADAS})
    print('chaves sem setor:', sem)
    salvar(cont, [(c, d[:4]) for c, d in sem], origem)
