"""v10e: compara a leitura do GetDFPData2 com o nosso leitor (contas tratadas) e com o painel v10d.

Executar da raiz, depois de rodar_getdfpdata2.R:
  python data/audits/v10e_20261002/getdfpdata2/comparar_getdfpdata2.py

Três níveis:
1. Leitor, DFP: 277 companhias × DFP 2010–2025 × contas 3.01, 3.05, 3.11, 6.01, consolidado e individual,
   coluna do exercício corrente (ÚLTIMO), mesma janela exata.
2. Leitor, ITR: amostra estratificada de 300 companhia-trimestres (semente fixa), trimestre e acumulado no ano.
3. Ponta a ponta: TTM do 4º trimestre do painel PIT v10d contra o valor anual do GetDFPData2 (exercício em dezembro).
Os mesmos ZIPs alimentam os dois lados (hash conferido), então divergências apontam para o leitor, não para a fonte.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
ACCOUNTS = ["3.01", "3.05", "3.11", "6.01"]
PANEL_VARS = {"3.01": "revenue_ttm", "3.05": "ebit_ttm", "3.11": "net_income_total_ttm", "6.01": "cfo_ttm"}
KEY = ["cd_cvm", "reference_date", "consolidated", "statement", "account_code", "start_date", "end_date"]
SEED = 20261002


def theirs(path, document):
    g = pl.read_csv(path, infer_schema_length=0)
    scale = pl.when(pl.col("ESCALA_MOEDA").str.to_uppercase().str.contains("MIL")).then(1000).otherwise(1)
    statement = (pl.when(pl.col("GRUPO_DFP").str.contains("(?i)resultado")).then(pl.lit("DRE"))
                 .when(pl.col("GRUPO_DFP").str.contains("(?i)indireto")).then(pl.lit("DFC_MI"))
                 .when(pl.col("GRUPO_DFP").str.contains("(?i)direto")).then(pl.lit("DFC_MD")))
    g = g.with_columns(pl.col("CD_CVM").cast(pl.Float64).cast(pl.Int64).cast(pl.String).str.zfill(6).alias("cd_cvm"),
                       pl.col("DT_REFER").alias("reference_date"), pl.col("GRUPO_DFP").str.contains("(?i)consolidado").alias("consolidated"),
                       statement.alias("statement"), pl.col("CD_CONTA").alias("account_code"), pl.col("DT_INI_EXERC").alias("start_date"),
                       pl.col("DT_FIM_EXERC").alias("end_date"), (pl.col("VL_CONTA").cast(pl.Float64) * scale).alias("value_gdfpd2"),
                       pl.col("VERSAO").cast(pl.Float64).cast(pl.Int64).alias("version_gdfpd2"), pl.col("ESCALA_MOEDA").alias("scale_gdfpd2"))
    g = g.filter(pl.col("account_code").is_in(ACCOUNTS) & pl.col("statement").is_not_null())
    return g.group_by(KEY).agg(pl.col("value_gdfpd2").unique().alias("values"), pl.col("version_gdfpd2").max(), pl.col("scale_gdfpd2").first()).with_columns(
        pl.col("values").list.len().alias("n_gdfpd2"), pl.col("values").list.first().alias("value_gdfpd2")).drop("values").with_columns(pl.lit(document).alias("document"))


def ours(document, companies, years):
    rel = [ROOT / "data/research/round5/accounting_released", ROOT / "data/research/round12/accounting_released"]
    files = [f for d in rel for f in sorted(d.glob(f"{document.lower()}_*.parquet")) if int(f.stem[-4:]) in years]
    frames = [pl.scan_parquet(f).filter(pl.col("cd_cvm").is_in(companies) & pl.col("account_code").is_in(ACCOUNTS)
                                       & (pl.col("exercise_order") == "ÚLTIMO") & pl.col("statement_type").is_in(["DRE", "DFC_MI", "DFC_MD"])
                                       & (pl.col("equity_column").fill_null("") == "")).select(
        "cd_cvm", "reference_date", "consolidated", pl.col("statement_type").alias("statement"), "account_code", "start_date", "end_date",
        pl.col("analytic_value").cast(pl.Float64).alias("value_ours"), pl.col("filing_version").alias("version_ours"), "quality_status") for f in files]
    o = pl.concat([f.collect() for f in frames])
    return o.group_by(KEY).agg(pl.col("value_ours").unique().alias("values"), pl.col("version_ours").max(), pl.col("quality_status").first()).with_columns(
        pl.col("values").list.len().alias("n_ours"), pl.col("values").list.first().alias("value_ours")).drop("values")


def classify(frame, a="value_ours", b="value_gdfpd2"):
    x, y = pl.col(a), pl.col(b)
    near = lambda u, v: (u - v).abs() <= pl.max_horizontal(pl.lit(0.01), (u.abs() * 1e-9))
    return frame.with_columns(
        pl.when(x.is_null() & y.is_null()).then(pl.lit("ambos_nulos"))
        .when(y.is_null()).then(pl.lit("so_nosso")).when(x.is_null()).then(pl.lit("so_getdfpdata2"))
        .when(near(x, y)).then(pl.lit("identico"))
        .when(near(x, -y)).then(pl.lit("sinal"))
        .when(near(x, y * 1000) | near(x * 1000, y)).then(pl.lit("escala"))
        .when((x - y).abs() <= pl.max_horizontal(0.005 * pl.max_horizontal(x.abs(), y.abs()), pl.lit(4000.0))).then(pl.lit("dentro_da_tolerancia"))
        .otherwise(pl.lit("divergente")).alias("classe"))


def main():
    companies = pl.read_csv(O / "empresas_277.csv", infer_schema_length=0).with_columns(pl.col("codigo_cvm").str.zfill(6))
    codes = companies["codigo_cvm"].to_list()
    summary = {}
    # 1. Leitor, DFP.
    g = theirs(O / "getdfpdata2_dfp.csv", "DFP")
    o = ours("DFP", codes, range(2010, 2026))
    dfp = classify(o.join(g, on=KEY, how="full", coalesce=True))
    dfp.write_parquet(O / "comparacao_leitor_dfp.parquet")
    by = dfp.group_by("account_code", "consolidated", "classe").len().sort("account_code", "consolidated", "classe")
    by.write_csv(O / "resumo_leitor_dfp.csv")
    summary["dfp"] = dfp.group_by("classe").len().sort("len", descending=True).to_dicts()
    summary["dfp_versao_diferente"] = dfp.filter(pl.col("version_ours").is_not_null() & pl.col("version_gdfpd2").is_not_null() & (pl.col("version_ours") != pl.col("version_gdfpd2"))).height
    # 2. Leitor, ITR: amostra de 300 companhia-trimestres (estratos ano × trimestre).
    g = theirs(O / "getdfpdata2_itr.csv", "ITR")
    o = ours("ITR", codes, range(2011, 2026))
    keys = o.select("cd_cvm", "reference_date").unique().with_columns(pl.col("reference_date").str.slice(0, 4).alias("ano"), pl.col("reference_date").str.slice(5, 2).alias("mes"))
    per = -(-300 // keys.select("ano", "mes").unique().height)
    sample = pl.concat([grp.sample(n=min(per, grp.height), seed=SEED) for _, grp in keys.sort("ano", "mes", "cd_cvm").group_by(["ano", "mes"], maintain_order=True)])
    sample = sample.sample(n=min(300, sample.height), seed=SEED).sort("cd_cvm", "reference_date")
    sample.write_csv(O / "amostra_itr.csv")
    itr = classify(o.join(sample.select("cd_cvm", "reference_date"), on=["cd_cvm", "reference_date"], how="semi").join(
        g.join(sample.select("cd_cvm", "reference_date"), on=["cd_cvm", "reference_date"], how="semi"), on=KEY, how="full", coalesce=True))
    itr.write_parquet(O / "comparacao_leitor_itr.parquet")
    summary["itr_amostra"] = sample.height
    summary["itr"] = itr.group_by("classe").len().sort("len", descending=True).to_dicts()
    # 3. Ponta a ponta: TTM de dezembro do painel PIT contra o anual do GetDFPData2 no escopo usado pelo painel.
    panel = pl.read_parquet(ROOT / "data/exports/v10d_20261001/painel_fundamentos.parquet").filter(pl.col("reference_date").str.ends_with("12-31"))
    panel = panel.join(companies.select("company_id", pl.col("codigo_cvm").alias("cd_cvm")), on="company_id")
    annual = theirs(O / "getdfpdata2_dfp.csv", "DFP").filter(pl.col("start_date").str.slice(0, 4) == pl.col("end_date").str.slice(0, 4))
    annual = annual.filter(pl.col("start_date").str.ends_with("01-01") & pl.col("end_date").str.ends_with("12-31"))
    rows = []
    for code, var in PANEL_VARS.items():
        statements = ["DRE"] if code.startswith("3") else ["DFC_MI", "DFC_MD"]
        a = annual.filter((pl.col("account_code") == code) & pl.col("statement").is_in(statements)).group_by("cd_cvm", "reference_date", "consolidated").agg(
            pl.col("value_gdfpd2").first())
        p = panel.select("company_id", "cd_cvm", "reference_date", pl.col(var).alias("value_ours"), (~pl.col("scope_inherited").fill_null(False)).alias("consolidated"),
                         pl.col("has_values_known_after_cutoff").alias("adiado"), pl.lit(var).alias("variable"))
        rows.append(classify(p.join(a, on=["cd_cvm", "reference_date", "consolidated"], how="left")))
    e2e = pl.concat(rows)
    # Explicação de cada diferença (vocabulário fechado); o resto é "inexplicada".
    fiscal = pl.read_parquet(ROOT / "data/audits/v10b_20260930/documents_v10b.parquet").filter(pl.col("document_type") == "DFP").group_by("company_id").agg(
        (pl.col("reference_date").cast(pl.String).str.slice(5, 2) != "12").any().alias("exercicio_nao_civil"))
    starts = theirs(O / "getdfpdata2_dfp.csv", "DFP").filter(pl.col("end_date").str.ends_with("12-31") & ~pl.col("start_date").str.ends_with("01-01")).select(
        "cd_cvm", "reference_date").unique().with_columns(pl.lit(True).alias("inicio_fora_de_janeiro"))
    cells = pl.read_parquet(ROOT / "data/audits/v10d_20261001/pit_completo/lacunas_final/celulas.parquet").select(
        "company_id", pl.col("reference_date").cast(pl.String), "variable", pl.col("primary_cause").alias("causa_lacuna"))
    e2e = e2e.join(fiscal, on="company_id", how="left").join(starts, on=["cd_cvm", "reference_date"], how="left").join(
        cells, on=["company_id", "reference_date", "variable"], how="left").with_columns(
        pl.when(pl.col("classe").is_in(["identico", "dentro_da_tolerancia", "ambos_nulos"])).then(None)
        .when((pl.col("classe") == "so_nosso") & pl.col("exercicio_nao_civil").fill_null(False)).then(pl.lit("exercicio_nao_civil_sem_janela_jan_dez"))
        .when((pl.col("classe") == "so_nosso") & pl.col("inicio_fora_de_janeiro").fill_null(False)).then(pl.lit("data_de_inicio_corrigida_catalogo_v2"))
        .when(pl.col("classe") == "escala").then(pl.lit("escala_rotulada_errada_na_fonte_corrigida_no_painel"))
        .when((pl.col("classe") == "so_getdfpdata2") & pl.col("causa_lacuna").is_not_null()).then(pl.concat_str(pl.lit("lacuna_sinalizada:"), pl.col("causa_lacuna")))
        .when((pl.col("classe") == "divergente") & (pl.col("value_gdfpd2") == 0) & pl.col("consolidated")).then(pl.lit("consolidado_zerado_no_dfp_painel_deriva_trimestres"))
        .otherwise(pl.lit("inexplicada")).alias("explicacao"))
    e2e.write_parquet(O / "comparacao_painel_dezembro.parquet")
    summary["painel_dezembro"] = e2e.group_by("variable", "classe").len().sort("variable", "len", descending=[False, True]).to_dicts()
    summary["painel_dezembro_explicacoes"] = e2e.filter(pl.col("explicacao").is_not_null()).group_by("explicacao").len().sort("len", descending=True).to_dicts()
    compared = e2e.filter(pl.col("classe") != "ambos_nulos").height
    unexplained = e2e.filter(pl.col("explicacao") == "inexplicada").height
    summary["trava_inexplicadas"] = {"comparadas": compared, "inexplicadas": unexplained, "fracao": unexplained / compared if compared else None, "limite": 0.05,
                                      "ok": compared > 0 and unexplained / compared <= 0.05}
    dfp = dfp.with_columns(pl.when((pl.col("classe") == "so_getdfpdata2") & (pl.col("n_gdfpd2") > 1)).then(pl.lit("conflito_na_fonte_linhas_duplicadas"))
                           .when(pl.col("classe").is_in(["identico", "ambos_nulos"])).then(None).otherwise(pl.lit("inexplicada")).alias("explicacao"))
    dfp.write_parquet(O / "comparacao_leitor_dfp.parquet")
    summary["dfp_explicacoes"] = dfp.filter(pl.col("explicacao").is_not_null()).group_by("explicacao").len().to_dicts()
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    with pl.Config(tbl_rows=60, tbl_width_chars=200):
        print(json.dumps({k: v for k, v in summary.items() if k != "painel_dezembro"}, ensure_ascii=False, indent=1))
        print(e2e.group_by("variable", "classe").len().pivot(on="classe", index="variable", values="len"))


if __name__ == "__main__":
    main()
