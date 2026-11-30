"""Runs decidir.py --tudo once, in memory, with nine wrong decisions together (one per kind of failure): each must fail. Nothing is written."""
import contextlib, io, re, runpy, sys
R, V = sys.argv[1:3]
sys.stdout.reconfigure(encoding='utf8')
sys.path.insert(0, V + '/scripts')
import decisoes_vizinhas as dv
import copy
good = copy.deepcopy(dv.ROWS)
def put(k, **kw): dv.ROWS[k] = dict(copy.deepcopy(good[k]), **kw)
def doc(k, old, new): put(k, docs=[new if d == old else d for d in good[k]['docs']]); assert dv.ROWS[k]['docs'] != good[k]['docs'], (k, old)
def all_wrong():
    doc(('020605', '2019-12-31'), dv.F('90158', 638059981), dv.F('90158', 638059982))          # table quantity
    doc(('020931', '2012-09-30'), dv.I('351793', '108.807.556'), dv.I('351793', '108.807.557'))  # act text
    doc(('012319', '2012-12-31'), ('indice', '361488', ('2012', '2012-12-19', 'HOMOLOGA')), ('indice', '361488', ('2012', '2012-12-18', 'HOMOLOGA')))  # index date
    doc(('024392', '2022-03-31'), ('aberto', '112866', (3891569750, 0, 23180980)), ('aberto', '112866', (3891569750, 0, 1)))  # open data
    put(('020478', '2015-06-30'), docs=[dv.I('476068', '1.136.363.636')])                         # delivered after the formation
    put(('024392', '2025-06-30'), issued={'ON': 512630884})                                       # base_certa that is not
    put(('020478', '2015-12-31'), verdict='erro_provado')                                        # error that is not
    put(('020346', '2014-09-30'), issued={'ON': 41609103})                                        # rounding to the thousands
    put(('020605', '2020-09-30'), docs=[dv.F('90158', 638059981), dv.F('108763', 140429812)])     # another company
all_wrong(); expected = {k for k in dv.ROWS if dv.ROWS[k] != good[k]}
sys.argv = ['decidir.py', R, 'NAO_GRAVAR.csv', '--tudo']
buf = io.StringIO()
try:
    with contextlib.redirect_stdout(buf): runpy.run_path(V + '/scripts/decidir.py')
    code = 0
except SystemExit as e: code = e.code
lines = buf.getvalue().splitlines()
print('exit', code, '|', lines[0]); print('\n'.join(x[:190] for x in lines[1:]))
missed = [k for k in expected if not any(str(k) in x for x in lines)]
print('wrong rows', len(expected), '| not caught', missed)
sys.exit(1 if missed or len(lines) - 1 != len(expected) else 0)
