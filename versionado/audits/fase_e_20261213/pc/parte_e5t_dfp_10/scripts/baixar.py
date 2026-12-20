"""Baixa do RAD as versões de lista.csv para uma pasta própria (dados não confiáveis: grava bytes, nunca executa nem extrai). Retomável: pula o id que já tem sha256
registrado com status ok em indice.csv. Reaproveita, COPIANDO, pacotes já baixados em outras pastas. Ritmo educado e novas tentativas com espera.
Para sozinho se o espaço livre cair abaixo do mínimo ou se mais de 5% das tentativas falharem (depois de 100).
Uso: python -I baixar_lista_rad.py <lista.csv> <pasta_destino> <min_livre_gb> <pasta_reaproveitar>...
Versão 2 (10/12/2026, autorizada pelo pesquisador: "pode baixar a pausa para 1 s e testar 2 conexões"): variáveis de ambiente RAD_PAUSA (padrão 1 s)
e RAD_CONEXOES (padrão 1, downloads em paralelo, um por conexão); pula id que já tem nao_zip registrado (o RAD devolve vazio); para na hora se o RAD
responder 429 ou 403. O índice é gravado por uma só thread, com trava."""
import csv
import hashlib
import io
import shutil
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import httpx

LISTA, DEST, MIN_GB = Path(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3])
REUSO = [Path(p) for p in sys.argv[4:]]
DEST.mkdir(parents=True, exist_ok=True)
IDX = DEST / "indice.csv"
URL = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
CAMPOS = ["id_rad", "arquivo", "bytes", "sha256", "status", "erro", "http", "origem", "tentativas", "baixado_em"]
PAUSA, TENTATIVAS = float(os.environ.get("RAD_PAUSA", "1")), 4
CONEXOES = int(os.environ.get("RAD_CONEXOES", "1"))
TRAVA = threading.Lock()
PARAR = threading.Event()

feitos = {}
if IDX.exists():
    with open(IDX, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            feitos[r["id_rad"]] = r
with open(LISTA, encoding="utf-8", newline="") as f:
    lista = list(csv.DictReader(f))
# prioridade: ITR/DFP e FRE com linha material primeiro; depois o resto, do mais novo ao mais antigo
lista.sort(key=lambda r: (0 if r["tipo_doc"] != "FRE" or int(r["linhas_materiais"] or 0) > 0 else 1, r["data_entrega"]), reverse=False)
lista = [r for r in lista if r["tipo_doc"] != "FRE" or int(r["linhas_materiais"] or 0) > 0] + \
        sorted([r for r in lista if r["tipo_doc"] == "FRE" and int(r["linhas_materiais"] or 0) == 0], key=lambda r: r["data_entrega"], reverse=True)

novo = not IDX.exists()
fo = open(IDX, "a", encoding="utf-8", newline="")
w = csv.DictWriter(fo, fieldnames=CAMPOS)
if novo:
    w.writeheader()


def verifica(b):
    if b[:4] != b"PK\x03\x04":
        return "nao_zip"
    try:
        return "ok" if zipfile.ZipFile(io.BytesIO(b)).testzip() is None else "zip_corrompido"
    except zipfile.BadZipFile:
        return "zip_corrompido"


def grava(reg):
    w.writerow(reg)
    fo.flush()
    feitos[reg["id_rad"]] = reg


tent = falhas = 0
mb = 0.0
t0 = time.time()
print(f"{datetime.now():%H:%M} início: pausa {PAUSA} s, {CONEXOES} conexão(ões)", flush=True)


def um(r, c):
    global tent, falhas, mb
    idr = r["id_rad"]
    if PARAR.is_set():
        return
    livre = shutil.disk_usage(DEST).free / 1e9
    if livre < MIN_GB:
        print(f"PARADA: espaço livre {livre:.1f} GB < {MIN_GB} GB", flush=True)
        PARAR.set()
        return
    nome = f"{int(idr)}.zip"
    reuso = next((p / nome for p in REUSO if (p / nome).exists()), None)
    if reuso is not None:
        b = reuso.read_bytes()
        if verifica(b) == "ok":
            (DEST / nome).write_bytes(b)
            with TRAVA:
                grava(dict(id_rad=idr, arquivo=nome, bytes=len(b), sha256=hashlib.sha256(b).hexdigest(), status="ok", erro="", http="", origem=f"copia:{reuso.parent.name}",
                           tentativas=0, baixado_em=datetime.now(timezone.utc).isoformat()))
            return
    erro, http, st, b = "", "", "", b""
    for k in range(1, TENTATIVAS + 1):
        try:
            resp = c.get(URL.format(int(idr)))
            http, b = resp.status_code, resp.content
            if http in (429, 403):
                print(f"PARADA: o RAD respondeu {http} no id {idr}", flush=True)
                PARAR.set()
                return
            st = verifica(b)
            erro = "" if st == "ok" else f"{st}:{b[:80]!r}"
        except Exception as ex:                      # rede: nova tentativa com espera
            st, erro = "erro_rede", f"{type(ex).__name__}: {str(ex)[:120]}"
        if st == "ok" or PARAR.is_set():
            break
        time.sleep(PAUSA * 4 ** k)
    if st == "ok":
        (DEST / nome).write_bytes(b)
    with TRAVA:
        tent += 1
        if st == "ok":
            mb += len(b) / 1e6
            grava(dict(id_rad=idr, arquivo=nome, bytes=len(b), sha256=hashlib.sha256(b).hexdigest(), status="ok", erro="", http=http, origem="rad", tentativas=k,
                       baixado_em=datetime.now(timezone.utc).isoformat()))
        else:
            falhas += 1
            grava(dict(id_rad=idr, arquivo="", bytes=len(b), sha256=hashlib.sha256(b).hexdigest() if b else "", status=st, erro=erro, http=http, origem="rad", tentativas=TENTATIVAS,
                       baixado_em=datetime.now(timezone.utc).isoformat()))
        if tent % 50 == 0:
            ok = sum(1 for x in feitos.values() if x["status"] == "ok")
            dt = time.time() - t0
            print(f"{datetime.now():%H:%M} tentados {tent}, falhas {falhas}, ok no índice {ok}/{len(lista)}, livre {livre:.1f} GB, {dt / tent:.1f} s/item, {mb / dt:.2f} MB/s", flush=True)
        if tent >= 100 and falhas / tent > 0.05:
            print(f"PARADA: {falhas} falhas em {tent} tentativas (> 5%)", flush=True)
            PARAR.set()
    time.sleep(PAUSA)


fila = [r for r in lista if not (r["id_rad"] in feitos and feitos[r["id_rad"]]["status"] in ("ok", "nao_zip"))]
locais = threading.local()


def tarefa(r):
    if not hasattr(locais, "c"):
        locais.c = httpx.Client(timeout=180, follow_redirects=False, headers={"User-Agent": "Mozilla/5.0"})
    um(r, locais.c)


with ThreadPoolExecutor(CONEXOES) as ex:
    list(ex.map(tarefa, fila))
fo.close()
ok = sum(1 for x in feitos.values() if x["status"] == "ok")
print(f"FIM: ok {ok}/{len(lista)}, tentados nesta execução {tent}, falhas {falhas}, {(time.time() - t0) / 3600:.2f} h", flush=True)
