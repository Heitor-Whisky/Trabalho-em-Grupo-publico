"""Trava da base v15.3 contra a v15.2: só muda o que a correção de escala da capitalização v15.3 explica.

Executar da raiz, depois da base v15.3: python data/audits/didatico_v15_3_20261027/trava_v15_3.py
As linhas da formação com valor de mercado alterado vêm do manifesto da formação v15.3 (alteradas: companhia, data e potência k, com o
valor dividido por 10^k). Nas tabelas da entrega com chave por linha (base_principal, base_gretl, estado_empresa_data) e nos limites de
winsorização, confere:
- as mesmas chaves (company_id, formation_date) nas duas versões, sem duplicata, e as mesmas colunas;
- as linhas da base alcançadas são exatamente as 8 esperadas; nelas, e só nelas, market_value muda pelo fator exato (dividido por 10^k),
  ln_me cai k·ln 10, bm é multiplicado por 10^k e capitalizacao_corrigida passa a verdadeira (no Gretl: market_value, ln_me, bm, cap_fixed,
  conferidos contra a base v15.3);
- bm_winsor e bm_winsor_w25 (bm_w no Gretl) só mudam nas datas com linha da formação alterada (os limites são por data, sobre a
  população elegível da formação, que inclui linhas fora da base); nos limites, só as linhas de bm dessas datas;
- todas as outras células idênticas (nulos iguais, números com tolerância relativa de 1e-12).
Compara também o dicionário (só as quatro entradas reescritas), os cenários de sensibilidade (só sem_capitalizacao_corrigida, com 8 linhas
a menos) e o portão de qualidade (escala_valor_mercado sem quebra na v15.3; 7 quebras na v15.2). Falha com qualquer outra diferença.
Saída: trava_v15_3.json nesta pasta.
"""
import json
import math
import sys
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256
from marketdata.validation.research_gate import market_value_scale_breaks

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/exports/mestrado_didatico_v15_2_20261026"
B = ROOT / "data/exports/mestrado_didatico_v15_3_20261027"
FORMATION = ROOT / "data/audits/formacao_v15_3_20261027/resultado/manifest.json"
FK = ["company_id", "formation_date"]
EXPECTED_BASE = {"BR_CVM_024953|2021-03-31", "BR_CVM_025038|2021-03-31", "BR_CVM_025046|2021-03-31", "BR_CVM_025330|2021-12-31",
                 "BR_CVM_025330|2022-03-31", "BR_CVM_026000|2022-03-31", "BR_CVM_027707|2025-12-31", "BR_CVM_027707|2026-03-31"}
BREAKS_V15_2 = 7
# coluna -> onde pode mudar: "linhas" (as linhas alcançadas, com a regra de cada coluna) ou "datas" (as datas com linha alterada)
ALLOWED = {"base_principal.parquet": {"market_value": "linhas", "ln_me": "linhas", "bm": "linhas", "capitalizacao_corrigida": "linhas",
                                      "bm_winsor": "datas", "bm_winsor_w25": "datas"},
           "base_gretl.csv": {"market_value": "linhas", "ln_me": "linhas", "bm": "linhas", "cap_fixed": "linhas", "bm_w": "datas", "bm_w25": "datas"},
           "estado_empresa_data.parquet": {}}
GRETL = {"market_value": "market_value", "ln_me": "ln_me", "bm": "bm", "cap_fixed": "capitalizacao_corrigida", "bm_w": "bm_winsor",
         "bm_w25": "bm_winsor_w25"}
DICTIONARY_CHANGES = {"ln_me", "market_value", "bm", "capitalizacao_corrigida"}
SCENARIO = "sem_capitalizacao_corrigida"
LN10 = math.log(10)


def read(p):
    return pl.read_csv(p, infer_schema_length=0) if p.suffix == ".csv" else pl.read_parquet(p)


def day(c):
    return pl.col(c).cast(pl.String).str.slice(0, 10)


def changed(a, b, c):
    """Mask (on the joined frame) of the cells of column c that differ between the two versions."""
    x, y = pl.col(c), pl.col(c + "__b")
    if a.schema[c] != b.schema[c]:
        x, y = x.cast(pl.String), y.cast(pl.String)
    d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
    if a.schema[c] in (pl.Float64, pl.Float32) and a.schema[c] == b.schema[c]:
        d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False)
    return d


