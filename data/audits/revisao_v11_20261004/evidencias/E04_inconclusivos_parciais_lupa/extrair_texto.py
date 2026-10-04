"""Extrai o texto dos documentos baixados (PDF ou HTML) para textos/<nome>.txt, para leitura e citação.

Uso (da raiz do projeto): python .../extrair_texto.py
"""
import re
import shutil
import subprocess
from pathlib import Path

PASTA = Path(__file__).resolve().parent


def texto_pdf(p: Path) -> str:
    """pdftotext (Poppler) com layout; o executável precisa estar no PATH."""
    exe = shutil.which("pdftotext")
    if exe is None:
        raise SystemExit("pdftotext (Poppler) não encontrado no PATH")
    r = subprocess.run([exe, "-layout", "-enc", "UTF-8", str(p), "-"], capture_output=True, check=True)
    return r.stdout.decode("utf-8", "replace")


def texto_html(b: bytes) -> str:
    t = b.decode("utf-8", "replace")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S | re.I)
    t = re.sub(r"<br\s*/?>|</p>|</tr>|</div>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"[ \t]+", " ", t)


def main():
    out = PASTA / "textos"
    out.mkdir(exist_ok=True)
    for p in sorted((PASTA / "fontes").glob("*.bin")):
        b = p.read_bytes()
        t = texto_pdf(p) if b[:4] == b"%PDF" else texto_html(b)
        (out / (p.stem + ".txt")).write_text(t, encoding="utf-8")
        print(p.name[:80], len(t))


if __name__ == "__main__":
    main()
