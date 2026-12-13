"""v15, B8/C3: avisos aos acionistas (IPE da CVM) dos proventos que a B3 não registra, baixados do RAD para transcrição.

Para cada companhia e intervalo pedidos, lista no índice IPE (ipe/, marketdata.services.cvm_event_catalog) os documentos das categorias
Aviso aos Acionistas, Comunicado ao Mercado e Fato Relevante cujo assunto fala de proventos, baixa cada um (documentos/<sequência>.<ext>,
com o sha256) e extrai o texto (texto/<sequência>.txt) para a leitura dos valores por ação. Nada é interpretado aqui.

Uso: python baixar_avisos.py <codigo_cvm> <inicio> <fim> [<codigo_cvm> <inicio> <fim> ...]
     python baixar_avisos.py --seq <sequência> [<sequência> ...]   (documentos escolhidos no índice, de qualquer categoria)
O texto dos PDFs sai em seguida por extrair_texto.py (PyMuPDF do ambiente base).
"""
import hashlib
import io
import json
import re
import sys
import time
import zipfile
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from marketdata.services.cvm_event_catalog import read_archive  # noqa: E402

HERE = Path(__file__).resolve().parent
WORDS = ("divid", "juros", "jcp", "provento", "remunera", "bonifica", "grupamento", "desdobramento")
CATEGORIES = ("Aviso", "Comunicado", "Fato")


def catalogue(code, start, end):
    out = []
    for year in range(int(start[:4]), int(end[:4]) + 2):
        pointer = HERE / "ipe" / f"ipe_{year}.json"
        if not pointer.exists():
            continue
        meta = json.loads(pointer.read_text(encoding="utf8"))
        for r in read_archive(HERE / "ipe" / (meta["sha256"] + ".zip")):
            text = (r.get("Tipo", "") + " " + r["Assunto"]).lower()
            if (r["Codigo_CVM"].lstrip("0") == code.lstrip("0") and r["Categoria"].startswith(CATEGORIES) and start <= r["Data_Entrega"][:10] <= end
                    and any(w in text for w in WORDS)):
                out.append(r)
    return out


def text_of(content):
    if content[:4] == b"%PDF":
        return ""  # the P314 environment has no PDF reader: extrair_texto.py writes the text of the PDFs
    if content[:2] == b"PK":
        z = zipfile.ZipFile(io.BytesIO(content))
        return "\n".join(text_of(z.read(n)) for n in z.namelist() if n.lower().endswith((".pdf", ".zip")))
    return content.decode("latin1", errors="replace")


def identifier(link):
    """The document's sequence; links of the older IPE (before 2016) carry numSequencia=0 and are identified by p<protocol>."""
    seq = re.search(r"numSequencia=(\d+)", link).group(1)
    return seq if seq != "0" else "p" + re.search(r"numProtocolo=(\d+)", link).group(1)


def by_sequence(sequences):
    """IPE rows of the given identifiers (see ``identifier``; any category or subject: an assembly's minutes, a notice without subject)."""
    wanted, out = set(sequences), []
    for pointer in sorted((HERE / "ipe").glob("ipe_[0-9][0-9][0-9][0-9].json")):  # not the failure records
        meta = json.loads(pointer.read_text(encoding="utf8"))
        out += [r for r in read_archive(HERE / "ipe" / (meta["sha256"] + ".zip")) if identifier(r["Link_Download"]) in wanted]
    return out


def main():
    args = sys.argv[1:]
    (HERE / "documentos").mkdir(exist_ok=True)
    (HERE / "texto").mkdir(exist_ok=True)
    index_path = HERE / "avisos.json"
    index = json.loads(index_path.read_text(encoding="utf8")) if index_path.exists() else {}
    if args and args[0] == "--seq":
        batches = [by_sequence(args[1:])]
    else:
        batches = [catalogue(code, start, end) for code, start, end in zip(args[0::3], args[1::3], args[2::3])]
    with httpx.Client(timeout=120, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (compatible; marketdata-pesquisa-academica)"}) as client:
        for batch in batches:
            for r in batch:
                code = r["Codigo_CVM"]
                seq = identifier(r["Link_Download"])
                if seq in index:
                    continue
                time.sleep(1.0)
                content = client.get(r["Link_Download"]).content
                ext = "pdf" if content[:4] == b"%PDF" else "zip" if content[:2] == b"PK" else "bin"
                (HERE / "documentos" / f"{seq}.{ext}").write_bytes(content)
                try:
                    text = text_of(content)
                except Exception as exc:  # recorded; the document is still kept
                    text = f"[texto não extraído: {exc}]"
                (HERE / "texto" / f"{seq}.txt").write_text(text, encoding="utf8")
                index[seq] = {"codigo_cvm": code, "entrega": r["Data_Entrega"], "categoria": r["Categoria"], "assunto": r["Assunto"],
                              "versao": r["Versao"], "link": r["Link_Download"], "arquivo": f"documentos/{seq}.{ext}",
                              "sha256": hashlib.sha256(content).hexdigest(), "caracteres": len(text)}
                print(seq, r["Data_Entrega"], r["Assunto"][:80], len(text), flush=True)
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf8")


if __name__ == "__main__":
    main()
