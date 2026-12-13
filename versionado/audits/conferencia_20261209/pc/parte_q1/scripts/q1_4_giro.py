"""Q1 passo 4a (e): liquidez_classe.giro sobre a linha-base crua das duas tabelas, sem decididas, com o código do master (motor_q1m, e1ca0abb)
ou do ramo claude/project-thread-4cfjjs (motor_q1b, 48d8db2), a COTAHIST inteira de 2009 a 2026 e o mapa de séries da própria regra (como na P17b).
Uso: q1_4_giro.py <motor_q1m|motor_q1b>. Grava as medidas por linha; a comparação é o q1_4_comparar.py."""
import json, sys
from pathlib import Path
import polars as pl
c = pl.col
B = Path('C:/motor_execucoes/pendencias_quantidade_20261211'); mot = sys.argv[1]; M = B / mot; S = B / 'saida' / 'q1_4'
sys.path.insert(0, str(M))
import marketdata  # noqa: E402
assert Path(marketdata.__file__).resolve().is_relative_to(M.resolve())
from marketdata.live import liquidez_classe as lc  # noqa: E402
TAB = {'v15_3': 'C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet',
       'v2_24_bruta': 'C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet'}
R = M / 'data/live/capitalizacao'
regra = lc.ler_regra(R)
cot = lc.ler_cotacoes(['C:/motor_execucoes/cotahist_20261208/cotahist_vista_2010_2026.parquet', 'C:/motor_execucoes/trava_provas_20261210/saida_p17b/cotahist_vista_2009.parquet'])
units = lc.ler_units(R)
out = {'motor': mot, 'commit': (M / 'ORIGEM_COMMIT.txt').read_text().strip(), 'regra': regra['version']}
for n, p in TAB.items():
    base = pl.read_parquet(p)
    _, mapa = lc.medir(base, cot, regra, units)
    fix, casos, med = lc.giro(base, cot, mapa, regra, set())
    med.write_parquet(S / f'giro_medidas_{mot}_{n}.parquet')
    out[n] = lc.contagens_giro(med, fix, casos)['giro']
    print(n, json.dumps(out[n], ensure_ascii=False), flush=True)
(S / f'giro_{mot}.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), 'utf8')
