"""E5ax: rodada final do PR 147 (head 7db0bdce: regra do balanço antigo só na triagem final) a partir de cópia da _r52; cadeia --so-registrar --desde e02_documentos_acoes, conferir, linhas, sob a trava.
Mesmo python da _r52 (C:/Users/hcarr/anaconda3/python.exe), para a comparação não misturar versões do polars."""
import os, shutil, subprocess, sys, time, json
REPO = "C:/motor_execucoes/wt_e5ax"; E = "C:/motor_execucoes/fase_e_20261214/e5ax/prova"
ORIG = "C:/motor_execucoes/ff3_pacote_v2_25_r52"; DST = "C:/motor_execucoes/ff3_pacote_v2_25_e5ax"
sys.path.insert(0, REPO)
from marketdata.live.conferencia import uma_por_vez
with uma_por_vez("E5ax: copia da _r52, cadeia --desde e02_documentos_acoes, conferir, linhas", esperar=True):
    print(f"trava obtida {time.strftime('%H:%M:%S')}", flush=True)
    livre = shutil.disk_usage("C:/").free / 1e9; print(f"livre antes: {livre:.2f} GB", flush=True)
    if livre < 2: print("PARADA: menos de 2 GB livres", flush=True); sys.exit(4)
    bat = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "(Get-CimInstance Win32_Battery).BatteryStatus"], capture_output=True, text=True).stdout.strip()
    print(f"Win32_Battery BatteryStatus: {bat}", flush=True)
    if bat != "2": print("PARADA: PC fora da tomada", flush=True); sys.exit(5)
    if os.path.exists(DST): print(f"PARADA: {DST} já existe", flush=True); sys.exit(2)
    t = time.time(); shutil.copytree(ORIG, DST, symlinks=True); print(f"== cópia da _r52 ({time.time()-t:.0f}s)", flush=True)
    CFG = "config/ff3/v2_25_pacote_pc_e5ax.json"; tempos = {}
    for nome, args, obrig in (("cadeia", ["-m", "marketdata", "ff3", CFG, "cadeia", "--so-registrar", "--desde", "e02_documentos_acoes"], True),
                              ("conferir", ["-m", "marketdata", "ff3", CFG, "conferir"], False),
                              ("linhas", ["-m", "marketdata", "ff3", CFG, "linhas"], False)):
        t = time.time()
        with open(f"{E}/e5ax_{nome}.log", "w", encoding="utf-8") as lg:
            r = subprocess.run([sys.executable, *args], cwd=REPO, stdout=lg, stderr=subprocess.STDOUT)
        tempos[nome] = {"saida": r.returncode, "s": round(time.time() - t)}
        print(f"== {nome}: saida {r.returncode} ({tempos[nome]['s']}s)", flush=True)
        json.dump(tempos, open(f"{E}/tempos.json", "w"))
        if r.returncode != 0 and obrig: sys.exit(1)
    print(f"livre depois: {shutil.disk_usage('C:/').free/1e9:.2f} GB", flush=True)
