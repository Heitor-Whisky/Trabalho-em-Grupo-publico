"""E9b, passo 2: as células de sinal diferente (passo 1) e as da Springer (010960) com rota e documentos do painel longo, e o PL da mesma data
na coluna do exercício anterior da DFP seguinte (o que a visão reapresentada lê). Uso: python e9b_passo2.py <trilha> <saida> pit|restated|juntar"""
import sys
from pathlib import Path
import polars as pl
sys.path.insert(0, str(Path(__file__).resolve().parent))
c = pl.col
trilha, saida, modo = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
p1 = pl.read_csv(saida / "e9b_sinal_pl_passo1.csv", infer_schema_length=0)
VARS = ["equity_total", "equity_controlling"]
if modo in ("pit", "restated"):
    from celulas_longas import celulas
    cias = sorted(set(p1["company_id"].to_list()) | {"BR_CVM_010960"})
    t = celulas(trilha, modo, VARS, cias)
    t.drop("calculation_json").write_parquet(saida / f"e9b_celulas_{modo}.parquet")
    print(modo, t.height, t.group_by("formula").len().sort("len", descending=True).head(10).rows())
    sys.exit()
from zips_cvm import ler  # noqa: E402
t = pl.concat([pl.read_parquet(saida / f"e9b_celulas_{v}.parquet") for v in ("pit", "restated")], how="diagonal_relaxed")
alvo = p1.select("visao", "company_id", "reference_date", "variable", "valor_cvm", "pl_individual", "base", "tipo").unique()
cel = t.join(alvo, on=["visao", "company_id", "reference_date", "variable"], how="inner")
# a última célula conhecida de cada chave (a do painel largo)
cel = cel.sort("knowledge_date").group_by("visao", "company_id", "reference_date", "variable").agg(pl.all().last(), c("value").n_unique().alias("valores_distintos"))
# PL na coluna PENÚLTIMO da DFP do exercício seguinte
cds = {int(x[7:]) for x in cel["company_id"].to_list()}
seg = []
for ano in range(2011, 2027):
    for b in ("con", "ind"):
        d = ler("dfp", ano, "BPP", cds, b)
        if d.height:
            d = d.filter(c("ORDEM_EXERC").str.contains("PEN") & c("CD_CONTA").is_in(["2.03", "2.07"]) & c("DS_CONTA").str.to_lowercase().str.contains("patrim"))
            seg.append(d.select(c("CD_CVM").cast(pl.Int64), c("DT_FIM_EXERC").alias("reference_date"), pl.lit(b).alias("b"), "valor", "DT_REFER", "VERSAO"))
seg = pl.concat(seg).with_columns(c("CD_CVM").map_elements(lambda v: f"BR_CVM_{v:06d}", return_dtype=pl.String).alias("company_id"))
seg = seg.pivot(on="b", index=["company_id", "reference_date"], values="valor", aggregate_function="first").rename({"con": "pl_seguinte_con", "ind": "pl_seguinte_ind"}, strict=False)
cel = cel.join(seg, on=["company_id", "reference_date"], how="left")
cel.write_csv(saida / "e9b_sinal_pl_celulas.csv")
for r in cel.sort("company_id", "reference_date", "visao", "variable").select("visao", "company_id", "reference_date", "variable", "value", "valor_cvm", "pl_individual",
                                                                              "pl_seguinte_con", "pl_seguinte_ind", "formula", "observation_document", "reasons").rows():
    print(r)
spr = t.filter(c("company_id") == "BR_CVM_010960").sort("visao", "variable", "reference_date", "knowledge_date")
spr.write_csv(saida / "e9b_springer_celulas.csv")
print(spr.select("visao", "variable", "reference_date", "knowledge_date", "value", "formula", "observation_document", "reasons").rows())
