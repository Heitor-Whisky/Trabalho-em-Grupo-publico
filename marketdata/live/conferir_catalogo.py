"""O gabarito do catálogo de indicadores e dos múltiplos, sobre qualquer release, por identidades que não dependem das fórmulas do catálogo.

Levado de versionado/audits/instrumento_20261031/conferir_catalogo.py, que fica como registro da v17 e que a publicação ainda chama (marketdata/live/release.py). As
contas são as mesmas; as datas e a amostra vêm da parte ``catalogo`` de config/conferencias/<rodada>.json (marketdata/live/conferir_rodada.py).
1. EBITDA aproximado (EBIT mais a D&A da DVA): igual a ebitda_ttm (EBIT mais a D&A da DRE) mais a diferença entre as duas D&A, onde os dois existem, nas cinco datas (ebitda_pair); e, em todas as linhas
   do painel, as linhas em que os dois EBITDA diferem são contadas à parte, e a diferença tem de ser a das duas D&A. As duas D&A podem ler versões diferentes de um mesmo trimestre e diferir:
   na 014869 em 31/03/2026 (rodada 3 de 01/12/2026), o ITR do 1T26 mudou em R$ 1 mil o comparativo do 1T25 da DVA (182.783 para 182.782), e cada D&A usa uma versão. Comparar os dois EBITDA
   sem essa diferença acusaria a versão, não um erro de soma;
2. DuPont: net_margin_ttm × asset_turnover_ttm × equity_multiplier = roe_total_ttm; e os seis fatores, carga tributária, efeito das descontinuadas, carga financeira, ebit_margin_ttm, giro e
   multiplicador, também dão roe_total_ttm; a carga tributária é 1 − effective_tax_rate;
3. dívida: net_debt_identified = dívida financeira − caixa elegível, então net_debt_assets + eligible_cash/ativo = debt_assets;
4. caixa: fcf_margin = cfo_margin − capex_revenue; accruals_assets = roa_ttm − cfo_assets_ttm;
5. crescimento: assets_yoy usa o saldo anterior conhecido no corte, que pode ser o comparativo reapresentado pela DFP nova, e não o publicado um ano antes. Não há identidade independente da
   fórmula: refazer assets / saldo anterior − 1 repete o catálogo. Conta-se quantas companhias têm o saldo anterior igual ao publicado um ano antes, e nelas assets_yoy é conferido contra o ativo
   publicado na referência anterior, uma linha do painel que o catálogo não lê;
6. múltiplos: 1/pvp = bm e ln(market_value) = ln_me da base; pl recalculado da coluna de lucro; EV/EBITDA contra valor de mercado e dívida lidos da base. A base é a que o
   próprio release publica como formation_rows (na v17, a base da v17; num release vivo com base, a base viva, que pode ter correções que a v17 não tem);
7. recálculo à mão em 6 companhias, com números do painel.
Um release sem base de formação só passa se a configuração o declara em ``releases_sem_base``, e o relatório diz que os múltiplos ficaram sem conferir. Identidade sem
par nenhum reprova (``sem_conferencia``).
"""
import math

import polars as pl

from marketdata.fundamentals import Fundamentals
from marketdata.live.conferir_inicial import SemInsumo

TOLERANCE = 1e-9


def gap(a, b):
    both = pl.DataFrame({"a": a, "b": b}, schema={"a": pl.Float64, "b": pl.Float64}).drop_nulls()
    if both.is_empty():
        return 0, 0.0
    return both.height, float(((both["a"] - both["b"]).abs() / (1 + both["b"].abs())).max())


DISCLOSED = "ebitda_disclosed_ttm"  # o EBITDA que a companhia imprimiu; os releases de antes da Base 4.0 não o usam em ebitda_ttm


def has_disclosed(f):
    return DISCLOSED in f._panel().collect_schema().names()


def from_disclosed(c):
    """Linha em que ebitda_ttm é o número impresso pela companhia, porque não há D&A da DRE para somar: não é soma, e se confere contra o próprio número impresso."""
    none = pl.Series([False] * c.height, dtype=pl.Boolean)
    return none if DISCLOSED not in c.columns else (c["dda_income_ttm"].is_null() & (c["ebitda_ttm"] == c[DISCLOSED]).fill_null(False))


def ebitda_pair(c):
    """(EBITDA aproximado, ebitda_ttm + dda_dva_ttm − dda_income_ttm): iguais quando as duas somas estão certas, qualquer que seja a diferença entre as D&A. Sem a D&A da DRE, a diferença conta zero
    (ebitda_everywhere acusa essa linha se os dois EBITDA diferirem). A linha do EBITDA impresso pela companhia fica fora (from_disclosed)."""
    c = c.filter(~from_disclosed(c))
    return c["ebitda_approx_ttm"], c["ebitda_ttm"] + (c["dda_dva_ttm"] - c["dda_income_ttm"]).fill_null(0)


