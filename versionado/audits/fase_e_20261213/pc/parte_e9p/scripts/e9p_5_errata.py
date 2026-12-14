"""E9p, passo 5: errata da rodada5 publicada (data/live/rodada5). As células da linhagem publicada (linhagem_pit, linhagem_reapresentado) com valor
cujo canonical_components cita uma linha que as regras MECHANICAL_COMPARATIVE_COPY_ agora marcam (passo 1c), e o valor da mesma célula no painel
publicado (painel_fundamentos para a PIT, painel_reapresentado para a reapresentada), quando a variável é coluna dele. Só leitura.
Uso: python e9p_5_errata.py <linhas_marcadas_copia.csv> <saida>"""
import json, sys
from pathlib import Path
import polars as pl
from marketdata.utils.paths import project_root
c = pl.col
marc = pl.read_csv(sys.argv[1], infer_schema_length=0).select("canonical_id", "tipo_bloco",
        pl.concat_str(c("company_id").str.slice(-6), pl.lit(" "), c("document_id"), pl.lit(" v"), c("filing_version"), pl.lit(" "), c("end_date")).alias("bloco"))
saida = Path(sys.argv[2]); saida.mkdir(parents=True, exist_ok=True)
R = project_root() / "data/live/rodada5"
cias = sorted(marc.select(pl.lit("BR_CVM_") + c("bloco").str.slice(0, 6)).to_series().unique().to_list())
res = {}
for visao, lin, painel in (("pit", "linhagem_pit", "painel_fundamentos"), ("restated", "linhagem_reapresentado", "painel_reapresentado")):
    L = (pl.scan_parquet(R / f"{lin}.parquet").filter(c("company_id").is_in(cias))
         .select("company_id", "reference_date", "variable", "value", "status", "reasons", "canonical_components").collect())
    ex = L.select("company_id", "reference_date", "variable", "canonical_components").explode("canonical_components").rename({"canonical_components": "canonical_id"}).join(marc, on="canonical_id")
    cit = ex.group_by("company_id", "reference_date", "variable").agg(c("canonical_id").n_unique().alias("linhas_copia_citadas"),
                                                                     c("tipo_bloco").unique().sort().str.join(",").alias("tipos"), c("bloco").unique().sort().str.join(";").alias("blocos"))
    cel = L.drop("canonical_components").join(cit, on=["company_id", "reference_date", "variable"]).with_columns(c("reasons").list.join(","))
    pcols = pl.scan_parquet(R / f"{painel}.parquet").collect_schema().names()
    P = pl.scan_parquet(R / f"{painel}.parquet").filter(c("company_id").is_in(cias)).collect()
    vals = []
    for r in cel.iter_rows(named=True):
        if r["variable"] in pcols:
            v = P.filter((c("company_id") == r["company_id"]) & (c("reference_date") == r["reference_date"]))[r["variable"]].to_list()
            vals.append(v[0] if len(v) == 1 else (None if not v else f"{len(v)} linhas"))
        else:
            vals.append("fora_do_painel")
    cel = cel.with_columns(pl.Series("valor_no_painel", [str(x) if x is not None else None for x in vals]))
    com_valor = cel.filter(c("value").is_not_null())
    com_valor.sort("company_id", "reference_date", "variable").write_csv(saida / f"errata_{visao}.csv")
    no_painel = com_valor.filter(c("valor_no_painel").is_not_null() & (c("valor_no_painel") != "fora_do_painel"))
    res[visao] = {"celulas_que_citam_copia": cel.height, "com_valor": com_valor.height, "na": cel.height - com_valor.height,
                  "com_valor_no_painel_publicado": no_painel.height,
                  "com_valor_variavel_fora_do_painel": com_valor.filter(c("valor_no_painel") == "fora_do_painel").height,
                  "por_tipo": dict(com_valor.group_by("tipos").len().iter_rows()),
                  "por_companhia": dict(com_valor.group_by("company_id").len().sort("company_id").iter_rows()),
                  "por_data": dict(com_valor.group_by("company_id", "reference_date").len().sort("company_id", "reference_date")
                                   .select(pl.concat_str(c("company_id").str.slice(-6), pl.lit(" "), c("reference_date")), "len").iter_rows())}
(saida / "errata.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf8")
print(json.dumps(res, ensure_ascii=False, indent=1))
