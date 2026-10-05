# -*- coding: utf-8 -*-
"""E17c, passo 1: lista no índice IPE da CVM os documentos das companhias em torno de cada evento das 11 janelas e baixa do
RAD/CVM (e da B3) os documentos selecionados, com o texto extraído para textos/.

Índices IPE: as cópias locais do E10 (data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/fontes/
ipe_cia_aberta_<ano>.zip), só leitura; o sha256 de cada uma vai para ipe_indices.json. Categorias: aviso aos acionistas, fato
relevante, comunicado ao mercado, reunião da administração e assembleia. Intervalo por alvo: Data_Entrega de 100 dias antes do
dia ex até 75 dias depois.

Cada download vai para fontes/ e é registrado em fontes.json (url, arquivo, sha256, bytes, consultado_em UTC,
data_disponibilidade = Data_Entrega do índice IPE ou data do documento da B3, descrição, cabeçalhos HTTP). Arquivo já registrado
não é baixado de novo. O ENET às vezes devolve uma página vazia (~4 kB): repete até 4 vezes.
Domínios permitidos: www.rad.cvm.gov.br e www.b3.com.br (fontes públicas). Limites: 30 MB por arquivo, 300 MB no tema.

Uso (da raiz do projeto, P314):
    python data/audits/revisao_v11_1_20261004/evidencias/E17c_subscricoes_auditoria/baixar_documentos.py listar
    python data/audits/revisao_v11_1_20261004/evidencias/E17c_subscricoes_auditoria/baixar_documentos.py baixar
    python data/audits/revisao_v11_1_20261004/evidencias/E17c_subscricoes_auditoria/baixar_documentos.py texto
"""
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import polars as pl
import requests

ROOT = Path.cwd()
PASTA = Path(__file__).resolve().parent
FONTES, TEXTOS, REGISTRO = PASTA / "fontes", PASTA / "textos", PASTA / "fontes.json"
IPE = ROOT / "data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/fontes"
LIMITE, LIMITE_TEMA = 30 * 1024 * 1024, 300 * 1024 * 1024
UA = {"User-Agent": "Mozilla/5.0 (pesquisa academica; revisao v11.1 E17c)"}
OLE = bytes.fromhex("d0cf11e0")  # Word 97-2003 (.doc)
CATEGORIAS = ["Aviso aos Acionistas", "Fato Relevante", "Comunicado ao Mercado", "Reunião da Administração", "Assembleia"]

# alvo (<ticker>_<dia ex>), código CVM, dia ex, motivo
ALVOS = [
    ("VIVR3_2013-08-07", 20702, "2013-08-07", "direito VIVR11 (DIR DEB) de 07/08 a 29/08/2013"),
    ("CVCB3_2023-06-14", 23310, "2023-06-14", "oferta primária com prioridade (Yahoo ajusta antes de 14/06/2023)"),
    ("JALL3_2023-08-21", 25496, "2023-08-21", "direito JALL1 de 21/08 a 14/09/2023"),
    ("VVEO3_2026-07-02", 25682, "2026-07-02", "direito VVEO1 de 02/07 a 26/08/2026"),
    ("IFCM3_2025-03-31", 25747, "2025-03-31", "direito IFCM1 (D03) de 31/03 a 25/04/2025"),
    ("IFCM3_2025-04-17", 25747, "2025-04-17", "direitos IFCM11 e IFCM12 (DIR, ISIN M1) de 17/04 a 13/05/2025"),
    ("IFCM3_2025-07-31", 25747, "2025-07-31", "grupamento (marca G, sem registro na B3)"),
    ("IFCM3_2025-09-12", 25747, "2025-09-12", "direito IFCM1 (D04) de 12/09 a 13/10/2025"),
    ("IFCM3_2025-11-12", 25747, "2025-11-12", "grupamento de 07/11 e direito IFCM1 (D05) de 12/11 a 09/12/2025"),
    ("IFCM3_2026-01-16", 25747, "2026-01-16", "direito IFCM1 (D06) de 16/01 a 11/02/2026"),
    ("IFCM3_2026-03-27", 25747, "2026-03-27", "direito IFCM1 (D07) de 27/03 a 22/04/2026"),
    ("ONCO3_2024-05-28", 26123, "2024-05-28", "direito ONCO1 (D01) de 28/05 a 21/06/2024"),
    ("ONCO3_2025-10-09", 26123, "2025-10-09", "direito ONCO1 (D02) de 09/10 a 04/11/2025"),
]