def identities(f, days):
    out = {}
    wanted = ["ebitda_approx_ttm", "ebitda_ttm", "net_margin_ttm", "asset_turnover_ttm", "equity_multiplier", "roe_total_ttm", "debt_assets", "net_debt_assets", "eligible_cash", "assets", "fcf_margin", "cfo_margin", "capex_revenue",
              "accruals_assets", "roa_ttm", "cfo_assets_ttm", "revenue_ttm", "dupont_tax_burden", "dupont_discontinued_effect", "dupont_interest_burden", "ebit_margin_ttm", "effective_tax_rate", "dda_dva_ttm", "dda_income_ttm"]
    wanted += [DISCLOSED] if has_disclosed(f) else []
    for day in days:
        c = f.cross_section(wanted, reference=day).data
        checks = {"ebitda": ebitda_pair(c), "dupont": (c["net_margin_ttm"] * c["asset_turnover_ttm"] * c["equity_multiplier"], c["roe_total_ttm"]),
                  "divida": (c["net_debt_assets"] + c["eligible_cash"] / c["assets"], c["debt_assets"]), "caixa": (c["cfo_margin"] - c["capex_revenue"], c["fcf_margin"]), "accruals": (c["accruals_assets"], c["roa_ttm"] - c["cfo_assets_ttm"]),
                  "dupont_seis": (c["dupont_tax_burden"] * c["dupont_discontinued_effect"] * c["dupont_interest_burden"] * c["ebit_margin_ttm"] * c["asset_turnover_ttm"] * c["equity_multiplier"], c["roe_total_ttm"]),
                  "carga_tributaria": (c["dupont_tax_burden"], 1 - c["effective_tax_rate"])}
        out[day] = {k: gap(*v) for k, v in checks.items()}
    return out


def growth(f, before, day):
    now = f.cross_section(["assets_yoy", "assets", "assets_prior_year_at_current_cutoff"], reference=day).data
    past = f.cross_section(["assets"], reference=before).data.select("company_id", pl.col("assets").alias("publicado"))
    joined = now.join(past, on="company_id").filter((pl.col("assets_prior_year_at_current_cutoff") > 0) & pl.col("publicado").is_not_null())
    same = joined.filter(((pl.col("assets_prior_year_at_current_cutoff") / pl.col("publicado") - 1).abs()) < 1e-9)
    counted = {"comparativo_igual_ao_publicado": same.height, "companhias": joined.height}
    return gap(same["assets_yoy"], same["assets"] / same["publicado"] - 1), counted


def ebitda_everywhere(f):
    """Every panel row with both EBITDA: how many differ, and whether each difference is the gap between the two D&A, dda_dva_ttm against dda_income_ttm (ebitda_ttm = ebit_ttm + dda_income_ttm).
    The rows whose EBITDA is the one the company printed (from_disclosed) are listed apart, with the value and the relative distance to EBIT plus the DVA D&A;
    one ten times or more away from it, or of the opposite sign, is a number read wrong (``divulgado_longe_da_soma``) and fails the check."""
    rows = f._panel().select("company_id", "reference_date", "ebit_ttm", "dda_dva_ttm", "dda_income_ttm", "ebitda_ttm", *([DISCLOSED] if has_disclosed(f) else [])).collect()
    both = rows.filter(pl.all_horizontal(pl.col(c).is_not_null() for c in ("ebit_ttm", "dda_dva_ttm", "ebitda_ttm")))
    diff = both.with_columns((pl.col("ebit_ttm") + pl.col("dda_dva_ttm") - pl.col("ebitda_ttm")).alias("d"), (pl.col("dda_dva_ttm") - pl.col("dda_income_ttm")).alias("dda"))
    differ = diff.filter(pl.col("d").abs() > 0.5)  # values in reais, rounded to the thousand
    printed = differ.filter(from_disclosed(differ))
    differ = differ.filter(~from_disclosed(differ))
    added = pl.col("ebit_ttm") + pl.col("dda_dva_ttm")
    printed = printed.with_columns((pl.col("d") / pl.col("ebitda_ttm").abs()).alias("relativa"))
    ratio = pl.col("ebitda_ttm") / added
    far = printed.filter((ratio >= 10) | (ratio <= 0.1))
    unexplained = differ.filter((pl.col("d") - pl.col("dda")).abs().fill_null(float("inf")) > 0.5)
    return {"linhas_com_os_dois": both.height, "diferem": differ.select("company_id", "reference_date", "d").to_dicts(), "sem_ser_pela_dda": unexplained.height} | (
        {"divulgado_pela_companhia": printed.select("company_id", "reference_date", "ebitda_ttm", "d", "relativa").to_dicts(), "divulgado_longe_da_soma": far.height} if printed.height else {})


