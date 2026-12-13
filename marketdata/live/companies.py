"""New companies, proposed and never added by themselves.

A proposal is a filer of the vintage that no earlier decision covers: not in the universe and not in the reference sheet of evaluated companies (which keeps the reason each one was left out),
with an active share registration (Categoria A) and outside the financial sectors of the CVM registry. The rule only proposes: the researcher confirms, and a confirmed company enters the selection,
which every company shares, so the next run is a full one.

Financial sectors are those of the registry, the same rule for every company, and none of the 429 companies of the universe is in one of them.

On the proposals, apply_rule marks which meet the inclusion rule of the universe (researcher's choice, 02/11/2026): the exchange tickers come from the FCA the company files with CVM, by CNPJ, so
no ticker is guessed by name, and the sessions from the stored COTAHIST, which ends where the v17 market ends until the market is renewed (Block 8).
"""
import io
import zipfile
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.live import download, vintage
from marketdata.utils.insumos import insumo

UNIVERSE = Path("versionado/research/round20/universo_20261103.parquet")
REFERENCE = Path("versionado/research/round20/companies_reference_20261103.parquet")
REGISTRY_FALLBACK = Path("data/raw/cvm/cad/cad_cia_aberta.csv")
REGISTRY_IN_VINTAGE = Path("cad/cad_cia_aberta.csv")
FCA_FALLBACK = Path("data/raw/cvm/fca")
COTAHIST = insumo("cotahist_vista_v11") + "/*.parquet"
SHARES = ("Ações Ordinárias", "Ações Preferenciais", "Units")
STANDARD_LOT = "02"
FINANCIAL_SECTORS = ("Arrendamento Mercantil", "Bancos", "Bolsas de Valores/Mercadorias e Futuros", "Intermediação Financeira", "Securitização de Recebíveis", "Seguradoras e Corretoras",
                     "Emp. Adm. Part. - Bancos", "Emp. Adm. Part. - Crédito Imobiliário", "Emp. Adm. Part. - Intermediação Financeira", "Emp. Adm. Part. - Seguradoras e Corretoras")


def registry(path: Path) -> pl.DataFrame:
    """The CVM registry, one row per CVM code: the latest situation."""
    frame = pl.read_csv(path, separator=";", encoding="latin1", infer_schema_length=0)
    return frame.with_columns(pl.col("CD_CVM").str.zfill(6).alias("cd_cvm")).sort("DT_INI_SIT", nulls_last=False).unique("cd_cvm", keep="last")


def evaluated(root: Path) -> set:
    """CVM codes some earlier decision already covers: the universe and the reference sheet."""
    universe = pl.read_parquet(root / UNIVERSE, columns=["company_id"])["company_id"].str.slice(7).to_list()
    reference = pl.read_parquet(root / REFERENCE, columns=["resolved_cvm_code"])["resolved_cvm_code"].drop_nulls().str.zfill(6).to_list()
    return set(universe) | set(reference)


def propose(index: pl.DataFrame, cadastre: pl.DataFrame, known: set) -> pl.DataFrame:
    """Filers of ``index`` outside ``known``, with an active share registration and outside the financial sectors, those traded on the exchange first."""
    filers = (index.with_columns(pl.col("cd_cvm").str.zfill(6)).filter(~pl.col("cd_cvm").is_in(sorted(known)))
              .group_by("cd_cvm").agg(pl.len().alias("documentos"), pl.col("reference_date").min().alias("primeira_referencia"), pl.col("reference_date").max().alias("ultima_referencia")))
    joined = filers.join(cadastre.select("cd_cvm", pl.col("DENOM_SOCIAL").alias("nome"), pl.col("SETOR_ATIV").alias("setor"), pl.col("CATEG_REG").alias("categoria"),
                                         pl.col("SIT").alias("situacao"), pl.col("TP_MERC").alias("mercado"), pl.col("CNPJ_CIA").alias("cnpj"),
                                         (pl.col("PAIS") if "PAIS" in cadastre.columns else pl.lit(None, pl.String)).alias("pais")), on="cd_cvm", how="left")
    chosen = joined.filter((pl.col("categoria") == "Categoria A") & (pl.col("situacao") == "ATIVO") & ~pl.col("setor").is_in(FINANCIAL_SECTORS))
    return chosen.sort(pl.col("mercado") != "BOLSA", "setor", "nome", nulls_last=True)


