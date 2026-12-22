"""E5am: prova do PR 140 (head fc35b0d3) a partir de cópia da _r44; cadeia --so-registrar --desde e02_documentos_acoes, conferir, linhas, sob a trava.
Só começa se a _r44 terminou a cadeia com saída 0 (esperar_e_rodar.log da r44); senão para sem tocar em nada.
Roda com o python da _r44 (C:/Users/hcarr/anaconda3/python.exe, polars 1.44.2), para a comparação não misturar versões do polars."""
import os, shutil, subprocess, sys, time, json
REPO = "C:/motor_execucoes/wt_e5am"; E = "C:/motor_execucoes/fase_e_20261214/e5am"
ORIG = "C:/motor_execucoes/ff3_pacote_v2_25_r44"; DST = "C:/motor_execucoes/ff3_pacote_v2_25_e5am"
LOG_R44 = "C:/motor_execucoes/ff3_2_25_r44/esperar_e_rodar.log"
sys.path.insert(0, REPO)
from marketdata.live.conferencia import uma_por_vez
with uma_por_vez("E5am (PR 140, fc35b0d3): copia da _r44, cadeia --desde e02_documentos_acoes, conferir, linhas", esperar=True):
    print(f"trava obtida {time.strftime('%H:%M:%S')}", flush=True)
    r44 = open(LOG_R44, encoding="utf-8", errors="replace").read()
    if "== r44 cadeia: saida 0" not in r44 or "FIM" not in r44:
        print("PARADA: a _r44 não terminou a cadeia com saída 0; espero o aviso do coordenador", flush=True); sys.exit(3)
    livre = shutil.disk_usage("C:/").free / 1e9; print(f"livre antes: {livre:.2f} GB", flush=True)
    if livre < 5: print("PARADA: menos de 5 GB livres", flush=True); sys.exit(4)
    if os.path.exists(DST): print(f"PARADA: {DST} já existe", flush=True); sys.exit(2)
    t = time.time(); shutil.copytree(ORIG, DST); print(f"== cópia da _r44 ({time.time()-t:.0f}s)", flush=True)
    CFG = "config/ff3/v2_25_pacote_pc_e5am.json"; tempos = {}
    for nome, args, obrig in (("cadeia", ["-m", "marketdata", "ff3", CFG, "cadeia", "--so-registrar", "--desde", "e02_documentos_acoes"], True),
                              ("conferir", ["-m", "marketdata", "ff3", CFG, "conferir"], False),
                              ("linhas", ["-m", "marketdata", "ff3", CFG, "linhas"], False)):
        t = time.time()
        with open(f"{E}/e5am_{nome}.log", "w", encoding="utf-8") as lg:
            r = subprocess.run([sys.executable, *args], cwd=REPO, stdout=lg, stderr=subprocess.STDOUT)
        tempos[nome] = {"saida": r.returncode, "s": round(time.time() - t)}
        print(f"== {nome}: saida {r.returncode} ({tempos[nome]['s']}s)", flush=True)
        json.dump(tempos, open(f"{E}/tempos.json", "w"))
        if r.returncode != 0 and obrig: sys.exit(1)
    print(f"livre depois: {shutil.disk_usage('C:/').free/1e9:.2f} GB", flush=True)
