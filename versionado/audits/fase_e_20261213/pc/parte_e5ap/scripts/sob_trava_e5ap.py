"""E5ap: prova do PR 141 (head 385e4f75, preço na base do mês na v2_08) a partir de cópia da _e5ao; cadeia --so-registrar --desde v2_08_serie_referencia, conferir, linhas, sob a trava.
Só começa se a _e5ao terminou a cadeia com saída 0 (tempos.json da e5ao); senão para sem tocar em nada.
Roda com o python da _r44 e da _e5am (C:/Users/hcarr/anaconda3/python.exe, polars 1.44.2), para a comparação não misturar versões do polars."""
import os, shutil, subprocess, sys, time, json
REPO = "C:/motor_execucoes/wt_e5ao"; E = "C:/motor_execucoes/fase_e_20261214/e5ap"
ORIG = "C:/motor_execucoes/ff3_pacote_v2_25_e5ao"; DST = "C:/motor_execucoes/ff3_pacote_v2_25_e5ap"
TEMPOS_E5AM = "C:/motor_execucoes/fase_e_20261214/e5ao/tempos.json"
sys.path.insert(0, REPO)
from marketdata.live.conferencia import uma_por_vez
with uma_por_vez("E5ap (PR 141, 385e4f75): copia da _e5ao, cadeia --desde v2_08_serie_referencia, conferir, linhas", esperar=True):
    print(f"trava obtida {time.strftime('%H:%M:%S')}", flush=True)
    t5 = json.load(open(TEMPOS_E5AM))
    if t5.get("cadeia", {}).get("saida") != 0:
        print("PARADA: a _e5ao não terminou a cadeia com saída 0; espero o aviso do coordenador", flush=True); sys.exit(3)
    livre = shutil.disk_usage("C:/").free / 1e9; print(f"livre antes: {livre:.2f} GB", flush=True)
    if livre < 2: print("PARADA: menos de 2 GB livres", flush=True); sys.exit(4)
    if os.path.exists(DST): print(f"PARADA: {DST} já existe", flush=True); sys.exit(2)
    t = time.time(); shutil.copytree(ORIG, DST); print(f"== cópia da _e5ao ({time.time()-t:.0f}s)", flush=True)
    CFG = "config/ff3/v2_25_pacote_pc_e5ap.json"; tempos = {}
    for nome, args, obrig in (("cadeia", ["-m", "marketdata", "ff3", CFG, "cadeia", "--so-registrar", "--desde", "v2_08_serie_referencia"], True),
                              ("conferir", ["-m", "marketdata", "ff3", CFG, "conferir"], False),
                              ("linhas", ["-m", "marketdata", "ff3", CFG, "linhas"], False)):
        t = time.time()
        with open(f"{E}/e5ap_{nome}.log", "w", encoding="utf-8") as lg:
            r = subprocess.run([sys.executable, *args], cwd=REPO, stdout=lg, stderr=subprocess.STDOUT)
        tempos[nome] = {"saida": r.returncode, "s": round(time.time() - t)}
        print(f"== {nome}: saida {r.returncode} ({tempos[nome]['s']}s)", flush=True)
        json.dump(tempos, open(f"{E}/tempos.json", "w"))
        if r.returncode != 0 and obrig: sys.exit(1)
    print(f"livre depois: {shutil.disk_usage('C:/').free/1e9:.2f} GB", flush=True)
