"""Variantes de limiar da formação v15.5 (3 e 10 pp), pelo gerador da v15 (data/audits/formacao_v15_20261024/gerar_variantes_v15.py)
sobre formacao_v15_5.json. As variantes da v15.1, que a estimação v15.3 usava, têm o mesmo beta das sucessões que a v15.5 corrige.
Executar da raiz, depois de preparar_formacao_v15_5.py:
    python data/audits/formacao_v15_5_20261028/gerar_variantes_v15_5.py
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("variantes_v15", ROOT / "data/audits/formacao_v15_20261024/gerar_variantes_v15.py")
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)
G.O, G.SOURCE = O, O / "formacao_v15_5.json"

if __name__ == "__main__":
    G.main()
