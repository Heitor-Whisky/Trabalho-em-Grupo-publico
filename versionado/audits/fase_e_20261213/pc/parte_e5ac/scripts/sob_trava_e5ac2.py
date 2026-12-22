"""E5ac: PR 134 head f0bd8150 (_r34 + TESOURARIA_DA_SERIE_DAS_EMITIDAS), cópia da saída da _r34, cadeia --so-registrar --desde e04_capitalizacao, conferir, linhas, sob a trava."""
import subprocess, sys, time, shutil, os, json
REPO = "C:/motor_execucoes/repo_e5ac"; B = "C:/motor_execucoes/fase_e_20261214/e5ac"
sys.path.insert(0, REPO)
from marketdata.live.conferencia import uma_por_vez
SRC = "C:/motor_execucoes/ff3_pacote_v2_25_r34"; DST = "C:/motor_execucoes/ff3_pacote_v2_25_e5ac2"; CFG = "config/ff3/v2_25_pacote_pc_e5ac2.json"
tempos = {}
with uma_por_vez("E5ac2 (PR 134 f0bd8150): copia da _r34, cadeia --desde e04, conferir, linhas", esperar=True):
    print(f"trava obtida {time.strftime('%H:%M:%S')}", flush=True)
    if os.path.exists(DST):
        print(f"PARADA: {DST} já existe"); sys.exit(2)
    t = time.time(); shutil.copytree(SRC, DST); print(f"== cópia ({time.time()-t:.0f}s)", flush=True)
    for nome, args, obrig in (("cadeia", ["-m", "marketdata", "ff3", CFG, "cadeia", "--so-registrar", "--desde", "e04_capitalizacao"], True),
                              ("conferir", ["-m", "marketdata", "ff3", CFG, "conferir"], False),
                              ("linhas", ["-m", "marketdata", "ff3", CFG, "linhas"], False)):
        t = time.time()
        with open(f"{B}/e5ac2_{nome}.log", "w", encoding="utf-8") as lg:
            r = subprocess.run([sys.executable, *args], cwd=REPO, stdout=lg, stderr=subprocess.STDOUT)
        tempos[nome] = {"saida": r.returncode, "s": round(time.time() - t)}
        print(f"== {nome}: saida {r.returncode} ({time.time() - t:.0f}s)", flush=True)
        if r.returncode != 0 and obrig: break
json.dump(tempos, open(f"{B}/tempos2.json", "w"), indent=1)
print("FIM", time.strftime('%H:%M:%S'), flush=True)
