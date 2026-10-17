"""Extrai dos ZIPs ITR/DFP locais (dados abertos da CVM) as demonstrações das companhias dos 56 saltos.

Executar da raiz: python data/audits/didatico_v12_20261017/comparabilidade/curadoria_saltos/extrair_contas_locais.py
Somente leitura dos ZIPs de data/research/round3/raw e data/raw/cvm (2011 a 2026). Saídas nesta pasta:
contas_locais.parquet (BPA, BPP, DRE, DFC, DMPL; consolidado e individual), documentos_locais.parquet (índice com o link RAD)
e zips_locais.json (caminho e sha256 de cada ZIP lido).
"""
import hashlib
import json
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
PASTAS = [ROOT / "data/research/round3/raw", ROOT / "data/raw/cvm/itr", ROOT / "data/raw/cvm/dfp"]
DEMS = ("BPA", "BPP", "DRE", "DFC_MI", "DFC_MD", "DMPL")
# PRIO Forte (BR_CVM_027740): os documentos até 2023 estão no código da Dommo Energia (CVM 23493, mesmo CNPJ 08.926.302/0001-05).
ALIAS = {23493: 27740}
COLS = ["CD_CVM", "DT_REFER", "VERSAO", "GRUPO_DFP", "ESCALA_MOEDA", "ORDEM_EXERC", "DT_INI_EXERC", "DT_FIM_EXERC", "COLUNA_DF",
        "CD_CONTA", "DS_CONTA", "VL_CONTA"]


def sha256(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    s = pd.read_csv(O / "saltos_v12.csv")
    cods = {int(c[-6:]) for c in s.company_id} | set(ALIAS)
    zips = {}
    for pasta in PASTAS:
        for z in sorted(pasta.glob("*_cia_aberta_20*.zip")):
            zips.setdefault(z.name, z)
    partes, docs, reg = [], [], []
    for nome, z in sorted(zips.items()):
        tipo = nome[:3].upper()
        reg.append(dict(arquivo=nome, caminho=str(z.relative_to(ROOT)).replace("\\", "/"), sha256=sha256(z), bytes=z.stat().st_size))
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                base = n.rsplit("_", 1)[0]
                if n == nome.replace(".zip", ".csv"):
                    d = pd.read_csv(zf.open(n), sep=";", encoding="latin1", dtype=str)
                    d = d[pd.to_numeric(d.CD_CVM, errors="coerce").isin(cods)]
                    docs.append(d.assign(tipo=tipo, zip=nome))
                    continue
                dem = next((x for x in DEMS if base.endswith(f"_{x}_con") or base.endswith(f"_{x}_ind")), None)
                if not dem:
                    continue
                esc = "con" if base.endswith("_con") else "ind"
                for ch in pd.read_csv(zf.open(n), sep=";", encoding="latin1", dtype=str, chunksize=400_000,
                                      usecols=lambda c: c in COLS):
                    ch = ch[pd.to_numeric(ch.CD_CVM, errors="coerce").isin(cods)]
                    if len(ch):
                        partes.append(ch.assign(tipo=tipo, dem=dem, escopo=esc, zip=nome))
        print(nome, sum(len(p) for p in partes))
    c = pd.concat(partes, ignore_index=True)
    c["VL_CONTA"] = pd.to_numeric(c.VL_CONTA, errors="coerce")
    c["cod_painel"] = pd.to_numeric(c.CD_CVM).replace(ALIAS)
    c.to_parquet(O / "contas_locais.parquet", index=False)
    d = pd.concat(docs, ignore_index=True)
    d["cod_painel"] = pd.to_numeric(d.CD_CVM).replace(ALIAS)
    d.to_parquet(O / "documentos_locais.parquet", index=False)
    (O / "zips_locais.json").write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
