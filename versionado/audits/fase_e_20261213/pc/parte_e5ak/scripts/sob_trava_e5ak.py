"""E5ak: PR 139 head c0c5c9ee (master com o PR 138 + um ato por espécie na camada diária, 016101 sem os FRE 146498 e 147220, marca na tesouraria),
cópia da saída da _e5ai, cadeia --so-registrar --desde v2_06_acoes (v2_06, v2_07 e todas as etapas), conferir, linhas, sob a trava."""
import subprocess, sys, time, shutil, os, json
REPO = "C:/motor_execucoes/repo_e5ak"; B = "C:/motor_execucoes/fase_e_20261214/e5ak"
sys.path.insert(0, REPO)
from marketdata.live.conferencia import uma_por_vez
SRC = "C:/motor_execucoes/ff3_pacote_v2_25_e5ai"; DST = "C:/motor_execucoes/ff3_pacote_v2_25_e5ak"; CFG = "config/ff3/v2_25_pacote_pc_e5ak.json"
tempos = {}
with uma_por_vez("E5ak (PR 139 c0c5c9ee): copia da _e5ai, cadeia --desde v2_06_acoes, conferir, linhas", esperar=True):
    print(f"trava obtida {time.strftime('%H:%M:%S')}", flush=True)
    if os.path.exists(DST):
        print(f"PARADA: {DST} já existe"); sys.exit(2)
    t = time.time(); shutil.copytree(SRC, DST); print(f"== cópia ({time.time()-t:.0f}s)", flush=True)
    for nome, args, obrig in (("cadeia", ["-m", "marketdata", "ff3", CFG, "cadeia", "--so-registrar", "--desde", "v2_06_acoes"], True),
                              ("conferir", ["-m", "marketdata", "ff3", CFG, "conferir"], False),
                              ("linhas", ["-m", "marketdata", "ff3", CFG, "linhas"], False)):
        t = time.time()
        with open(f"{B}/e5ak_{nome}.log", "w", encoding="utf-8") as lg:
            r = subprocess.run([sys.executable, *args], cwd=REPO, stdout=lg, stderr=subprocess.STDOUT)
        tempos[nome] = {"saida": r.returncode, "s": round(time.time() - t)}
        print(f"== {nome}: saida {r.returncode} ({time.time() - t:.0f}s)", flush=True)
        if r.returncode != 0 and obrig: break
json.dump(tempos, open(f"{B}/tempos.json", "w"), indent=1)
print("FIM", time.strftime('%H:%M:%S'), flush=True)
