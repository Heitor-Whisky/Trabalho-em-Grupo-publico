"""Pendência E03 (v12): baixa do RAD/CVM os avisos aos acionistas, fatos relevantes e atas que declaram os proventos das 10
omissões totais do E03 e extrai o texto (pdftotext -layout, antiword ou HTML sem marcação) para textos/.

Cópia adaptada de E03b_pendencias_proventos/baixar_documentos.py. Seleção: protocolos do índice IPE (ipe_candidatos.csv, de
listar_ipe.py) listados em SELECAO. Cada download vai para fontes/ e é registrado em fontes.json (url, arquivo, sha256, bytes,
consultado_em UTC, data_disponibilidade = Data_Entrega do índice IPE, descrição, cabeçalhos HTTP). Um arquivo já registrado não é
baixado de novo. O ENET às vezes devolve uma página vazia (~4 kB): repete até 4 vezes. Pausa de 1 s antes de cada requisição.

Domínio permitido: www.rad.cvm.gov.br (fonte pública da CVM). Limites: 30 MB por arquivo, 100 MB no tema.
Uso (da raiz do projeto, P314): python data/audits/formacao_v12_20261017/pendencias/e03_omissoes/baixar_documentos.py
"""
import hashlib
import json
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import polars as pl
import requests

PASTA = Path(__file__).resolve().parent
FONTES, TEXTOS, REGISTRO = PASTA / "fontes", PASTA / "textos", PASTA / "fontes.json"
LIMITE, LIMITE_TEMA = 30 * 1024 * 1024, 100 * 1024 * 1024
UA = {"User-Agent": "Mozilla/5.0 (pesquisa academica; pendencia E03 v12)"}
OLE = bytes.fromhex("d0cf11e0")
PAUSA = 1.0

# (alvo, protocolo IPE). O alvo é <ticker>_<data com do provento>.
SELECAO = [
    ("VALE3_2011-10-14", "307792"), ("VALE3_2011-10-14", "307784"), ("VALE3_2011-10-14", "305712"),
    ("KEPL3_2012-10-29", "355057"), ("KEPL3_2012-10-29", "355058"),
    ("LEVE3_2013-04-19", "376500"), ("LEVE3_2013-04-19", "376504"), ("LEVE3_2013-04-19", "375617"),
    ("LEVE3_2013-12-06", "403427"), ("LEVE3_2013-12-06", "403431"),
    ("SAPR4_2012-06-29", "341787"), ("SAPR4_2012-06-29", "341119"),
    ("SAPR4_2012-12-28", "361448"),
    ("BRAP4_2012-10-31", "355423"), ("BRAP4_2012-10-31", "355927"),
    ("MULT3_2013-09-26", "394823"), ("MULT3_2013-09-26", "394820"),
    ("DXCO3_2014-02-17", "410846"), ("DXCO3_2014-02-17", "410845"),
    ("ABEV3_2025-08-07", "1405755"), ("ABEV3_2025-08-07", "1405754"),
]


def carregar():
    return json.loads(REGISTRO.read_text(encoding="utf-8")) if REGISTRO.exists() else []


def registrar(entrada):
    dados = [d for d in carregar() if d.get("arquivo") != entrada["arquivo"]]
    dados.append(entrada)
    REGISTRO.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def vazio(b):
    return len(b) < 6000 and b"ENET Download de Documento" in b


def curto(s, n=40):
    return re.sub(r"[^0-9A-Za-zÀ-ú]+", "_", str(s or ""))[:n].strip("_")


