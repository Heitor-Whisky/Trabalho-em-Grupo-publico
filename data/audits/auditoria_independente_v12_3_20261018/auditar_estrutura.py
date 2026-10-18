"""Auditoria independente v12.3 - área 1: estrutura e trava contra a v12.2.

Executar da raiz do projeto:
    PYTHONUTF8=1 MKL_THREADING_LAYER=sequential python data/audits/auditoria_independente_v12_3_20261018/auditar_estrutura.py
Só lê as bases; grava nesta pasta: estrutura_colunas_diferentes.csv, estrutura_setor_alterado.csv, resultado_estrutura.json.
Não usa código do projeto (marketdata) nem a trava oficial para derivar resultados; a trava só é lida no fim, para comparação.
"""
import hashlib
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = ROOT / "data/audits/auditoria_independente_v12_3_20261018"
B3 = ROOT / "data/exports/mestrado_didatico_v12_3_20261018/base_principal.parquet"
B2 = ROOT / "data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet"
KEY = ["company_id", "formation_date"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def norm(df):
    out = []
    for c, t in df.schema.items():
        if isinstance(t, pl.Datetime):
            out.append(pl.col(c).cast(pl.Datetime("us")))
        elif isinstance(t, pl.List):
            out.append(pl.col(c).list.join("|"))
        else:
            out.append(pl.col(c))
    return df.select(out)


def main():
    b3 = norm(pl.read_parquet(B3))
    b2 = norm(pl.read_parquet(B2))
    res = {"inputs": {str(B3.relative_to(ROOT)): sha(B3), str(B2.relative_to(ROOT)): sha(B2)},
           "linhas_v12_3": b3.height, "linhas_v12_2": b2.height,
           "companhias_v12_3": b3["company_id"].n_unique(), "companhias_v12_2": b2["company_id"].n_unique(),
           "chave_duplicada_v12_3": int(b3.select(KEY).is_duplicated().sum()),
           "colunas_so_v12_3": [c for c in b3.columns if c not in b2.columns],
           "colunas_so_v12_2": [c for c in b2.columns if c not in b3.columns]}
    k3 = b3.select(KEY)
    k2 = b2.select(KEY)
    res["chaves_so_v12_3"] = k3.join(k2, on=KEY, how="anti").height
    res["chaves_so_v12_2"] = k2.join(k3, on=KEY, how="anti").height
    common = [c for c in b3.columns if c in b2.columns and c not in KEY]
    j = b3.join(b2, on=KEY, how="inner", suffix="__v2")
    rows = []
    masks = {}
    for c in common:
        a, b = pl.col(c), pl.col(c + "__v2")
        diff_exact = j.select((a.ne_missing(b)).alias("d"))["d"]
        n_exact = int(diff_exact.sum())
        n_tol = n_exact
        if j.schema[c] in (pl.Float64, pl.Float32) and n_exact:
            n_tol = int(j.select((((a - b).abs() > 1e-9 * (1 + b.abs())) | (a.is_null() != b.is_null())).fill_null(False).alias("d"))["d"].sum())
        if n_exact:
            masks[c] = diff_exact
            rows.append(dict(coluna=c, linhas_diferentes=n_exact, linhas_diferentes_acima_1e9=n_tol,
                             nulos_v12_3=int(j[c].is_null().sum()), nulos_v12_2=int(j[c + "__v2"].is_null().sum())))
    diff = pl.DataFrame(rows).sort("linhas_diferentes", descending=True)
    diff.write_csv(OUT / "estrutura_colunas_diferentes.csv")
    res["colunas_diferentes"] = {r["coluna"]: r["linhas_diferentes"] for r in rows}

    # protected groups: must be identical
    protected = [c for c in common if (
        c.startswith(("return_", "entry_", "exit_", "roa_", "equity_assets_pct", "ln_assets", "cfo_assets", "revenue_growth", "debt_assets",
                      "cash_assets", "asset_turnover", "mom_", "beta_", "ret_capm", "ret_ff3", "factor_", "excess_", "benchmark_", "risk_free",
                      "net_income", "assets", "equity_total", "revenue_", "cash", "financial_debt"))
        or c in ("complete_basico", "complete_ampliado", "complete_opcional", "split", "setor_fca_na_data", "macrossetor_fca_na_data",
                 "ticker", "instrument_id", "firm_id", "estimation_id"))]
    res["colunas_protegidas_verificadas"] = len(protected)
    res["colunas_protegidas_com_diferenca"] = [c for c in protected if c in masks]

    # where do the allowed differences fall?
    mv = masks.get("market_value", pl.Series([False] * j.height))
    lnme = masks.get("ln_me", pl.Series([False] * j.height))
    res["ln_me_difere_fora_de_market_value"] = int((lnme & ~mv).sum())
    res["market_value_difere_fora_de_ln_me"] = int((mv & ~lnme).sum())
    res["market_value_linhas_alteradas"] = int(mv.sum())
    res["market_value_novos_nulos"] = int(j.select(pl.col("market_value").is_null() & pl.col("market_value__v2").is_not_null())["market_value"].sum())
    bmd = masks.get("bm", pl.Series([False] * j.height))
    pl_np = j.select((pl.col("equity_total") <= 0).fill_null(False))["equity_total"]
    res["bm_difere"] = int(bmd.sum())
    res["bm_difere_sem_pl_nao_positivo_nem_market_value"] = int((bmd & ~pl_np & ~mv).sum())
    # flags vs changes
    f_corr = j["capitalizacao_corrigida"].fill_null(False)
    f_dir = j["capitalizacao_direitos_economicos"].fill_null(False)
    newnull = j.select(pl.col("market_value").is_null() & pl.col("market_value__v2").is_not_null()).to_series()
    res["marca_capitalizacao_corrigida"] = int(f_corr.sum())
    res["marca_capitalizacao_direitos_economicos"] = int(f_dir.sum())
    res["market_value_alterado_sem_marca_nem_nulo_novo"] = int((mv & ~f_corr & ~f_dir & ~newnull).sum())
    res["marcas_sem_alteracao_market_value"] = int(((f_corr | f_dir) & ~mv).sum())
    res["restritas_nulo_sem_marca_propria"] = int((newnull & ~f_corr & ~f_dir).sum())
    restr = j.filter(newnull).select("company_id", "name", pl.col("formation_date").dt.date(), "market_value__v2", "complete_mercado__v2",
                                     "equity_total").sort("company_id", "formation_date")
    restr.write_csv(OUT / "estrutura_market_value_restrito.csv")
    res["restritas_no_mercado_v12_2"] = int(restr["complete_mercado__v2"].sum())
    corr = j.filter(f_corr).select("company_id", "name", pl.col("formation_date").dt.date(), "market_value", "market_value__v2", "complete_mercado__v2")
    res["corrigidas_no_mercado_v12_2"] = int(corr["complete_mercado__v2"].sum())
    res["corrigidas"] = [dict(r, formation_date=str(r["formation_date"]), razao=r["market_value__v2"] / r["market_value"]) for r in corr.to_dicts()]
    # complete_mercado transitions
    cm = j.select(pl.col("complete_mercado").fill_null(False).alias("a"), pl.col("complete_mercado__v2").fill_null(False).alias("b"))
    res["complete_mercado_v12_3"] = int(cm["a"].sum())
    res["complete_mercado_v12_2"] = int(cm["b"].sum())
    res["complete_mercado_entra"] = int((cm["a"] & ~cm["b"]).sum())
    res["complete_mercado_sai"] = int((~cm["a"] & cm["b"]).sum())
    # sector changes
    sc = j.filter(pl.col("sector").ne_missing(pl.col("sector__v2")) | pl.col("macro_sector").ne_missing(pl.col("macro_sector__v2")))
    sect = sc.group_by("company_id", "name", "sector__v2", "sector", "macro_sector").agg(
        pl.len().alias("linhas"), pl.col("formation_date").min().dt.date().alias("primeira"), pl.col("formation_date").max().dt.date().alias("ultima")).sort("company_id")
    tot = b3.group_by("company_id").agg(pl.len().alias("linhas_empresa"), pl.col("formation_date").min().dt.date().alias("primeira_empresa"),
                                        pl.col("formation_date").max().dt.date().alias("ultima_empresa"))
    sect = sect.join(tot, on="company_id", how="left")
    sect.write_csv(OUT / "estrutura_setor_alterado.csv")
    res["setor_companhias_alteradas"] = sect["company_id"].n_unique()
    res["setor_linhas_alteradas"] = int(sc.height)
    res["setor_alteracoes"] = [dict(r, primeira=str(r["primeira"]), ultima=str(r["ultima"]), primeira_empresa=str(r["primeira_empresa"]),
                                    ultima_empresa=str(r["ultima_empresa"])) for r in sect.to_dicts()]
    res["setor_origem_sempre_sem_setor_principal"] = bool(sect["sector__v2"].str.contains("Sem Setor Principal").all())
    remaining = b3.filter(pl.col("sector").str.contains("Sem Setor Principal")).group_by("company_id", "name").agg(pl.len().alias("linhas"))
    res["continuam_sem_setor_principal"] = remaining.sort("company_id").to_dicts()

    # formation panel v12.3 vs v12.2 (read column by column to keep memory low)
    F3 = ROOT / "data/audits/formacao_v12_3_20261018/resultado/painel_formacao.parquet"
    F2 = ROOT / "data/audits/formacao_v12_2_20261017/resultado/painel_formacao.parquet"
    fs3, fs2 = pl.read_parquet_schema(F3), pl.read_parquet_schema(F2)
    fk = ["company_id", "formation_date"]
    k3 = pl.read_parquet(F3, columns=fk)
    k2 = pl.read_parquet(F2, columns=fk)
    form = {"linhas_v12_3": k3.height, "linhas_v12_2": k2.height, "chaves_iguais": k3.sort(fk).equals(k2.sort(fk)),
            "colunas_so_v12_3": [c for c in fs3 if c not in fs2], "colunas_so_v12_2": [c for c in fs2 if c not in fs3]}
    fdiff = {}
    for c in [c for c in fs3 if c in fs2 and c not in fk]:
        a = norm(pl.read_parquet(F3, columns=fk + [c]))
        bb = norm(pl.read_parquet(F2, columns=fk + [c]))
        jj = a.join(bb, on=fk, how="inner", suffix="__v2")
        n = int(jj.select(pl.col(c).ne_missing(pl.col(c + "__v2")).sum()).item())
        if n:
            fdiff[c] = n
    form["colunas_diferentes"] = fdiff
    r3, r2 = (ROOT / "data/audits/formacao_v12_3_20261018/resultado/retornos_formacao.parquet",
              ROOT / "data/audits/formacao_v12_2_20261017/resultado/retornos_formacao.parquet")
    form["retornos_formacao_conteudo_igual"] = pl.read_parquet(r3).equals(pl.read_parquet(r2))
    res["formacao"] = form

    # official lock, for comparison only
    trava = json.loads((ROOT / "data/audits/didatico_v12_3_20261018/trava_v12_3.json").read_text(encoding="utf8"))
    res["trava_oficial"] = {"complete_mercado": trava.get("complete_mercado"), "linhas_pl_nao_positivo": trava.get("linhas_pl_nao_positivo"),
                            "linhas_com_capitalizacao_corrigida": trava.get("linhas_com_capitalizacao_corrigida"),
                            "market_value_nulo_novo": trava.get("market_value_nulo_novo"), "outra": trava.get("outra")}
    (OUT / "resultado_estrutura.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k not in ("corrigidas",)}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
