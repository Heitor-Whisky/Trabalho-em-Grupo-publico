"""v10e: compara os valores coletados manualmente em sites públicos (coleta.xlsx preenchida) com o painel.

Executar da raiz, depois de preencher coleta.xlsx e salvar as capturas em capturas/:
  python data/audits/v10e_20261002/amostra_publica/comparar_amostra.py

Para cada valor coletado:
- converte para R$ mil pela coluna unidade_site (R$, R$ mil, R$ milhões, R$ bilhões);
- confere a captura (arquivo em capturas/) e grava o sha256;
- compara com o PIT e com o reapresentado, tolerância máx(0,5%, 4 unidades de R$ mil);
- classifica automaticamente: igual_pit, igual_reapresentado (versão), escala, sinal; o resto fica
  "a_classificar" para a coluna classe_manual (definição, escopo, versão, escala, sinal, inexplicada).
Trava do plano: inexplicadas ≤ 5% dos valores coletados.
"""
import hashlib
import json
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
UNITS = {"r$": 1e-3, "r$ mil": 1.0, "r$ milhões": 1e3, "r$ milhoes": 1e3, "r$ milhão": 1e3, "r$ bilhões": 1e6, "r$ bilhoes": 1e6}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main():
    import pandas as pd
    sheet = pl.from_pandas(pd.read_excel(O / "coleta.xlsx", sheet_name="coleta", dtype=str))
    filled = sheet.filter(pl.col("valor_site").is_not_null() & (pl.col("valor_site").str.strip_chars() != ""))
    if filled.height == 0:
        print("Nenhum valor coletado ainda."); return
    def to_float(text):
        """Número como exibido no site: "1.234.567", "1.234,5", "-12,3" ou "1234.5"."""
        import re
        s = (text or "").strip().replace(" ", "").replace(" ", "")
        if "," in s:
            s = s.replace(".", "").replace(",", ".")
        elif s.count(".") > 1 or re.fullmatch(r"-?\d{1,3}\.\d{3}", s):
            s = s.replace(".", "")
        return float(s)
    rows = []
    for r in filled.iter_rows(named=True):
        unit = UNITS.get((r.get("unidade_site") or "r$ mil").strip().lower())
        value = to_float(r["valor_site"]) * unit if unit is not None else None
        capture = O / "capturas" / (r.get("arquivo_captura") or "")
        rows.append(r | {"valor_site_R$_mil": value, "captura_existe": capture.is_file() and bool(r.get("arquivo_captura")),
                         "captura_sha256": sha(capture) if capture.is_file() and r.get("arquivo_captura") else None})
    out = pl.DataFrame(rows, infer_schema_length=None).with_columns(
        pl.col("nosso_pit_R$_mil").cast(pl.Float64), pl.col("nosso_reapresentado_R$_mil").cast(pl.Float64))
    site, pit, rest = pl.col("valor_site_R$_mil"), pl.col("nosso_pit_R$_mil"), pl.col("nosso_reapresentado_R$_mil")
    tol = lambda ref: pl.max_horizontal(0.005 * ref.abs(), pl.lit(4.0))
    near = lambda a, b: (a - b).abs() <= tol(b)
    out = out.with_columns(
        pl.when(site.is_null()).then(pl.lit("unidade_invalida"))
        .when(pit.is_not_null() & near(site, pit)).then(pl.lit("igual_pit"))
        .when(rest.is_not_null() & near(site, rest)).then(pl.lit("igual_reapresentado"))
        .when(pit.is_not_null() & (near(site * 1000, pit) | near(site, pit * 1000))).then(pl.lit("escala"))
        .when(pit.is_not_null() & near(-site, pit)).then(pl.lit("sinal"))
        .when(pit.is_null() & rest.is_null()).then(pl.lit("sem_valor_nosso"))
        .otherwise(pl.lit("a_classificar")).alias("classe_automatica"))
    if "classe_manual" not in out.columns:
        out = out.with_columns(pl.lit(None, pl.String).alias("classe_manual"))
    # Classificação manual registrada à parte (classificacao_manual.csv), sem alterar a planilha de coleta.
    manual = O / "classificacao_manual.csv"
    if manual.exists():
        m = pl.read_csv(manual, infer_schema_length=0).rename({"classe_manual": "_classe_manual"})
        out = out.join(m, on=["amostra_id", "variavel"], how="left").with_columns(
            pl.coalesce(pl.col("_classe_manual"), pl.col("classe_manual")).alias("classe_manual")).drop("_classe_manual")
    final = pl.coalesce(pl.col("classe_manual"), pl.col("classe_automatica"))
    out = out.with_columns(final.alias("classe"))
    out.write_parquet(O / "comparacao_amostra.parquet")
    out.to_pandas().to_excel(O / "comparacao_amostra.xlsx", index=False, engine="openpyxl")
    total = out.height
    unexplained = out.filter(pl.col("classe").is_in(["inexplicada", "a_classificar"])).height  # sem_valor_nosso é cobertura, não divergência
    summary = {"coletados": total, "sem_captura": out.filter(~pl.col("captura_existe")).height,
               "classes": out.group_by("classe").len().sort("len", descending=True).to_dicts(),
               "trava_inexplicadas": {"inexplicadas_ou_pendentes": unexplained, "fracao": unexplained / total, "limite": 0.05, "ok": unexplained / total <= 0.05}}
    (O / "resumo_amostra.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
