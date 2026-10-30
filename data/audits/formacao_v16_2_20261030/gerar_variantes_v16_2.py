"""Variantes de limiar da formação v16.2 (3 e 10 pp), pelo gerador da v15 (data/audits/formacao_v15_20261024/gerar_variantes_v15.py)
sobre formacao_v16_2.json, como a v16 e a v16.1 fizeram sobre as delas.
Executar da raiz, depois de preparar_formacao_v16_2.py:
    python data/audits/formacao_v16_2_20261030/gerar_variantes_v16_2.py
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("variantes_v15", ROOT / "data/audits/formacao_v15_20261024/gerar_variantes_v15.py")
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)
G.O, G.SOURCE = O, O / "formacao_v16_2.json"

if __name__ == "__main__":
    G.main()
