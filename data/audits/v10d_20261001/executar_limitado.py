"""v10d: executa uma etapa com paralelismo limitado e vigia de memória (após o travamento de 02/10/2026).

Uso (da raiz):
  python data/audits/v10d_20261001/executar_limitado.py reintegrar <config.json> [--workers 2]
  python data/audits/v10d_20261001/executar_limitado.py regenerar <run.json> [--workers 2]

O limite de processos é aplicado por fora da configuração (que entra na assinatura dos checkpoints),
portanto a retomada reaproveita o que já foi concluído. Cada partição é independente: o número de
processos não altera nenhum resultado. Se a memória livre cair abaixo do piso, a execução inteira é
interrompida (filhos incluídos) antes que a máquina trave; os checkpoints permitem retomar.

Desde 03/10/2026 (data/audits/desempenho_20261003):
- a semente de hash do Python fica fixa (PYTHONHASHSEED=0) no processo principal e nos filhos, para que a
  trilha de cálculo não dependa da ordem de iteração de conjuntos entre execuções;
- o Windows é mantido acordado enquanto a etapa roda (SetThreadExecutionState). Isso não impede o
  standby ao passar para a bateria nem ao fechar a tampa: rode na tomada e com a tampa aberta;
- saltos de mais de 5 s no registro de memória são marcados como suspensão detectada;
- o fim de cada etapa registra a duração.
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
GAP_SECONDS = 5.0
ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001


def keep_awake(on):
    """Asks Windows not to sleep while the stage runs (no-op elsewhere)."""
    if sys.platform != "win32":
        return False
    import ctypes
    flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0)
    return bool(ctypes.windll.kernel32.SetThreadExecutionState(flags))


def watchdog(log):
    me = psutil.Process()
    last = time.monotonic()
    while True:
        now = time.monotonic()
        if now - last > GAP_SECONDS:
            # The loop sleeps 1 s; a longer gap means the machine (or this process) was suspended.
            note = f"[vigia {datetime.now():%H:%M:%S}] suspensão detectada: {now - last:.0f} s sem registro"
            print(note, flush=True)
            log.write(note + "\n")
        last = now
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


def run(args, extra):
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("etapa", choices=["reintegrar", "regenerar"])
    parser.add_argument("config")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--piso", type=float, default=4.0, help="GB livres mínimos")
    parser.add_argument("--log", default=None, help="arquivo do registro de memória (padrão: memoria.log nesta pasta)")
    # Opções desconhecidas seguem para o regenerate-derived (ex.: --policy, --scope-policy).
    args, extra = parser.parse_known_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        # The seed must be set before the interpreter starts: relaunch this script with it.
        import subprocess
        env = {**os.environ, "PYTHONHASHSEED": "0"}
        sys.exit(subprocess.run([sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]], env=env).returncode)
    global FLOOR_GB
    FLOOR_GB = args.piso
    log = open(args.log or Path(__file__).resolve().parent / "memoria.log", "a", encoding="utf8")
    log.write(f"== {datetime.now():%Y-%m-%d %H:%M:%S} {args.etapa} {args.config} workers<={args.workers}\n")
    awake = keep_awake(True)
    print(f"workers<={args.workers} piso={FLOOR_GB}GB PYTHONHASHSEED=0 mantido_acordado={awake}", flush=True)
    threading.Thread(target=watchdog, args=(log,), daemon=True).start()
    started = time.monotonic()
    try:
        run(args, extra)
    finally:
        keep_awake(False)
        note = f"== fim {args.etapa} {args.config}: {time.monotonic() - started:.0f} s"
        print(note, flush=True)
        log.write(note + "\n"); log.flush()


if __name__ == "__main__":
    main()
