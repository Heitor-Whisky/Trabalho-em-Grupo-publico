"""Estimação da base v14.1: a da v14 (data/audits/estimacao_v14_20261019/estimar_v14.py e, por ela, as regras da v13, da v12.4 e da
v12.3: modelos, grade, winsorização 2,5%/97,5%, amostras e variantes), sem mudança de regra, com a formação v14.1 e as variantes de
limiar refeitas sobre ela. Amostras novas por marca: sem_capitalizacao_unit e sem_capitalizacao_unit_alupar.

Executar da raiz, com MKL_THREADING_LAYER=sequential:
    python data/audits/estimacao_v14_1_20261019/estimar_v14_1.py data/exports/mestrado_didatico_v14_1_20261019 data/audits/estimacao_v14_1_20261019/v14_1
A mesma função estima a entrega do cenário conjunto (critérios anteriores), com os limites de winsorização dela:
    python data/audits/estimacao_v14_1_20261019/estimar_v14_1.py data/exports/mestrado_didatico_v14_1_criterios_anteriores_20261019 data/audits/estimacao_v14_1_20261019/criterios_anteriores
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("estimar_v14", ROOT / "data/audits/estimacao_v14_20261019/estimar_v14.py")
V14 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V14)
V = V14.V
V.SAMPLES = {**V.SAMPLES, "sem_capitalizacao_unit": "capitalizacao_unit", "sem_capitalizacao_unit_alupar": "capitalizacao_unit_alupar"}
V.VARIANTS = ROOT / "data/audits/formacao_v14_1_20261019/variantes"
V.MAIN_FORMATION = ROOT / "data/audits/formacao_v14_1_20261019/resultado/painel_formacao.parquet"

if __name__ == "__main__":
    V.main()
