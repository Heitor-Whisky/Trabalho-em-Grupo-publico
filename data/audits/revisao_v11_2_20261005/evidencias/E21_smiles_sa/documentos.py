"""E21: documentos DFP/ITR da Smiles S.A. (CVM 23140, CNPJ 15.912.764/0001-20) nos ZIPs locais da CVM, a regra documental de
pelo menos 5 anos de ITR e 5 de DFP entre 2011 e 2025 com lucro presente, e a sobreposição com os documentos da Smiles Fidelidade
(CVM 24252, CNPJ 05.730.375/0001-20) de referência até 2017.

Executar da raiz do projeto:
  python data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/documentos.py
Leitura direta dos ZIPs (somente leitura): data/research/round3/raw/{dfp,itr}_cia_aberta_*.zip e data/raw/cvm/{dfp,itr}/*.zip.
O mesmo ano pode estar nas duas pastas; os documentos são deduplicados por (tipo, CD_CVM, DT_REFER, VERSAO, ID_DOC), guardando os
ZIPs de origem. Lucro presente (regra escrita, a mesma de data/audits/v11_2_20261005/montar_universo_v11_2.py): conta 3.11 (DRE,
individual ou consolidada) com valor não nulo no exercício atual (ORDEM_EXERC ÚLTIMO) do documento, período terminando na DT_REFER.
Colunas por período: "acum" quando o período começa em 1º de janeiro, "trim" nos demais (o trimestre do ITR e, na DFP de 2012, o
exercício que começa na constituição, 10/06/2012). Também se registra se o lucro é diferente de zero (lucro_diferente_de_zero) e a
contagem estrita correspondente, porque a DFP 2012 tem 3.01 e 3.11 iguais a zero (companhia pré-operacional).
Saídas: documentos_cvm.csv (um documento por linha, com receita 3.01 e lucro 3.11 do período atual, individual e consolidado),
documentos_regra.json (anos por tipo e a regra) e sobreposicao_24252.csv (24252 e 23140 nas mesmas datas de referência).
"""
import io
import json
import zipfile
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
ZIPS = sorted([*(ROOT / "data/research/round3/raw").glob("*_cia_aberta_*.zip"), *(ROOT / "data/raw/cvm/dfp").glob("*.zip"),
               *(ROOT / "data/raw/cvm/itr").glob("*.zip")])
CODES = {23140: "SMILES S.A.", 24252: "SMILES FIDELIDADE S.A."}
LAST_YEAR_24252 = 2017


def read_csv(z, name):
    return pl.read_csv(io.BytesIO(z.read(name)), separator=";", encoding="latin1", infer_schema_length=0, quote_char='"')


