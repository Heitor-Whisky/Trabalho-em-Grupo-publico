"""Estimação da base v15.2: a da v15.1 (data/audits/estimacao_v15_1_20261026/estimar_v15_1.py), sem mudança de regra, com as duas
amostras das marcas novas: desde_2012 (sem as formações de 2011, o recorte contínuo proposto como período principal) e
sem_revisao_conhecida_nao_usada (sem as linhas que usam um trimestre de versão já revisada antes da formação). A formação e as variantes
de limiar são as da v15.1. As demais especificações devem reproduzir as da v15.1 (comparar_resultados_v15_2_v15_1.py confere).

Executar da raiz, com MKL_THREADING_LAYER=sequential:
    python data/audits/estimacao_v15_2_20261026/estimar_v15_2.py data/exports/mestrado_didatico_v15_2_20261026 data/audits/estimacao_v15_2_20261026/v15_2
Mesmas observações (básico × ampliado × mercado), com o script da v12:
    python data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py data/exports/mestrado_didatico_v15_2_20261026 data/audits/estimacao_v15_2_20261026/v15_2_mesma_amostra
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
V.SAMPLES = {**V.SAMPLES, "desde_2012": "formacao_2011", "sem_revisao_conhecida_nao_usada": "revisao_conhecida_nao_usada"}

if __name__ == "__main__":
    V.main()
