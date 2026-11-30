"""line(sequence): the dates of the issuer's own treasury rows of one FRE, with the parser of ler.py. An empty set means no date."""
import io
import json
import re
import zipfile
from pathlib import Path

import ler

D = Path(__file__).resolve().parents[1] / "fontes"
FILES = {r["sequencia"]: r for r in json.loads((D / "fontes.json").read_text("utf8"))}


def line(number):
    outer = zipfile.ZipFile(D / FILES[number]["arquivo"])
    inner = [n for n in outer.namelist() if n.lower().endswith(".fre")]
    if inner:
        z = zipfile.ZipFile(io.BytesIO(outer.read(inner[0])))
        rows = [ler.text(e, "DataUltimaAlteracao") for e in ler.xml(z.read("ControleAcionario.xml")) if ler.text(e, "TipoRegistro") == "AcoesTesouraria"] if "ControleAcionario.xml" in z.namelist() else []
    else:
        root = ler.xml(outer.read(next(n for n in outer.namelist() if re.search(r"FRE.*v\d+\.xml$", n))))
        rows = [ler.text(e, "Acionista/UltimaAlteracao") for e in root.iter("PosicaoAcionaria")
                if ler.text(e, "Acionista/TipoPessoaAcionista") == "AcoesTesouraria" and ler.text(e, "NumeroIdentificadorAcionistaPai") in ("", "0")]
    return {d for d in (ler.day(x) for x in rows if x) if d}
