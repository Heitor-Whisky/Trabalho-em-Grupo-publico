"""E5y3 (só ligada, head eb78f589): as duas cadeias FF3 2.25 do PR 124 (repo_e5y_eb78 = eb78f589), controle (chave desligada) e ligada, --desde e02, cada uma sobre sua cópia da _e5w.
Uma só posse da trava pesada, uma cadeia depois da outra; mede tempo e pico de memória."""
import json, subprocess, sys, threading, time
import psutil
REPO = "C:/motor_execucoes/ff3_fonte_20261213/repo_e5y_eb78"
sys.path.insert(0, REPO)
from marketdata.live.conferencia import uma_por_vez
D = "C:/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5y/scripts"
PASSOS = [(f"cadeia_{r}", ["-m", "marketdata", "ff3", f"{D}/v2_25_pacote_pc_e5y3_{r}.json", "cadeia", "--desde", "e02_documentos_acoes", "--so-registrar"]) for r in ("ligada",)]
res = []
with uma_por_vez("E5y3 (só ligada, head eb78f589): FF3 2.25 PR 127 (eb78f589), controle e ligada, cadeia --desde e02 (cópias da _e5w)", esperar=True):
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
json.dump(res, open("C:/motor_execucoes/fase_e_20261214/e5y3/tempo_memoria.json", "w"), indent=1)
sys.exit(0 if all(r["saida"] == 0 for r in res) else 1)
