"""Trava da base v11.2 contra a base v11.1: toda diferença tem de vir de uma causa da revisão v11.2.

Executar da raiz: python data/audits/didatico_v11_2_20261005/trava_v11_2.py
Compara data/exports/mestrado_didatico_v11_2_20261005/base_principal.parquet com data/exports/mestrado_didatico_v11_1_20261004 por
(company_id, formation_date). Causas das linhas que entram ou saem (a primeira que se aplica):
- companhia_nova_e21: a Smiles S.A. original (BR_CVM_023140), que só tem chaves novas;
- conversao_e20: companhia com conversão de PN em ON ligada pelo E20 (liquidez da ON medida na PN depois da troca; data/audits/
  formacao_v11_2_20261005/sucessoes_liquidez_v11_2.csv, linhas successor_listed_before = true), da janela que atravessa a troca (formação
  até 92 dias antes) a dois anos depois dela;
- correcao_v11_2: janela corrigida ou suspensa por um tema da v11.2 (E20, E21, E16c; retornos/decisoes_retorno_v11_2.csv);
- maturacao: uma data anterior da companhia mudou de estado (utilizável, papel elegível ou elegível na formação), efeito em cascata;
- sem_causa: falha da trava.
Nas linhas comuns, as colunas originais (não winsorizadas) que mudam: explicadas pelas mesmas causas; as colunas de alerta de janela
(ALERT_COLUMNS) também pelas janelas refeitas e pelas correções novas (alertas/janelas_refeitas_v11_2.csv); occurrence_start muda por
construção nas companhias com conversão ligada. Colunas novas da v11.2 (marcas por linha e new_v11_2) não entram na comparação.
Saídas: trava_v11_2.json e trava_v11_2_linhas.csv na pasta da base v11.2.
"""
import json
from datetime import date, timedelta
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
A = ROOT / "data/exports/mestrado_didatico_v11_1_20261004"
B = ROOT / "data/exports/mestrado_didatico_v11_2_20261005"
REV = ROOT / "data/audits/revisao_v11_2_20261005"
SMILES = "BR_CVM_023140"
KEY = ["company_id", "formation_date"]
NEW_THEMES = {"E20_conversoes_pn_on", "E21_smiles_sa", "E16c_janelas_novas_instrumentos"}
ALERT_COLUMNS = {"return_cross_check", "janela_com_alerta", "subscricao_banda_maior_1pp", "restituicao_capital_na_janela", "provento_repetido_na_janela",
                 "ret_alt_prov_rep_pct", "marca_x_sem_fator_na_janela", "situacao_especial_na_janela", "dias_situacao_especial", "bdi58_na_janela"}
BY_CONSTRUCTION = {"volume_basis"}
SUCCESSION_COLUMNS = {"occurrence_start"}  # successor occurrence starts at the predecessor's validity (liquidity_from)


def day(frame):
    return frame.with_columns(pl.col("formation_date").cast(pl.Date))


def keys(path, **filters):
    f = pl.read_csv(path, infer_schema_length=0)
    for c, values in filters.items():
        f = f.filter(pl.col(c).is_in(sorted(values)))
    return set(zip(f["company_id"].to_list(), [d[:10] for d in f["formation_date"].to_list()]))


