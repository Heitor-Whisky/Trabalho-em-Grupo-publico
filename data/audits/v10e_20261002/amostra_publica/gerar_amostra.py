"""v10e: amostra estratificada de ~30 companhia-anos para conferência manual em sites públicos.

Executar da raiz: python data/audits/v10e_20261002/amostra_publica/gerar_amostra.py
Estratos: macrossetor (setor declarado à CVM) × porte (tercil da receita) × reapresentação (algum valor anual
reapresentado difere do PIT). Anos 2015–2024. Semente fixa. Gera:
  amostra.csv          companhia-anos sorteados e o estrato de cada um
  coleta.xlsx          planilha de coleta: nossos valores (PIT e reapresentado) e campos a preencher no site
  capturas/            pasta onde salvar cada página (PDF/HTML/PNG); o hash é calculado na comparação
A coleta é manual (termos de uso e robots.txt dos sites); nenhum acesso automático é feito aqui.
"""
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SEED, N = 20261002, 30
VARS = [("revenue_ttm", "Receita líquida"), ("ebit_ttm", "EBIT"), ("net_income_owners_ttm", "Lucro líquido da controladora"),
        ("net_income_total_ttm", "Lucro líquido total"), ("ebitda_ttm", "EBITDA"), ("cfo_ttm", "Fluxo de caixa operacional")]
MACRO = [("Petróleo|Mineração|Siderur|Metalur|Papel|Química|Petroquím", "Commodities e insumos"),
         ("Energia Elétrica|Saneamento", "Utilidades"),
         ("Comércio|Varejo|Têxtil|Alimentos|Bebidas|Fumo|Hotel|Educação|Saúde|Serviços médicos|Farmac|Higiene", "Consumo e serviços"),
         ("Constru|Const\. Civil|Imobili|Engenharia|Transporte|Logística|Máquinas|Veículos|Autopeças", "Infraestrutura, construção e indústria"),
         ("Comunicação|Telecomunica|Tecnologia|Informática", "Tecnologia e telecom")]


def macro(sector):
    import re
    for pattern, label in MACRO:
        if sector and re.search(pattern, sector, re.I):
            return label
    return "Outros"


def main():
    panel = pl.read_parquet(ROOT / "data/exports/v10d_20261001/painel_fundamentos.parquet").filter(
        pl.col("reference_date").str.ends_with("12-31") & pl.col("reference_date").str.slice(0, 4).cast(pl.Int32).is_between(2015, 2024)
        & pl.col("revenue_ttm").is_not_null())
    ref = pl.read_parquet(ROOT / "data/research/round5/companies_reference.parquet").select(
        pl.col("codigo_cvm").str.zfill(6).alias("cvm"), "setor_atividade_cvm")
    names = pl.read_parquet(ROOT / "data/exports/mestrado_20260916_200025/painel_validado_v4/empresas_277.parquet").select(
        "company_id", pl.col("codigo_cvm").str.zfill(6).alias("cvm"))
    tickers = pl.read_parquet(ROOT / "data/research/round5/companies_reference.parquet").select(
        pl.col("codigo_cvm").str.zfill(6).alias("cvm"), pl.col("tickers_observados").cast(pl.String).alias("tickers_observados"))
    frame = panel.join(names, on="company_id").join(ref, on="cvm", how="left").join(tickers, on="cvm", how="left").with_columns(
        pl.col("setor_atividade_cvm").map_elements(macro, return_dtype=pl.String).alias("macrossetor"),
        pl.any_horizontal([(pl.col(v) - pl.col(v + "_restated")).abs() > 4000 for v, _ in VARS if v + "_restated" in panel.columns]).fill_null(False).alias("reapresentado"),
        pl.col("reference_date").str.slice(0, 4).alias("ano"))
    frame = frame.with_columns(pl.col("revenue_ttm").qcut(3, labels=["pequena", "media", "grande"]).cast(pl.String).alias("porte"))
    strata = frame.group_by("macrossetor", "porte", "reapresentado").len()
    per = {tuple(r[:3]): r[3] for r in strata.iter_rows()}
    # Alocação proporcional com pelo menos 1 por estrato não vazio até completar N; uma companhia entra uma vez.
    picked, used = [], set()
    shuffled = frame.sample(fraction=1.0, seed=SEED, shuffle=True)
    for key in sorted(per, key=lambda k: -per[k]):
        rows = shuffled.filter((pl.col("macrossetor") == key[0]) & (pl.col("porte") == key[1]) & (pl.col("reapresentado") == key[2]))
        quota = max(1, round(N * per[key] / frame.height))
        for r in rows.iter_rows(named=True):
            if quota == 0 or len(picked) >= N:
                break
            if r["company_id"] in used:
                continue
            picked.append(r); used.add(r["company_id"]); quota -= 1
    sample = pl.DataFrame(picked).select("company_id", "cvm", "name", "ticker", "tickers_observados", "ano", "reference_date", "macrossetor", "porte", "reapresentado").sort("macrossetor", "porte", "company_id")
    sample = sample.with_row_index("amostra_id", offset=1)
    sample.write_csv(O / "amostra.csv")
    long = []
    for v, label in VARS:
        long.append(sample.join(frame.select("company_id", "reference_date", pl.col(v).alias("pit"), pl.col(v + "_restated").alias("reapresentado_valor")
                                              if v + "_restated" in frame.columns else pl.lit(None, pl.Float64).alias("reapresentado_valor")),
                                on=["company_id", "reference_date"], how="left").with_columns(pl.lit(v).alias("variavel"), pl.lit(label).alias("rotulo")))
    coleta = pl.concat(long).select("amostra_id", "company_id", "cvm", "name", "ticker", "tickers_observados", "ano", "variavel", "rotulo",
                                    (pl.col("pit") / 1000).round(0).alias("nosso_pit_R$_mil"), (pl.col("reapresentado_valor") / 1000).round(0).alias("nosso_reapresentado_R$_mil")).with_columns(
        *[pl.lit(None, pl.String).alias(c) for c in ["site", "url", "data_captura", "valor_site", "unidade_site", "arquivo_captura", "observacao"]]).sort("amostra_id", "variavel")
    (O / "capturas").mkdir(exist_ok=True)
    coleta.to_pandas().to_excel(O / "coleta.xlsx", sheet_name="coleta", index=False, engine="openpyxl")
    with pl.Config(tbl_rows=40, tbl_width_chars=200):
        print(sample.group_by("macrossetor", "porte", "reapresentado").len().sort("macrossetor"))
        print(sample.height, "companhia-anos;", coleta.height, "valores a coletar")


if __name__ == "__main__":
    main()
