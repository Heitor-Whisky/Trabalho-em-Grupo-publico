"""Variantes de limiar da formação v15 (robustez da estimação): a formação v15 com o limiar de divergência das correções de evento de
3 e de 10 pp, no lugar de 5 pp (market_signals.event_corrections.divergence), como as da v14.1. A estimação v15 as procura em
variantes/<nome>/resultado (estimar_v15.py) e pulava a variante ausente.

Executar da raiz, depois de preparar_formacao_v15.py:
    python data/audits/formacao_v15_20261024/gerar_variantes_v15.py
Para cada variante, escreve variantes/<nome>/formacao.json (os caminhos de entrada da formação v15 refeitos a partir da pasta da
variante) e roda a formação na pasta da variante.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SOURCE = O / "formacao_v15.json"
VARIANTS = {"limiar_3pp": 0.03, "limiar_10pp": 0.10}


def rebase(value, folder):
    """A relative input path of the v15 formation, rewritten relative to the variant folder."""
    if isinstance(value, list):
        return [rebase(v, folder) for v in value]
    if isinstance(value, str) and not os.path.isabs(value):
        return Path(os.path.relpath(O / value, folder)).as_posix()
    return value


def main():
    base = json.loads(SOURCE.read_text("utf8"))
    if base["market_signals"]["event_corrections"]["divergence"] != 0.05:
        raise SystemExit("a formação v15 não tem o limiar principal de 5 pp")
    for name, divergence in VARIANTS.items():
        folder = O / "variantes" / name
        folder.mkdir(parents=True, exist_ok=True)
        cfg = json.loads(json.dumps(base))
        cfg["inputs"] = {k: rebase(v, folder) for k, v in base["inputs"].items()}
        cfg["market_signals"]["event_corrections"]["divergence"] = divergence
        (folder / "formacao.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
        run = subprocess.run([sys.executable, "-m", "marketdata", "formation", str(folder / "formacao.json")], capture_output=True, text=True)
        (folder / "formacao.log").write_text(run.stdout + run.stderr, encoding="utf8")
        if run.returncode:
            raise SystemExit(f"formação da variante {name} falhou (ver {folder / 'formacao.log'})")
        print(name, run.stdout.strip().splitlines()[-1][:300])


if __name__ == "__main__":
    main()
