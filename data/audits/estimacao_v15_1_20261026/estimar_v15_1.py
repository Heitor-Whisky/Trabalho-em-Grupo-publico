"""Estimação da base v15.1: a da v15 (data/audits/estimacao_v15_20261025/estimar_v15.py, e por ela as regras da v14.1 até a v12.3),
sem mudança de regra, com a formação v15.1 e as variantes de limiar sobre ela (data/audits/formacao_v15_1_20261026/variantes).

Executar da raiz, com MKL_THREADING_LAYER=sequential:
    python data/audits/estimacao_v15_1_20261026/estimar_v15_1.py data/exports/mestrado_didatico_v15_1_20261026 data/audits/estimacao_v15_1_20261026/v15_1
Mesmas observações (básico × ampliado × mercado), com o script da v12:
    python data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py data/exports/mestrado_didatico_v15_1_20261026 data/audits/estimacao_v15_1_20261026/v15_1_mesma_amostra
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("estimar_v15", ROOT / "data/audits/estimacao_v15_20261025/estimar_v15.py")
V15 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V15)
V = V15.V
V.VARIANTS = ROOT / "data/audits/formacao_v15_1_20261026/variantes"
V.MAIN_FORMATION = ROOT / "data/audits/formacao_v15_1_20261026/resultado/painel_formacao.parquet"

if __name__ == "__main__":
    V.main()
