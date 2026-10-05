import zipfile, io, sys
import polars as pl
from pathlib import Path
ROOT = Path(r"C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo")
_cache = {}


def zpath(kind, year):
    for d in ["data/research/round3/raw", "data/raw/cvm/" + kind]:
        p = ROOT / d / f"{kind}_cia_aberta_{year}.zip"
        if p.exists():
            return p
    raise FileNotFoundError(kind + str(year))


def load(kind, year, cd_cvm, stmts=("DRE",), scopes=("con", "ind"), accounts=None, dt_refer=None):
    p = zpath(kind, year)
    out = []
    with zipfile.ZipFile(p) as z:
        for st in stmts:
            for sc in scopes:
                name = f"{kind}_cia_aberta_{st}_{sc}_{year}.csv"
                if name not in z.namelist():
                    continue
                ck = (str(p), name)
                if ck not in _cache:
                    _cache[ck] = z.read(name).decode("latin1").splitlines()
                raw = _cache[ck]
                key = ";" + str(int(cd_cvm)).zfill(6) + ";"
                lines = [raw[0]] + [l for l in raw[1:] if key in l]
                if len(lines) == 1:
                    continue
                df = pl.read_csv(io.StringIO("\n".join(lines)), separator=";", infer_schema_length=0, quote_char=None)
                df = df.filter(pl.col("CD_CVM").cast(pl.Int64) == int(cd_cvm))
                if accounts:
                    df = df.filter(pl.col("CD_CONTA").is_in(accounts))
                if dt_refer:
                    df = df.filter(pl.col("DT_REFER") == dt_refer)
                out.append(df.with_columns(pl.lit(st).alias("ST"), pl.lit(sc).alias("SC")))
    return pl.concat(out, how="diagonal_relaxed") if out else pl.DataFrame()


def show(df, cols=("DT_REFER", "VERSAO", "SC", "ESCALA_MOEDA", "ORDEM_EXERC", "DT_INI_EXERC", "DT_FIM_EXERC", "CD_CONTA", "VL_CONTA")):
    pl.Config.set_tbl_rows(200)
    pl.Config.set_fmt_str_lengths(45)
    pl.Config.set_tbl_width_chars(260)
    c = [x for x in cols if x in df.columns]
    print(df.select(c).sort([x for x in ["SC", "DT_REFER", "DT_INI_EXERC", "DT_FIM_EXERC", "CD_CONTA"] if x in c]))
