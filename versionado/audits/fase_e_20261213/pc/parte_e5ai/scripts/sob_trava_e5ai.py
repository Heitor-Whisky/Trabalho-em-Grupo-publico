"""E5ai: PR 138 head 3a74dfb5 (r39 + EVENTO_DE_CLASSE_UMA_VEZ, um ato por classe e no acumulado da espécie, + descartes da 021636 e da 016101), cópia da saída da _r39,
cadeia --so-registrar --desde e02_documentos_acoes, conferir, linhas, sob a trava."""
import subprocess, sys, time, shutil, os, json
REPO = "C:/motor_execucoes/repo_e5ai"; B = "C:/motor_execucoes/fase_e_20261214/e5ai"
sys.path.insert(0, REPO)
from marketdata.live.conferencia import uma_por_vez
SRC = "C:/motor_execucoes/ff3_pacote_v2_25_r39"; DST = "C:/motor_execucoes/ff3_pacote_v2_25_e5ai"; CFG = "config/ff3/v2_25_pacote_pc_e5ai.json"
tempos = {}
with uma_por_vez("E5ai (PR 138 3a74dfb5): copia da _r39, cadeia --desde e02, conferir, linhas", esperar=True):
    print(f"trava obtida {time.strftime('%H:%M:%S')}", flush=True)
    if os.path.exists(DST):
        print(f"PARADA: {DST} já existe"); sys.exit(2)
    t = time.time(); shutil.copytree(SRC, DST); print(f"== cópia ({time.time()-t:.0f}s)", flush=True)
    for nome, args, obrig in (("cadeia", ["-m", "marketdata", "ff3", CFG, "cadeia", "--so-registrar", "--desde", "e02_documentos_acoes"], True),
                              ("conferir", ["-m", "marketdata", "ff3", CFG, "conferir"], False),
                              ("linhas", ["-m", "marketdata", "ff3", CFG, "linhas"], False)):
        t = time.time()
        with open(f"{B}/e5ai_{nome}.log", "w", encoding="utf-8") as lg:
            r = subprocess.run([sys.executable, *args], cwd=REPO, stdout=lg, stderr=subprocess.STDOUT)
        tempos[nome] = {"saida": r.returncode, "s": round(time.time() - t)}
        print(f"== {nome}: saida {r.returncode} ({time.time() - t:.0f}s)", flush=True)
        if r.returncode != 0 and obrig: break
json.dump(tempos, open(f"{B}/tempos.json", "w"), indent=1)
print("FIM", time.strftime('%H:%M:%S'), flush=True)