def exchange_tickers(archives: list) -> pl.DataFrame:
    """Share tickers by CNPJ (digits only), from every FCA document of ``archives`` (valor_mobiliario): ON, PN and Units, without the B suffix of the organized over-the-counter market.
    The Mercado field the company fills in is not used: it is self-declared, and the rule asks for sessions in the standard lot, which the COTAHIST shows (Brisanet's successor, 027693,
    declares another market and trades BRST3)."""
    frames = []
    for path in archives:
        year = Path(path).stem.rsplit("_", 1)[-1]
        with zipfile.ZipFile(path) as archive:
            body = archive.read(f"fca_cia_aberta_valor_mobiliario_{year}.csv")
        frames.append(pl.read_csv(io.BytesIO(body), separator=";", encoding="latin1", infer_schema_length=0).select("CNPJ_Companhia", "Valor_Mobiliario", "Codigo_Negociacao", "Mercado"))
    rows = pl.concat(frames) if frames else pl.DataFrame(schema={c: pl.String for c in ("CNPJ_Companhia", "Valor_Mobiliario", "Codigo_Negociacao", "Mercado")})
    shares = rows.filter(pl.col("Valor_Mobiliario").is_in(SHARES) & pl.col("Codigo_Negociacao").is_not_null()
                         & ~pl.col("Codigo_Negociacao").str.ends_with("B"))
    return shares.select(pl.col("CNPJ_Companhia").str.replace_all(r"\D", "").alias("cnpj_digitos"), pl.col("Codigo_Negociacao").str.strip_chars().alias("ticker")).unique().sort("cnpj_digitos", "ticker")


def standard_lot(quotes: pl.LazyFrame, tickers: list, since: str = "2011-01-01") -> pl.DataFrame:
    """Sessions in the standard lot (BDI 02) since ``since`` by ticker: the first, the last and how many."""
    return (quotes.filter(pl.col("ticker").is_in(sorted(set(tickers))) & (pl.col("bdi_code") == STANDARD_LOT) & (pl.col("date") >= since))
            .group_by("ticker").agg(pl.col("date").min().alias("primeiro_pregao"), pl.col("date").max().alias("ultimo_pregao"), pl.len().alias("pregoes")).collect())


def apply_rule(proposed: pl.DataFrame, tickers: pl.DataFrame, trading: pl.DataFrame, year: int) -> pl.DataFrame:
    """The inclusion rule of the universe (docs/pesquisa/UNIVERSO.md) on the proposals: Brazilian issuer, a share on the exchange, at least one session in the standard lot since 2011 and no
    debut in ``year``, the year of the vintage. There is no minimum history: the universe dropped it because counting years over the whole period looked ahead. ``motivo`` is the first rule a
    company fails, and ``atende_regra`` is true when there is none."""
    traded = tickers.join(trading, on="ticker", how="left").group_by("cnpj_digitos").agg(
        pl.col("ticker").sort().str.join(" ").alias("tickers_bolsa"), pl.col("primeiro_pregao").min(), pl.col("ultimo_pregao").max(), pl.col("pregoes").sum())
    joined = proposed.with_columns(pl.col("cnpj").str.replace_all(r"\D", "").alias("cnpj_digitos")).join(traded, on="cnpj_digitos", how="left").drop("cnpj_digitos")
    reason = (pl.when(pl.col("pais").is_not_null() & (pl.col("pais") != "BRASIL")).then(pl.lit("emissor estrangeiro"))
              .when(pl.col("mercado") == "BALCÃO ORGANIZADO").then(pl.lit("negociação só em balcão"))
              .when(pl.col("tickers_bolsa").is_null()).then(pl.lit("sem ação no FCA"))
              .when(pl.col("pregoes").fill_null(0) == 0).then(pl.lit("sem pregão no lote padrão desde 2011"))
              .when(pl.col("primeiro_pregao") >= f"{year}-01-01").then(pl.lit(f"estreia em {year}")))
    return joined.with_columns(pl.col("pregoes").fill_null(0), reason.alias("motivo")).with_columns(pl.col("motivo").is_null().alias("atende_regra")).sort(
        pl.col("atende_regra").not_(), pl.col("mercado") != "BOLSA", "setor", "nome", nulls_last=True)


def fca_archives(root: Path, folder: Path) -> list:
    """The FCA archives of the vintage, or the stored ones of its two years when it has none."""
    own = sorted((folder / "fca").glob("fca_cia_aberta_*.zip"))
    if own:
        return own
    year = int(folder.name[:4])
    return [p for p in (root / FCA_FALLBACK / f"fca_cia_aberta_{y}.zip" for y in (year - 1, year)) if p.exists()]


def proposals(root: Path, folder: Path) -> tuple:
    """The proposals of a vintage folder with the universe rule applied, and the sources they used: the vintage's registry and FCA, or the stored ones when the vintage has none."""
    index = pl.concat([download.archive_index(path, kind, year) for kind, year, path in vintage.archives(folder)])
    path: Optional[Path] = folder / REGISTRY_IN_VINTAGE if (folder / REGISTRY_IN_VINTAGE).exists() else root / REGISTRY_FALLBACK
    proposed = propose(index, registry(path), evaluated(root))
    archives = fca_archives(root, folder)
    tickers = exchange_tickers(archives)
    trading = standard_lot(pl.scan_parquet(str(root / COTAHIST)), tickers["ticker"].to_list())
    return apply_rule(proposed, tickers, trading, int(folder.name[:4])), {"cadastro": str(path), "fca": [str(a) for a in archives], "cotahist": COTAHIST}
