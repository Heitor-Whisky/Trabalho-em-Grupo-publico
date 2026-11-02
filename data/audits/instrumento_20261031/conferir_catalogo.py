"""Gabarito do catálogo de indicadores e dos múltiplos, por identidades que não dependem das fórmulas do catálogo.

Executar da raiz: python data/audits/instrumento_20261031/conferir_catalogo.py
1. EBITDA aproximado: igual a ebitda_ttm onde os dois existem;
2. DuPont: net_margin_ttm × asset_turnover_ttm × equity_multiplier = roe_total_ttm;
3. dívida: net_debt_identified = dívida financeira − caixa elegível, então net_debt_assets + eligible_cash/ativo = debt_assets;
4. caixa: fcf_margin = cfo_margin − capex_revenue; accruals_assets = roa_ttm − cfo_assets_ttm;
5. crescimento: assets_yoy usa o saldo anterior conhecido no corte, que pode ser o comparativo reapresentado pela DFP nova, e não o publicado um ano antes. Confere-se contra essa coluna, e conta-se à parte
   quantas companhias têm os dois saldos iguais;
6. múltiplos: 1/pvp = bm e ln(market_value) = ln_me da base; pl recalculado da coluna de lucro; EV/EBITDA contra valor de mercado e dívida lidos da base;
7. recálculo à mão em 6 companhias, com números do painel.
Outro release: --release <nome ou pasta com release.json> --saida <arquivo>. Um release sem base de formação (os vivos, até a renovação do mercado) não confere os múltiplos.
Saída: conferencia_catalogo.json. Falha com qualquer diferença acima da tolerância.
"""
import argparse
import json
import math
from pathlib import Path

import polars as pl

from marketdata.fundamentals import Fundamentals
from marketdata.fundamentals.release import ReleaseError

O = Path(__file__).resolve().parent
DATES = ["2013-12-31", "2017-06-30", "2020-12-31", "2024-12-31", "2026-03-31"]
FORMATIONS = ["2013-12-31", "2018-06-30", "2021-12-31", "2024-06-30", "2026-06-30"]
BASE = "data/exports/mestrado_didatico_v17_20261030/observacoes_auditadas.parquet"
SAMPLE = ["PETR4", "VALE3", "WEGE3", "MGLU3", "ABEV3", "SBSP3"]
TOLERANCE = 1e-9


def gap(a, b):
    both = pl.DataFrame({"a": a, "b": b}, schema={"a": pl.Float64, "b": pl.Float64}).drop_nulls()
    if both.is_empty():
        return 0, 0.0
    return both.height, float(((both["a"] - both["b"]).abs() / (1 + both["b"].abs())).max())


def identities(f):
    out = {}
    wanted = ["ebitda_approx_ttm", "ebitda_ttm", "net_margin_ttm", "asset_turnover_ttm", "equity_multiplier", "roe_total_ttm", "debt_assets", "net_debt_assets", "eligible_cash", "assets", "fcf_margin", "cfo_margin", "capex_revenue",
              "accruals_assets", "roa_ttm", "cfo_assets_ttm", "revenue_ttm"]
    for day in DATES:
        c = f.cross_section(wanted, reference=day).data
        checks = {"ebitda": (c["ebitda_approx_ttm"], c["ebitda_ttm"]), "dupont": (c["net_margin_ttm"] * c["asset_turnover_ttm"] * c["equity_multiplier"], c["roe_total_ttm"]),
                  "divida": (c["net_debt_assets"] + c["eligible_cash"] / c["assets"], c["debt_assets"]), "caixa": (c["cfo_margin"] - c["capex_revenue"], c["fcf_margin"]), "accruals": (c["accruals_assets"], c["roa_ttm"] - c["cfo_assets_ttm"])}
        out[day] = {k: gap(*v) for k, v in checks.items()}
    return out


def growth(f):
    day, before = "2024-12-31", "2023-12-31"
    now = f.cross_section(["assets_yoy", "assets", "assets_prior_year_at_current_cutoff"], reference=day).data
    past = f.cross_section(["assets"], reference=before).data.select("company_id", pl.col("assets").alias("publicado"))
    joined = now.join(past, on="company_id").filter((pl.col("assets_prior_year_at_current_cutoff") > 0) & pl.col("publicado").is_not_null())
    counted = {"comparativo_igual_ao_publicado": joined.filter(((pl.col("assets_prior_year_at_current_cutoff") / pl.col("publicado") - 1).abs()) < 1e-9).height, "companhias": joined.height}
    return gap(joined["assets_yoy"], joined["assets"] / joined["assets_prior_year_at_current_cutoff"] - 1), counted


