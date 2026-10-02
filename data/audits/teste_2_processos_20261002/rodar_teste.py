"""Teste: reintegração completa da rodada reapresentada com 2 processos, sob o vigia de memória.

Executar da raiz: python data/audits/teste_2_processos_20261002/rodar_teste.py
Roda executar_limitado.py (--workers 2 --piso 4) e registra, a cada segundo, a memória do grupo de
processos (pai e filhos) e a memória livre do sistema (memoria.csv). Depois compara o resultado com
a reintegração da v10d: sha256 de cada partição (checkpoints.json) e da linhagem consolidada.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import psutil

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
REFERENCE = ROOT / "data/audits/v10d_20261001/restated_completo/reintegrado"
OUTPUT = O / "restated/reintegrado"


def tree_rss(process):
    total, workers = 0, 0
    for p in [process] + process.children(recursive=True):
        try:
            total += p.memory_info().rss
            workers += p.name().lower().startswith("python")
        except psutil.Error:
            pass
    return total / 1e9, workers


def main():
    start = time.time()
    with open(O / "execucao.log", "w", encoding="utf8") as log, open(O / "memoria.csv", "w", encoding="utf8") as mem:
        mem.write("segundos,grupo_gb,processos_python,livre_gb\n")
        child = subprocess.Popen([sys.executable, str(ROOT / "data/audits/v10d_20261001/executar_limitado.py"), "reintegrar",
                                  str(O / "reintegrar_restated.json"), "--workers", "2", "--piso", "4"],
                                 cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        process = psutil.Process(child.pid)
        peak, low = 0.0, 1e9
        while child.poll() is None:
            rss, count = tree_rss(process)
            free = psutil.virtual_memory().available / 1e9
            peak, low = max(peak, rss), min(low, free)
            mem.write(f"{time.time() - start:.0f},{rss:.2f},{count},{free:.1f}\n"); mem.flush()
            time.sleep(1)
    summary = {"codigo_saida": child.returncode, "minutos": round((time.time() - start) / 60, 1),
               "pico_grupo_gb": round(peak, 2), "minimo_livre_gb": round(low, 1)}
    if child.returncode == 0:
        new = json.loads((OUTPUT / "checkpoints.json").read_text("utf8"))["completed"]
        old = json.loads((REFERENCE / "checkpoints.json").read_text("utf8"))["completed"]
        same = [n for n in old if n in new and new[n]["sha256"] == old[n]["sha256"]]
        summary |= {"particoes": len(new), "particoes_identicas_a_v10d": len(same),
                    "diferentes": sorted(set(old) ^ set(new) | {n for n in old if n in new and n not in same}),
                    "linhagem_identica_a_v10d": json.loads((OUTPUT / "manifest.json").read_text("utf8"))["long_sha256"]
                    == json.loads((REFERENCE / "manifest.json").read_text("utf8"))["long_sha256"]}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
