"""Trava da base v12 contra a v11.4: cada linha que entra, sai ou muda tem causa classificada.

Executar da raiz, depois da base v12: python data/audits/didatico_v12_20261017/trava_v12.py
Compara base_principal de data/exports/mestrado_didatico_v12_20261017 com a de data/exports/mestrado_didatico_v11_4_20261016
(chave company_id, formation_date):
- linhas novas: companhia_nova (new_v12), correcao_v12 (janela com correção de retorno nova na v12: Eletropaulo 30/06/2018 e Contax
  31/12/2019), painel_v12 (companhia com mudança documentada no painel v12, release allowed_changes) ou maturacao (a contagem das quatro
  formações anteriores utilizáveis mudou pela mudança documentada de outra linha da companhia);
- linhas que saem: d1 (Ambev S.A. e IMC: as formações anteriores perderam o instrumento com o D1 e a maturação não fecha), painel_v12;
- linhas comuns, por coluna:
  - winsorizacao: cópias winsorizadas (_winsor, _winsor_w25) cujo valor original não mudou (os limites são por data e a população da
    data mudou com as companhias e linhas novas);
  - insumo_v12: identificação dos arquivos de preço (snapshot e sha256 do Yahoo v12, que contém o da v11 intacto), com o retorno igual;
  - contagem_da_companhia: contagens de linhas da companhia (company_rows_*), que mudam com as linhas que entram ou saem;
  - teste_provento_v12: provento_repetido_estado, pelo teste das janelas que a v11.4 não testara;
  - d1: occurrence_start e predecessor_ticker da Ambev S.A. e da IMC;
  - correcao_v12: janela cuja correção de retorno mudou na v12 (tipo, retorno ou evidência: Eletropaulo, Contax e as 10 do E03);
  - curadoria_saltos_v12: linha com alerta de comparabilidade novo da curadoria dos 56 saltos de ativo (comparabilidade/curadoria_saltos);
  - painel_v12: qualquer outra coluna, em companhia com mudança documentada no painel v12;
  - outra: o resto. Tem de ser zero.
Saídas: trava_v12.json e trava_v12_diferencas.csv (coluna, causa, células) nesta pasta.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/exports/mestrado_didatico_v11_4_20261016"
B = ROOT / "data/exports/mestrado_didatico_v12_20261017"
UNIVERSE = ROOT / "data/research/round17/universo_v12.parquet"
RELEASE = ROOT / "data/audits/v12_20261016/painel/release_panel_v12.json"
CORR_A = ROOT / "data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet"
CORR_B = ROOT / "data/audits/formacao_v12_20261017/correcoes_retorno_v12.parquet"
KEY = ["company_id", "formation_date"]
CURATED = ROOT / "data/audits/didatico_v12_20261017/comparabilidade/curadoria_saltos/alertas_curadoria_v12.csv"
D1 = {"BR_CVM_023264", "BR_CVM_023574"}
INPUT_COLUMNS = {"source_entry_snapshot", "source_exit_snapshot", "source_entry_chart_sha256", "source_exit_chart_sha256"}


def main():
    a, b = pl.read_parquet(A / "base_principal.parquet"), pl.read_parquet(B / "base_principal.parquet")
    new_ids = set(pl.read_parquet(UNIVERSE).filter(pl.col("new_v12"))["company_id"].to_list())
    documented = set(json.loads(RELEASE.read_text("utf8"))["allowed_changes"])
    corr_a, corr_b = pl.read_parquet(CORR_A), pl.read_parquet(CORR_B)
    new_corr = (corr_b.join(corr_a.select(KEY + ["correction_type"]), on=KEY, how="left", suffix="_a")
                .filter(pl.col("correction_type_a").is_null() | (pl.col("correction_type_a") != pl.col("correction_type")))
                .filter(pl.col("correction_type") != "suspend").select(KEY).with_columns(pl.col("formation_date").cast(pl.Datetime("ms"))))
    changed_corr = (corr_b.join(corr_a.select(KEY + ["correction_type", "return", "evidence"]), on=KEY, how="left", suffix="_a")
                    .filter(~pl.col("correction_type").eq_missing(pl.col("correction_type_a")) | ~pl.col("return").eq_missing(pl.col("return_a"))
                            | ~pl.col("evidence").eq_missing(pl.col("evidence_a"))).select(KEY).with_columns(pl.col("formation_date").cast(pl.Datetime("ms"))))
    curated = pl.read_csv(CURATED, infer_schema_length=0).select("company_id", pl.col("formation_date").str.to_datetime().cast(pl.Datetime("ms")))
    key = lambda df: set(map(tuple, df.select(KEY).rows()))
    corr_keys = key(new_corr)
    only_b, only_a = b.join(a, on=KEY, how="anti"), a.join(b, on=KEY, how="anti")

    def cause_added(c, d):
        if c in new_ids:
            return "companhia_nova"
        if (c, d) in corr_keys:
            return "correcao_v12"
        if c in documented:
            return "painel_v12"
        return "outra"
    added = only_b.select(KEY).with_columns(pl.struct(KEY).map_elements(lambda r: cause_added(r["company_id"], r["formation_date"]), return_dtype=pl.String).alias("causa"))
    removed = only_a.select(KEY).with_columns(pl.when(pl.col("company_id").is_in(sorted(D1))).then(pl.lit("d1"))
                                             .when(pl.col("company_id").is_in(sorted(documented))).then(pl.lit("painel_v12")).otherwise(pl.lit("outra")).alias("causa"))
    audit = pl.read_parquet(B / "observacoes_auditadas.parquet", columns=KEY + ["primary_exclusion"])
    removed = removed.join(audit.with_columns(pl.col("formation_date").cast(only_a.schema["formation_date"])), on=KEY, how="left")
    j = a.join(b, on=KEY, suffix="__b")
    rows = []
    for c in [x for x in a.columns if x in b.columns and x not in KEY]:
        d = j.filter(~pl.col(c).eq_missing(pl.col(c + "__b"))).select(KEY + [c, c + "__b"])
        if not d.height:
            continue
        original = c.split("_winsor")[0] if "_winsor" in c else None
        if original and original in a.columns:
            same = d.join(j.select(KEY + [original, original + "__b"]), on=KEY).filter(pl.col(original).eq_missing(pl.col(original + "__b")))
            rest = d.join(same.select(KEY), on=KEY, how="anti")
            if same.height:
                rows.append({"coluna": c, "causa": "winsorizacao", "celulas": same.height})
            d = rest
            if not d.height:
                continue
        if c in INPUT_COLUMNS:
            ok = d.join(j.select(KEY + ["return_raw", "return_raw__b"]), on=KEY).filter(pl.col("return_raw").eq_missing(pl.col("return_raw__b")))
            rows.append({"coluna": c, "causa": "insumo_v12" if ok.height == d.height else "outra", "celulas": d.height})
            continue
        if c.startswith("company_rows_"):
            rows.append({"coluna": c, "causa": "contagem_da_companhia", "celulas": d.height})
            continue
        if c == "provento_repetido_estado":
            rows.append({"coluna": c, "causa": "teste_provento_v12", "celulas": d.height})
            continue
        d = d.join(changed_corr.with_columns(pl.lit(True).alias("_corr")), on=KEY, how="left").join(
            curated.with_columns(pl.lit(True).alias("_cur")), on=KEY, how="left")
        labelled = d.with_columns(pl.when(pl.col("company_id").is_in(sorted(D1)) & pl.lit(c in {"occurrence_start", "predecessor_ticker"})).then(pl.lit("d1"))
                                  .when(pl.col("_corr").fill_null(False)).then(pl.lit("correcao_v12"))
                                  .when(pl.col("_cur").fill_null(False)).then(pl.lit("curadoria_saltos_v12"))
                                  .when(pl.col("company_id").is_in(sorted(documented))).then(pl.lit("painel_v12")).otherwise(pl.lit("outra")).alias("causa"))
        for cause, n in labelled.group_by("causa").len().iter_rows():
            rows.append({"coluna": c, "causa": cause, "celulas": n})
        if labelled.filter(pl.col("causa") == "outra").height:
            print(c, labelled.filter(pl.col("causa") == "outra").head(5))
    table = pl.DataFrame(rows, schema={"coluna": pl.String, "causa": pl.String, "celulas": pl.Int64}).sort("causa", "coluna")
    table.write_csv(O / "trava_v12_diferencas.csv")
    by = dict(table.group_by("causa").agg(pl.col("celulas").sum()).sort("causa").iter_rows())
    out = {"linhas_v11_4": a.height, "linhas_v12": b.height, "companhias_v11_4": a["company_id"].n_unique(), "companhias_v12": b["company_id"].n_unique(),
           "linhas_novas": dict(added.group_by("causa").len().sort("causa").iter_rows()),
           "linhas_novas_fora_das_companhias_novas": added.filter(pl.col("causa") != "companhia_nova").with_columns(pl.col("formation_date").cast(pl.Date).cast(pl.String)).to_dicts(),
           "linhas_que_saem": removed.with_columns(pl.col("formation_date").cast(pl.Date).cast(pl.String)).to_dicts(),
           "celulas_alteradas_por_causa": by, "colunas_com_outra": table.filter(pl.col("causa") == "outra")["coluna"].to_list(),
           "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A / "base_principal.parquet", B / "base_principal.parquet", RELEASE, CORR_A, CORR_B]},
           "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "trava_v12.json").write_text(json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in out.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))
    if by.get("outra") or "outra" in out["linhas_novas"] or removed.filter(pl.col("causa") == "outra").height:
        raise SystemExit("trava v11.4 → v12 com diferença sem causa")


if __name__ == "__main__":
    main()
