"""Procura nos textos citados os valores por ação e as datas declaradas em decisoes.csv."""
import os, re, json, sys
import pandas as pd

ROOT = r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
E = os.path.join(ROOT, r"data\audits\revisao_v11_20261004\evidencias\E03b_pendencias_proventos")
dec = pd.read_csv(os.path.join(E, "decisoes.csv"), dtype={"formation_date": str})
tx = os.listdir(os.path.join(E, "textos"))
ids = sys.argv[1].split(",") if len(sys.argv) > 1 else dec.id.tolist()
for _, d in dec[dec.id.isin(ids)].iterrows():
    prots = [p.strip() for p in str(d.documentos).split(",")]
    files = [t for t in tx if any(f"_{p}_" in t for p in prots)]
    print(f"===== {d.id} {d.ticker} {d.formation_date} docs={prots} arquivos={len(files)}")
    vals = re.findall(r"R\$ ?([\d\.]*\d,\d+)", str(d.proventos_aviso)) + re.findall(r"([\d]+,\d{4,})", str(d.eventos_acoes))
    vals = sorted(set(v for v in vals))
    for f in files:
        t = open(os.path.join(E, "textos", f), encoding="utf-8", errors="replace").read()
        flat = re.sub(r"\s+", " ", t)
        hits = []
        for v in vals:
            core = v.rstrip("0") if "," in v else v
            core = core[:-1] if core.endswith(",") else core
            for m in re.finditer(re.escape(core), flat):
                hits.append(flat[max(0, m.start() - 110): m.end() + 60])
                break
        for kw in ["ex-", "ex ", "“ex", "\"ex", "data base", "data-base", "posição", "detentores", "inscritos", "titulares", "record"]:
            pass
        print(f"  -- {f[:90]} ({len(t)} chars)")
        for h in hits:
            print("     ...", h)
