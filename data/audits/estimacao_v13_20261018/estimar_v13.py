"""Estimação da base v13: a da v12.4 (data/audits/estimacao_v12_4_20261018/estimar_v12_4.py, que importa a da v12.3: modelos, grade,
winsorização 2,5%/97,5%, amostras e variantes), importada sem mudança de regra, com a formação v13 e as variantes de limiar refeitas sobre
ela (data/audits/formacao_v13_20261018/variantes).

Executar da raiz, com MKL_THREADING_LAYER=sequential:
    python data/audits/estimacao_v13_20261018/estimar_v13.py data/exports/mestrado_didatico_v13_20261018 data/audits/estimacao_v13_20261018/v13
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("estimar_v12_4", ROOT / "data/audits/estimacao_v12_4_20261018/estimar_v12_4.py")
V124 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V124)
V = V124.V123
V.VARIANTS = ROOT / "data/audits/formacao_v13_20261018/variantes"
V.MAIN_FORMATION = ROOT / "data/audits/formacao_v13_20261018/resultado/painel_formacao.parquet"

if __name__ == "__main__":
    V.main()