# (alvo, protocolo IPE) escolhidos depois da leitura de ipe_candidatos.csv
SELECAO = [
    ("VIVR3_2013-08-07", "389122"), ("VIVR3_2013-08-07", "389189"), ("VIVR3_2013-08-07", "392408"), ("VIVR3_2013-08-07", "393405"),
    ("CVCB3_2023-06-14", "1111609"), ("CVCB3_2023-06-14", "1113621"), ("CVCB3_2023-06-14", "1113620"), ("CVCB3_2023-06-14", "1116010"),
    ("CVCB3_2023-06-14", "1116354"),
    ("JALL3_2023-08-21", "1135771"), ("JALL3_2023-08-21", "1135770"), ("JALL3_2023-08-21", "1135766"),
    ("VVEO3_2026-07-02", "1538683"), ("VVEO3_2026-07-02", "1538682"), ("VVEO3_2026-07-02", "1556028"), ("VVEO3_2026-07-02", "1564334"),
    ("IFCM3_2025-03-31", "1352121"), ("IFCM3_2025-03-31", "1352105"),
    ("IFCM3_2025-04-17", "1361015"), ("IFCM3_2025-04-17", "1361014"), ("IFCM3_2025-04-17", "1361013"),
    ("IFCM3_2025-07-31", "1395727"), ("IFCM3_2025-07-31", "1395726"), ("IFCM3_2025-07-31", "1405589"),
    ("IFCM3_2025-09-12", "1423700"), ("IFCM3_2025-09-12", "1423741"), ("IFCM3_2025-09-12", "1423347"), ("IFCM3_2025-09-12", "1421773"),
    ("IFCM3_2025-11-12", "1430899"), ("IFCM3_2025-11-12", "1430468"), ("IFCM3_2025-11-12", "1441399"), ("IFCM3_2025-11-12", "1437823"),
    ("IFCM3_2025-11-12", "1437822"), ("IFCM3_2025-11-12", "1436616"),
    ("IFCM3_2026-01-16", "1466878"), ("IFCM3_2026-01-16", "1466877"),
    ("IFCM3_2026-03-27", "1493337"), ("IFCM3_2026-03-27", "1493327"),
    ("ONCO3_2024-05-28", "1241938"), ("ONCO3_2024-05-28", "1241640"), ("ONCO3_2024-05-28", "1241940"),
    ("ONCO3_2025-10-09", "1430840"), ("ONCO3_2025-10-09", "1430771"), ("ONCO3_2025-10-09", "1430727"),
]

