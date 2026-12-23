"""As contas de caixa, aplicações, dívida e saldo final da DFC de um ZIP dos dados abertos da CVM.

    python -I extrair_cvm.py <dfp|itr>_cia_aberta_AAAA.zip <pasta de saída>

Fonte: https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/{DFP,ITR}/DADOS/. Só a posição do próprio período (ORDEM_EXERC último), em reais."""
import sys
import zipfile
from pathlib import Path

import polars as pl

LINES = {"BPA": r"^1$|^1\.01$|^1\.01\.0[12](\.\d\d)*$", "BPP": r"^2$|^2\.0[123]$|^2\.01\.04(\.\d\d)*$|^2\.02\.01(\.\d\d)*$|^2\.0[12]\.0\d(\.\d\d)*$",
         "DFC_MD": r"^6\.05", "DFC_MI": r"^6\.05"}


def main(source: Path, target: Path) -> None:
    kind, year, out = source.stem[:3], source.stem[-4:], []
    with zipfile.ZipFile(source) as z:
        for statement, pattern in LINES.items():
            for scope in ("con", "ind"):
                name = f"{kind}_cia_aberta_{statement}_{scope}_{year}.csv"
                if name not in z.namelist():
                    continue
                d = pl.read_csv(z.read(name), separator=";", encoding="windows-1252", infer_schema=False, quote_char=None)
                d = d.filter((pl.col("ORDEM_EXERC") != "PENÚLTIMO") & pl.col("CD_CONTA").str.contains(pattern) & (pl.col("DT_REFER") == pl.col("DT_FIM_EXERC")))
                scale = pl.when(pl.col("ESCALA_MOEDA") == "MIL").then(1000.0).otherwise(1.0)
                out.append(d.select(pl.col("CD_CVM").str.zfill(6).alias("cvm"), "DENOM_CIA", "DT_REFER", pl.col("VERSAO").cast(pl.Int64), "CD_CONTA", "DS_CONTA",
                                    (pl.col("VL_CONTA").cast(pl.Float64) * scale).alias("valor"), pl.lit(kind.upper()).alias("tipo"), pl.lit(scope).alias("escopo")))
    target.mkdir(parents=True, exist_ok=True)
    pl.concat(out).unique(maintain_order=True).write_parquet(target / f"{source.stem}.parquet")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
