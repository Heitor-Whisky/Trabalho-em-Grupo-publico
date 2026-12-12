"""Ponto de entrada único das cadeias de entrega (v15.5, revisão geral de 28/10/2026), no lugar dos rodar_*.sh com o Python fixo.

Uso, da raiz e no ambiente do projeto (P314):
    python scripts/rodar_entrega.py <cadeia.json>   (a cadeia da v15.5, data/audits/didatico_v15_5_20261028, está na tag arquivo-pre-reorganizacao)
    python scripts/rodar_entrega.py <cadeia.json> --desde estimacao --ate selo
    python scripts/rodar_entrega.py <cadeia.json> --listar
A cadeia é um JSON {"descricao": texto, "passos": [{"nome", "log", "comando": [...], "requer_ausente": caminho opcional}]}. Em cada
comando, "{python}" vira o Python que roda este script (sys.executable). O ambiente de cada passo tem MKL_THREADING_LAYER=sequential,
PYTHONUTF8=1 e PYTHONIOENCODING=utf-8, sem PYTHONPATH. A saída de cada passo vai para o seu log; a cadeia para no primeiro erro e mostra
o fim do log. "requer_ausente": o passo recusa começar se o caminho existir (a preparação da base não reescreve uma entrega).
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = {"MKL_THREADING_LAYER": "sequential", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}


def load(path):
    chain = json.loads(Path(path).read_text("utf8"))
    names = [p["nome"] for p in chain["passos"]]
    if len(set(names)) != len(names):
        raise SystemExit("passos com nome repetido na cadeia")
    return chain


def select(steps, start=None, end=None):
    names = [p["nome"] for p in steps]
    for n in (start, end):
        if n is not None and n not in names:
            raise SystemExit(f"passo desconhecido: {n} (passos: {', '.join(names)})")
    i = names.index(start) if start else 0
    j = names.index(end) + 1 if end else len(steps)
    return steps[i:j]


def run(step, env):
    if step.get("requer_ausente") and (ROOT / step["requer_ausente"]).exists():
        raise SystemExit(f"{step['nome']}: {step['requer_ausente']} já existe (afaste antes de refazer)")
    command = [sys.executable if c == "{python}" else c for c in step["comando"]]
    log = ROOT / step["log"]
    log.parent.mkdir(parents=True, exist_ok=True)
    started = time.time()
    print(f"== {step['nome']} {time.strftime('%H:%M:%S')}", flush=True)
    with log.open("w", encoding="utf8") as out:
        code = subprocess.run(command, cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT).returncode
    if code:
        tail = log.read_text("utf8", errors="replace").splitlines()[-20:]
        print("\n".join(tail))
        raise SystemExit(f"== falhou: {step['nome']} (código {code}; log em {step['log']})")
    print(f"   ok em {time.time() - started:.0f} s", flush=True)


def main(argv=None):
    a = argparse.ArgumentParser(description="Roda uma cadeia de entrega passo a passo")
    a.add_argument("cadeia", type=Path)
    a.add_argument("--desde")
    a.add_argument("--ate")
    a.add_argument("--listar", action="store_true")
    args = a.parse_args(argv)
    chain = load(args.cadeia)
    steps = select(chain["passos"], args.desde, args.ate)
    if args.listar:
        for p in steps:
            print(f"{p['nome']}: {' '.join(p['comando'])}")
        return
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"} | ENV
    print(chain.get("descricao", ""), flush=True)
    for p in steps:
        run(p, env)
    print(f"== cadeia completa {time.strftime('%H:%M:%S')}")


if __name__ == "__main__":
    main()
