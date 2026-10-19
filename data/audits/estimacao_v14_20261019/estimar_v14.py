"""Estimação da base v14: a da v13 (data/audits/estimacao_v13_20261018/estimar_v13.py, que importa as regras da v12.4 e da v12.3: modelos,
grade, winsorização 2,5%/97,5%, amostras e variantes), importada sem mudança de regra, com a formação v14 e as variantes de limiar
refeitas sobre ela (data/audits/formacao_v14_20261019/variantes). Amostras novas por marca: sem_liquidez_flexivel (a regra de liquidez
da v13), sem_historico_curto, sem_ativo_anterior_individual e sem_contexto_restrito_superado.

Executar da raiz, com MKL_THREADING_LAYER=sequential:
    python data/audits/estimacao_v14_20261019/estimar_v14.py data/exports/mestrado_didatico_v14_20261019 data/audits/estimacao_v14_20261019/v14
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("estimar_v13", ROOT / "data/audits/estimacao_v13_20261018/estimar_v13.py")
V13 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V13)
V = V13.V
V.SAMPLES = {**V.SAMPLES, "sem_liquidez_flexivel": "liquidez_flexivel", "sem_historico_curto": "historico_menor_que_um_ano", "sem_ativo_anterior_individual": "ativo_anterior_individual",
             "sem_contexto_restrito_superado": "contexto_restrito_superado"}
V.VARIANTS = ROOT / "data/audits/formacao_v14_20261019/variantes"
V.MAIN_FORMATION = ROOT / "data/audits/formacao_v14_20261019/resultado/painel_formacao.parquet"

if __name__ == "__main__":
    V.main()
