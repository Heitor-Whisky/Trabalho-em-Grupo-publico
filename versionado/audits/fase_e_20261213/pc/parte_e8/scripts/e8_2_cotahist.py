"""E8, passo 2: os pregões diários dos códigos de cada caso nas COTAHIST da B3 (lote padrão 010 e fracionário 020), com ESPECI e FATCOT.
Uso: python -I -X utf8 e8_2_cotahist.py <pasta_zips> <saida>. Saída: pregoes_e8.csv e o sha256 de cada zip em zips_e8.json."""
import hashlib, io, json, sys, zipfile
from pathlib import Path
Z, S = Path(sys.argv[1]), Path(sys.argv[2])
RAIZ = {"ODER": (2018, 2021), "SJOS": (2009, 2017), "SCLO": (2009, 2017), "MTIG": (2014, 2016), "LLIS": (2022, 2023), "VSTE": (2022, 2023),
        "GOLL": (2025, 2026), "AMBP": (2025, 2026)}
anos = sorted({a for de, ate in RAIZ.values() for a in range(de, ate + 1)})
linhas, shas = [], {}
for a in anos:
    zp = Z / f"COTAHIST_A{a}.ZIP"
    shas[zp.name] = hashlib.sha256(zp.read_bytes()).hexdigest()
    z = zipfile.ZipFile(zp)
    with z.open(z.namelist()[0]) as f:
        for l in io.TextIOWrapper(f, encoding="latin1"):
            if l[:2] != "01" or l[24:27] not in ("010", "020"):
                continue
            cod = l[12:24].strip()
            r = cod[:4]
            if r in RAIZ and RAIZ[r][0] <= a <= RAIZ[r][1]:
                linhas.append([l[2:6] + "-" + l[6:8] + "-" + l[8:10], cod, l[24:27], l[27:39].strip(), l[39:49].strip(), int(l[108:121]) / 100,
                               int(l[147:152]), int(l[152:170]), int(l[170:188]) / 100, l[210:217].strip(), l[230:242].strip()])
S.mkdir(parents=True, exist_ok=True)
with open(S / "pregoes_e8.csv", "w", encoding="utf8") as f:
    f.write("data,codneg,mercado,nome,especi,preult,totneg,quatot,voltot,fatcot,codisi\n")
    for x in sorted(linhas, key=lambda x: (x[1], x[0])):
        f.write(",".join(str(v).replace(",", " ") for v in x) + "\n")
(S / "zips_e8.json").write_text(json.dumps(shas, indent=1), "utf8")
print(len(linhas), "pregões")
