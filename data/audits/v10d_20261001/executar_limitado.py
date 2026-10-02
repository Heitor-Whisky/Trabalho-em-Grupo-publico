"""v10d: executa uma etapa com paralelismo limitado e vigia de memória (após o travamento de 02/10/2026).

Uso (da raiz):
  python data/audits/v10d_20261001/executar_limitado.py reintegrar <config.json> [--workers 2]
  python data/audits/v10d_20261001/executar_limitado.py regenerar <run.json> [--workers 2]

O limite de processos é aplicado por fora da configuração (que entra na assinatura dos checkpoints),
portanto a retomada reaproveita o que já foi concluído. Cada partição é independente: o número de
processos não altera nenhum resultado. Se a memória livre cair abaixo do piso, a execução inteira é
interrompida (filhos incluídos) antes que a máquina trave; os checkpoints permitem retomar.
"""
import argparse
import concurrent.futures
import os
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import psutil

FLOOR_GB = 4.0  # sobrescrito por --piso


def watchdog(log):
    me = psutil.Process()
    while True:
        available = psutil.virtual_memory().available / 1e9
        if available < FLOOR_GB:
            print(f"[vigia {datetime.now():%H:%M:%S}] memória livre {available:.1f} GB < {FLOOR_GB} GB: interrompendo", flush=True)
            for child in me.children(recursive=True):
                child.kill()
            os._exit(3)
        log.write(f"{datetime.now():%H:%M:%S} livre={available:.1f}GB\n"); log.flush()
        time.sleep(1)


def capped(limit):
    base = concurrent.futures.ProcessPoolExecutor

    class Capped(base):
        def __init__(self, max_workers=None, *args, **kwargs):
            super().__init__(min(max_workers or limit, limit), *args, **kwargs)
    return Capped


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("etapa", choices=["reintegrar", "regenerar"])
    parser.add_argument("config")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--piso", type=float, default=4.0, help="GB livres mínimos")
    # Opções desconhecidas seguem para o regenerate-derived (ex.: --policy, --scope-policy).
    args, extra = parser.parse_known_args()
    global FLOOR_GB
    FLOOR_GB = args.piso
    log = open(Path(__file__).resolve().parent / "memoria.log", "a", encoding="utf8")
    log.write(f"== {datetime.now():%Y-%m-%d %H:%M:%S} {args.etapa} {args.config} workers<={args.workers}\n")
    print(f"workers<={args.workers} piso={FLOOR_GB}GB", flush=True)
    threading.Thread(target=watchdog, args=(log,), daemon=True).start()
    Capped = capped(args.workers)
    if args.etapa == "reintegrar":
        from marketdata.services import reintegrate_panel
        reintegrate_panel.ProcessPoolExecutor = Capped
        reintegrate_panel.reintegrate(args.config)
    else:
        from marketdata.services import derived_regeneration
        derived_regeneration.ProcessPoolExecutor = Capped
        from marketdata.cli import main as cli
        sys.argv = ["marketdata", "regenerate-derived", args.config] + extra
        cli()


if __name__ == "__main__":
    main()