def multiples(f, formations):
    out = {}
    rows = f.release.path("formation_rows")  # the rows the multiples read: an identity against the same base, whatever corrections it carries
    for day in formations:
        m = f.multiples(day).data
        base = (pl.scan_parquet(rows).filter(pl.col("formation_date") == pl.lit(day).str.to_datetime()).select("company_id", "bm", "ln_me", pl.col("market_value").alias("mv"), pl.col("net_income_owners_ttm").alias("lucro"), pl.col("net_debt_identified").alias("dl"), "ebit_ttm", "dda_dva_ttm").collect())
        j = m.join(base, on="company_id", how="left").with_columns(pl.col("pvp").replace([float("inf")], None))
        ev_ebitda = ((j["mv"] + j["dl"]) / (j["ebit_ttm"] + j["dda_dva_ttm"])).to_frame("x").with_columns(pl.when(pl.col("x").is_finite()).then("x")).to_series()
        positive = (j["ebit_ttm"] + j["dda_dva_ttm"]) > 0
        out[day] = {"linhas": m.height, "pvp": gap(1 / j["pvp"], j["bm"]), "ln_me": gap(j["market_value"].log(), j["ln_me"]), "pl": gap(j["pl"], (j["mv"] / j["lucro"]).zip_with(j["lucro"] > 0, pl.Series([None] * j.height, dtype=pl.Float64))),
                    "ev_ebitda": gap(j["ev_ebitda"], ev_ebitda.zip_with(positive.fill_null(False), pl.Series([None] * j.height, dtype=pl.Float64))), "extremos": int(((j["pl"] > 1000) | (j["ev_ebitda"] > 1000)).sum())}
    return out


def by_hand(f, symbols, day):
    out = {}
    for symbol in symbols:
        raw = {c: f.value(symbol, c, reference=day).value for c in ("ebit_ttm", "dda_dva_ttm", "revenue_ttm", "financial_debt_identified", "assets", "cash", "debt_short", "net_income_owners_ttm", "equity_controlling_average")}
        hand = {"ebitda_approx_margin": (raw["ebit_ttm"] + raw["dda_dva_ttm"]) / raw["revenue_ttm"], "debt_assets": raw["financial_debt_identified"] / raw["assets"], "cash_short_debt": raw["cash"] / raw["debt_short"] if raw["debt_short"] else None,
                "roe_owners_ttm": raw["net_income_owners_ttm"] / raw["equity_controlling_average"] if raw["equity_controlling_average"] and raw["equity_controlling_average"] > 0 else None}
        read = {k: f.value(symbol, k, reference=day).value for k in hand}
        out[symbol] = {k: {"catalogo": read[k], "mao": hand[k], "ok": read[k] == hand[k] or (read[k] is not None and hand[k] is not None and math.isclose(read[k], hand[k], rel_tol=1e-12))} for k in hand}
    return out


def without_pairs(result):
    """The parts of the check that compared nothing: an identity without a pair has difference zero, and would otherwise pass."""
    empty = [f"{name} em {day}" for part in ("identidades", "multiplos") for day, checks in result[part].items() for name, v in checks.items() if isinstance(v, tuple) and not v[0]]
    empty += [] if result["crescimento"][0] else ["crescimento"]
    empty += [] if result["ebitda_no_painel"]["linhas_com_os_dois"] else ["EBITDA em todo o painel"]
    return empty + [f"conta à mão de {s}" for s, checks in result["a_mao"].items() if all(x["mao"] is None for x in checks.values())]


def conferir(par, release):
    """The report over ``release`` (a name, or the absolute path of a folder with release.json); ``par`` is the part ``catalogo`` of config/conferencias/<rodada>.json."""
    empty = [k for k in ("datas", "formacoes", "amostra") if not par[k]]
    if empty:
        raise SemInsumo(f"a configuração da conferência do catálogo tem lista vazia: {empty}")
    f = Fundamentals(release)
    without_base = "formation_rows" not in f.release.files
    if without_base and f.release.name not in par["releases_sem_base"]:
        raise SemInsumo(f"o release {f.release.name} não tem a base de formação (formation_rows), e os múltiplos ficariam sem conferir; se ele é só de painel, declare-o em releases_sem_base")
    yoy, restated = growth(f, *par["crescimento"])
    result = {"release": f.release.name, "indicadores": len(f.indicators), "identidades": identities(f, par["datas"]), "crescimento": yoy, "comparativo": restated, "ebitda_no_painel": ebitda_everywhere(f),
              "multiplos": {} if without_base else multiples(f, par["formacoes"]), "a_mao": by_hand(f, par["amostra"], par["data_da_amostra"])}
    if without_base:
        result["multiplos_sem_conferir"] = "release só de painel, sem base de formação, declarado em releases_sem_base"
    pairs = [v for d in result["identidades"].values() for v in d.values()] + [yoy] + [v for d in result["multiplos"].values() for v in d.values() if isinstance(v, tuple)]
    hand = all(x["ok"] for s in result["a_mao"].values() for x in s.values())
    result["pares_conferidos"] = sum(n for n, _ in pairs)
    result["maior_diferenca_relativa"] = max(d for _, d in pairs)
    result["sem_conferencia"] = without_pairs(result)
    result["tudo_ok"] = (result["maior_diferenca_relativa"] < TOLERANCE and hand and not result["ebitda_no_painel"]["sem_ser_pela_dda"] and not result["ebitda_no_painel"].get("divulgado_longe_da_soma")
                         and not result["sem_conferencia"])
    return result
