"""Variantes de limiar da formação v16 (3 e 10 pp), pelo gerador da v15 (data/audits/formacao_v15_20261024/gerar_variantes_v15.py)
sobre formacao_v16.json, como a v15.5 fez sobre a dela.
Executar da raiz, depois de preparar_formacao_v16.py:
    python data/audits/formacao_v16_20261028/gerar_variantes_v16.py
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("variantes_v15", ROOT / "data/audits/formacao_v15_20261024/gerar_variantes_v15.py")
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)
G.O, G.SOURCE = O, O / "formacao_v16.json"

if __name__ == "__main__":
    G.main()
