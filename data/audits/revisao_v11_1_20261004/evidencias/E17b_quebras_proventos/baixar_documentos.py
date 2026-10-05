"""E17b, passo 3: baixa do RAD/CVM os avisos aos acionistas, fatos relevantes e atas dos eventos das 30 janelas e extrai o texto
(pdftotext -layout, antiword ou HTML sem marcação) para textos/.

Cópia do baixar_documentos.py do E16 (mesmas regras do E03b), com a seleção do E17b: protocolos do índice IPE (ipe_candidatos.csv,
gerado por listar_ipe.py) listados em SELECAO, por alvo. Cada download vai para fontes/ e é registrado em fontes.json (url,
arquivo, sha256, bytes, consultado_em UTC, data_disponibilidade = Data_Entrega do índice IPE, descrição, cabeçalhos HTTP). Um
arquivo já registrado não é baixado de novo. O ENET às vezes devolve uma página vazia (~4 kB): repete até 4 vezes.

Domínio permitido: rad.cvm.gov.br (fonte pública da CVM). Limites: 30 MB por arquivo, 300 MB no tema.
Uso (da raiz do projeto, P314): python data/audits/revisao_v11_1_20261004/evidencias/E17b_quebras_proventos/baixar_documentos.py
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
UA = {"User-Agent": "Mozilla/5.0 (pesquisa academica; revisao v11.1 E17b)"}
OLE = bytes.fromhex("d0cf11e0")  # Word 97-2003 (.doc)

# (alvo, protocolo IPE). O alvo é <ticker>_<data com do evento>.
SELECAO = [
    # Taurus: dividendo da AGO/E de 29/04/2025 e bonificação de 10% (aumento de capital); o CA de 07/05/2025 declarou outro provento
    ("TASA3_2025-04-29", "1367305"), ("TASA3_2025-04-29", "1367277"),
    ("TASA3_2025-05-07", "1367306"), ("TASA3_2025-05-07", "1373517"), ("TASA3_2025-05-07", "1373512"),
    # Fras-le (Frasle Mobility): dividendos das AGO e JCP do CA, um alvo por pregão de quebra; em 2022, também a oferta restrita
    # com prioridade aos acionistas (fato relevante reapresentado de 31/03/2022 e aviso de aumento de capital de 07/04/2022)
    ("FRAS3_2017-05-04", "565753"), ("FRAS3_2017-05-04", "559063"),
    ("FRAS3_2017-06-22", "572513"),
    ("FRAS3_2017-12-19", "590456"),
    ("FRAS3_2018-06-27", "633718"),
    ("FRAS3_2018-12-14", "656388"),
    ("FRAS3_2019-05-03", "700412"), ("FRAS3_2019-05-03", "679363"),
    ("FRAS3_2019-07-26", "701382"),
    ("FRAS3_2019-12-16", "725924"),
    ("FRAS3_2020-12-18", "816982"),
    ("FRAS3_2021-04-16", "860309"), ("FRAS3_2021-04-16", "838563"),
    ("FRAS3_2021-07-22", "884795"),
    ("FRAS3_2021-12-21", "926606"), ("FRAS3_2021-12-21", "926633"),
    ("FRAS3_2022-04-18", "966790"), ("FRAS3_2022-04-18", "952973"), ("FRAS3_2022-04-18", "965927"), ("FRAS3_2022-04-18", "962674"),
    ("FRAS3_2022-07-19", "997871"), ("FRAS3_2022-07-19", "997865"),
    ("FRAS3_2022-12-21", "1041449"), ("FRAS3_2022-12-21", "1041440"),
    ("FRAS3_2023-07-20", "1123071"), ("FRAS3_2023-07-20", "1123068"),
    ("FRAS3_2023-12-20", "1173088"), ("FRAS3_2023-12-20", "1173085"),
    ("FRAS3_2024-04-22", "1222895"), ("FRAS3_2024-04-22", "1208228"), ("FRAS3_2024-04-22", "1205967"),
    ("FRAS3_2024-07-22", "1260536"), ("FRAS3_2024-07-22", "1260551"),
    ("FRAS3_2024-12-19", "1314507"), ("FRAS3_2024-12-19", "1314821"),
    ("FRAS3_2025-07-04", "1396602"), ("FRAS3_2025-07-04", "1396603"),
    ("FRAS3_2025-12-16", "1455479"), ("FRAS3_2025-12-16", "1455581"),
    ("FRAS3_2026-07-16", "1544412"), ("FRAS3_2026-07-16", "1544413"), ("FRAS3_2026-07-16", "1545311"),
    # Romi: JCP de 25/03/2024 (ex 01/04), bonificação de 5% (ex 02/04) e JCP de 11/06/2024
    ("ROMI3_2024-04-01", "1212656"), ("ROMI3_2024-04-01", "1211900"), ("ROMI3_2024-04-01", "1211896"), ("ROMI3_2024-04-01", "1243029"),
    ("ROMI3_2024-06-17", "1249066"), ("ROMI3_2024-06-17", "1249060"),
    # Klabin 2014: dividendo de 20/03/2014 e desdobramento (ex 25/03/2014)
    ("KLBN4_2014-03-20", "414927"), ("KLBN4_2014-03-20", "410403"),
    ("KLBN4_2014-03-24", "414929"), ("KLBN4_2014-03-24", "418909"), ("KLBN4_2014-03-24", "411313"),
    # Klabin 2025: dividendos de 03/11/2025, dividendos intercalares de 08/12/2025 e bonificação de 1%
    ("KLBN3_2025-11-07", "1439087"), ("KLBN3_2025-11-07", "1439086"),
    ("KLBN3_2025-12-15", "1454103"), ("KLBN3_2025-12-15", "1454093"),
    ("KLBN3_2025-12-17", "1454107"),
    # Energisa: dividendos e bonificação de 10% de 19/11/2025
    ("ENGI3_2025-11-26", "1447532"), ("ENGI3_2025-11-26", "1447527"), ("ENGI3_2025-11-26", "1448800"),
    ("ENGI3_2025-11-27", "1447539"), ("ENGI3_2025-11-27", "1447537"),
    # Copasa: dividendos extraordinários e desdobramento da AGE de 19/11/2020
    ("CSMG3_2020-11-19", "810072"), ("CSMG3_2020-11-19", "809993"),
    ("CSMG3_2020-11-25", "810079"),
    # Totvs: dividendos e desdobramento da AGO/E de 27/04/2020
    ("TOTS3_2020-04-27", "756747"), ("TOTS3_2020-04-27", "739371"),
    ("TOTS3_2020-04-30", "756672"),
    # Blau: dividendos intermediários de 15/12/2025 (ex 19/12), bonificação de 30% (ex 06/01/2026) e JCP de 18/03/2026
    ("BLAU3_2026-01-05", "1462052"), ("BLAU3_2026-01-05", "1462036"), ("BLAU3_2026-01-05", "1462056"), ("BLAU3_2026-01-05", "1457531"),
    ("BLAU3_2026-03-23", "1491661"), ("BLAU3_2026-03-23", "1491658"),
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
    c = pl.read_csv(PASTA / "ipe_candidatos.csv", infer_schema_length=0)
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