def multiples(f):
    out = {}
    for day in FORMATIONS:
        m = f.multiples(day).data
        base = (pl.scan_parquet(BASE).filter(pl.col("formation_date") == pl.lit(day).str.to_datetime()).select("company_id", "bm", "ln_me", pl.col("market_value").alias("mv"), pl.col("net_income_owners_ttm").alias("lucro"), pl.col("net_debt_identified").alias("dl"), "ebit_ttm", "dda_dva_ttm").collect())
        j = m.join(base, on="company_id", how="left").with_columns(pl.col("pvp").replace([float("inf")], None))
        ev_ebitda = ((j["mv"] + j["dl"]) / (j["ebit_ttm"] + j["dda_dva_ttm"])).to_frame("x").with_columns(pl.when(pl.col("x").is_finite()).then("x")).to_series()
        positive = (j["ebit_ttm"] + j["dda_dva_ttm"]) > 0
        out[day] = {"linhas": m.height, "pvp": gap(1 / j["pvp"], j["bm"]), "ln_me": gap(j["market_value"].log(), j["ln_me"]), "pl": gap(j["pl"], (j["mv"] / j["lucro"]).zip_with(j["lucro"] > 0, pl.Series([None] * j.height, dtype=pl.Float64))),
                    "ev_ebitda": gap(j["ev_ebitda"], ev_ebitda.zip_with(positive.fill_null(False), pl.Series([None] * j.height, dtype=pl.Float64))), "extremos": int(((j["pl"] > 1000) | (j["ev_ebitda"] > 1000)).sum())}
    return out


def by_hand(f):
    out = {}
    for symbol in SAMPLE:
        day = "2024-12-31"
        raw = {c: f.value(symbol, c, reference=day).value for c in ("ebit_ttm", "dda_dva_ttm", "revenue_ttm", "financial_debt_identified", "assets", "cash", "debt_short", "net_income_owners_ttm", "equity_controlling_average")}
        hand = {"ebitda_approx_margin": (raw["ebit_ttm"] + raw["dda_dva_ttm"]) / raw["revenue_ttm"], "debt_assets": raw["financial_debt_identified"] / raw["assets"], "cash_short_debt": raw["cash"] / raw["debt_short"] if raw["debt_short"] else None,
                "roe_owners_ttm": raw["net_income_owners_ttm"] / raw["equity_controlling_average"] if raw["equity_controlling_average"] and raw["equity_controlling_average"] > 0 else None}
        read = {k: f.value(symbol, k, reference=day).value for k in hand}
        out[symbol] = {k: {"catalogo": read[k], "mao": hand[k], "ok": read[k] == hand[k] or (read[k] is not None and hand[k] is not None and math.isclose(read[k], hand[k], rel_tol=1e-12))} for k in hand}
    return out


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", default="v17")
    parser.add_argument("--saida", type=Path, default=O / "conferencia_catalogo.json")
    args = parser.parse_args(argv)
    f = Fundamentals(args.release)
    yoy, restated = growth(f)
    try:
        f.release.path("formation_rows")
        found = multiples(f)
    except ReleaseError:
        found = {}
    result = {"release": f.release.name, "indicadores": len(f.indicators), "identidades": identities(f), "crescimento": yoy, "comparativo": restated, "multiplos": found, "a_mao": by_hand(f)}
    pairs = [v for d in result["identidades"].values() for v in d.values()] + [yoy] + [v for d in result["multiplos"].values() for k, v in d.items() if isinstance(v, tuple)]
    hand = all(x["ok"] for s in result["a_mao"].values() for x in s.values())
    result["pares_conferidos"] = sum(n for n, _ in pairs)
    result["maior_diferenca_relativa"] = max(d for _, d in pairs)
    result["tudo_ok"] = result["maior_diferenca_relativa"] < TOLERANCE and hand
    args.saida.write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k != "a_mao"}, ensure_ascii=False, default=str))
    print(json.dumps(result["a_mao"], ensure_ascii=False)[:900])
    if not result["tudo_ok"]:
        raise SystemExit("o catálogo não bate com as identidades")


if __name__ == "__main__":
    main()
