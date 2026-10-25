"""Trava da base v15 contra a v14.1: relatório de mudanças (linhas que entram e saem, colunas alteradas), com falha só estrutural.

Executar da raiz, depois da base v15: python data/audits/didatico_v15_20261025/trava_v15.py
Compara base_principal das duas entregas na chave company_id, formation_date. Diferente da trava v14 -> v14.1, linhas podem entrar e
sair: mudam o painel contábil (versões originais do RAD no PIT, curadoria documental, DFP 2026), a formação (regras B1-B11, séries B3
v15, capitalização da Azul) e as regras. Por linha que entra ou sai, o estado nas duas entregas (estado_empresa_data.parquet:
primary_exclusion, referência, seleção, retorno); a causa é a primeira exclusão na entrega em que a linha não está. Por coluna das
linhas comuns, as células alteradas, agrupadas como na v14.1:
- proveniencia_formacao_v15: source_* (arquivos da formação v15);
- limites_de_winsorizacao_por_data: cópias winsorizadas;
- conjuntos_e_contagens: complete_* e contagens por companhia;
- painel_contabil_v15: as demais, quando todas as células estão nas companhias com mudança documentada no release-panel v15;
- formacao_ou_painel_v15: as demais com alguma célula fora delas (regras e séries da formação v15; informativo, não falha).
Falha só por problema estrutural: chave duplicada, chave nula, ou coluna da v14.1 ausente na v15 (fora das exclusivas dos critérios
anteriores, RETIRED: nenhuma coluna da base principal da v14.1 é exclusiva desse cenário, que só existia em sensibilidade.csv).
Coluna nova esperada: capitalizacao_quantidade_documental.
Saídas: trava_v15.json, trava_v15_diferencas.csv e trava_v15_linhas.csv.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
DA = ROOT / "data/exports/mestrado_didatico_v14_1_20261019"
DB = ROOT / "data/exports/mestrado_didatico_v15_20261025"
A, B = DA / "base_principal.parquet", DB / "base_principal.parquet"
SA, SB = DA / "estado_empresa_data.parquet", DB / "estado_empresa_data.parquet"
RELEASE = ROOT / "data/audits/v15_20261024/painel/release_panel_v15.json"
KEY = ["company_id", "formation_date"]
NEW = {"capitalizacao_quantidade_documental"}
RETIRED = set()
COUNTS = {"prior_eligible_formations", "company_rows_main", "company_rows_common"}
STATE = ["primary_exclusion", "reference_date", "selection_reason", "return_status_3m"]


def differs(x, y, dtype):
    d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
    if dtype in (pl.Float64, pl.Float32):
        d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False)
    return d


def state(path, label):
    s = pl.read_parquet(path, columns=KEY + STATE).with_columns(pl.col("formation_date").cast(pl.Date))
    return s.rename({c: f"{c}_{label}" for c in STATE})


def main():
    a, b = (pl.read_parquet(p).with_columns(pl.col("formation_date").cast(pl.Date)) for p in (A, B))
    problems = {"chaves_duplicadas": {k: int(t.select(KEY).is_duplicated().sum()) for k, t in (("v14_1", a), ("v15", b))},
                "chaves_nulas": {k: int(t.select(pl.any_horizontal(pl.col(KEY).is_null())).to_series().sum()) for k, t in (("v14_1", a), ("v15", b))},
                "colunas_ausentes": sorted(set(a.columns) - set(b.columns) - RETIRED)}
    structural = any(problems["chaves_duplicadas"].values()) or any(problems["chaves_nulas"].values()) or problems["colunas_ausentes"]
    allowed = list(json.loads(RELEASE.read_text("utf8"))["allowed_changes"])
    sa, sb = state(SA, "v14_1"), state(SB, "v15")
    new_rows = b.join(a, on=KEY, how="anti").select(KEY).with_columns(pl.lit("entra").alias("sentido"))
    out_rows = a.join(b, on=KEY, how="anti").select(KEY).with_columns(pl.lit("sai").alias("sentido"))
    moved = (pl.concat([new_rows, out_rows]).join(sa, on=KEY, how="left").join(sb, on=KEY, how="left")
             .with_columns(pl.when(pl.col("sentido") == "entra")
                           .then(pl.concat_str(pl.lit("v14_1:"), pl.col("primary_exclusion_v14_1").fill_null("sem_estado")))
                           .otherwise(pl.concat_str(pl.lit("v15:"), pl.col("primary_exclusion_v15").fill_null("sem_estado"))).alias("causa"),
                           (pl.col("reference_date_v14_1") != pl.col("reference_date_v15")).fill_null(True).alias("referencia_mudou"),
                           pl.col("company_id").is_in(allowed).alias("companhia_com_mudanca_contabil_documentada"))
             .sort("sentido", "company_id", "formation_date"))
    moved.with_columns(pl.col("formation_date").cast(pl.String)).write_csv(O / "trava_v15_linhas.csv")
    j = a.join(b, on=KEY, suffix="__b")
    table, types = [], []
    for c in [c for c in a.columns if c not in KEY and c in b.columns]:
        x, y, dtype = pl.col(c), pl.col(c + "__b"), a.schema[c]
        if a.schema[c] != b.schema[c]:
            types.append({"coluna": c, "v14_1": str(a.schema[c]), "v15": str(b.schema[c])})
            x, y, dtype = x.cast(pl.String), y.cast(pl.String), pl.String
        hit = j.filter(differs(x, y, dtype))
        if not hit.height:
            continue
        outside = hit.filter(~pl.col("company_id").is_in(allowed)).height
        if c.startswith("source_"):
            cause = "proveniencia_formacao_v15"
        elif "winsor" in c:
            cause = "limites_de_winsorizacao_por_data"
        elif c in COUNTS or c.startswith("complete_"):
            cause = "conjuntos_e_contagens"
        else:
            cause = "painel_contabil_v15" if not outside else "formacao_ou_painel_v15"
        table.append({"coluna": c, "causa": cause, "celulas": hit.height, "companhias": hit["company_id"].n_unique(),
                      "celulas_fora_das_companhias_documentadas": outside})
    diff = pl.DataFrame(table, schema={"coluna": pl.String, "causa": pl.String, "celulas": pl.Int64, "companhias": pl.Int64,
                                       "celulas_fora_das_companhias_documentadas": pl.Int64}).sort("celulas", descending=True)
    diff.write_csv(O / "trava_v15_diferencas.csv")
    sets = ["complete_basico", "complete_ampliado", "complete_mercado"]
    by = lambda t, s: dict(t.filter(pl.col("sentido") == s).group_by("causa").len().sort("len", descending=True).iter_rows())
    summary = {"linhas": {"v14_1": a.height, "v15": b.height, "novas": new_rows.height, "que_saem": out_rows.height, "comuns": j.height},
               "companhias": {"v14_1": a["company_id"].n_unique(), "v15": b["company_id"].n_unique(),
                              "novas": sorted(set(b["company_id"]) - set(a["company_id"])), "que_saem": sorted(set(a["company_id"]) - set(b["company_id"]))},
               "conjuntos": {k: {"v14_1": int(a[k].sum()), "v15": int(b[k].sum())} for k in sets},
               "novas_por_causa": by(moved, "entra"), "que_saem_por_causa": by(moved, "sai"),
               "linhas_que_saem": moved.filter(pl.col("sentido") == "sai").select(KEY + ["causa"]).with_columns(pl.col("formation_date").cast(pl.String)).to_dicts(),
               "linhas_com_referencia_mudada": int(moved["referencia_mudou"].sum()),
               "linhas_sem_causa": int(moved["causa"].str.ends_with("sem_estado").sum()),
               "celulas_por_causa": dict(diff.group_by("causa").agg(pl.col("celulas").sum()).sort("causa").iter_rows()),
               "colunas_alteradas": diff.height, "tipos_alterados": types,
               "colunas_novas": sorted(set(b.columns) - set(a.columns)), "colunas_novas_inesperadas": sorted(set(b.columns) - set(a.columns) - NEW),
               "colunas_retiradas": sorted(set(a.columns) & RETIRED),
               "marcas_novas": {c: int(b[c].sum()) for c in sorted(NEW) if c in b.columns},
               "colunas_fora_do_permitido": [],  # mesmo formato da trava v14.1 (a planilha lê esta chave); a v15 não tem lista de permitidas
               "problemas_estruturais": problems,
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A, B, SA, SB, RELEASE]}, "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "trava_v15.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs", "linhas_que_saem")}, ensure_ascii=False, indent=1, default=str))
    if structural:
        raise SystemExit(f"problema estrutural: {problems}")


if __name__ == "__main__":
    main()
