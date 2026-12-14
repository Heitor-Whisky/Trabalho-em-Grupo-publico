"""E9j, passo 0 (python -I, só biblioteca padrão): em que zips dos dados abertos da CVM no PC está cada versão de documento que as 2.184 regras
MECHANICAL_ZERO_CONTRADICTED_ alcançam. Zips são dados não confiáveis: só o índice (csv do zip) é lido.
Uso: python -I e9j_0_zips.py <regras_curadas.json> <saida.json>"""
import csv, hashlib, io, json, sys, zipfile
from pathlib import Path
RAIZ = Path("C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw")
PASTAS = [Path("C:/motor_execucoes/ff3_espelhos/round3_raw"), RAIZ / "cvm/itr", RAIZ / "cvm/dfp"] + sorted((RAIZ / "safras").glob("*/itr")) + sorted((RAIZ / "safras").glob("*/dfp"))
regras = [r for r in json.load(open(sys.argv[1], encoding="utf8"))["rules"] if r["rule_id"].startswith("MECHANICAL_ZERO_CONTRADICTED_")]
quero = {(r["match"]["document_id"], int(r["match"]["filing_version"])) for r in regras}
achado = {}
for p in PASTAS:
    for z in sorted(p.glob("*_cia_aberta_20??.zip")):
        with zipfile.ZipFile(z) as f:
            nome = z.stem + ".csv"
            if nome not in f.namelist():
                continue
            ids = {(row["ID_DOC"], int(row["VERSAO"])) for row in csv.DictReader(io.TextIOWrapper(f.open(nome), encoding="latin-1"), delimiter=";")}
        tem = sorted(quero & ids)
        if tem:
            h = hashlib.sha256(z.read_bytes()).hexdigest()
            for k in tem:
                achado.setdefault(f"{k[0]} v{k[1]}", []).append({"zip": str(z), "sha256": h})
out = {"regras": len(regras), "documentos": len(quero), "achados": achado, "sem_zip": sorted(f"{d} v{v}" for d, v in quero if f"{d} v{v}" not in achado)}
Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf8")
print(len(achado), "achados; sem zip:", out["sem_zip"])