def rule(c, j):
    """Rows of the joined frame (the reached ones) where column c does not follow the scale correction."""
    k = pl.col("k").cast(pl.Float64)
    num = lambda s: pl.col(s).cast(pl.Float64, strict=False)
    if c == "market_value":
        bad = ((num("market_value__b") * 10 ** k / num("market_value")) - 1).abs() > 1e-9
    elif c == "ln_me":
        bad = (num("ln_me__b") - (num("ln_me") - k * LN10)).abs() > 1e-9
    elif c == "bm":
        bad = pl.when(num("bm").is_null()).then(num("bm__b").is_not_null()).otherwise(((num("bm__b") / (num("bm") * 10 ** k)) - 1).abs() > 1e-9)
    else:  # capitalizacao_corrigida / cap_fixed
        bad = ~pl.col(c + "__b").cast(pl.String).str.to_lowercase().is_in(["true", "1"])
    return j.filter(bad.fill_null(True))


def compare(name, reached, dates, base_b=None):
    a, b = read(A / name), read(B / name)
    if "formation_date" in a.columns:
        a, b = a.with_columns(day("formation_date").alias("_fd")), b.with_columns(day("formation_date").alias("_fd"))
    key = ["company_id", "_fd"]
    out = {"linhas": {"v15_2": a.height, "v15_3": b.height}, "companhias": {"v15_2": a["company_id"].n_unique(), "v15_3": b["company_id"].n_unique()},
           "chaves_so_numa": a.select(key).join(b.select(key), on=key, how="anti").height + b.select(key).join(a.select(key), on=key, how="anti").height,
           "duplicadas": int(b.select(key).is_duplicated().sum()),
           "colunas_novas": sorted(set(b.columns) - set(a.columns)), "colunas_ausentes": sorted(set(a.columns) - set(b.columns))}
    j = (a.join(b, on=key, suffix="__b", how="inner")
         .join(reached.select("company_id", pl.col("formation_date").alias("_fd"), "k"), on=key, how="left")
         .with_columns(pl.col("k").is_not_null().alias("_alcancada"), pl.col("_fd").is_in(sorted(dates)).alias("_na_data")))
    allowed, diff, outside, broken = ALLOWED[name], {}, {}, {}
    for c in [c for c in a.columns if c in b.columns and c not in key + ["formation_date"]]:
        rows = j.filter(changed(a, b, c))
        if not rows.height:
            continue
        diff[c] = rows.height
        where = allowed.get(c)
        bad = rows if where is None else rows.filter(~pl.col("_alcancada")) if where == "linhas" else rows.filter(~pl.col("_na_data"))
        if bad.height:
            outside[c] = [f"{r[0]}|{r[1]}" for r in bad.select(key).head(10).rows()]
        if where == "linhas":
            wrong = rule(c, j.filter(pl.col("_alcancada")))
            if wrong.height:
                broken[c] = [f"{r[0]}|{r[1]}" for r in wrong.select(key).rows()]
    out["celulas_diferentes"] = diff
    out["fora_do_permitido"] = outside
    out["fora_da_regra_de_escala"] = broken
    if name == "base_principal.parquet":
        out["linhas_alcancadas"] = sorted(f"{r[0]}|{r[1]}" for r in j.filter(pl.col("_alcancada")).select(key).rows())
        out["linhas_alcancadas_esperadas"] = set(out["linhas_alcancadas"]) == EXPECTED_BASE
        out["datas_com_bm_winsor_alterado"] = sorted(set(j.filter(changed(a, b, "bm_winsor"))["_fd"])) if "bm_winsor" in diff else []
    if name == "base_gretl.csv" and base_b is not None:  # the changed Gretl cells carry the values of base v15.3
        g = j.select(key + [c + "__b" for c in GRETL if c in b.columns]).join(
            base_b.select(pl.col("company_id"), day("formation_date").alias("_fd"), *[pl.col(v) for c, v in GRETL.items() if c in b.columns]), on=key)
        mismatch = {}
        for c, v in GRETL.items():
            if c not in b.columns:
                continue
            x = pl.col(c + "__b").cast(pl.Float64, strict=False)
            y = pl.col(v).cast(pl.Int64).cast(pl.Float64) if base_b.schema[v] == pl.Boolean else pl.col(v).cast(pl.Float64)
            n = g.filter(x.is_not_null() & (((x - y).abs() > 1e-6 * (1 + y.abs())) | y.is_null())).height
            if n:
                mismatch[c] = n
        out["gretl_diferente_da_base_v15_3"] = mismatch
    out["ok"] = not (out["chaves_so_numa"] or out["duplicadas"] or out["colunas_novas"] or out["colunas_ausentes"] or outside or broken
                     or out.get("gretl_diferente_da_base_v15_3") or out.get("linhas_alcancadas_esperadas") is False)
    return out