def main():
    docs, values = [], []
    for p in ZIPS:
        kind, year = p.stem.split("_")[0], p.stem.rsplit("_", 1)[1]
        if kind not in ("dfp", "itr") or not (2011 <= int(year) <= 2025):
            continue
        with zipfile.ZipFile(p) as z:
            names = set(z.namelist())
            index = read_csv(z, f"{kind}_cia_aberta_{year}.csv").with_columns(pl.col("CD_CVM").cast(pl.Int64))
            index = index.filter(pl.col("CD_CVM").is_in(list(CODES)) & ((pl.col("CD_CVM") == 23140) | (pl.col("DT_REFER").str.slice(0, 4).cast(pl.Int64) <= LAST_YEAR_24252)))
            if not index.height:
                continue
            docs.append(index.with_columns(pl.lit(kind).alias("tipo"), pl.lit(str(p.relative_to(ROOT)).replace("\\", "/")).alias("zip")))
            for scope in ("ind", "con"):
                name = f"{kind}_cia_aberta_DRE_{scope}_{year}.csv"
                if name not in names:
                    continue
                dre = read_csv(z, name).with_columns(pl.col("CD_CVM").cast(pl.Int64)).filter(
                    pl.col("CD_CVM").is_in(list(CODES)) & pl.col("CD_CONTA").is_in(["3.01", "3.11"]) & (pl.col("ORDEM_EXERC") == "ÚLTIMO")
                    & (pl.col("DT_FIM_EXERC") == pl.col("DT_REFER")))
                values.append(dre.select("CD_CVM", "DT_REFER", "VERSAO", "DT_INI_EXERC", "DT_FIM_EXERC", "CD_CONTA", "VL_CONTA",
                                         pl.lit(kind).alias("tipo"), pl.lit(scope).alias("escopo")))
    docs = pl.concat(docs, how="diagonal_relaxed")
    zips = docs.group_by("tipo", "CD_CVM", "DT_REFER", "VERSAO", "ID_DOC").agg(pl.col("zip").unique().sort().str.join(" | ").alias("zips_locais"))
    docs = docs.unique(["tipo", "CD_CVM", "DT_REFER", "VERSAO", "ID_DOC"]).drop("zip").join(zips, on=["tipo", "CD_CVM", "DT_REFER", "VERSAO", "ID_DOC"])
    vals = pl.concat(values).unique()
    # Período anual/acumulado (início em 1º de janeiro) e trimestral (ITR: três meses), por conta e escopo.
    vals = vals.with_columns(pl.when(pl.col("DT_INI_EXERC").str.slice(5, 5) == "01-01").then(pl.lit("acum")).otherwise(pl.lit("trim")).alias("periodo"))
    wide = vals.with_columns((pl.col("CD_CONTA").str.replace(r"\.", "_") + "_" + pl.col("escopo") + "_" + pl.col("periodo")).alias("k")).pivot(
        on="k", index=["tipo", "CD_CVM", "DT_REFER", "VERSAO"], values="VL_CONTA", aggregate_function="first")
    out = docs.join(wide, on=["tipo", "CD_CVM", "DT_REFER", "VERSAO"], how="left")
    profit_cols = [c for c in out.columns if c.startswith("3_11_")]
    out = out.with_columns(pl.any_horizontal([pl.col(c).is_not_null() for c in profit_cols]).fill_null(False).alias("lucro_presente"),
                           pl.any_horizontal([pl.col(c).cast(pl.Float64) != 0 for c in profit_cols]).fill_null(False).alias("lucro_diferente_de_zero"))
    cols = ["tipo", "CD_CVM", "DENOM_CIA", "CNPJ_CIA", "DT_REFER", "VERSAO", "ID_DOC", "DT_RECEB", "CATEG_DOC", "LINK_DOC", "lucro_presente", "lucro_diferente_de_zero"]
    cols = [c for c in cols if c in out.columns] + sorted(c for c in out.columns if c.startswith("3_")) + ["zips_locais"]
    out = out.select(cols).sort("CD_CVM", "tipo", "DT_REFER", "VERSAO")
    out.write_csv(O / "documentos_cvm.csv")
    smiles = out.filter(pl.col("CD_CVM") == 23140)
    if set(smiles["CNPJ_CIA"].unique().to_list()) != {"15.912.764/0001-20"}:
        raise SystemExit("CNPJ inesperado na 23140")
    years = {k: sorted({d[:4] for d in smiles.filter((pl.col("tipo") == k) & pl.col("lucro_presente"))["DT_REFER"].to_list()}) for k in ("dfp", "itr")}
    years = {k: [y for y in v if "2011" <= y <= "2025"] for k, v in years.items()}
    strict = {k: sorted({d[:4] for d in smiles.filter((pl.col("tipo") == k) & pl.col("lucro_diferente_de_zero"))["DT_REFER"].to_list()}) for k in ("dfp", "itr")}
    strict = {k: [y for y in v if "2011" <= y <= "2025"] for k, v in strict.items()}
    overlap = (out.filter(pl.col("CD_CVM") == 24252).select("tipo", "DT_REFER", pl.col("VERSAO").alias("versao_24252"), pl.col("ID_DOC").alias("id_24252"),
                                                            pl.col("DT_RECEB").alias("receb_24252"), *[pl.col(c).alias(c + "_24252") for c in out.columns if c.startswith("3_")])
               .join(smiles.sort("VERSAO").group_by("tipo", "DT_REFER").agg(pl.all().last()).select(
                   "tipo", "DT_REFER", pl.col("VERSAO").alias("versao_23140"), pl.col("ID_DOC").alias("id_23140"), pl.col("DT_RECEB").alias("receb_23140"),
                   *[pl.col(c).alias(c + "_23140") for c in out.columns if c.startswith("3_")]), on=["tipo", "DT_REFER"], how="left").sort("tipo", "DT_REFER"))
    overlap.write_csv(O / "sobreposicao_24252.csv")
    rule = {"anos_com_lucro_presente": years, "n_anos": {k: len(v) for k, v in years.items()},
            "regra_5_itr_5_dfp_2011_2025": all(len(v) >= 5 for v in years.values()),
            "anos_com_lucro_diferente_de_zero": strict, "regra_estrita_lucro_diferente_de_zero": all(len(v) >= 5 for v in strict.values()),
            "documentos_23140": smiles.height, "documentos_24252_ate_2017": out.filter(pl.col("CD_CVM") == 24252).height,
            "zips_lidos": [str(p.relative_to(ROOT)).replace("\\", "/") for p in ZIPS]}
    (O / "documentos_regra.json").write_text(json.dumps(rule, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in rule.items() if k != "zips_lidos"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
