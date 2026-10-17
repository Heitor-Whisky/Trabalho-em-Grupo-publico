"""Manutenção da série B3 (pendência da seção 2 de docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md): medir antes de corrigir.

Executar da raiz: python data/audits/didatico_v12_1_20261017/serie_b3_manutencao/medir.py
Itens: as 8 falsas quebras da regra marker_breaks e as 22 janelas da Fras-le com provento sem registro na B3 (E17b da revisão v11.1,
decisoes.csv), a Klabin em 16/12/2025 (metade dos dividendos intercalares na série B3) e os erros latentes FIQE3, RECV3, IFCM3 (2022) e
VLID3. A série B3 só afeta uma linha da base quando a linha usa a série (price_source b3_cotahist_total_return): para cada item, as linhas
da base v12.1 das mesmas companhias com a série B3, e, nelas, as janelas que contêm a data do problema. Nada é alterado.
Saída: resultado.json nesta pasta.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "data/exports/mestrado_didatico_v12_1_20261017/base_principal.parquet"
E17B = ROOT / "data/audits/revisao_v11_1_20261004/evidencias/E17b_quebras_proventos/decisoes.csv"
CODES = {"KLBN": "Klabin", "FRAS": "Fras-le", "TOTS": "Totvs", "CSMG": "Copasa", "ROMI": "Romi", "TASA": "Taurus", "ENGI": "Energisa", "BLAU": "Blau",
         "FIQE": "Unifique", "RECV": "PetroRecôncavo", "IFCM": "Infracommerce", "VLID": "Valid"}
KLABIN_DATE = "2025-12-16"
# datas dos problemas na série B3 (E17b: data ex de cada janela decidida; Klabin 16/12/2025)


def main():
    b = pl.read_parquet(BASE, columns=["company_id", "formation_date", "ticker", "provider_symbol", "price_source", "entry_date", "exit_date"]).with_columns(
        pl.col("ticker").str.slice(0, 4).alias("code"), pl.col("entry_date").cast(pl.Date), pl.col("exit_date").cast(pl.Date))
    mine = b.filter(pl.col("code").is_in(list(CODES)))
    b3 = mine.filter(pl.col("price_source") == "b3_cotahist_total_return")
    klabin = b3.filter((pl.col("code") == "KLBN") & (pl.col("entry_date") <= pl.lit(KLABIN_DATE).str.to_date()) & (pl.col("exit_date") >= pl.lit(KLABIN_DATE).str.to_date()))
    dec = pl.read_csv(E17B, infer_schema_length=0)
    # a janela da base com a série B3 contém algum pregão problemático (entrada < pregão <= saída)? Pregões: as quebras das janelas decididas
    # no E17b (coluna quebras, "data tipo" separados por ";") e a Klabin
    problem = (dec.select(pl.col("ticker").str.slice(0, 4).alias("code"), pl.col("quebras").str.split(";").alias("q")).explode("q")
               .select("code", pl.col("q").str.strip_chars().str.slice(0, 10).str.to_date().alias("p_date")))
    touched = b3.join(problem, on="code", how="inner").filter((pl.col("entry_date") < pl.col("p_date")) & (pl.col("p_date") <= pl.col("exit_date")))
    result = {"linhas_da_base_dessas_companhias": dict(mine.group_by("code").len().sort("code").iter_rows()),
              "linhas_com_a_serie_b3": dict(b3.group_by("code").len().sort("code").iter_rows()),
              "por_fonte": mine.group_by("code", "price_source").len().sort("code", "price_source").to_dicts(),
              "klabin_janelas_com_16_12_2025_na_serie_b3": klabin.height,
              "linhas_com_a_serie_b3_lista": b3.select("company_id", "formation_date", "ticker", "provider_symbol", "entry_date", "exit_date").with_columns(
                  pl.col("formation_date").cast(pl.Date).cast(pl.String), pl.col("entry_date").cast(pl.String), pl.col("exit_date").cast(pl.String)).to_dicts(),
              "e17b_decisoes": dict(dec.group_by("decisao").len().sort("decisao").iter_rows()),
              "linhas_com_a_serie_b3_sobre_janela_problematica": touched.height + klabin.height,
              "conclusao": ("Nenhuma linha da base v12.1 usa a série B3 dessas companhias numa janela com os pregões problemáticos (as linhas com a série B3 "
                            "são correções corrigido_para_b3 de outras janelas); as correções da série não mudam a base."
                            if touched.height + klabin.height == 0 else "Há linhas da base com a série B3 sobre janela problemática: corrigir."),
              "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [BASE, E17B]}, "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "resultado.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
