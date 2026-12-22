"""E5ac: diagnóstico do motivo por linha (e04_diag.py) sobre uma cópia da saída da e5ac2, sob a trava."""
import subprocess, sys, time, shutil, os
REPO = "C:/motor_execucoes/repo_e5ac"; B = "C:/motor_execucoes/fase_e_20261214/e5ac"
sys.path.insert(0, REPO)
from marketdata.live.conferencia import uma_por_vez
from marketdata.ff3 import executar as X
from marketdata.ff3.config import load
SRC = "C:/motor_execucoes/ff3_pacote_v2_25_e5ac2"; DST = "C:/motor_execucoes/ff3_pacote_v2_25_e5ac2_diag"
W = "C:/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5ac/scripts/e04_diag.py"
with uma_por_vez("E5ac diagnóstico (motivo por linha, e04 sem gravar, cópia da e5ac2)", esperar=True):
    print(f"trava obtida {time.strftime('%H:%M:%S')}", flush=True)
    if os.path.exists(DST):
        print(f"PARADA: {DST} já existe"); sys.exit(2)
    shutil.copytree(SRC, DST)
    c = load(f"{REPO}/config/ff3/v2_25_pacote_pc_e5ac2_diag.json")
    env = X.ambiente(c, "e04_capitalizacao", False); env["E5AC_DIAG_SAIDA"] = f"{B}/diag_motivos.csv"
    t = time.time()
    with open(f"{B}/diag.log", "w", encoding="utf-8") as lg:
        r = subprocess.run([c.python or sys.executable, str(X.PASTA / "lancar.py"), W], cwd=X.PASTA / "etapas", env=env, stdout=lg, stderr=subprocess.STDOUT)
    print(f"== diag: saida {r.returncode} ({time.time() - t:.0f}s)", flush=True)
print("FIM", time.strftime('%H:%M:%S'), flush=True)
