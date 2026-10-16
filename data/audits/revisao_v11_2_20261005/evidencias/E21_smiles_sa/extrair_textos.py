"""E21 (cópia do extrair_textos.py da E19): confere o sha256 de cada fonte de fontes.json e extrai o texto de cada documento para textos/<nome>.txt.

Executar da raiz do projeto:
  python data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/extrair_textos.py
PDF: pdftotext -layout -enc UTF-8 (poppler). Word 97 (OLE, .doc): antiword -m UTF-8.txt. Os zips do IPE não têm texto.
"""
import hashlib
import json
import subprocess
from pathlib import Path

O = Path(__file__).resolve().parent
T = O / "textos"


def main():
    T.mkdir(exist_ok=True)
    reg = json.loads((O / "fontes.json").read_text("utf8"))
    files = {r["arquivo"] for r in reg}
    orphans = sorted(str(p.relative_to(O)).replace("\\", "/") for p in (O / "fontes").iterdir() if p.is_file())
    orphans = [p for p in orphans if p not in files]
    if orphans:
        raise SystemExit(f"arquivos em fontes/ fora do manifesto: {orphans}")
    n = 0
    for r in reg:
        src = O / r["arquivo"]
        if hashlib.sha256(src.read_bytes()).hexdigest() != r["sha256"]:
            raise SystemExit(f"sha256 diverge: {r['arquivo']}")
        out = T / (src.stem + ".txt")
        if src.suffix == ".pdf":
            subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(src), str(out)], check=True)
        elif src.suffix == ".doc":
            text = subprocess.run(["antiword", "-m", "UTF-8.txt", str(src)], check=True, capture_output=True).stdout
            out.write_bytes(text)
        else:
            continue
        n += 1
    print(len(reg), "fontes conferidas;", n, "textos extraídos")


if __name__ == "__main__":
    main()
