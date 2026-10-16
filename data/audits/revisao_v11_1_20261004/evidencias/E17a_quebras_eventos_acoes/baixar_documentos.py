"""E17a, passo 3: baixa do RAD/CVM os avisos aos acionistas, fatos relevantes e atas dos eventos em ações das janelas do E17a e
extrai o texto (pdftotext -layout, antiword ou HTML sem marcação) para textos/.

Mesmas regras do baixar_documentos.py do E03b/E16. A seleção sai de ipe_candidatos.csv (listar_ipe.py), por alvo (ticker e data ex),
só entre os documentos de relevância 2 (assunto, tipo ou espécie citam bonificação, desdobramento, grupamento ou agrupamento):
  - avisos aos acionistas: os 2 de entrega mais próxima da data ex (até 30 dias depois);
  - fatos relevantes: os 2 últimos entregues até 5 dias depois da data ex;
  - ata ou sumário de assembleia, ou ata do conselho de administração: o último entregue até a data ex ou, sem ele, o primeiro depois;
  - sem aviso e sem fato relevante: também o comunicado ao mercado e a proposta da administração mais recentes.
EXTRA lista protocolos acrescentados à mão (alvo, protocolo, motivo). Cada download vai para fontes/ e é registrado em fontes.json
(url, arquivo, sha256, bytes, consultado_em UTC, data_disponibilidade = Data_Entrega do índice IPE, descrição, cabeçalhos HTTP).
Um arquivo já registrado não é baixado de novo. O ENET às vezes devolve uma página vazia (~4 kB): repete até 4 vezes.

Domínio permitido: www.rad.cvm.gov.br (fonte pública da CVM). Limites: 30 MB por arquivo, 400 MB no tema.
Uso (da raiz do projeto, P314, PYTHONUTF8=1):
    python data/audits/revisao_v11_1_20261004/evidencias/E17a_quebras_eventos_acoes/baixar_documentos.py
"""
import hashlib
import json
import re
import shutil
import subprocess
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import polars as pl
import requests

sys_path_ok = __import__("sys").path.insert(0, str(Path(__file__).resolve().parent))

PASTA = Path(__file__).resolve().parent
FONTES, TEXTOS, REGISTRO = PASTA / "fontes", PASTA / "textos", PASTA / "fontes.json"
LIMITE, LIMITE_TEMA = 30 * 1024 * 1024, 400 * 1024 * 1024
UA = {"User-Agent": "Mozilla/5.0 (pesquisa academica; revisao v11.1 E17a)"}
OLE = bytes.fromhex("d0cf11e0")  # Word 97-2003 (.doc)

