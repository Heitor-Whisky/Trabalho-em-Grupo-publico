"""Q1 passo 4b (cópia do p17b_3): a base inteira completa com o código do ramo 48d8db2 (motor_q1b) ou do master e1ca0abb (motor_q1m), nas duas tabelas,
com a lista e o registro de cada código, a COTAHIST de 2009 a 2026, o FRE de capital e o patrimônio da rodada4_base. Uso: q1_4b_base_inteira.py <motor_q1m|motor_q1b> <v15_3|v2_24_bruta>."""
import json, os, sys, time
from pathlib import Path
import polars as pl
B = Path('C:/motor_execucoes/trava_provas_20261210'); Q = Path('C:/motor_execucoes/pendencias_quantidade_20261211'); mot, n = sys.argv[1], sys.argv[2]; M = Q / mot; S = Q / 'saida' / 'q1_4'
REL = Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/live/rodada4_base')
os.environ['MARKETDATA_ROOT'] = str(REL.parent.parent.parent)  # só para ler o release do patrimônio
sys.path.insert(0, str(M))
import marketdata  # noqa: E402
assert Path(marketdata.__file__).resolve().is_relative_to(M.resolve())
from marketdata.live import capitalizacao as cap  # noqa: E402
from marketdata.live import liquidez_classe as lc  # noqa: E402
TAB = {'v15_3': B / 'privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet',
       'v2_24_bruta': Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet')}
COT = ['C:/motor_execucoes/cotahist_20261208/cotahist_vista_2010_2026.parquet', 'C:/motor_execucoes/trava_provas_20261210/saida_p17b/cotahist_vista_2009.parquet']
FRE_CAP = 'C:/motor_execucoes/fre_capital_20261207'
R = M / 'data/live/capitalizacao'
out = {'motor': mot, 'commit': (M / 'ORIGEM_COMMIT.txt').read_text().strip(), 'tabela': n}
t0 = time.time()
try:
    cap.executar_base_inteira(f'q1_{mot}_{n}', str(TAB[n]), str(R), str(S / f'oficial_{mot}_{n}'), meses_cobertura=['2026-06'], fre_capital=FRE_CAP,
                              patrimonio=str(REL), raiz=M, cotahist=COT)
    out['oficial'] = 'completou'
except SystemExit as e:
    out['oficial'] = str(e.code)[:600]
paradas = {}
_orig = cap.conferir_tesouraria_escala
def _tes(*a, **k):
    try:
        return _orig(*a, **k)
    except cap.TesourariaEscalaSuspeita as e:
        paradas['tesouraria_escala'] = e.lista.height
        return pl.DataFrame(schema=cap.TESOURARIA_ESCALA_SCHEMA | {'resolvida_por': pl.String})
cap.conferir_tesouraria_escala = _tes
cap.ERRO_PROVADO_DIVERGENTE = 'registrar'  # a divergência segue; ela fica em 'erro_provado_divergente' (a contagem vem do passo do registro)
regras, conferidos = cap.ler_regras(R)
pad = cap.INSUMOS_PADRAO; fre_p = [M / p for p in pad['fre']]; ev = M / pad['eventos']
base = pl.read_parquet(TAB[n])
d = cap.erro_provado_base_inteira(base, cap.ler_erro_provado(R))[2].height + cap.erro_provado_base_inteira(base, cap.ler_erro_provado_dezembro(R), 'dezembro_formacao')[2].height
paradas['erro_provado_divergente'] = d
est = cap.ler_estruturais(R)
r = cap.calcular_base_inteira(base, cap.ler_erro_provado(R), est, regras, conferidos,
                              [cap._ler_csv(p / cap.FRE_LIDO, infer_schema_length=0) for p in fre_p], [cap._ler_csv(p / cap.FRE_DOCUMENTOS, infer_schema_length=0) for p in fre_p],
                              pl.read_parquet(ev / cap.EVENTOS_ARQUIVO), pl.read_parquet(ev / cap.EMISSORES_ARQUIVO),
                              cap.ler_capital_fre(Path(FRE_CAP)), cap.ler_patrimonio(str(REL)),
                              cap.ler_cotacoes_unit(M / cap.COTACOES_UNIT, est) if any(e['regra']['tipo'] in cap.TIPOS_COM_UNIT for e in est['regras']) else None,
                              (lc.ler_regra(R), lc.ler_cotacoes(COT), lc.ler_conferidas(R), lc.ler_units(R)), cap.ler_erro_provado_dezembro(R))
out['paradas_registradas'] = paradas
out['segundos'] = round(time.time() - t0, 1)
tab = r['tabela']
tab.select(*cap.KEY, 'me_documental', *cap.REGISTRO_BASE_INTEIRA).write_parquet(S / f'bi_{mot}_{n}.parquet')
liq = r['liquidez_classe']
out['contagens_liquidez'] = liq['contagens']
out['casos_liquidez'] = dict(liq['casos'].group_by('caso').len().sort('caso').iter_rows())
if 'giro' in liq:
    liq['giro'].write_csv(S / f'bi_giro_{mot}_{n}.csv')
    liq['casos'].filter(pl.col('caso') == 'liquidez_giro_linha_ja_decidida').write_csv(S / f'bi_giro_ja_decidida_{mot}_{n}.csv')
out['correcoes'] = dict(tab.filter(pl.col('correcao_base_inteira').is_not_null()).group_by(pl.col('correcao_base_inteira').str.split(':').list.first()).len().sort('correcao_base_inteira').iter_rows())
(S / f'bi_{mot}_{n}.json').write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), 'utf8')
print(json.dumps(out, ensure_ascii=False, default=str)[:3000])
