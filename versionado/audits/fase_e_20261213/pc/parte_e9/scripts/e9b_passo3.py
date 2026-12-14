"""E9b, passo 3: causa de cada célula de sinal diferente e conferência da Springer (010960). Uso: python e9b_passo3.py <saida>"""
import sys
from pathlib import Path
import polars as pl
c = pl.col
s = Path(sys.argv[1])
cel = pl.read_csv(s / "e9b_sinal_pl_celulas.csv", infer_schema_length=0)
p1 = pl.read_csv(s / "e9b_sinal_pl_passo1.csv", infer_schema_length=0).select("visao", "company_id", "reference_date", "variable", c("VERSAO").alias("versao_dados_abertos"))
cel = cel.join(p1, on=["visao", "company_id", "reference_date", "variable"], how="left")
f = lambda x: None if x in (None, "") else float(x)


def causa(r):
    v, cvm, ind, sc, si = f(r["value"]), f(r["valor_cvm"]), f(r["pl_individual"]), f(r["pl_seguinte_con"]), f(r["pl_seguinte_ind"])
    if cvm == 0 and ind is not None and abs(v - ind) <= 1:
        return "consolidado_zerado", "O formulário consolidado vem com o PL zerado e o painel lê o individual, que é o PL da companhia: o painel está certo."
    if r["visao"] == "restated" and ((sc is not None and abs(v - sc) <= 1) or (si is not None and abs(v - si) <= 1)):
        if v == 0 and ind not in (None, 0):
            return "primeiro_ano_comparativo_zerado", ("A reapresentada lê a coluna do exercício anterior da DFP seguinte, que vem zerada no consolidado (a companhia não "
                                                       "consolidava no primeiro ano); o PL do próprio ano é outro. Zero de coluna não preenchida virou valor.")
        return "reapresentado_na_dfp_seguinte", "A reapresentada lê o PL refeito na coluna do exercício anterior da DFP seguinte, com o sinal trocado em relação ao original: o painel segue o documento."
    if r["visao"] == "pit" and r["filing_version"] == "1" and (r["versao_dados_abertos"] or "1") != "1":
        return "versao_1_corrigida_depois", ("A PIT lê a versão 1 entregue na data; a versão que ficou nos dados abertos (posterior) trocou o sinal. O painel segue a versão 1, "
                                             "conferida no insumo da rodada (basic_candidate_accounts_v17).")
    return "sem_causa", ""


cel = cel.with_columns(pl.Series("causa", [causa(r)[0] for r in cel.iter_rows(named=True)]), pl.Series("explicacao", [causa(r)[1] for r in cel.iter_rows(named=True)]))
cols = ["visao", "company_id", "reference_date", "variable", "value", "valor_cvm", "pl_individual", "pl_seguinte_con", "pl_seguinte_ind", "formula",
        "observation_document", "filing_version", "versao_dados_abertos", "causa", "explicacao"]
cel.select(cols).sort("company_id", "reference_date", "visao", "variable").write_csv(s / "e9b_sinal_pl.csv")
print(cel.group_by("visao", "causa").agg(pl.len(), c("company_id").n_unique().alias("cias")).sort("visao", "causa").rows())
print(cel.group_by("causa").agg(c("company_id").unique().sort()).rows())
# Springer: o painel contra o PL da CVM na mesma data
sp = pl.read_csv(s / "e9b_springer_celulas.csv", infer_schema_length=0).filter(c("value") != "")
print("springer", sp.group_by("visao", "variable").agg(pl.len(), (c("value").cast(pl.Float64) < 0).sum().alias("negativas")).rows())
