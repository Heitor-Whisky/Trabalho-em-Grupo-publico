"""Extrai texto das fontes primárias baixadas (fontes/) para textos/.

- PDFs do IPE (fato relevante, comunicado, aviso, ata): pdftotext -layout -enc UTF-8.
- Pacotes ENET do ITR e da DFP: o XML do documento traz os anexos (release e notas explicativas) como PDF em
  base64 (campo ImagemObjetoArquivoPdf); cada anexo é decodificado em memória e convertido em texto.
  O formato antigo (.itr, 2021) é um zip interno com o mesmo XML.

Rodar da raiz do projeto:
    python data/audits/didatico_v12_20261017/comparabilidade/curadoria_saltos/extrair_textos.py (cópia do extrair_textos.py do E13b)
"""
from __future__ import annotations

import base64
import io
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

PASTA = Path(__file__).resolve().parent
FONTES = PASTA / "fontes"
TEXTOS = PASTA / "textos"
PDFTOTEXT = shutil.which("pdftotext") or r"C:\Program Files\Git\mingw64\bin\pdftotext.exe"


def pdf_para_texto(dados: bytes, destino: Path) -> int:
    # o pdftotext do Git (mingw) não abre caminhos com acentos; trabalha numa pasta temporária ASCII
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "a.pdf"
        saida = Path(tmp) / "a.txt"
        p.write_bytes(dados)
        subprocess.run([PDFTOTEXT, "-enc", "UTF-8", "-layout", str(p), str(saida)],
                       check=False, capture_output=True)
        if saida.exists():
            destino.write_bytes(saida.read_bytes())
    return destino.stat().st_size if destino.exists() else 0


def xml_do_pacote(z: zipfile.ZipFile) -> bytes | None:
    for n in z.namelist():
        if n.lower().endswith(".xml") and ("ITR" in n.upper() or "DFP" in n.upper()) and not n.startswith("Formulario"):
            return z.read(n)
    for n in z.namelist():
        if n.lower().endswith((".itr", ".dfp")):
            interno = zipfile.ZipFile(io.BytesIO(z.read(n)))
            for m in interno.namelist():
                if m.lower().endswith(".xml"):
                    dados = interno.read(m)
                    if b"ImagemObjetoArquivoPdf" in dados:
                        return dados
    return None


def main() -> None:
    TEXTOS.mkdir(exist_ok=True)
    for f in sorted(FONTES.glob("*.bin")):
        cabeca = f.read_bytes()[:8]
        if cabeca.startswith(b"%PDF"):
            n = pdf_para_texto(f.read_bytes(), TEXTOS / f"{f.stem}.txt")
            print(f"{f.name}: {n} bytes de texto")
        elif cabeca.startswith(b"PK"):
            z = zipfile.ZipFile(f)
            x = xml_do_pacote(z)
            if x is None:
                print(f"{f.name}: XML do ITR não encontrado")
                continue
            t = x.decode("utf-8", "replace")
            padrao = re.compile(r"<NomeArquivoPdf>([^<]*)</NomeArquivoPdf>\s*<ImagemObjetoArquivoPdf>([^<]+)</ImagemObjetoArquivoPdf>")
            for i, m in enumerate(padrao.finditer(t), 1):
                nome = re.sub(r"[^\w.-]+", "_", m.group(1))[:60]
                dados = base64.b64decode(m.group(2))
                n = pdf_para_texto(dados, TEXTOS / f"{f.stem}__anexo{i}_{nome}.txt")
                print(f"{f.name}: anexo {i} {m.group(1)} -> {n} bytes de texto")
        elif cabeca.startswith(b"\xd0\xcf\x11\xe0"):
            # Word 97-2003 (.doc, OLE): texto em cp1252 ou UTF-16LE dentro do fluxo WordDocument;
            # extração simples de trechos legíveis (>= 20 caracteres)
            bruto = f.read_bytes()
            trechos = []
            for codec, padrao in (("cp1252", rb"[\x20-\x7e\xa0-\xff\r\n\t]{20,}"),
                                  ("utf-16-le", rb"(?:[\x20-\x7e\xa0-\xff\r\n\t]\x00){20,}")):
                for m in re.finditer(padrao, bruto):
                    trechos.append(m.group(0).decode(codec, "replace"))
            destino = TEXTOS / f"{f.stem}.txt"
            destino.write_text("\n".join(trechos), encoding="utf-8")
            print(f"{f.name}: documento Word (OLE); {destino.stat().st_size} bytes de texto")
        else:
            print(f"{f.name}: não é PDF nem pacote ENET (página de erro do RAD); sem texto")


if __name__ == "__main__":
    main()
