"""Calibra os pesos a populacao da base por estrato, antes de abrir titulares. Nao usa EBITDA. Uso: python -I -X utf8 4_calibrar_pesos.py
peso_cal = peso * N_h / soma dos pesos do estrato, com os 100 titulares. Nao e refeito depois das faltas (REGRA_PONDERACAO.md)."""
import hashlib, json
from pathlib import Path
import pandas as pd

S = Path(__file__).resolve().parent
p = pd.read_csv(S/'pesos_titulares.csv', encoding='utf-8-sig')
r = pd.read_csv(S/'inclusao_por_estrato.csv', encoding='utf-8-sig').set_index('estrato')
assert len(p) == 100 and (p.groupby('estrato').size() == r.titulares.reindex(sorted(r.index))).all()
fator = r.populacao_base / p.groupby('estrato').peso.sum()
p['fator_calibracao'] = p.estrato.map(fator)
p['peso_cal'] = p.peso * p.fator_calibracao
soma = p.groupby('estrato').peso_cal.sum()
assert ((soma - r.populacao_base).abs() < 1e-6).all() and abs(p.peso_cal.sum() - 2516) < 1e-6
p[['company_id', 'reference_date', 'estrato', 'prob_inclusao', 'peso', 'fator_calibracao', 'peso_cal']].to_csv(S/'pesos_calibrados.csv', index=False, encoding='utf-8-sig')
print(fator.round(4).to_dict())
j = json.loads((S/'insumos_sorteio.json').read_text('utf-8'))
j['pesos_do_medidor'] = {n: hashlib.sha256((S/n).read_bytes()).hexdigest()
                         for n in ('pesos_titulares.csv', 'pesos_reservas.csv', 'pesos_calibrados.csv', 'inclusao_por_estrato.csv', 'populacao_por_estrato.csv', '4_calibrar_pesos.py')}
(S/'insumos_sorteio.json').write_text(json.dumps(j, ensure_ascii=False, indent=1), 'utf-8')
print('gravado pesos_calibrados.csv; soma', round(p.peso_cal.sum(), 6))
