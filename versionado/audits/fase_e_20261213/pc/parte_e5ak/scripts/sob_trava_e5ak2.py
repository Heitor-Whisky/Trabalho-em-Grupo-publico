"""E5ak, retomada: PR 139 head bfd849ab (só descartes_curados_2_25.csv com aspas e um teste mudam desde c0c5c9ee), na mesma saída _e5ak,
cadeia --so-registrar --desde e02_documentos_acoes (camada, eB2, eA2, eA4, eA5 e e01 já feitos no c0c5c9ee), conferir, linhas, sob a trava.
O e02 da primeira rodada parou antes de gravar: as tabelas do e02 na _e5ak eram iguais às da _e5ai (saidas_parcial/e5ak_arquivos.csv)."""
import subprocess, sys, time, os, json
REPO = "C:/motor_execucoes/repo_e5ak"; B = "C:/motor_execucoes/fase_e_20261214/e5ak"
sys.path.insert(0, REPO)
from marketdata.live.conferencia import uma_por_vez
DST = "C:/motor_execucoes/ff3_pacote_v2_25_e5ak"; CFG = "config/ff3/v2_25_pacote_pc_e5ak.json"
tempos = {}
with uma_por_vez("E5ak retomada (PR 139 bfd849ab): cadeia --desde e02 na _e5ak, conferir, linhas", esperar=True):
    print(f"trava obtida {time.strftime('%H:%M:%S')}", flush=True)
    if not os.path.isdir(DST):
        print(f"PARADA: {DST} não existe"); sys.exit(2)
    for nome, args, obrig in (("cadeia", ["-m", "marketdata", "ff3", CFG, "cadeia", "--so-registrar", "--desde", "e02_documentos_acoes"], True),
                              ("conferir", ["-m", "marketdata", "ff3", CFG, "conferir"], False),
                              ("linhas", ["-m", "marketdata", "ff3", CFG, "linhas"], False)):
        t = time.time()
        with open(f"{B}/e5ak2_{nome}.log", "w", encoding="utf-8") as lg:
            r = subprocess.run([sys.executable, *args], cwd=REPO, stdout=lg, stderr=subprocess.STDOUT)
        tempos[nome] = {"saida": r.returncode, "s": round(time.time() - t)}
        print(f"== {nome}: saida {r.returncode} ({time.time() - t:.0f}s)", flush=True)
        if r.returncode != 0 and obrig: break
json.dump(tempos, open(f"{B}/tempos2.json", "w"), indent=1)
print("FIM", time.strftime('%H:%M:%S'), flush=True)
