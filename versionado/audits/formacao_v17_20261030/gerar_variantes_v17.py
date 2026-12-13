"""Variantes da formação v17. Executar da raiz, depois de preparar_formacao_v17.py: python data/audits/formacao_v17_20261030/gerar_variantes_v17.py
1. limiar_3pp e limiar_10pp: o gerador da v15 (data/audits/formacao_v15_20261024/gerar_variantes_v15.py) sobre formacao_v17.json, como a v16 e a v16.1
   fizeram sobre as delas. A estimação as procura em variantes/<nome>/resultado.
2. so_chaves: a formação v16.2, com os insumos dela, mais só as chaves novas de preparar_formacao_v17.py (configure). Serve à trava: o que muda entre a
   v16.2 e esta variante é efeito das regras da v17, medido fora das entregas e célula a célula (causa regra).
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V162 = ROOT / "data/audits/formacao_v16_2_20261030"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


G = load("variantes_v15", ROOT / "data/audits/formacao_v15_20261024/gerar_variantes_v15.py")
G.O, G.SOURCE = O, O / "formacao_v17.json"
P = load("preparar_v17", O / "preparar_formacao_v17.py")


def only_keys():
    folder = O / "variantes" / "so_chaves"
    folder.mkdir(parents=True, exist_ok=True)
    base = json.loads((V162 / "formacao_v16_2.json").read_text("utf8"))
    cfg = P.configure(base)
    G.O = V162  # the inputs of v16.2 are relative to its folder
    try:
        cfg["inputs"] = {k: G.rebase(v, folder) for k, v in base["inputs"].items()}
    finally:
        G.O = O
    (folder / "formacao.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    run = subprocess.run([sys.executable, "-m", "marketdata", "formation", str(folder / "formacao.json")], capture_output=True, text=True)
    (folder / "formacao.log").write_text(run.stdout + run.stderr, encoding="utf8")
    if run.returncode:
        raise SystemExit(f"formação da variante so_chaves falhou (ver {folder / 'formacao.log'})")
    print("so_chaves", run.stdout.strip().splitlines()[-1][:300])


if __name__ == "__main__":
    G.main()
    only_keys()
