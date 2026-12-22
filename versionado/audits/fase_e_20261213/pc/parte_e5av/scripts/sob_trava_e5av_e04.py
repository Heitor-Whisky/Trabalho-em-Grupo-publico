"""E5av (3): o e04 do head 3754cf8b, sem mudança de código, numa cópia da _e5au. Controle: e04 na cópia sem mudança (tem de dar a capitalização da _e5au). Medição: e04 com
acoes_docs_emitidas_temporal e acoes_docs_emitidas da triagem nova (saídas do e5av_triagem.py). Sob a trava; para se faltar disco, se o PC estiver fora da tomada ou se a
cópia já existir. A _e5au só é lida."""
import os, shutil, subprocess, sys, time, json
REPO = "C:/motor_execucoes/wt_e5au"; E = "C:/motor_execucoes/fase_e_20261214/e5av"
ORIG = "C:/motor_execucoes/ff3_pacote_v2_25_e5au"; DST = "C:/motor_execucoes/ff3_pacote_v2_25_e5av_medicao"
CFG = "config/ff3/v2_25_pacote_pc_e5av_medicao.json"
VARS0 = sys.argv[1:] or ["controle", "regra_nova"]
sys.path.insert(0, REPO)
from marketdata.live.conferencia import uma_por_vez
with uma_por_vez("E5av: e04 numa cópia da _e5au (controle e triagem nova)", esperar=True):
    print(f"trava obtida {time.strftime('%H:%M:%S')}", flush=True)
    livre = shutil.disk_usage("C:/").free / 1e9; print(f"livre antes: {livre:.2f} GB", flush=True)
    if livre < 2: print("PARADA: menos de 2 GB livres", flush=True); sys.exit(4)
    bat = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "(Get-CimInstance Win32_Battery).BatteryStatus"], capture_output=True, text=True).stdout.strip()
    print(f"Win32_Battery BatteryStatus: {bat}", flush=True)
    if bat != "2": print("PARADA: PC fora da tomada", flush=True); sys.exit(5)
    if os.path.exists(DST) and VARS0 == ["controle", "regra_nova"]: print(f"PARADA: {DST} já existe", flush=True); sys.exit(2)
    if not os.path.exists(DST):
        t = time.time(); shutil.copytree(ORIG, DST, symlinks=True); print(f"== cópia da _e5au ({time.time()-t:.0f}s)", flush=True)
    else: print("== cópia já existe: as entradas da triagem são trocadas e o e04 regrava as saídas", flush=True)
    tempos = {}
    def rodar(nome, etapa):
        t0 = time.time()
        with open(f"{E}/logs/e5av_{etapa}_{nome}.log", "w", encoding="utf-8") as lg:
            r = subprocess.run([sys.executable, "-m", "marketdata", "ff3", CFG, *etapa.split()], cwd=REPO, stdout=lg, stderr=subprocess.STDOUT)
        tempos[f"{nome}_{etapa}"] = {"saida": r.returncode, "s": round(time.time() - t0)}; print(f"== {etapa} {nome}: saida {r.returncode} ({round(time.time()-t0)}s)", flush=True)
        json.dump(tempos, open(f"{E}/logs/tempos_e04_{'_'.join(VARS0)}.json", "w"))
        return r.returncode
    def guardar(nome, desde):
        dst = f"{E}/saidas/pacote_{nome}"; n = 0
        for raiz, _d, fs in os.walk(DST):
            for f in fs:
                p = os.path.join(raiz, f)
                if os.path.getmtime(p) >= desde and not f.endswith(".lock"):
                    rel = os.path.relpath(p, DST); os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True); shutil.copy2(p, os.path.join(dst, rel)); n += 1
        print(f"== guardados {n} arquivos de {nome}", flush=True)
    VARS = sys.argv[1:] or ["controle", "regra_nova"]
    for nome in VARS:
        if nome != "controle":
            for nm in ("acoes_docs_emitidas_temporal", "acoes_docs_emitidas"):
                shutil.copy2(f"{E}/saidas/{nm}_{nome}.parquet", f"{DST}/dados/{nm}.parquet")
        t0 = time.time() - 1
        if rodar(nome, "e04_capitalizacao --so-registrar") != 0: sys.exit(1)
        rodar(nome, "linhas")
        guardar(nome, t0)
    print(f"livre depois: {shutil.disk_usage('C:/').free/1e9:.2f} GB", flush=True)
