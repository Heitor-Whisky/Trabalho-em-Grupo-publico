"""Universo v11 (round15): as 337 da round14 mais as 32 companhias que a aba de referência excluiu por histórico.

Executar da raiz: python data/research/round15/montar_universo.py
Nada da aba, do round5 ou da round14 é alterado: esta pasta acrescenta linhas.
- As 32 (data/audits/revisao_exclusoes_v9_20261004/universo_inicial/exclusoes_historico_injustificadas.csv) passam na regra
  escrita (5 anos com ITR e 5 com DFP entre 2011 e 2025) pela contagem oficial da CVM:
  * 12 'already_meets_with_2011_2024_sources': a aba omitiu os DFP de 2011 e de 2020 (correção comprovada);
  * 20 'now_meets_including_2025': passam com a safra 2025 (mudança de critério aprovada no plano v11, D2).
  A conferência mecânica das 32 contra a contagem das linhas extraídas (data/research/round15/contabil_*) é refeita aqui.
- Saídas: selecao_v11.parquet (esquema de round14/selecao_335.parquet: as 335 intactas mais as 32), universo_v11.parquet
  (esquema de round14/universo_v9.parquet mais new_v11 e review_round15: as 337 intactas mais as 32) e motivos_v11.csv
  (motivo original e motivo na v11 de cada companhia nova). Fictor, ADH e Habitasul seguem com a decisão da round14 e
  dos temas E11/E12 da revisão v11 (registrados em motivos_v11.csv quando concluídos).
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
ROUND14 = ROOT / "data/research/round14"
NEW = ROOT / "data/audits/revisao_exclusoes_v9_20261004/universo_inicial/exclusoes_historico_injustificadas.csv"
REFERENCE = ROOT / "data/research/round5/companies_reference.parquet"
LIMIT = "filing_date_from_stored_CVM_metadata_not_reference_date; no_intraday_timestamp; no_missing_versions_reconstruction"
REASON = {"already_meets_with_2011_2024_sources": ("recovered_round15_dfp_count", "historico_corrigido",
                                                   "Correção comprovada: a aba omitiu os DFP de 2011 e de 2020; pela contagem oficial a companhia já tinha 5 anos de ITR e de DFP entre 2011 e 2024."),
          "now_meets_including_2025": ("recovered_round15_harvest_2025", "safra_2025",
                                       "Mudança de critério aprovada (plano v11, D2): passa na regra escrita (2011-2025) com o ITR e, em 4 casos, o DFP de 2025.")}


def years(text):
    return sorted(str(int(y)) for y in json.loads(text)) if text else []


def main():
    sel = pl.read_parquet(ROUND14 / "selecao_335.parquet")
    uni = pl.read_parquet(ROUND14 / "universo_v9.parquet")
    new = pl.read_csv(NEW, infer_schema_length=0).with_columns(("BR_CVM_" + pl.col("codigo_cvm").str.zfill(6)).alias("company_id"))
    ref = pl.read_parquet(REFERENCE).select("internal_company_id", "external_company_id", "nome_empresarial", "cnpj_digits", "codigo_cvm") \
        .rename({"internal_company_id": "company_id"}).unique("company_id")
    assert new.height == 32 and not set(new["company_id"]) & set(sel["company_id"]) and not set(new["company_id"]) & set(uni["company_id"])
    released = pl.concat([pl.read_parquet(p, columns=["company_id", "document_type", "reference_date", "filing_date"])
                          for p in sorted(O.glob("contabil_*/accounting_released/*.parquet"))]).unique()
    rows = []
    for r in new.iter_rows(named=True):
        itr, dfp = years(r["original_dre_itr_years"]), years(r["original_dre_dfp_years"])
        inside = lambda ys: [y for y in ys if "2011" <= y <= "2025"]
        if len(inside(itr)) < 5 or len(inside(dfp)) < 5:
            raise ValueError(f"{r['company_id']}: não passa na regra pela contagem oficial")
        mine = released.filter((pl.col("company_id") == r["company_id"]) & pl.col("reference_date").is_between(pl.lit("2011-01-01"), pl.lit("2025-12-31")))
        got = {t: sorted({d[:4] for d in mine.filter(pl.col("document_type") == t)["reference_date"].to_list()}) for t in ["ITR", "DFP"]}
        if len(got["ITR"]) < 5 or len(got["DFP"]) < 5:
            raise ValueError(f"{r['company_id']}: as linhas extraídas não confirmam a regra ({got})")
        periods = mine.select("reference_date", "document_type", "filing_date").unique(["reference_date", "document_type"])
        code, kind, text = REASON[r["history_change_type"]]
        rows.append(dict(company_id=r["company_id"], itr_years=inside(itr), dfp_years=inside(dfp), minimum_history_met=True, company_identity="confirmed",
                         instrument_identity="curated_intervals_only", restricted_accounts_versions=0, price_coverage="within_declared_intervals",
                         dated_original_periods=int(periods["filing_date"].is_not_null().sum()), original_periods=periods.height,
                         disclosure_limit=LIMIT, included=True, reasons=[code], review_class=kind, review_reason=text,
                         motivo_original=r["motivo_exclusao"], anos_itr_aba=r["itr_anos_com_dados"], anos_dfp_aba=r["dfp_anos_com_dados"],
                         anos_itr_extraidos=",".join(got["ITR"]), anos_dfp_extraidos=",".join(got["DFP"])))
    add = pl.DataFrame(rows, infer_schema_length=None).join(ref, on="company_id", how="left").rename({"nome_empresarial": "name"})
    if add["external_company_id"].null_count() or add["cnpj_digits"].null_count():
        raise ValueError("companhia nova sem identidade na referência")
    sel_new = add.select(sel.columns).cast(sel.schema)
    selection = pl.concat([sel, sel_new])
    uni_new = add.with_columns(pl.lit("incluir").alias("review_decision"), pl.lit(None, pl.String).alias("reliable_start"),
                               pl.lit(None, pl.String).alias("reliable_end"), pl.lit(False).alias("recovered"))
    universe = pl.concat([uni.with_columns(pl.lit(False).alias("new_v11"), pl.lit(None, pl.String).alias("review_round15")),
                          uni_new.select(uni.columns).cast(uni.schema).with_columns(pl.lit(True).alias("new_v11"),
                                                                                     uni_new["review_class"].alias("review_round15"))])
    for frame, name in [(selection, "selecao_v11.parquet"), (universe, "universo_v11.parquet")]:
        if frame["company_id"].is_duplicated().any():
            raise ValueError(f"{name}: companhia repetida")
        frame.write_parquet(O / name)
    add.select("company_id", "codigo_cvm", "name", "motivo_original", "anos_itr_aba", "anos_dfp_aba", "itr_years", "dfp_years",
               "anos_itr_extraidos", "anos_dfp_extraidos", "review_class", "review_reason").with_columns(
        pl.col("itr_years").list.join(","), pl.col("dfp_years").list.join(",")).sort("review_class", "company_id").write_csv(O / "motivos_v11.csv")
    manifest = {"selecao": selection.height, "universo": universe.height, "novas": add.height,
                "por_classe": add.group_by("review_class").len().sort("review_class").to_dicts(),
                "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [ROUND14 / "selecao_335.parquet", ROUND14 / "universo_v9.parquet", NEW, REFERENCE]},
                "outputs": {n: compute_file_sha256(O / n) for n in ["selecao_v11.parquet", "universo_v11.parquet", "motivos_v11.csv"]},
                "code": compute_file_sha256(Path(__file__))}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: manifest[k] for k in ["selecao", "universo", "novas", "por_classe"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
