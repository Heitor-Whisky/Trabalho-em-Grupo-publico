"""E5u: cadeia FF3 2.25 (repo_e5u_d853 = master d8533d7, config da E5s + FONTES na cópia com as 10 DFP), --desde e02, sobre a cópia da _e5p (ff3_pacote_v2_25_e5u).
Uma só posse da trava pesada; mede tempo e pico de memória (soma do RSS da árvore de processos, amostra a cada 2 s)."""
import json, subprocess, sys, threading, time
import psutil
REPO = "C:/motor_execucoes/ff3_fonte_20261213/repo_e5u_d853"
sys.path.insert(0, REPO)
from marketdata.live.conferencia import uma_por_vez
CFG = "C:/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5u/scripts/v2_25_pacote_pc_e5u.json"
PASSOS = [("cadeia_desde_e02", ["-m", "marketdata", "ff3", CFG, "cadeia", "--desde", "e02_documentos_acoes", "--so-registrar"])]
res = []
with uma_por_vez("E5u: FF3 2.25 (d8533d7, duas chaves) com as 10 DFP do RAD, cadeia --desde e02 (cópia ff3_pacote_v2_25_e5u)", esperar=True):
    print(f"trava obtida {time.strftime('%H:%M:%S')}", flush=True)
    for nome, args in PASSOS:
        t = time.time()
        p = subprocess.Popen([sys.executable, *args], cwd=REPO)
        pico = [0]
        def amostra():
            pp = psutil.Process(p.pid)
            while p.poll() is None:
                try:
                    pico[0] = max(pico[0], sum(x.memory_info().rss for x in [pp, *pp.children(recursive=True)]))
                except psutil.Error:
                    pass
                time.sleep(2)
        th = threading.Thread(target=amostra, daemon=True); th.start()
        rc = p.wait(); th.join(5)
        r = {"passo": nome, "saida": rc, "segundos": round(time.time() - t), "pico_gb": round(pico[0] / 2**30, 2)}
        res.append(r); print("==", json.dumps(r), flush=True)
        if rc != 0:
            break
json.dump(res, open("C:/motor_execucoes/fase_e_20261214/e5u/tempo_memoria.json", "w"), indent=1)
sys.exit(0 if all(r["saida"] == 0 for r in res) else 1)
