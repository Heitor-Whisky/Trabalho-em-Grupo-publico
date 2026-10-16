"""E03b: baixa do RAD/CVM os avisos aos acionistas, fatos relevantes e atas que definem os proventos das janelas pendentes
e extrai o texto (pdftotext -layout, ou HTML sem marcação) para textos/.

Seleção: protocolos do índice IPE (ipe_candidatos.csv, gerado por listar_ipe.py) listados em SELECAO, por alvo. Cada download
vai para fontes/ e é registrado em fontes.json (url, arquivo, sha256, bytes, consultado_em UTC, data_disponibilidade = Data_Entrega
do índice IPE, descrição, cabeçalhos HTTP). Um arquivo já registrado não é baixado de novo. O ENET às vezes devolve uma página
vazia (~4 kB): repete até 4 vezes.

Domínio permitido: rad.cvm.gov.br (fonte pública da CVM). Limites: 30 MB por arquivo, 300 MB no tema.
Uso (da raiz do projeto, P314): python data/audits/revisao_v11_20261004/evidencias/E03b_pendencias_proventos/baixar_documentos.py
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
UA = {"User-Agent": "Mozilla/5.0 (pesquisa academica; revisao v11 E03b)"}
OLE = bytes.fromhex("d0cf11e0")  # Word 97-2003 (.doc): o RAD serve alguns documentos antigos assim

# (alvo, protocolo IPE). O alvo é <ticker>_<data com do provento>.
SELECAO = [
    ("EUCA4_2011-12-23", "315341"), ("EUCA4_2011-12-23", "315335"),
    ("LIGT3_2011-12-16", "314785"), ("LIGT3_2011-12-16", "315590"),
    ("DXCO3_2012-02-16", "321105"), ("DXCO3_2012-02-16", "321118"), ("DXCO3_2012-02-16", "313816"),
    ("NATU3_2012-02-24", "321033"),
    ("EQTL3_2012-03-19", "325694"), ("EQTL3_2012-03-19", "322339"),
    ("EGIE3_2012-04-13", "325301"), ("EGIE3_2012-04-13", "331354"), ("EGIE3_2012-04-13", "332382"),
    ("VIVT3_2012-04-11", "330779"), ("VIVT3_2012-04-11", "330390"),
    ("VALE3_2012-10-16", "354240"), ("VALE3_2012-10-16", "352487"), ("VALE3_2012-10-16", "354239"),
    ("LEVE3_2012-12-04", "359339"), ("LEVE3_2012-12-04", "360747"), ("LEVE3_2012-12-28", "362144"),
    ("CMIG3_2012-12-21", "361780"), ("CMIG3_2012-12-21", "361776"), ("CMIG3_2012-12-21", "361180"),
    ("NATU3_2013-02-15", "365380"),
    ("CSNA3_2013-04-01", "373198"), ("CSNA3_2013-04-01", "373196"),
    ("VALE3_2013-04-16", "376030"), ("VALE3_2013-04-16", "373205"),
    ("LPSB3_2013-04-22", "376994"), ("LPSB3_2013-04-22", "376705"), ("LPSB3_2013-04-22", "379328"),
    ("PETR3_2013-04-29", "378104"), ("PETR3_2013-04-29", "377524"),
    ("CMIG3_2013-04-30", "378480"), ("CMIG3_2013-04-30", "374856"), ("CMIG3_2013-04-30", "383359"),
    ("RADL3_2013-06-21", "385433"),
    ("CSNA3_2013-08-07", "389599"), ("CSNA3_2013-08-07", "389593"),
    ("CMIG3_2013-12-05", "403224"), ("CMIG3_2013-12-05", "404201"),
    ("NATU3_2014-02-19", "410443"),
    ("ABEV3_2014-04-02", "415695"), ("ABEV3_2014-04-02", "406558"),
    ("LIGT3_2014-04-24", "421121"), ("LIGT3_2014-04-24", "421063"),
    ("CMIG3_2014-04-30", "422908"), ("CMIG3_2014-04-30", "420841"), ("CMIG3_2014-04-30", "415447"),
    ("CMIG3_2014-06-27", "430664"), ("CMIG3_2014-06-27", "430641"),
    ("VIVT3_2015-02-10", "453798"), ("VIVT3_2015-02-10", "453797"),
    ("NATU3_2015-02-18", "455694"),
    ("LIGT3_2015-04-10", "464698"), ("LIGT3_2015-04-10", "463714"),
    ("LEVE3_2015-04-29", "467314"), ("LEVE3_2015-04-29", "467284"), ("LEVE3_2015-04-29", "467244"),
    ("EZTC3_2015-04-30", "468533"), ("EZTC3_2015-04-30", "468445"), ("EZTC3_2015-04-30", "467654"),
    ("TAEE11_2015-12-18", "495872"), ("TAEE11_2015-12-18", "495839"),
    ("EVEN3_2016-04-22", "511724"), ("EVEN3_2016-04-22", "511723"), ("EVEN3_2016-05-23", "515494"),
    ("PMAM3_2016-04-29", "513568"), ("PMAM3_2016-04-29", "513635"),
    ("GRND3_2018-05-03", "612020"), ("GRND3_2018-05-03", "612043"), ("GRND3_2018-05-07", "613600"),
    ("CSNA3_2018-08-22", "638721"), ("CSNA3_2018-08-22", "638790"),
    ("MOVI3_2019-09-27", "713339"), ("MOVI3_2019-09-27", "713337"), ("MOVI3_2019-09-27", "713507"), ("MOVI3_2019-09-27", "713509"),
    ("MOVI3_2019-09-27", "698635"), ("MOVI3_2019-09-27", "698162"),
    ("EUCA3_2021-01-06", "819775"), ("EUCA3_2021-01-06", "819772"),
    ("CLSC4_2022-03-30", "960936"), ("CLSC4_2022-03-30", "957894"),
    ("DASA3_2022-12-26", "1043041"), ("DASA3_2022-12-26", "1043040"), ("DASA3_2022-12-26", "1044523"), ("DASA3_2022-12-26", "1038823"),
    ("CLSC4_2023-09-29", "1145657"), ("CLSC4_2023-09-29", "1145112"),
    ("REDE3_2025-11-11", "1441171"), ("REDE3_2025-11-11", "1441159"),
    ("VULC3_2025-10-20", "1434244"), ("VULC3_2025-10-20", "1413734"), ("VULC3_2025-11-04", "1437759"), ("VULC3_2025-11-04", "1439786"),
    # Segunda leva: avisos posteriores à data com (retificação, bloqueio ou cancelamento do provento, pagamento).
    ("CSNA3_2018-08-22", "639318"), ("CSNA3_2018-08-22", "639534"),
    ("MOVI3_2019-09-27", "714151"), ("MOVI3_2019-09-27", "714856"),
    ("PMAM3_2016-04-29", "518224"), ("PMAM3_2016-04-29", "521086"),
    ("PETR3_2013-04-29", "382459"),
    ("CLSC4_2022-03-30", "976378"),
    ("CMIG3_2013-04-30", "385152"), ("CMIG3_2014-04-30", "429882"), ("CMIG3_2014-04-30", "430086"), ("CMIG3_2012-12-21", "362677"),
    ("CSNA3_2013-04-01", "376206"),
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