# documentos da B3 (fonte pública): (alvo, url, data do documento, descrição)
B3_DOCS = [
    ("CVCB3_2023-06-14",
     "https://www.b3.com.br/data/files/FB/43/16/80/5CDF8810C7AB8988AC094EA8/CE%20061-2023-VNC%20Evento%20Corporativo%20de%20Atualiza%C3%A7%C3%A3o%20para%20CVCB3_PT.pdf",
     "2023-06-27", "B3 Comunicado Externo 061/2023-VNC (27/06/2023): evento corporativo de atualização para CVCB3, distribuição 114 para 115 em 29/06/2023, sem impacto financeiro"),
]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def indice(ano, cache, meta):
    if ano in cache:
        return cache[ano]
    p = IPE / f"ipe_cia_aberta_{ano}.zip"
    if not p.exists():
        cache[ano] = None
        return None
    meta[str(ano)] = {"arquivo": str(p.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(p),
                      "url": f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{ano}.zip"}
    z = zipfile.ZipFile(p)
    nome = [n for n in z.namelist() if n.endswith(".csv")][0]
    df = pd.read_csv(io.BytesIO(z.read(nome)), sep=";", encoding="latin1", dtype=str, engine="python", on_bad_lines="warn")
    cache[ano] = pl.from_pandas(df).with_columns(pl.col("Codigo_CVM").cast(pl.Int64))
    return cache[ano]


def listar():
    cache, meta, saida = {}, {}, []
    for alvo, cvm, ex, motivo in ALVOS:
        d_ex = date.fromisoformat(ex)
        de, ate = (d_ex - timedelta(days=100)).isoformat(), (d_ex + timedelta(days=75)).isoformat()
        for ano in sorted({(d_ex - timedelta(days=100)).year, d_ex.year, (d_ex + timedelta(days=75)).year}):
            d = indice(ano, cache, meta)
            if d is None:
                continue
            x = d.filter((pl.col("Codigo_CVM") == cvm) & pl.col("Categoria").is_in(CATEGORIAS)
                         & (pl.col("Data_Entrega") >= de) & (pl.col("Data_Entrega") <= ate))
            if x.height:
                saida.append(x.with_columns(pl.lit(alvo).alias("alvo"), pl.lit(ex).alias("data_ex"), pl.lit(motivo).alias("motivo"),
                                            pl.lit(ano).alias("ano_indice")))
    out = (pl.concat(saida, how="diagonal").with_columns(pl.col("Link_Download").str.extract(r"numProtocolo=(\d+)").alias("protocolo"))
           .unique(["alvo", "protocolo"]).sort("alvo", "Data_Entrega", "protocolo"))
    out.write_csv(PASTA / "ipe_candidatos.csv")
    (PASTA / "ipe_indices.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(out.height, "linhas;", out["alvo"].n_unique(), "alvos com documento")


def carregar():
    return json.loads(REGISTRO.read_text(encoding="utf-8")) if REGISTRO.exists() else []


def registrar(entrada):
    dados = [d for d in carregar() if d.get("arquivo") != entrada["arquivo"]]
    dados.append(entrada)
    REGISTRO.write_text(json.dumps(sorted(dados, key=lambda d: d["arquivo"]), ensure_ascii=False, indent=2), encoding="utf-8")


def vazio(b):
    return len(b) < 6000 and b"ENET Download de Documento" in b


def curto(s, n=40):
    return re.sub(r"[^0-9A-Za-z]+", "_", str(s or ""))[:n].strip("_")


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


def baixar_url(url, base, desc, data_disp, extra, dominios=("www.rad.cvm.gov.br", "www.b3.com.br")):
    """Baixa url para fontes/<base>.<ext> (ext pelo conteúdo: pdf, doc ou html); reaproveita o arquivo já registrado."""
    for d in carregar():
        if d.get("url") == url and (PASTA / d["arquivo"]).exists():
            return PASTA / d["arquivo"], False
    if (urlparse(url).hostname or "") not in dominios:
        raise SystemExit(f"domínio não permitido: {url}")
    usado = sum(d.get("bytes", 0) for d in carregar())
    for _ in range(4):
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
    registrar({"url": url, "arquivo": f"fontes/{destino.name}", "sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b),
               "consultado_em": consultado, "data_disponibilidade": data_disp, "descricao": desc,
               "http": {"status": r.status_code, "content-type": r.headers.get("Content-Type"),
                        "content-disposition": r.headers.get("Content-Disposition")}, **extra})
    return destino, True


def baixar():
    c = pl.read_csv(PASTA / "ipe_candidatos.csv", infer_schema_length=0)
    TEXTOS.mkdir(exist_ok=True)
    novos = 0
    for alvo, prot in SELECAO:
        x = c.filter(pl.col("protocolo") == prot).unique("protocolo")
        if x.height == 0:
            raise SystemExit(f"SEM LINHA NO ÍNDICE: {alvo} {prot}")
        r = x.to_dicts()[0]
        nome = f"{alvo}_{r['Data_Entrega']}_{prot}_{curto(r['Categoria'], 14)}_{curto(r['Assunto'] or r['Tipo'], 30)}"
        desc = (f"RAD/CVM {r['Nome_Companhia']} (CVM {r['Codigo_CVM']}): {r['Categoria']} | {r['Tipo']} | {r['Especie']} | "
                f"assunto: {r['Assunto']} | data de referência {r['Data_Referencia']} | entrega {r['Data_Entrega']} | versão {r['Versao']} "
                f"(protocolo IPE {prot})")
        p, novo = baixar_url(r["Link_Download"], nome, desc, r["Data_Entrega"],
                             {"alvo": alvo, "protocolo_ipe": prot, "fonte": "RAD/CVM",
                              "base_data_disponibilidade": f"Data_Entrega do documento no índice IPE {r['ano_indice']} da CVM"})
        if p is None:
            continue
        novos += novo
        (TEXTOS / (p.stem + ".txt")).write_text(texto(p), encoding="utf-8")
        if novo:
            time.sleep(1)
    for alvo, url, data_doc, desc in B3_DOCS:
        p, novo = baixar_url(url, f"{alvo}_{data_doc}_B3_{curto(desc, 40)}", desc, data_doc,
                             {"alvo": alvo, "protocolo_ipe": None, "fonte": "B3",
                              "base_data_disponibilidade": "data do comunicado externo da B3"})
        if p is not None:
            novos += novo
            (TEXTOS / (p.stem + ".txt")).write_text(texto(p), encoding="utf-8")
    print("novos downloads:", novos, "| registrados:", len(carregar()))


def refazer_texto():
    TEXTOS.mkdir(exist_ok=True)
    for d in carregar():
        p = PASTA / d["arquivo"]
        if sha(p) != d["sha256"]:
            raise SystemExit(f"sha256 difere: {p}")
        (TEXTOS / (p.stem + ".txt")).write_text(texto(p), encoding="utf-8")
    print("textos:", len(carregar()))


if __name__ == "__main__":
    passo = sys.argv[1] if len(sys.argv) > 1 else ""
    {"listar": listar, "baixar": baixar, "texto": refazer_texto}.get(passo, lambda: print(__doc__))()
