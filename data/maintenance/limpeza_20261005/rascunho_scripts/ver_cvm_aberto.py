import zipfile, io, os
import polars as pl

ROOT = r"C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
SRC = {
    ("itr", 2021): "data/research/round3/raw/itr_cia_aberta_2021.zip",
    ("itr", 2022): "data/research/round3/raw/itr_cia_aberta_2022.zip",
    ("itr", 2023): "data/raw/cvm/itr/itr_cia_aberta_2023.zip",
    ("itr", 2024): "data/research/round3/raw/itr_cia_aberta_2024.zip",
    ("itr", 2025): "data/research/round3/raw/itr_cia_aberta_2025.zip",
    ("itr", 2026): "data/raw/cvm/itr/itr_cia_aberta_2026.zip",
    ("dfp", 2021): "data/research/round3/raw/dfp_cia_aberta_2021.zip",
    ("dfp", 2022): "data/research/round3/raw/dfp_cia_aberta_2022.zip",
    ("dfp", 2023): "data/raw/cvm/dfp/dfp_cia_aberta_2023.zip",
    ("dfp", 2024): "data/research/round3/raw/dfp_cia_aberta_2024.zip",
    ("dfp", 2025): "data/research/round3/raw/dfp_cia_aberta_2025.zip",
}
CODES = {"023310": [2021, 2022, 2023], "018414": [2024, 2025, 2026]}
ACCS = ["3.07", "3.08", "3.09", "3.10", "3.11", "3.11.01"]
rows = []
meta = []
for (kind, year), rel in SRC.items():
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        print("missing", p)
        continue
    zf = zipfile.ZipFile(p)
    names = zf.namelist()
    for scope in ["con", "ind"]:
        nm = f"{kind}_cia_aberta_DRE_{scope}_{year}.csv"
        if nm not in names:
            continue
        df = pl.read_csv(io.BytesIO(zf.read(nm)), separator=";", encoding="latin1", infer_schema_length=0)
        df = df.filter(pl.col("CD_CVM").str.zfill(6).is_in([c for c, ys in CODES.items() if year in ys]))
        df = df.filter(pl.col("CD_CONTA").is_in(ACCS))
        df = df.with_columns(pl.lit(kind).alias("kind"), pl.lit(scope).alias("scope"))
        rows.append(df.select(["kind", "scope", "CD_CVM", "VERSAO", "DT_REFER", "DT_INI_EXERC", "DT_FIM_EXERC", "ORDEM_EXERC", "ESCALA_MOEDA", "CD_CONTA", "VL_CONTA"]))
    nm = f"{kind}_cia_aberta_{year}.csv"
    if nm in names:
        df = pl.read_csv(io.BytesIO(zf.read(nm)), separator=";", encoding="latin1", infer_schema_length=0)
        df = df.filter(pl.col("CD_CVM").str.zfill(6).is_in([c for c, ys in CODES.items() if year in ys]))
        meta.append(df.with_columns(pl.lit(kind).alias("kind")))
allr = pl.concat(rows)
pl.Config.set_tbl_rows(500); pl.Config.set_tbl_width_chars(250); pl.Config.set_tbl_formatting("ASCII_MARKDOWN")
w = allr.pivot(on="CD_CONTA", index=["kind", "scope", "CD_CVM", "DT_REFER", "VERSAO", "DT_FIM_EXERC", "DT_INI_EXERC", "ORDEM_EXERC", "ESCALA_MOEDA"], values="VL_CONTA").sort(["CD_CVM", "scope", "DT_REFER", "ORDEM_EXERC", "DT_INI_EXERC"])
print(w)
m = pl.concat(meta, how="diagonal")
print(m.select([c for c in m.columns if c in ("kind", "CD_CVM", "DT_REFER", "VERSAO", "ID_DOC", "DT_RECEB")]).sort(["CD_CVM", "DT_REFER", "VERSAO"]))