def main():
    a, b = day(pl.read_parquet(A / "base_principal.parquet")), day(pl.read_parquet(B / "base_principal.parquet"))
    sa, sb = day(pl.read_parquet(A / "estado_empresa_data.parquet")), day(pl.read_parquet(B / "estado_empresa_data.parquet"))
    conversions = pl.read_csv(ROOT / "data/audits/formacao_v11_2_20261005/sucessoes_liquidez_v11_2.csv", infer_schema_length=0).filter(
        pl.col("successor_listed_before") == "true")
    succession = {r["company_id"]: date.fromisoformat(r["succession_date"]) for r in conversions.iter_rows(named=True)}
    corrected = keys(REV / "retornos/decisoes_retorno_v11_2.csv", fonte=NEW_THEMES)
    alert_windows = keys(REV / "alertas/janelas_refeitas_v11_2.csv") | corrected
    states = ["accounting_usable", "security_eligible", "formation_eligible"]
    became = (sa.select(KEY + [pl.col(c).alias(c + "_a") for c in states]).join(sb.select(KEY + [pl.col(c).alias(c + "_b") for c in states]), on=KEY, how="full",
                                                                                  coalesce=True)
              .filter(pl.any_horizontal([pl.col(c + "_a").ne_missing(pl.col(c + "_b")) for c in states])).group_by("company_id")
              .agg(pl.col("formation_date").min().alias("_first_change")))

    def cause(r):
        k = (r["company_id"], str(r["formation_date"]))
        if r["company_id"] == SMILES:
            return "companhia_nova_e21"
        start = succession.get(r["company_id"])
        if start is not None and start - timedelta(days=92) <= r["formation_date"] <= start + timedelta(days=730):
            return "conversao_e20"
        if k in corrected:
            return "correcao_v11_2"
        if r["_first_change"] is not None and r["_first_change"] < r["formation_date"]:
            return "maturacao"
        return "sem_causa"

    added = b.join(a.select(KEY), on=KEY, how="anti").select(KEY).join(sa.select(KEY + [pl.col("primary_exclusion").alias("motivo_outro_lado")]), on=KEY, how="left")
    removed = a.join(b.select(KEY), on=KEY, how="anti").select(KEY).join(sb.select(KEY + [pl.col("primary_exclusion").alias("motivo_outro_lado")]), on=KEY, how="left")
    rows = []
    for side, frame in [("entra_na_v11_2", added), ("sai_na_v11_2", removed)]:
        for r in frame.join(became, on="company_id", how="left").iter_rows(named=True):
            rows.append(dict(company_id=r["company_id"], formation_date=r["formation_date"], lado=side, motivo_outro_lado=r["motivo_outro_lado"], causa=cause(r)))
    lines = pl.DataFrame(rows, schema={"company_id": pl.String, "formation_date": pl.Date, "lado": pl.String, "motivo_outro_lado": pl.String, "causa": pl.String})
    common = a.join(b, on=KEY, how="inner", suffix="__v11_1").join(became, on="company_id", how="left").with_columns(
        pl.struct(KEY + ["_first_change"]).map_elements(lambda s: cause(s) != "sem_causa", return_dtype=pl.Boolean).alias("_explained"),
        pl.struct(KEY).map_elements(lambda s: (s["company_id"], str(s["formation_date"])) in alert_windows, return_dtype=pl.Boolean).alias("_alert"))
    original = [c for c in a.columns if c not in KEY and "winsor" not in c and c + "__v11_1" in common.columns and not a.schema[c].is_nested()]
    changed = {}
    for c in original:
        diff = common.filter(pl.col(c).ne_missing(pl.col(c + "__v11_1")))
        if diff.height:
            ok = diff["_explained"] | (diff["_alert"] if c in ALERT_COLUMNS else False)
            if c in SUCCESSION_COLUMNS:
                ok = ok | diff["company_id"].is_in(sorted(succession))
            changed[c] = dict(linhas=diff.height, explicadas=int(ok.sum()), companhias=diff["company_id"].n_unique())
    unexplained_columns = {c: v for c, v in changed.items() if v["explicadas"] < v["linhas"] and c not in BY_CONSTRUCTION
                           and not c.startswith(("source_", "n_firm", "company_rows"))}
    summary = {"v11_1": {"linhas": a.height, "companhias": a["company_id"].n_unique()}, "v11_2": {"linhas": b.height, "companhias": b["company_id"].n_unique()},
               "entram": added.height, "saem": removed.height,
               "causas": {f"{r['lado']}:{r['causa']}": r["len"] for r in lines.group_by("lado", "causa").len().sort("lado", "causa").iter_rows(named=True)},
               "sem_causa": lines.filter(pl.col("causa") == "sem_causa").with_columns(pl.col("formation_date").cast(pl.String)).to_dicts(),
               "linhas_comuns": common.height, "colunas_novas": sorted(set(b.columns) - set(a.columns)), "colunas_retiradas": sorted(set(a.columns) - set(b.columns)),
               "colunas_originais_alteradas": changed, "colunas_com_linhas_sem_causa": unexplained_columns}
    lines.sort("lado", "causa", *KEY).write_csv(B / "trava_v11_2_linhas.csv")
    (B / "trava_v11_2.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "colunas_originais_alteradas"}, ensure_ascii=False, indent=1, default=str)[:6000])
    if summary["sem_causa"] or unexplained_columns:
        raise SystemExit("trava v11.2: diferença sem causa")


if __name__ == "__main__":
    main()
