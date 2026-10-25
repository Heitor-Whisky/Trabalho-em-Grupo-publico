"""Estimação da base v15: a da v14.1 (data/audits/estimacao_v14_1_20261019/estimar_v14_1.py e, por ela, as regras da v14, da v13, da
v12.4 e da v12.3: modelos, grade, winsorização 2,5%/97,5%, amostras e variantes), sem mudança de regra, com a formação v15 e as
variantes de limiar procuradas sobre ela (data/audits/formacao_v15_20261024/variantes; a estimação da v12.3 pula a variante cujo
arquivo não existe). Amostra nova por marca: sem_capitalizacao_quantidade_documental. Sem a estimação do cenário conjunto (retirado).

Executar da raiz, com MKL_THREADING_LAYER=sequential:
    python data/audits/estimacao_v15_20261025/estimar_v15.py data/exports/mestrado_didatico_v15_20261025 data/audits/estimacao_v15_20261025/v15
Mesmas observações (básico × ampliado × mercado), com o script da v12:
    python data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py data/exports/mestrado_didatico_v15_20261025 data/audits/estimacao_v15_20261025/v15_mesma_amostra
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("estimar_v14_1", ROOT / "data/audits/estimacao_v14_1_20261019/estimar_v14_1.py")
V141 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V141)
V = V141.V
V.SAMPLES = {**V.SAMPLES, "sem_capitalizacao_quantidade_documental": "capitalizacao_quantidade_documental"}
V.VARIANTS = ROOT / "data/audits/formacao_v15_20261024/variantes"
V.MAIN_FORMATION = ROOT / "data/audits/formacao_v15_20261024/resultado/painel_formacao.parquet"

if __name__ == "__main__":
    V.main()