def limits(name, dates):
    a, b = read(A / name), read(B / name)
    key = ["variable", "signal_date", "scope", "population"]
    a, b = a.with_columns(day("signal_date")), b.with_columns(day("signal_date"))
    j = a.join(b, on=key, suffix="__b", how="inner")
    rows = j.filter(pl.any_horizontal([changed(a, b, c) for c in a.columns if c not in key and c in b.columns]))
    bad = rows.filter(~((pl.col("variable") == "bm") & pl.col("signal_date").is_in(sorted(dates))))
    out = {"linhas": {"v15_2": a.height, "v15_3": b.height},
           "chaves_so_numa": a.select(key).join(b.select(key), on=key, how="anti").height + b.select(key).join(a.select(key), on=key, how="anti").height,
           "colunas_iguais": a.columns == b.columns, "linhas_alteradas": rows.height,
           "alteradas": sorted(f"{r[0]}|{r[1]}" for r in rows.select("variable", "signal_date").unique().rows()),
           "fora_do_permitido": [f"{r[0]}|{r[1]}" for r in bad.select("variable", "signal_date").head(10).rows()]}
    out["ok"] = not (out["chaves_so_numa"] or not out["colunas_iguais"] or out["fora_do_permitido"])
    return out


def main():
    formation = json.loads(FORMATION.read_text("utf8"))
    reached = pl.DataFrame(formation["alteradas"]).select("company_id", day("formation_date").alias("formation_date"), pl.col("k").cast(pl.Int64))
    dates = set(reached["formation_date"])
    base_b = read(B / "base_principal.parquet")
    res = {"formacao_v15_3": {"linhas_alteradas": reached.height, "companhias": reached["company_id"].n_unique(), "datas": len(dates)}}
    for name in ALLOWED:
        res[name] = compare(name, reached, dates, base_b)
    for p in sorted(A.glob("limites_winsorizacao*.parquet")):
        res[p.name] = limits(p.name, dates) if (B / p.name).exists() else {"ok": False, "ausente_na_v15_3": True}
    da, db = (read(p / "dicionario.csv") for p in (A, B))
    alt = da.join(db, on="variable", suffix="__b").filter(
        pl.any_horizontal([(pl.col(c).fill_null("") != pl.col(c + "__b").fill_null("")) for c in ("definition", "formula", "unit", "limitation", "gretl_name")]))
    res["dicionario"] = {"entradas": {"v15_2": da.height, "v15_3": db.height}, "novas": sorted(set(db["variable"]) - set(da["variable"])),
                         "retiradas": sorted(set(da["variable"]) - set(db["variable"])), "alteradas": sorted(alt["variable"].to_list())}
    res["dicionario"]["ok"] = (not res["dicionario"]["novas"] and not res["dicionario"]["retiradas"]
                               and set(res["dicionario"]["alteradas"]) == DICTIONARY_CHANGES)
    sa, sb = (read(p / "sensibilidade.csv") for p in (A, B))
    col = sa.columns[0]
    common = sa.join(sb, on=col, suffix="__b")
    different = common.filter(pl.any_horizontal([pl.col(c).fill_null("") != pl.col(c + "__b").fill_null("") for c in sa.columns if c != col]))
    target = common.filter(pl.col(col) == SCENARIO)
    res["cenarios"] = {"v15_2": sa.height, "v15_3": sb.height, "novos": sorted(set(sb[col]) - set(sa[col])), "retirados": sorted(set(sa[col]) - set(sb[col])),
                       "comuns_diferentes": sorted(different[col].to_list()),
                       SCENARIO: {"v15_2": int(target["observations"][0]), "v15_3": int(target["observations__b"][0])}}
    res["cenarios"]["ok"] = (not res["cenarios"]["novos"] and not res["cenarios"]["retirados"] and set(res["cenarios"]["comuns_diferentes"]) <= {SCENARIO}
                             and res["cenarios"][SCENARIO]["v15_2"] - res["cenarios"][SCENARIO]["v15_3"] == len(EXPECTED_BASE))
    gate = {c["checagem"]: c for c in json.loads((B / "qualidade/qualidade.json").read_text("utf8"))["checagens"]["base"]}.get("escala_valor_mercado")
    before = market_value_scale_breaks(read(A / "base_principal.parquet").to_pandas()).height
    after = market_value_scale_breaks(base_b.to_pandas()).height
    res["escala_valor_mercado"] = {"quebras_v15_2": before, "quebras_v15_3": after, "portao_v15_3": gate and {k: gate[k] for k in ("situacao", "quebras")}}
    res["escala_valor_mercado"]["ok"] = before == BREAKS_V15_2 and after == 0 and bool(gate) and gate["situacao"] == "ok"
    res["tudo_ok"] = all(v["ok"] for v in res.values() if isinstance(v, dict) and "ok" in v)
    res["code_sha256"] = compute_file_sha256(Path(__file__))
    (O / "trava_v15_3.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False, default=str))
    if not res["tudo_ok"]:
        sys.exit("a v15.3 difere da v15.2 além da correção de escala, do dicionário e do cenário esperados (trava_v15_3.json)")


if __name__ == "__main__":
    main()
