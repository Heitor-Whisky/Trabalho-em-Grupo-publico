"""Quotes, for each IPE PDF of fontes/fontes.json, the sentence with the share count; writes fontes/ipe_frases.json, read by ler.py.
Run with -I -X utf8 (needs pdftotext). The PDF is only converted to text. Each anchor must be found in the text, or the script stops; the quote
is cut from the extracted text, never typed. A document with no anchor must have no number of a million or more followed by 'ações'."""
import json
import re
import subprocess
from pathlib import Path

D = Path(__file__).resolve().parents[1] / "fontes"
QUANTITY = re.compile(r"\b\d{1,3}(?:\.\d{3}){2,}\b(?!,\d)(?:\s*\([^)]{0,200}\))?\s+(?:novas\s+|de\s+)?ações", re.I)
ANCHORS = {
    "1421385": [r"9\.981\.683 ações"], "1421389": [r"cancelamento de 23\.082\.763", r"dividido em 834\.845\.356"], "1421390": [r"As 5 ações objeto"],
    "1425399": [r"emissão de 602\.799\.006"], "1425514": [r"emissão de 602\.799\.006", r"dividido em 1\.437\.644\.362"],
    "1426142": [r"773\.712\.698", r"há 6 \(seis\) ações atualmente em tesouraria"], "1426144": [r"773\.712\.698"], "1431930": [r"Ações ON 662\.350\.688"],
    "1450654": [r"2\.028\.544\.286", r"279\.941\.393"], "1454311": [r"emissão de 606\.796\.117"],
    "1454315": [r"para R\$ 100\.135\.201\.429,75", r"606\.796\.117"], "1454317": [r"606\.796\.117"], "1454335": [r"606\.796\.117 ações PNC"],
    "1459593": [r"emissão de 606\.796\.117", r"Data ex-direito na B3"], "1459605": [r"606\.796\.117 novas ações PNCs"],
    "1459826": [r"dividido em 2\.028\.544\.286"], "1460667": [r"1\.878\.688\.044 ações ordinárias", r"15\.813\.915 preferenciais classe C"],
    "1465682": [r"Ações PNC 27\.030\.419"],
}
out = {}
for f in json.loads((D / "fontes.json").read_text("utf8")):
    if f["tipo_documento"] != "IPE":
        continue
    seq = str(f["sequencia"])
    run = subprocess.run(["pdftotext", "-enc", "UTF-8", "-layout", str(D / f["arquivo"]), "-"], capture_output=True, check=True)
    t = re.sub(r"\s+", " ", run.stdout.decode("utf8", "replace"))
    if len(t) < 300:
        raise SystemExit(f"{seq}: PDF sem texto")
    quotes = []
    for a in ANCHORS.get(seq, []):
        m = re.search(a, t)
        if not m:
            raise SystemExit(f"{seq}: trecho não encontrado: {a}")
        start = t.rfind(" ", 0, max(1, m.start() - 110)) + 1
        end = t.find(" ", min(len(t) - 1, m.end() + 190))
        quotes.append("«…" + t[start:end if end > 0 else len(t)] + "…»")
    if not quotes:
        hit = QUANTITY.search(t)
        if hit:
            raise SystemExit(f"{seq}: sem trecho escolhido, mas o texto tem {hit.group()[:80]}")
        out[seq] = "O texto extraído do PDF não traz número de ações de um milhão ou mais (busca por número seguido de 'ações'); quantidades vazias"
    else:
        out[seq] = "Trechos do texto extraído: " + " ".join(quotes) + ". Quantidades só na frase: um IPE não tem a composição nem o quadro de capital"
(D / "ipe_frases.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf8")
for k, v in out.items():
    print(k, v[:600])
