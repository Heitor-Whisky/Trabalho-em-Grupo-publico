"""E9p, passo 0: onde estão as linhas liberadas (accounting_released, em data/ e versionado/) de cada versão de documento que as regras
MECHANICAL_COMPARATIVE_COPY_ alcançam (os 22 blocos da E9o), e as colunas desses arquivos. Só leitura.
Uso: python e9p_0_linhas_liberadas.py <blocos.json da E9o> <saida.json>"""
import json, sys
from pathlib import Path
import polars as pl
from marketdata.utils.paths import project_root
proj = project_root()
blocos = json.loads(Path(sys.argv[1]).read_text("utf8"))
quero = sorted({(b["document_id"], int(b["filing_version"])) for b in blocos})
docs = [d for d, _ in quero]
achado, colunas = {}, {}
for pat in ("data/research/round*/**/accounting_released/*.parquet", "versionado/research/round*/**/accounting_released/*.parquet"):
    for f in sorted(proj.glob(pat)):
        lf = pl.scan_parquet(f)
        sch = lf.collect_schema()
        colunas.setdefault(tuple(sch.names()), []).append(str(f.relative_to(proj)))
        n = (lf.filter(pl.col("document_id").cast(pl.String).is_in(docs)).group_by(pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64))
             .agg(pl.len().alias("n"), pl.col("canonical_id").sort().hash().alias("h") if "canonical_id" in sch.names() else pl.len().alias("h")).collect())
        for d, v, k, h in n.iter_rows():
            if (d, v) in quero:
                achado.setdefault(f"{d} v{v}", []).append({"arquivo": str(f.relative_to(proj)), "linhas": k})
out = {"versoes": [f"{d} v{v}" for d, v in quero], "achados": achado, "sem_linhas": [f"{d} v{v}" for d, v in quero if f"{d} v{v}" not in achado],
       "esquemas": {" | ".join(k): v[:3] + ([f"... {len(v)} arquivos"] if len(v) > 3 else []) for k, v in colunas.items()}}
Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf8")
for k in out["versoes"]:
    print(k, [(a["arquivo"].split("accounting_released")[0], a["linhas"]) for a in achado.get(k, [])])
print("sem linhas", out["sem_linhas"]); print(len(out["esquemas"]), "esquemas")
