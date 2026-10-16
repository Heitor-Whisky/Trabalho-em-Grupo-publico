"""Travas de regressão depois da limpeza de 14/10/2026: o rodar_travas_v11_2.py da revisão v11.2, com as saídas nesta pasta (travas/)
para não sobrescrever o registro oficial, mais as bases v11.2 e v11.3 (que usam as chaves novas e por isso entram sem a checagem de
chaves antigas). Executar da raiz:
    $env:MKL_THREADING_LAYER = "sequential"; python data/maintenance/limpeza_20261014/rodar_travas_pos_limpeza.py
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("travas_v11_2", ROOT / "data/audits/revisao_v11_2_20261005/travas/rodar_travas_v11_2.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.O = Path(__file__).resolve().parent / "travas"
module.O.mkdir(exist_ok=True)
module.BASES = module.BASES + [("v11_2", "examples/prepare_didactic_panel_v11_2.json", "data/exports/mestrado_didatico_v11_2_20261005"),
                               ("v11_3", "examples/prepare_didactic_panel_v11_3.json", "data/exports/mestrado_didatico_v11_3_20261006")]
old_keys = module.old_keys
module.old_keys = lambda label, cfg: cfg if label in ("v11_2", "v11_3") else old_keys(label, cfg)
module.main()
