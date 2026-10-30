"""Extrai dos ZIPs oficiais da CVM (round3 + ITR 2026 do round13, se houver) as linhas da DFC das companhias da triagem. Nao muda dado. Escreve dfc_triagem.parquet."""
import io, sys, zipfile
from pathlib import Path
import polars as pl, pandas as pd
ROOT = Path(__file__).resolve().parents[6]
HERE = Path(__file__).resolve().parents[1]
D = ROOT / "data/research/round3/raw"
x = pd.read_parquet(HERE / "ponte_operandos.parquet")
codes = sorted({int(c.split("_")[-1]) for c in x.company_id} | {int(c.split("_")[-1]) for c in sys.argv[1:]})
out = []
for z in sorted(p for p in D.glob("*.zip") if p.name[:3] in ("dfp", "itr")):
    kind = z.name[:3]
    with zipfile.ZipFile(z) as f:
        for n in f.namelist():
            if "_DFC_" in n and "_con_" in n or ("_DFC_" in n and "_ind_" in n):
                with f.open(n) as h:
                    d = pl.read_csv(io.BytesIO(h.read()), separator=";", encoding="latin1", infer_schema_length=0, truncate_ragged_lines=True, quote_char=None)
                d = d.filter(pl.col("CD_CVM").cast(pl.Int64, strict=False).is_in(codes))
                if d.height:
                    out.append(d.with_columns(pl.lit(z.name).alias("zip"), pl.lit(n).alias("membro"), pl.lit(kind).alias("kind")))
all_ = pl.concat(out, how="diagonal")
all_.write_parquet(HERE / "dfc_triagem.parquet")
print(all_.height, all_.columns)
