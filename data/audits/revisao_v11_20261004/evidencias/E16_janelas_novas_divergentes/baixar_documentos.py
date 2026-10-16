"""E16, passo 3: baixa do RAD/CVM os avisos aos acionistas, fatos relevantes e atas dos eventos das janelas com provento ou
evento societário e extrai o texto (pdftotext -layout, antiword ou HTML sem marcação) para textos/.

Cópia do baixar_documentos.py do E03b (mesmas regras), com a seleção do E16: protocolos do índice IPE (ipe_candidatos.csv,
gerado por listar_ipe.py) listados em SELECAO, por alvo. Cada download vai para fontes/ e é registrado em fontes.json (url,
arquivo, sha256, bytes, consultado_em UTC, data_disponibilidade = Data_Entrega do índice IPE, descrição, cabeçalhos HTTP). Um
arquivo já registrado não é baixado de novo. O ENET às vezes devolve uma página vazia (~4 kB): repete até 4 vezes.

Domínio permitido: rad.cvm.gov.br (fonte pública da CVM). Limites: 30 MB por arquivo, 300 MB no tema.
Uso (da raiz do projeto, P314): python data/audits/revisao_v11_20261004/evidencias/E16_janelas_novas_divergentes/baixar_documentos.py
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
LIMITE, LIMITE_TEMA = 30 * 1024 * 1024, 300 * 1024 * 1024
UA = {"User-Agent": "Mozilla/5.0 (pesquisa academica; revisao v11 E16)"}
OLE = bytes.fromhex("d0cf11e0")  # Word 97-2003 (.doc)

# (alvo, protocolo IPE). O alvo é <ticker>_<data com do evento>.
SELECAO = [
    ("EUCA4_2012-12-27", "362070"),
    ("GRND3_2012-11-06", "354867"), ("GRND3_2012-11-06", "357714"),
    ("LIGT3_2012-12-14", "361228"), ("LIGT3_2012-12-14", "361207"),
    ("SHUL4_2013-10-23", "397729"),
    ("DASA3_2016-04-25", "513022"),
    ("IFCM3_2022-08-16", "1007260"), ("IFCM3_2022-08-16", "1007264"), ("IFCM3_2022-08-16", "1007255"), ("IFCM3_2022-08-16", "1009366"),
    ("IFCM3_2022-08-16", "1018389"), ("IFCM3_2022-08-16", "1019565"),
    ("IFCM3_2023-12-05", "1140530"), ("IFCM3_2023-12-05", "1170249"), ("IFCM3_2023-12-05", "1170251"), ("IFCM3_2023-12-05", "1174038"),
    ("FIQE3_2025-12-11", "1453796"), ("FIQE3_2025-12-11", "1453789"),
    ("FIQE3_2025-12-29", "1462001"), ("FIQE3_2025-12-29", "1462003"), ("FIQE3_2025-12-29", "1462077"), ("FIQE3_2025-12-29", "1461994"), ("FIQE3_2025-12-29", "1462202"),
    ("RECV3_2026-01-08", "1459160"), ("RECV3_2026-01-08", "1459677"), ("RECV3_2026-01-08", "1462725"),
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
    """Baixa url para fontes/<base>.<ext> (ext pelo conteúdo: pdf, doc ou html); reaproveita o arquivo já registrado."""
    for d in carregar():
        if d.get("protocolo_ipe") == extra["protocolo_ipe"] and d.get("alvo") == extra["alvo"] and (PASTA / d["arquivo"]).exists():
            return PASTA / d["arquivo"], False
    if (urlparse(url).hostname or "") != "www.rad.cvm.gov.br":
        raise SystemExit(f"domínio não permitido: {url}")
    usado = sum(d.get("bytes", 0) for d in carregar())
    for tentativa in range(4):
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
        raise SystemExit("arquivo acima de 30 MB ou tema acima de 300 MB")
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
        if novo:
            time.sleep(1)
    print("novos downloads:", novos, "| registrados:", len(carregar()))


if __name__ == "__main__":
    main()
