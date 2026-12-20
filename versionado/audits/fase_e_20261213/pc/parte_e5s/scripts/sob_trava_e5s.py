"""E5s: cadeia FF3 2.25 com conversoes_curadas versionadas (repo_e5s_d853 = master d8533d7), --desde e04, sobre a cópia da _e5p (ff3_pacote_v2_25_e5s). Uma só posse da trava pesada;
mede tempo e pico de memória (soma do RSS da árvore de processos, amostra a cada 2 s)."""
import json, subprocess, sys, threading, time
import psutil
REPO = "C:/motor_execucoes/ff3_fonte_20261213/repo_e5s_d853"
sys.path.insert(0, REPO)
from marketdata.live.conferencia import uma_por_vez
CFG = "config/ff3/v2_25_pacote_pc_e5s.json"
PASSOS = [
          ("cadeia_desde_e04", ["-m", "marketdata", "ff3", CFG, "cadeia", "--desde", "e04_capitalizacao", "--so-registrar"])]
res = []
with uma_por_vez("E5s: FF3 2.25 + conversoes_curadas versionadas, cadeia --desde e04 (cópia ff3_pacote_v2_25_e5s)", esperar=True):
    print(f"trava obtida {time.strftime('%H:%M:%S')}", flush=True)
    for nome, args in PASSOS:
        t = time.time()
        p = subprocess.Popen([sys.executable, *args], cwd=REPO)
        pico = [0]
        def amostra():
            pp = psutil.Process(p.pid)
            while p.poll() is None:
                try:
                    s = sum(x.memory_info().rss for x in [pp, *pp.children(recursive=True)])
                    pico[0] = max(pico[0], s)
                except psutil.Error:
                    pass
                time.sleep(2)
        th = threading.Thread(target=amostra, daemon=True); th.start()
        rc = p.wait(); th.join(5)
        r = {"passo": nome, "saida": rc, "segundos": round(time.time() - t), "pico_gb": round(pico[0] / 2**30, 2)}
        res.append(r); print("==", json.dumps(r), flush=True)
        if rc != 0:
            break
json.dump(res, open("C:/motor_execucoes/fase_e_20261214/e5s/tempo_memoria.json", "w"), indent=1)
sys.exit(0 if all(r["saida"] == 0 for r in res) else 1)