# (alvo <ticker>_<data ex>, protocolo IPE, motivo) acrescentados à mão depois da leitura dos primeiros documentos.
EXTRA = [
    ("POMO3_2024-03-08", "1201647", "comunicado ao mercado com as datas da bonificação"),
    ("POMO3_2024-03-08", "1197786", "fato relevante da bonificação e do JCP"),
    ("VIVR3_2019-04-15", "679557", "comunicado da aprovação do grupamento (a ata é digitalizada)"),
    ("SLCE3_2019-05-02", "687477", "ata da AGO/E que aprovou o desdobramento e os dividendos"),
    ("SLCE3_2019-05-02", "686539", "aviso de pagamento de dividendos (base por ação)"),
    ("EZTC3_2016-05-02", "513891", "ata da AGO com os dividendos do mesmo ex (base por ação)"),
    ("EZTC3_2016-05-02", "513509", "comunicado de pagamento de dividendos"),
    ("EZTC3_2019-04-29", "682791", "aviso de dividendos do mesmo ex (base por ação)"),
    ("TRIS3_2025-12-29", "1459723", "aviso de dividendos com ex em 29/12/2025"),
    ("TRIS3_2025-12-29", "1444821", "aviso de dividendos de novembro de 2025"),
    ("EGIE3_2018-12-12", "648580", "aviso de JCP e dividendos intermediários"),
    ("EGIE3_2018-12-12", "657441", "aviso de nova data ex do JCP de 2018"),
    ("UNIP3_2022-04-22", "968826", "aviso de dividendos do mesmo ex (base por ação)"),
    # Fora do intervalo de ipe_candidatos.csv: procurados no índice IPE do ano indicado.
    ("CMIG3_2022-05-02", "991062", "aviso de declaração de JCP com ex em 27/06/2022 (mesma janela)", 2022),
    ("CMIG3_2022-05-02", "991033", "aviso de pagamento de dividendos e JCP (junho de 2022)", 2022),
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
        if d.get("protocolo_ipe") == extra["protocolo_ipe"] and (PASTA / d["arquivo"]).exists():
            if extra["alvo"] not in d.get("alvos", [d.get("alvo")]):
                d["alvos"] = sorted(set(d.get("alvos", [d.get("alvo")])) | {extra["alvo"]})
                registrar(d)
            return PASTA / d["arquivo"], False
    if (urlparse(url).hostname or "") != "www.rad.cvm.gov.br":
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
        raise SystemExit("arquivo acima de 30 MB ou tema acima de 400 MB")
    ext = ".pdf" if b[:4] == b"%PDF" else ".doc" if b[:4] == OLE else ".zip" if b[:2] == b"PK" else ".html"
    FONTES.mkdir(exist_ok=True)
    destino = FONTES / (base + ext)
    destino.write_bytes(b)
    registrar({"url": url, "arquivo": f"fontes/{destino.name}", "sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b), "consultado_em": consultado,
               "data_disponibilidade": data_disp, "descricao": desc,
               "http": {"status": r.status_code, "content-type": r.headers.get("Content-Type"),
                        "content-disposition": r.headers.get("Content-Disposition")}, **extra, "alvos": [extra["alvo"]]})
    return destino, True


def selecao(c):
    """Protocolos por alvo pelas regras do cabeçalho."""
    out = []
    c = c.filter(pl.col("relevancia") == "2").unique(["ticker", "data_ex", "protocolo"])
    for (tk, dx), g in c.group_by(["ticker", "data_ex"], maintain_order=True):
        ex = date.fromisoformat(dx)
        g = g.with_columns(pl.col("Data_Entrega").str.to_date().alias("_ent"))
        esc = []
        av = g.filter((pl.col("Categoria") == "Aviso aos Acionistas") & (pl.col("_ent") <= ex + timedelta(days=30)))
        av = av.with_columns((pl.col("_ent") - pl.lit(ex)).dt.total_days().abs().alias("_dist")).sort("_dist", "_ent").head(2)
        fr = g.filter((pl.col("Categoria") == "Fato Relevante") & (pl.col("_ent") <= ex + timedelta(days=5))).sort("_ent").tail(2)
        ata_mask = (((pl.col("Categoria") == "Assembleia") & pl.col("Especie").is_in(["Ata", "Sumário das Decisões"]))
                    | ((pl.col("Categoria") == "Reunião da Administração") & (pl.col("Tipo") == "Conselho de Administração")
                       & pl.col("Especie").is_in(["Ata", "Sumário das Decisões"])))
        atas = g.filter(ata_mask)
        antes = atas.filter(pl.col("_ent") <= ex).sort("_ent").tail(1)
        ata = antes if antes.height else atas.filter(pl.col("_ent") > ex).sort("_ent").head(1)
        esc += [(p, "aviso aos acionistas") for p in av["protocolo"]] + [(p, "fato relevante") for p in fr["protocolo"]]
        esc += [(p, "ata") for p in ata["protocolo"]]
        if av.height == 0 and fr.height == 0:
            cm = g.filter((pl.col("Categoria") == "Comunicado ao Mercado") & (pl.col("_ent") <= ex + timedelta(days=5))).sort("_ent").tail(1)
            pr = g.filter((pl.col("Categoria") == "Assembleia") & (pl.col("Especie") == "Proposta da Administração")
                          & (pl.col("_ent") <= ex)).sort("_ent").tail(1)
            esc += [(p, "comunicado ao mercado") for p in cm["protocolo"]] + [(p, "proposta da administração") for p in pr["protocolo"]]
        out += [(f"{tk}_{dx}", p, m) for p, m in esc]
    return out


def main():
    c = pl.read_csv(PASTA / "ipe_candidatos.csv", infer_schema_length=0)
    TEXTOS.mkdir(exist_ok=True)
    novos = 0
    alvos = selecao(c) + EXTRA
    print(len(alvos), "pares (alvo, protocolo)")
    for item in alvos:
        alvo, prot, motivo = item[:3]
        x = c.filter(pl.col("protocolo") == prot).unique("protocolo")
        if x.height == 0 and len(item) > 3:
            from listar_ipe import indice
            d = indice(item[3], {}, {})
            x = d.with_columns(pl.col("Link_Download").str.extract(r"numProtocolo=(\d+)").alias("protocolo"), pl.lit(item[3]).alias("ano_indice")).filter(
                pl.col("protocolo") == prot).unique("protocolo").with_columns(pl.col(pl.Int64).cast(pl.String))
        if x.height == 0:
            print("SEM LINHA NO ÍNDICE:", alvo, prot)
            continue
        r = x.to_dicts()[0]
        nome = f"{alvo}_{r['Data_Entrega']}_{prot}_{curto(r['Categoria'], 14)}_{curto(r['Assunto'], 30)}"
        desc = (f"RAD/CVM {r['Nome_Companhia']} (CVM {r['Codigo_CVM']}): {r['Categoria']} | {r['Tipo']} | {r['Especie']} | assunto: {r['Assunto']} | "
                f"data de referência {r['Data_Referencia']} | entrega {r['Data_Entrega']} | {r['Tipo_Apresentacao']} (protocolo IPE {prot})")
        p, novo = baixar(r["Link_Download"], nome, desc, r["Data_Entrega"],
                         {"alvo": alvo, "protocolo_ipe": prot, "motivo_selecao": motivo,
                          "base_data_disponibilidade": f"Data_Entrega do documento no índice IPE {r['ano_indice']} da CVM"})
        if p is None:
            continue
        novos += novo
        t = TEXTOS / (p.stem + ".txt")
        if not t.exists():
            t.write_text(texto(p), encoding="utf-8")
        if novo:
            time.sleep(1)
    print("novos downloads:", novos, "| registrados:", len(carregar()))


if __name__ == "__main__":
    main()
