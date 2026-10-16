"""Pico de uma companhia sozinha, com vigia: python medir_com_vigia.py RUN EMPRESA [EMPRESA ...]"""
import subprocess, sys, time
from pathlib import Path
import psutil
ROOT = Path.cwd()
for company in sys.argv[2:]:
    child = subprocess.Popen([sys.executable, str(ROOT / "data/audits/contrato_por_observacao_20261002/medir_pico.py"), "novo", sys.argv[1], company],
                             cwd=ROOT, stdout=subprocess.PIPE, text=True)
    low = 1e9
    while child.poll() is None:
        free = psutil.virtual_memory().available / 1e9; low = min(low, free)
        if free < 4:
            for p in psutil.Process(child.pid).children(recursive=True) + [psutil.Process(child.pid)]: p.kill()
            print(company, "interrompido pelo vigia"); break
        time.sleep(0.5)
    print(child.stdout.read().strip(), "| menor livre", round(low, 1), flush=True)
