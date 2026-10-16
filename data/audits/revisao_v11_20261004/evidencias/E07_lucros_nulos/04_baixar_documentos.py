"""E07 (lucros TTM nulos): baixa da CVM (ENET) os pacotes originais dos documentos e extrai PDFs e formulário estruturado.

Executar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos/04_baixar_documentos.py [document_id ...]

Cópia da lógica de E05_cvc_padtec/baixar_documentos.py (frmDownloadDocumento -> ZIP -> membros; PDFs anexados em base64
extraídos e convertidos em texto com pdftotext), gravando só nesta pasta. Downloads já presentes não são refeitos.
Cada arquivo baixado ou extraído é registrado em fontes.json (url, arquivo, sha256, consultado_em UTC,
data_disponibilidade = data de recebimento do documento na CVM conforme documents_v10g, descrição).
"""
import base64
import datetime as dt
import hashlib
import io
import json
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import polars as pl
import requests

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
SRC = OUT / "fontes"
ONLY = None  # lista opcional de document_id (argumento de linha de comando)
DOCS = {  # document_id -> (company_id, empresa, tipo, referência, versão)
    # A. valores nulos ou em conflito no próprio documento
    "106749": ("BR_CVM_020125", "Odontoprev", "ITR", "2021-06-30", 1),
    "115217": ("BR_CVM_012190", "Bombril", "ITR", "2022-03-31", 1),
    "110127": ("BR_CVM_020702", "Viver", "ITR", "2021-09-30", 3),
    # B. DFPs com DT_INI_EXERC da janela anual digitada depois do início do exercício
    "72149": ("BR_CVM_016101", "Gafisa", "DFP", "2017-12-31", 2),
    "72680": ("BR_CVM_023485", "Cosan Logística", "DFP", "2017-12-31", 3),
    "72315": ("BR_CVM_020451", "RNI", "DFP", "2017-12-31", 2),
    "94285": ("BR_CVM_011975", "Azevedo e Travassos", "DFP", "2019-12-31", 1),
    "85459": ("BR_CVM_012319", "Blue Tech", "DFP", "2018-12-31", 2),
    "91745": ("BR_CVM_024805", "Vivara", "DFP", "2019-12-31", 1),
    # C. ITRs de 2011 com rotas do TTM em desacordo (trimestre de 3 meses x diferença de acumulados)
    "12614": ("BR_CVM_020990", "Americanas", "ITR", "2011-09-30", 1),
    "12764": ("BR_CVM_019925", "BR Properties", "ITR", "2011-09-30", 1),
    "12469": ("BR_CVM_014133", "Tec Toy", "ITR", "2011-09-30", 1),
    "11061": ("BR_CVM_015458", "Embpar", "ITR", "2011-06-30", 1),
    "10951": ("BR_CVM_018724", "Bradespar", "ITR", "2011-06-30", 1),
    "10743": ("BR_CVM_004820", "Braskem", "ITR", "2011-06-30", 1),
    "10871": ("BR_CVM_016632", "Dexxos", "ITR", "2011-06-30", 1),
    "12759": ("BR_CVM_012572", "Recrusul", "ITR", "2011-09-30", 1),
    "12833": ("BR_CVM_011207", "Tecnosolo", "ITR", "2011-09-30", 1),
    "11054": ("BR_CVM_011207", "Tecnosolo", "ITR", "2011-06-30", 1),
    # D. exercício social não civil (fim de fevereiro; 2024 bissexto)
    "136924": ("BR_CVM_024228", "Camil", "DFP", "2024-02-28", 1),
    # E. ITRs de 3T21 cujo 3.11 de 9M21 restrito bloqueia a ponte contábil do TTM de 30/09/2022
    "109865": ("BR_CVM_002453", "Cemig", "ITR", "2021-09-30", 1),
    "109390": ("BR_CVM_025585", "CSN Mineração", "ITR", "2021-09-30", 1),
}
URL = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
LIMIT = 50 * 1024 * 1024
UA = {"User-Agent": "Mozilla/5.0 (pesquisa academica; leitura de documento publico CVM)"}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def main():
    SRC.mkdir(parents=True, exist_ok=True)
    registry_path = OUT / "fontes.json"
    registry = json.loads(registry_path.read_text(encoding="utf8")) if registry_path.exists() else []
    known = {r["arquivo"] for r in registry}
    docs = pl.read_parquet(ROOT / "data/audits/v10g_20261003/documents_v10g.parquet",
                           columns=["document_id", "company_id", "document_type", "reference_date", "filing_version", "receipt_dates", "filing_date"])
    pdftotext = shutil.which("pdftotext")
    import sys
    only = set(sys.argv[1:]) or None
    for seq, (cid, name, kind, ref, version) in DOCS.items():
        if only and seq not in only:
            continue
        meta = docs.filter((pl.col("document_id") == seq) & (pl.col("company_id") == cid))
        assert meta.height == 1, seq
        meta = meta.row(0, named=True)
        assert (meta["document_type"], meta["reference_date"], meta["filing_version"]) == (kind, ref, version), meta
        available = meta["filing_date"]
        url = URL.format(seq)
        dest = SRC / f"{seq}.zip"
        if not dest.exists():
            for attempt in range(2):
                try:
                    r = requests.get(url, timeout=(20, 120), headers=UA)
                    r.raise_for_status()
                    if not zipfile.is_zipfile(io.BytesIO(r.content)):
                        raise ValueError("resposta não é ZIP")
                    if len(r.content) > LIMIT:
                        raise ValueError("acima de 50 MB")
                    tmp = dest.with_suffix(".partial")
                    tmp.write_bytes(r.content)
                    tmp.replace(dest)
                    (SRC / f"{seq}.headers.json").write_text(json.dumps({"url": url, "status": r.status_code, "headers": dict(r.headers), "consultado_em": now()}, ensure_ascii=False, indent=2), encoding="utf8")
                    break
                except Exception as exc:  # noqa: BLE001
                    print(seq, "falha", attempt + 1, exc, flush=True)
                    if attempt == 0:
                        time.sleep(3)
            else:
                continue
            print(seq, "baixado", dest.stat().st_size, flush=True)
        consulted = json.loads((SRC / f"{seq}.headers.json").read_text(encoding="utf8"))["consultado_em"]
        desc = f"{name} {kind} {ref} v{version} (documento CVM {seq})"
        entries = [(dest, url, f"Pacote original ENET: {desc}")]
        outdir = SRC / seq
        outdir.mkdir(exist_ok=True)
        with zipfile.ZipFile(dest) as z:
            for member in z.namelist():
                body = z.read(member)
                target = outdir / Path(member).name
                if member.lower().endswith((".dfp", ".itr")) and body.startswith(b"PK"):
                    with zipfile.ZipFile(io.BytesIO(body)) as inner:
                        for m2 in inner.namelist():
                            t2 = outdir / ("inner_" + Path(m2).name)
                            t2.write_bytes(inner.read(m2))
                            entries.append((t2, url, f"Membro {m2} do arquivo {member} do pacote: {desc}"))
                            if Path(m2).name == "AnexoDocumento.xml":
                                tree = ET.fromstring(t2.read_bytes())
                                for i, node in enumerate(tree.iter("ImagemObjetoArquivoPdf")):
                                    if not (node.text or "").strip():
                                        continue
                                    pdf = SRC / f"{seq}_anexo{i}.pdf"
                                    pdf.write_bytes(base64.b64decode(node.text))
                                    entries.append((pdf, url, f"PDF anexo {i} (ImagemObjetoArquivoPdf) do AnexoDocumento.xml: {desc}"))
                                    if pdftotext:
                                        txt = pdf.with_suffix(".txt")
                                        subprocess.run([pdftotext, "-enc", "UTF-8", "-layout", str(pdf), str(txt)], check=True)
                else:
                    target.write_bytes(body)
                    entries.append((target, url, f"Membro {member} do pacote: {desc}"))
                    # Pacote atual (2026): o XML principal <cvm><tipo><data>v<versão>.xml traz as demonstrações estruturadas
                    # e, em XmlDemonstracoesFinanceirasDadosDFPAnexoDocumento, os PDFs anexados pela companhia (base64).
                    if member.lower().endswith(".xml") and b"ImagemObjetoArquivoPdf" in body:
                        tree = ET.fromstring(body)
                        names = [n.text for n in tree.iter("NomeArquivoPdf")]
                        for i, node in enumerate(tree.iter("ImagemObjetoArquivoPdf")):
                            if not (node.text or "").strip():
                                continue
                            pdf = SRC / f"{seq}_anexo{i}.pdf"
                            pdf.write_bytes(base64.b64decode(node.text))
                            label = names[i] if i < len(names) else ""
                            entries.append((pdf, url, f"PDF anexo {i} ('{label}', ImagemObjetoArquivoPdf de {member}): {desc}"))
                            if pdftotext:
                                subprocess.run([pdftotext, "-enc", "UTF-8", "-layout", str(pdf), str(pdf.with_suffix(".txt"))], check=True)
                    if member.lower().endswith(".pdf") and pdftotext:
                        subprocess.run([pdftotext, "-enc", "UTF-8", "-layout", str(target), str(target.with_suffix(".txt"))], check=True)
        for path, u, d in entries:
            rel = path.relative_to(ROOT).as_posix()
            if rel in known:
                continue
            registry.append({"url": u, "arquivo": rel, "sha256": sha(path), "bytes": path.stat().st_size, "consultado_em": consulted,
                             "data_disponibilidade": available, "base_data_disponibilidade": "data de recebimento na CVM (documents_v10g.filing_date) desta versão",
                             "company_id": cid, "document_id": seq, "descricao": d})
            known.add(rel)
    registry_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2), encoding="utf8")
    total = sum(r["bytes"] for r in registry if r["arquivo"].endswith(".zip"))
    print("registrados", len(registry), "downloads (zip) MB", round(total / 2**20, 2))


if __name__ == "__main__":
    main()
