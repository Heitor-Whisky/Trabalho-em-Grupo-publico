"""Travas de regressão depois da limpeza de 05/10/2026: o mesmo rodar_travas.py da revisão v11.1, com as saídas nesta pasta (travas/)
para não sobrescrever o registro oficial da v11.1. Executar da raiz:
    $env:MKL_THREADING_LAYER = "sequential"; python data/maintenance/limpeza_20261005/rodar_travas_pos_limpeza.py
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("travas_v11_1", ROOT / "data/audits/revisao_v11_1_20261004/travas/rodar_travas.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.O = Path(__file__).resolve().parent / "travas"
module.main()
