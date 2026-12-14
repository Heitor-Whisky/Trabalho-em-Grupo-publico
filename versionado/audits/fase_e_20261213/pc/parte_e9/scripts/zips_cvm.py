"""Zips de ITR e DFP dos dados abertos da CVM no PC: o mais recente de cada ano, com sha256. Dados não confiáveis, só lidos."""
import hashlib, io, zipfile
from pathlib import Path
import polars as pl

RAIZ = Path("C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw")
PASTAS = [Path("C:/motor_execucoes/ff3_espelhos/round3_raw"), RAIZ / "cvm/itr", RAIZ / "cvm/dfp"] + sorted((RAIZ / "safras").glob("*/itr")) + sorted((RAIZ / "safras").glob("*/dfp"))


def zips() -> dict:
    achados = {}
    for p in PASTAS:  # a ordem põe a safra mais recente por último
        for z in sorted(p.glob("*_cia_aberta_20??.zip")):
            achados[z.stem] = z
    return achados


_SHA = {}


def sha(z: Path) -> str:
    if z not in _SHA:
        h = hashlib.sha256()
        with open(z, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
        _SHA[z] = h.hexdigest()
    return _SHA[z]


def ler(tipo: str, ano: int, quadro: str, cd_cvm: set, consolidado: str = "con") -> pl.DataFrame:
    z = zips().get(f"{tipo}_cia_aberta_{ano}")
    if z is None:
        return pl.DataFrame()
    nome = f"{tipo}_cia_aberta_{quadro}_{consolidado}_{ano}.csv"
    with zipfile.ZipFile(z) as zz:
        if nome not in zz.namelist():
            return pl.DataFrame()
        d = pl.read_csv(io.BytesIO(zz.read(nome)), separator=";", encoding="latin1", infer_schema_length=0, quote_char=None, truncate_ragged_lines=True)
    d = d.filter(pl.col("CD_CVM").cast(pl.Int64).is_in(list(cd_cvm)))
    mult = pl.when(pl.col("ESCALA_MOEDA") == "MIL").then(1000.0).otherwise(1.0)
    return d.with_columns((pl.col("VL_CONTA").cast(pl.Float64) * mult).alias("valor"), pl.lit(z.name).alias("zip"), pl.lit(sha(z)).alias("zip_sha256"), pl.lit(consolidado).alias("base"))
