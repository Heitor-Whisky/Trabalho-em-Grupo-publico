"""Estimação da base v12.4: a da v12.3 (data/audits/estimacao_v12_3_20261018/estimar_v12_3.py: modelos, grade, winsorização 2,5%/97,5% e
variantes), importada sem mudança de regra, com a amostra sem_preco_bruto_abaixo_1 (fechamento bruto da COTAHIST na entrada < R$ 1, v12.4)
e as variantes de limiar refeitas sobre a formação v12.4 (data/audits/formacao_v12_4_20261018/variantes).

Executar da raiz, com MKL_THREADING_LAYER=sequential:
    python data/audits/estimacao_v12_4_20261018/estimar_v12_4.py data/exports/mestrado_didatico_v12_4_20261018 data/audits/estimacao_v12_4_20261018/v12_4
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("estimar_v12_3", ROOT / "data/audits/estimacao_v12_3_20261018/estimar_v12_3.py")
V123 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V123)
V123.SAMPLES = {**V123.SAMPLES, "sem_preco_bruto_abaixo_1": "preco_bruto_abaixo_1"}
V123.VARIANTS = ROOT / "data/audits/formacao_v12_4_20261018/variantes"
V123.MAIN_FORMATION = ROOT / "data/audits/formacao_v12_4_20261018/resultado/painel_formacao.parquet"

if __name__ == "__main__":
    V123.main()
