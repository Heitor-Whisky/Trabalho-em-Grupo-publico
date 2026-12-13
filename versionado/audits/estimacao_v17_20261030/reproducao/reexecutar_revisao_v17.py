"""Reexecuta na v17 a reprodução independente da revisão geral (v1_ a v4_, sem o módulo de estimação), como pede a verificação do plano.

Executar da raiz: python data/audits/estimacao_v17_20261030/reproducao/reexecutar_revisao_v17.py
Os scripts de data/audits/revisao_geral_v16_2_20261030 não são editados: cada um é copiado para esta pasta com os caminhos trocados, e a saída vai para v<n>_v17.log.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SOURCE = ROOT / "data/audits/revisao_geral_v16_2_20261030"
SWAPS = [("data/exports/mestrado_didatico_v16_2_20261030", "data/exports/mestrado_didatico_v17_20261030"), ("data/exports/v16_2_20261030", "data/exports/v17_20261030"),
         ("data/audits/formacao_v16_2_20261030/formacao_v16_2.json", "data/audits/formacao_v17_20261030/formacao_v17.json"),
         ("data/audits/formacao_v16_2_20261030", "data/audits/formacao_v17_20261030"),
         ("data/audits/estimacao_v16_2_20261030/v16_2", "data/audits/estimacao_v17_20261030/v17"), ("examples/prepare_didactic_panel_v16_2.json", "examples/prepare_didactic_panel_v17.json"),
         ("data/research/ff3_capitalizacao_v15_3_20261027", "data/research/ff3_capitalizacao_v17_20261030")]


def main():
    env = {**os.environ, "PYTHONUTF8": "1", "MKL_THREADING_LAYER": "sequential"}
    env.pop("PYTHONPATH", None)
    failed = []
    for name in ("v1_reproducao", "v2_mercado", "v3_motor", "v4_robustez"):
        text = (SOURCE / f"{name}.py").read_text("utf8")
        for a, b in SWAPS:
            text = text.replace(a, b)
        copy = O / f"{name}_v17.py"
        copy.write_text(text, encoding="utf8")
        run = subprocess.run([sys.executable, str(copy)], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf8", errors="replace")
        (O / f"{name}_v17.log").write_text(run.stdout + run.stderr, encoding="utf8")
        print(name, run.returncode)
        if run.returncode:
            failed.append(name)
    if failed:
        raise SystemExit(f"falharam: {failed}")


if __name__ == "__main__":
    main()
