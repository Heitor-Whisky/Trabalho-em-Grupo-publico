"""E5aa2: PR 132 head bdfbef29 (PR 131 já no master), config da _r29d mais TESOURARIA_VIZINHA_DISTANTE_IGUAL e TESOURARIA_ITEM_15_1_CONFIRMA,
cadeia --so-registrar --desde e02, conferir e linhas, sobre cópia da _r29d. Uma posse da trava; mede tempo e pico de memória de cada passo."""
import json, subprocess, sys, threading, time
import psutil
REPO = "C:/motor_execucoes/repo_e5aa2_bdfb"
sys.path.insert(0, REPO)
from marketdata.live.conferencia import uma_por_vez
D = "C:/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5aa2/scripts"; E = "C:/motor_execucoes/fase_e_20261214/e5aa2"
CFG = f"{D}/v2_25_pacote_pc_e5aa2.json"
PASSOS = [("cadeia", ["cadeia", "--so-registrar", "--desde", "e02_documentos_acoes"], True), ("conferir", ["conferir"], False), ("linhas", ["linhas"], False)]
res = []
with uma_por_vez("E5aa2 (fase E): FF3 2.25 PR 132 bdfbef29, cadeia --desde e02, conferir, linhas (cópia da _r29d)", esperar=True):
    print(f"trava obtida {time.strftime('%H:%M:%S')}", flush=True)
    for nome, args, obrig in PASSOS:
        t = time.time()
        with open(f"{E}/e5aa2_{nome}.log", "w", encoding="utf-8") as lg:
            p = subprocess.Popen([sys.executable, "-m", "marketdata", "ff3", CFG, *args], cwd=REPO, stdout=lg, stderr=subprocess.STDOUT)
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
        if rc != 0 and obrig:
            break
json.dump(res, open(f"{E}/tempo_memoria.json", "w"), indent=1)
sys.exit(0 if all(r["saida"] == 0 for r in res) else 1)