def texto(p):
    """Texto do documento: pdftotext -layout (PDF), antiword (Word 97-2003) ou HTML sem marcação."""
    b = p.read_bytes()
    if b[:4] == b"%PDF" or b[:4] == OLE:
        exe = shutil.which("pdftotext" if b[:4] == b"%PDF" else "antiword")
        if exe is None:
            raise SystemExit("pdftotext (Poppler) ou antiword não encontrado no PATH")
        cmd = [exe, "-layout", "-enc", "UTF-8", str(p), "-"] if b[:4] == b"%PDF" else [exe, "-m", "UTF-8.txt", str(p)]
        return subprocess.run(cmd, capture_output=True, check=True).stdout.decode("utf-8", "replace")
    if b[:2] == b"PK":
        return "[arquivo zip: ver fontes/]"
    t = b.decode("utf-8", "replace") if b"charset=utf-8" in b[:3000].lower() else b.decode("latin1", "replace")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S | re.I)
    t = re.sub(r"<br\s*/?>|</p>|</tr>|</div>|</td>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"&nbsp;", " ", t)
    return re.sub(r"[ \t]+", " ", t)


def baixar(url, base, desc, data_disp, extra):
    """Baixa url para fontes/<base>.<ext> (ext pelo conteúdo: pdf, doc, zip ou html); reaproveita o arquivo já registrado."""
    for d in carregar():
        if d.get("protocolo_ipe") == extra["protocolo_ipe"] and d.get("alvo") == extra["alvo"] and (PASTA / d["arquivo"]).exists():
            return PASTA / d["arquivo"], False
    if (urlparse(url).hostname or "") != "www.rad.cvm.gov.br":
        raise SystemExit(f"domínio não permitido: {url}")
    usado = sum(d.get("bytes", 0) for d in carregar())
    for _ in range(4):
        time.sleep(PAUSA)
        consultado = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        r = requests.get(url, headers=UA, timeout=120)
        r.raise_for_status()
        b = r.content
        if not vazio(b):
            break
        time.sleep(3)
    else:
        print("PÁGINA VAZIA APÓS 4 TENTATIVAS:", base)
        return None, False
    if len(b) > LIMITE or usado + len(b) > LIMITE_TEMA:
        raise SystemExit("arquivo acima de 30 MB ou tema acima de 100 MB")
    ext = ".pdf" if b[:4] == b"%PDF" else ".doc" if b[:4] == OLE else ".zip" if b[:2] == b"PK" else ".html"
    FONTES.mkdir(exist_ok=True)
    destino = FONTES / (base + ext)
    destino.write_bytes(b)
    registrar({"url": url, "arquivo": f"fontes/{destino.name}", "sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b), "consultado_em": consultado,
               "data_disponibilidade": data_disp, "descricao": desc,
               "http": {"status": r.status_code, "content-type": r.headers.get("Content-Type"),
                        "content-disposition": r.headers.get("Content-Disposition")}, **extra})
    return destino, True


def main():
    c = pl.read_csv(PASTA / "ipe_candidatos.csv", infer_schema_length=0).with_columns(
        pl.col("Link_Download").str.extract(r"numProtocolo=(\d+)").alias("protocolo"))
    TEXTOS.mkdir(exist_ok=True)
    novos = 0
    for alvo, prot in SELECAO:
        x = c.filter(pl.col("protocolo") == prot).unique("protocolo")
        if x.height == 0:
            print("SEM LINHA NO ÍNDICE:", alvo, prot)
            continue
        r = x.to_dicts()[0]
        nome = f"{alvo}_{r['Data_Entrega']}_{prot}_{curto(r['Categoria'], 14)}_{curto(r['Assunto'], 30)}"
        desc = (f"RAD/CVM {r['Nome_Companhia']} (CVM {r['Codigo_CVM']}): {r['Categoria']} | {r['Tipo']} | {r['Especie']} | assunto: {r['Assunto']} | "
                f"data de referência {r['Data_Referencia']} | entrega {r['Data_Entrega']} | {r['Tipo_Apresentacao']} (protocolo IPE {prot})")
        p, novo = baixar(r["Link_Download"], nome, desc, r["Data_Entrega"],
                         {"alvo": alvo, "protocolo_ipe": prot, "base_data_disponibilidade": f"Data_Entrega do documento no índice IPE {r['ano_indice']} da CVM"})
        if p is None:
            continue
        novos += novo
        (TEXTOS / (p.stem + ".txt")).write_text(texto(p), encoding="utf-8")
    print("novos downloads:", novos, "| registrados:", len(carregar()))


if __name__ == "__main__":
    main()
