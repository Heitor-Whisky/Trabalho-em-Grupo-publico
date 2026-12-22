"""E5aq: prova do PR 143 (head 4965ebc2, PRECO_COM_EVENTO_DA_CLASSE_PN) a partir de cópia da _e5ap; cadeia --so-registrar --desde e04_capitalizacao, conferir, linhas, sob a trava.
Só começa se a _e5ap terminou a cadeia com saída 0 (tempos.json da e5ap); senão para sem tocar em nada.
Roda com o python da _r44 e da _e5am (C:/Users/hcarr/anaconda3/python.exe, polars 1.44.2), para a comparação não misturar versões do polars."""
import os, shutil, subprocess, sys, time, json
REPO = "C:/motor_execucoes/wt_e5ao"; E = "C:/motor_execucoes/fase_e_20261214/e5aq"
ORIG = "C:/motor_execucoes/ff3_pacote_v2_25_e5ap"; DST = "C:/motor_execucoes/ff3_pacote_v2_25_e5aq"
TEMPOS_E5AM = "C:/motor_execucoes/fase_e_20261214/e5ap/tempos.json"
sys.path.insert(0, REPO)
from marketdata.live.conferencia import uma_por_vez
with uma_por_vez("E5aq (PR 143, 4965ebc2): copia da _e5ap, cadeia --desde e04_capitalizacao, conferir, linhas", esperar=True):
    print(f"trava obtida {time.strftime('%H:%M:%S')}", flush=True)
    t5 = json.load(open(TEMPOS_E5AM))
    if t5.get("cadeia", {}).get("saida") != 0:
        print("PARADA: a _e5ap não terminou a cadeia com saída 0; espero o aviso do coordenador", flush=True); sys.exit(3)
    livre = shutil.disk_usage("C:/").free / 1e9; print(f"livre antes: {livre:.2f} GB", flush=True)
    if livre < 2: print("PARADA: menos de 2 GB livres", flush=True); sys.exit(4)
    if os.path.exists(DST): print(f"PARADA: {DST} já existe", flush=True); sys.exit(2)
    t = time.time(); shutil.copytree(ORIG, DST); print(f"== cópia da _e5ap ({time.time()-t:.0f}s)", flush=True)
    CFG = "config/ff3/v2_25_pacote_pc_e5aq.json"; tempos = {}
    for nome, args, obrig in (("cadeia", ["-m", "marketdata", "ff3", CFG, "cadeia", "--so-registrar", "--desde", "e04_capitalizacao"], True),
                              ("conferir", ["-m", "marketdata", "ff3", CFG, "conferir"], False),
                              ("linhas", ["-m", "marketdata", "ff3", CFG, "linhas"], False)):
        t = time.time()
        with open(f"{E}/e5aq_{nome}.log", "w", encoding="utf-8") as lg:
            r = subprocess.run([sys.executable, *args], cwd=REPO, stdout=lg, stderr=subprocess.STDOUT)
        tempos[nome] = {"saida": r.returncode, "s": round(time.time() - t)}
        print(f"== {nome}: saida {r.returncode} ({tempos[nome]['s']}s)", flush=True)
        json.dump(tempos, open(f"{E}/tempos.json", "w"))
        if r.returncode != 0 and obrig: sys.exit(1)
    print(f"livre depois: {shutil.disk_usage('C:/').free/1e9:.2f} GB", flush=True)
