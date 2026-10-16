"""Text of the registered PDFs (pdftotext -layout), extracted only after re-checking each file's sha256."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path


def extract_texts(theme_folder: Path, pdftotext: str | None = None) -> dict:
    folder = Path(theme_folder)
    entries = json.loads((folder / "fontes.json").read_text(encoding="utf-8"))
    tool = pdftotext or shutil.which("pdftotext")
    if not tool:
        raise RuntimeError("pdftotext não encontrado (instale o poppler ou informe o caminho)")
    out = folder / "textos"
    out.mkdir(exist_ok=True)
    done, skipped = [], []
    for e in entries:
        path = folder / e["arquivo"]
        if e.get("tipo_conferido") != "pdf":
            skipped.append(e["arquivo"])
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest() != e["sha256"]:
            raise ValueError(f"{e['arquivo']}: sha256 diferente do registro")
        target = out / (path.stem + ".txt")
        subprocess.run([tool, "-layout", str(path), str(target)], check=True, capture_output=True)
        done.append(str(target.relative_to(folder)))
    return {"extraidos": done, "ignorados_nao_pdf": skipped}
