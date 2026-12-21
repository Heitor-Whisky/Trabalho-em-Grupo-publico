"""E5z3: PR 129 head 151504d3 (master aaad690c + as quatro chaves; config da _r27 com elas ligadas), cadeia --so-registrar --desde e02, conferir e linhas,
sobre cópia da _r27 (controle = conjunta _r27, código 6689df90 = master aaad690c). Uma posse da trava; mede tempo e pico de memória de cada passo."""
import json, subprocess, sys, threading, time
import psutil
REPO = "C:/motor_execucoes/ff3_fonte_20261213/repo_e5z3_1515"
sys.path.insert(0, REPO)
from marketdata.live.conferencia import uma_por_vez
D = "C:/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5z3/scripts"; E = "C:/motor_execucoes/fase_e_20261214/e5z3"
CFG = f"{D}/v2_25_pacote_pc_e5z3.json"
PASSOS = [("cadeia", ["cadeia", "--so-registrar", "--desde", "e02_documentos_acoes"], True), ("conferir", ["conferir"], False), ("linhas", ["linhas"], False)]
res = []
with uma_por_vez("E5z3 (fase E): FF3 2.25 PR 129 151504d3, cadeia --desde e02, conferir, linhas (cópia da _r28b)", esperar=True):
    print(f"trava obtida {time.strftime('%H:%M:%S')}", flush=True)
    for nome, args, obrig in PASSOS:
        t = time.time()
        with open(f"{E}/e5z3_{nome}.log", "w", encoding="utf-8") as lg:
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
