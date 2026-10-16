"""Fases 5 e 6 das melhorias (16/10/2026): mede, sem aplicar, o impacto de fontes, variáveis e decisões de método sobre a base v11.3.1.

Executar da raiz: python data/audits/melhorias_20261016/impacto/medir_impacto.py
Só lê: a base v11.3.1 (data/exports/mestrado_didatico_v11_3_1_20261016, mesmos dados da v11.3), os arquivos congelados do projeto
Fama 3 Fatores (FF3 v2.23 e v2, pasta irmã "Trabalho Fama 3 Fatores") e os FCA locais. Não muda nenhum arquivo da base; grava nesta
pasta resultados.json e uma tabela por medida (*.csv). Medidas:
- A: valor de mercado documental (FF3) e book-to-market na formação: cobertura, correlação com ln(ativo) e efeito no ROA;
- B: setor da CVM por data (histórico do FCA) contra o setor do cadastro usado na base;
- C: retorno ajustado por fatores (CAPM e Fama-French 3 com os fatores diários do NEFIN, betas da própria empresa em até 60 meses
     anteriores à formação, mínimo 24): cobertura e efeito no ROA como variável dependente alternativa;
- D: correções de insumo do FF3 (29 códigos mapeados à mão, eventos B3 de 88 códigos, ligações de continuidade, junções sem razão):
     quais tocam linhas da base;
- E (fase 6): convenção de provento que conserva riqueza, g = (P·r + D)/P_ant − 1, contra a do Yahoo/B3, nas janelas da base;
- F (fase 6): universo sem o requisito ex post de 5 anos de DFP/ITR (as 445 do FF3 negociadas de 07/2011 a 06/2026);
- G (fase 6): primeira entrega pelo ENET nas 9 reapresentações de PL acima de 30% do FF3 v2.1;
- H (fase 6): janelas sem retorno no fim da negociação (deslistagem) e a sensibilidade de −30% e −100%.
Efeito no ROA: o MQO com efeito de data e erro agrupado por empresa de data/audits/estimacao_v11_20261004/estimar.py (in_sample), no
conjunto ampliado e na amostra comum; as variáveis novas são winsorizadas a 1% e 99% por data, como as da base.
"""
import importlib.util
import json
import math
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
BASE = ROOT / "data/exports/mestrado_didatico_v11_3_1_20261016"
FF3 = ROOT.parent / "Trabalho Fama 3 Fatores"
D23, D2 = FF3 / "ff3_v2_23/dados", FF3 / "ff3_v2/dados"
AMPLIADO = ["roa_pct_winsor", "equity_assets_pct_winsor", "ln_assets", "cfo_assets_pct_winsor", "revenue_growth_pct_winsor", "debt_assets_pct_winsor"]
Y = "return_future_pct_winsor"
spec = importlib.util.spec_from_file_location("estimar", ROOT / "data/audits/estimacao_v11_20261004/estimar.py")
estimar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(estimar)


def base():
    b = pl.read_parquet(BASE / "base_principal.parquet")
    return b.with_columns(pl.col("formation_date").cast(pl.Date), pl.col("entry_date").cast(pl.Date), pl.col("exit_date").cast(pl.Date))


def winsor_by_date(frame, column, name):
    lo = pl.col(column).quantile(0.01).over("formation_date")
    hi = pl.col(column).quantile(0.99).over("formation_date")
    return frame.with_columns(pl.col(column).clip(lo, hi).alias(name))


def roa_effect(frame, y=Y, extra=()):
    """ROA coefficient (MQO with date effects, cluster by company) on the expanded set, plus the new variables, on complete rows."""
    cols = ["company_id", "formation_date", y, *AMPLIADO, *extra]
    d = frame.filter(pl.col("complete_ampliado")).select(cols).drop_nulls().to_pandas()
    d["formation_date"] = pd.to_datetime(d["formation_date"])
    rows = pd.DataFrame(estimar.in_sample(d, y, AMPLIADO + list(extra)))
    m = rows[rows.modelo == "mqo_efeito_data"].set_index("variavel")
    fm = rows[rows.modelo == "fama_macbeth"].set_index("variavel")
    out = {"n": int(len(d)), "empresas": int(d.company_id.nunique()),
           "roa_mqo": round(float(m.loc["roa_pct_winsor", "coef"]), 4), "roa_mqo_t": round(float(m.loc["roa_pct_winsor", "t"]), 2),
           "roa_fm": round(float(fm.loc["roa_pct_winsor", "coef"]), 4), "roa_fm_t": round(float(fm.loc["roa_pct_winsor", "t"]), 2)}
    for v in extra:
        out[f"{v}_mqo"] = round(float(m.loc[v, "coef"]), 4)
        out[f"{v}_mqo_t"] = round(float(m.loc[v, "t"]), 2)
    return out


def measure_market_value(b):
    cap = pl.read_parquet(D23 / "capitalizacao_documental.parquet").filter(pl.col("finalidade") == "mensal").select(
        "company_id", pl.col("ano_mes").cast(pl.String).alias("ano_mes"), "me_documental")
    x = b.with_columns(pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes")).join(cap, on=["company_id", "ano_mes"], how="left")
    x = x.with_columns(pl.when(pl.col("me_documental") > 0).then(pl.col("me_documental").log()).alias("ln_me"),
                       pl.when(pl.col("me_documental") > 0).then(pl.col("equity_total") / pl.col("me_documental")).alias("bm"))
    x = winsor_by_date(winsor_by_date(x, "ln_me", "ln_me_w"), "bm", "bm_w")
    ok = x.filter(pl.col("ln_me").is_not_null())
    corr = float(np.corrcoef(ok["ln_me"].to_numpy(), ok["ln_assets"].to_numpy())[0, 1])
    result = {"linhas_com_valor_de_mercado": ok.height, "de": b.height, "empresas_com_valor": ok["company_id"].n_unique(),
              "correlacao_ln_me_ln_ativo": round(corr, 3), "bm_mediana": round(float(ok["bm"].median()), 3),
              "bm_negativo": int((ok["bm"] < 0).sum()),
              "roa_base_mesmas_linhas": roa_effect(ok), "roa_com_ln_me_e_bm": roa_effect(ok, extra=("ln_me_w", "bm_w"))}
    ok.select("company_id", "formation_date", "me_documental", "ln_me", "bm").write_csv(HERE / "a_valor_de_mercado.csv")
    return result


def measure_sector(b):
    from marketdata.services.sector_history import sector_as_of, sector_history
    archives = {}
    for p in sorted((ROOT / "data/audits").glob("*/**/fca_cia_aberta_20*.zip")):
        archives.setdefault(p.name, p)
    history = sector_history(list(archives.values()))
    x = sector_as_of(b.select("company_id", "formation_date", "sector", "macro_sector"), history)
    differ = x.filter(pl.col("fca_sector").is_not_null() & (pl.col("fca_sector") != pl.col("sector")))
    differ.group_by("sector", "fca_sector").len().sort("len", descending=True).write_csv(HERE / "b_setor_por_data.csv")
    return {"arquivos_fca": sorted(archives), "linhas": x.height, "sem_fca_ate_a_data": int(x["fca_sector"].null_count()),
            "setor_diferente": differ.height, "empresas_com_setor_diferente": differ["company_id"].n_unique()}


def factor_windows(windows):
    nef = pl.read_csv(FF3 / "nefin_factors.csv").select(pl.col("Date").str.to_date().alias("data"), "Rm_minus_Rf", "SMB", "HML", "Risk_Free")
    n = nef.sort("data").with_columns((pl.col("Rm_minus_Rf") + pl.col("Risk_Free")).alias("Rm"))
    n = n.with_columns(*[(1 + pl.col(c)).log().cum_sum().alias(f"_c_{c}") for c in ("Rm", "Risk_Free", "SMB", "HML")])
    cum = n.select("data", *[f"_c_{c}" for c in ("Rm", "Risk_Free", "SMB", "HML")])
    a = windows.sort("entry_date").join_asof(cum.rename({"data": "_d0"}), left_on="entry_date", right_on="_d0", strategy="backward")
    a = a.rename({f"_c_{c}": f"_a_{c}" for c in ("Rm", "Risk_Free", "SMB", "HML")})
    a = a.sort("exit_date").join_asof(cum.rename({"data": "_d1"}), left_on="exit_date", right_on="_d1", strategy="backward")
    ok = (pl.col("_d1") == pl.col("exit_date")) & (pl.col("_d0") == pl.col("entry_date"))  # factors at both ends, else null
    f = lambda c: pl.when(ok).then((pl.col(f"_c_{c}") - pl.col(f"_a_{c}")).exp() - 1)
    a = a.with_columns(f("Rm").alias("rm_w"), f("Risk_Free").alias("rf_w"), f("SMB").alias("smb_w"), f("HML").alias("hml_w"))
    return a.with_columns((pl.col("rm_w") - pl.col("rf_w")).alias("mkt_w")).drop([c for c in a.columns if c.startswith("_")]), nef["data"].max()


def measure_factor_adjusted(b):
    windows, last = factor_windows(b.select("company_id", "formation_date", "entry_date", "exit_date", "return_future_pct"))
    monthly = pl.read_parquet(D23 / "painel_amplo_por_empresa.parquet").select(
        "company_id", pl.col("ano_mes").cast(pl.String), "ret", "Rf_int", "Mkt_int", "SMB_int", "HML_int").drop_nulls().to_pandas()
    groups = {c: g.sort_values("ano_mes") for c, g in monthly.groupby("company_id")}
    betas = []
    for r in windows.select("company_id", "formation_date").iter_rows(named=True):
        g = groups.get(r["company_id"])
        month = r["formation_date"].strftime("%Y-%m")
        if g is None:
            betas.append((None, None, None, None))
            continue
        h = g[g.ano_mes <= month].tail(60)
        if len(h) < 24:
            betas.append((None, None, None, None))
            continue
        y = (h.ret - h.Rf_int).to_numpy()
        X3 = np.column_stack([np.ones(len(h)), h.Mkt_int, h.SMB_int, h.HML_int])
        X1 = X3[:, :2]
        b3 = np.linalg.lstsq(X3, y, rcond=None)[0]
        b1 = np.linalg.lstsq(X1, y, rcond=None)[0]
        betas.append((b1[1], b3[1], b3[2], b3[3]))
    bt = pl.DataFrame(betas, schema={"beta_capm": pl.Float64, "b_mkt": pl.Float64, "b_smb": pl.Float64, "b_hml": pl.Float64}, orient="row")
    x = pl.concat([windows, bt], how="horizontal").with_columns(
        (pl.col("return_future_pct") - 100 * pl.col("rf_w") - 100 * pl.col("beta_capm") * pl.col("mkt_w")).alias("ret_capm_pct"),
        (pl.col("return_future_pct") - 100 * pl.col("rf_w") - 100 * (pl.col("b_mkt") * pl.col("mkt_w") + pl.col("b_smb") * pl.col("smb_w")
                                                                     + pl.col("b_hml") * pl.col("hml_w"))).alias("ret_ff3_pct"))
    x = b.join(x.select("company_id", "formation_date", "ret_capm_pct", "ret_ff3_pct", "rf_w", "beta_capm"), on=["company_id", "formation_date"], how="left")
    x = winsor_by_date(winsor_by_date(x, "ret_capm_pct", "ret_capm_w"), "ret_ff3_pct", "ret_ff3_w")
    ok = x.filter(pl.col("ret_ff3_w").is_not_null())
    corr = float(np.corrcoef(ok[Y].to_numpy(), ok["ret_ff3_w"].to_numpy())[0, 1])
    x.select("company_id", "formation_date", "return_future_pct", "ret_capm_pct", "ret_ff3_pct", "beta_capm").write_csv(HERE / "c_retorno_ajustado.csv")
    return {"nefin_ultimo_dia": str(last), "linhas_com_retorno_ajustado": ok.height, "de": b.height, "correlacao_com_retorno": round(corr, 3),
            "beta_capm_mediano": round(float(ok["beta_capm"].median()), 3),
            "roa_retorno_mesmas_linhas": roa_effect(ok), "roa_dependente_capm": roa_effect(ok, y="ret_capm_w"), "roa_dependente_ff3": roa_effect(ok, y="ret_ff3_w")}


def measure_input_corrections(b):
    out = {}
    windows = b.select("company_id", "ticker", "formation_date", "entry_date", "exit_date")
    tickers = pl.read_parquet(D2 / "tickers_v2.parquet").filter(pl.col("metodo_mapeamento") == "manual_cadastro_cvm").select("ticker", "company_id")
    cand = pl.read_csv(ROOT / "data/audits/formacao_v11_2_20261005/candidatos_formacao_v11_2.csv", infer_schema_length=0).select("ticker", pl.col("company_id").alias("company_teg"))
    t = tickers.join(cand.unique("ticker"), on="ticker", how="left")
    out["codigos_manuais_ff3"] = {"total": tickers.height, "tambem_candidatos_na_base": int(t["company_teg"].is_not_null().sum()),
                                  "mesma_companhia": int((t["company_teg"] == t["company_id"]).sum()),
                                  "linhas_da_base_com_esses_codigos": windows.join(tickers.select("ticker"), on="ticker", how="semi").height}
    ours = set()
    for p in (ROOT / "data/research").glob("eventos_b3_*/emissores.parquet"):
        ours |= set(pl.read_parquet(p)["code"].to_list())
    ev_issuers = pl.read_parquet(FF3 / "ff3_v2/fontes/eventos_b3_v2/emissores.parquet").select("code", "company_id")
    cash = pl.read_parquet(FF3 / "ff3_v2/fontes/eventos_b3_v2/eventos_dinheiro.parquet").select(
        "code", pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y", strict=False).alias("data_com"))
    new_codes = ev_issuers.filter(~pl.col("code").is_in(sorted(ours)))
    cash = cash.join(new_codes, on="code").drop_nulls("data_com")
    hit = windows.join(cash, on="company_id").filter((pl.col("data_com") >= pl.col("entry_date")) & (pl.col("data_com") < pl.col("exit_date")))
    out["eventos_b3_88_codigos"] = {"codigos_ff3": ev_issuers.height, "codigos_que_nao_estao_nas_coletas_da_base": new_codes.height,
                                    "empresas_desses_codigos_na_base": windows.join(new_codes.select("company_id").unique(), on="company_id", how="semi")["company_id"].n_unique(),
                                    "janelas_da_base_com_provento_ff3_dentro": hit.select("company_id", "formation_date").unique().height}
    hit.select("company_id", "formation_date", "code", "data_com").unique().write_csv(HERE / "d_janelas_com_provento_ff3.csv")
    cad = pl.read_parquet(D2 / "cadastro.parquet").filter(pl.col("ticker_sucessor").is_not_null()).select("ticker", "ticker_sucessor", "company_id", "tipo_relacao")
    succ = pl.read_csv(ROOT / "data/audits/formacao_v11_2_20261005/sucessoes_liquidez_v11_2.csv", infer_schema_length=0)
    known = set(succ["predecessor_symbol"].str.split(".").list.first().to_list()) | set(
        pl.read_csv(ROOT / "data/audits/formacao_v11_2_20261005/candidatos_formacao_v11_2.csv", infer_schema_length=0)["predecessor_ticker"].drop_nulls().str.split(">").explode().to_list())
    in_base = cad.join(windows.select("company_id").unique(), on="company_id", how="semi")
    out["continuidade_110"] = {"ligacoes_ff3": cad.height, "de_empresas_da_base": in_base.height,
                               "ja_conhecidas_na_formacao": int(in_base["ticker"].is_in(sorted(known)).sum()),
                               "por_tipo": cad.group_by("tipo_relacao").len().sort("tipo_relacao").to_dicts()}
    inst = pl.read_parquet(D23 / "instrumentos.parquet").select(pl.col("instrumento_id").alias("instrumento_raiz"), "company_id")
    junctions = pl.read_parquet(D23 / "retorno_mensal.parquet").filter(pl.col("marca_juncao") == "juncao_sem_relacao_provada").select(
        "instrumento_raiz", pl.col("ano_mes").cast(pl.String)).join(inst, on="instrumento_raiz", how="left")
    jw = windows.with_columns(pl.col("entry_date").dt.strftime("%Y-%m").alias("m0"), pl.col("exit_date").dt.strftime("%Y-%m").alias("m1")).join(
        junctions, on="company_id").filter((pl.col("ano_mes") >= pl.col("m0")) & (pl.col("ano_mes") <= pl.col("m1")))
    out["juncoes_sem_razao"] = {"meses_ff3": junctions.height, "janelas_da_base_que_os_contem": jw.select("company_id", "formation_date").unique().height}
    return out


def measure_dividend_convention(b):
    tickers = sorted(b["ticker"].unique().to_list())
    daily = pl.scan_parquet(D23 / "retorno_diario.parquet").filter(pl.col("ticker").is_in(tickers)).select(
        "ticker", pl.col("data").cast(pl.Date), "ret_patrimonio", "ret_ajustado").collect()
    w = b.select("company_id", "formation_date", "ticker", "entry_date", "exit_date", "return_future_pct", "price_source", "return_original_3m")
    j = w.join(daily, on="ticker").filter((pl.col("data") > pl.col("entry_date")) & (pl.col("data") <= pl.col("exit_date")))
    agg = j.group_by("company_id", "formation_date").agg(
        pl.len().alias("dias"), pl.col("ret_patrimonio").null_count().alias("nulos_p"), pl.col("ret_ajustado").null_count().alias("nulos_a"),
        ((1 + pl.col("ret_patrimonio")).product() - 1).mul(100).alias("ret_patrimonio_pct"), ((1 + pl.col("ret_ajustado")).product() - 1).mul(100).alias("ret_ajustado_pct"))
    x = w.join(agg, on=["company_id", "formation_date"], how="left").filter((pl.col("nulos_p") == 0) & (pl.col("nulos_a") == 0) & (pl.col("dias") >= 40))
    x = x.with_columns((pl.col("ret_patrimonio_pct") - pl.col("return_future_pct")).alias("dif_patrimonio"),
                       (pl.col("ret_ajustado_pct") - pl.col("return_future_pct")).alias("dif_ajustado"),
                       (pl.col("ret_patrimonio_pct") - pl.col("ret_ajustado_pct")).alias("dif_convencao"))
    x.write_csv(HERE / "e_convencao_proventos.csv")
    xb = b.join(x.select("company_id", "formation_date", "ret_patrimonio_pct"), on=["company_id", "formation_date"], how="inner")
    xb = winsor_by_date(xb, "ret_patrimonio_pct", "ret_patrimonio_w")
    q = lambda s, p: round(float(s.quantile(p)), 3)
    return {"janelas_comparadas": x.height, "de": b.height,
            "ff3_ajustado_vs_base_dentro_de_1pp": round(float((x["dif_ajustado"].abs() <= 1).mean()), 3),
            "conservacao_vs_ajustado": {"media_pp": round(float(x["dif_convencao"].mean()), 3), "p01": q(x["dif_convencao"], 0.01), "p99": q(x["dif_convencao"], 0.99),
                                        "janelas_acima_de_1pp": int((x["dif_convencao"].abs() > 1).sum()), "janelas_acima_de_5pp": int((x["dif_convencao"].abs() > 5).sum())},
            "roa_retorno_base_mesmas_linhas": roa_effect(xb), "roa_retorno_conservacao": roa_effect(xb, y="ret_patrimonio_w")}


def measure_universe(b):
    master = pl.scan_parquet(D23 / "base_mestre_diaria.parquet").filter(
        (pl.col("data").cast(pl.Date) >= date(2011, 7, 1)) & (pl.col("data").cast(pl.Date) <= date(2026, 6, 30))).select("company_id").unique().collect()
    universe = pl.read_parquet(ROOT / "data/research/round16/universo_v11_2.parquet")
    ours = set(universe["company_id"].to_list())
    only = master.filter(~pl.col("company_id").is_in(sorted(ours)))
    panel = pl.read_parquet(D23 / "painel_amplo_por_empresa.parquet").select("company_id", "ano_mes")
    months = panel.join(only, on="company_id", how="semi")
    names = pl.read_parquet(D2 / "empresas_v2.parquet").select("company_id", "company_name", "setor_cvm")
    only.join(names, on="company_id", how="left").join(months.group_by("company_id").len("meses_ff3"), on="company_id", how="left").sort(
        "meses_ff3", descending=True, nulls_last=True).write_csv(HERE / "f_universo_sem_requisito.csv")
    return {"companhias_ff3_negociadas": master.height, "no_universo_da_base": master.height - only.height, "so_no_ff3": only.height,
            "meses_ff3_dessas": months.height, "empresas_na_base_principal": b["company_id"].n_unique()}


def measure_enet(b):
    c = pl.read_parquet(D23 / "ff3_classificacao.parquet").filter(pl.col("pl_origem") == "enet_ultima_versao_entregue_ate_a_formacao").with_columns(
        (pl.col("pl_dez") / pl.col("pl_posterior_comparacao") - 1).alias("reapresentacao"))
    big = c.filter(pl.col("reapresentacao").abs() > 0.30).select("company_id", "ticker", "ano_formacao", "pl_dez", "pl_posterior_comparacao", "reapresentacao")
    ref = big.with_columns((pl.col("ano_formacao") - 1).cast(pl.String).alias("ano")).with_columns((pl.col("ano") + "-12-31").alias("reference_date"))
    rows = b.select("company_id", "formation_date", pl.col("reference_date").cast(pl.String), "equity_total").join(ref.select("company_id", "reference_date", "pl_dez", "pl_posterior_comparacao"),
                                                                                                                   on=["company_id", "reference_date"])
    rows = rows.with_columns((pl.col("equity_total") / pl.col("pl_posterior_comparacao") - 1).abs().lt(0.01).alias("base_usa_versao_posterior"),
                             (pl.col("equity_total") / pl.col("pl_dez") - 1).abs().lt(0.01).alias("base_usa_primeira_entrega"))
    rows.write_csv(HERE / "g_enet_reapresentacoes.csv")
    present = b.join(big.select("company_id").unique(), on="company_id", how="semi").group_by("company_id").agg(
        pl.col("reference_date").cast(pl.String).min().alias("primeira_referencia_na_base"), pl.len().alias("linhas"))
    return {"casos_ff3": big.height, "linhas_da_base_com_essas_referencias": rows.height, "empresas_dos_casos_na_base": present.to_dicts(),
            "base_com_versao_posterior": int(rows["base_usa_versao_posterior"].sum()), "base_com_primeira_entrega": int(rows["base_usa_primeira_entrega"].sum()),
            "casos": big.with_columns(pl.col("reapresentacao").round(3)).to_dicts()}


def measure_delisting(b):
    state = pl.read_parquet(BASE / "estado_empresa_data.parquet").with_columns(pl.col("formation_date").cast(pl.Date))
    last_included = state.filter(pl.col("included_main")).group_by("company_id").agg(pl.col("formation_date").max().alias("ultima_principal"))
    cand = state.filter(pl.col("accounting_usable") & pl.col("security_eligible") & ~pl.col("return_observed")
                        & pl.col("primary_exclusion").is_in(["endpoint_not_observed", "instrument_or_return_unavailable"])).join(last_included, on="company_id")
    cand = cand.filter(pl.col("formation_date") > pl.col("ultima_principal"))
    later = state.filter(pl.col("return_observed")).group_by("company_id").agg(pl.col("formation_date").max().alias("ultimo_retorno"))
    cand = cand.join(later, on="company_id", how="left").filter(pl.col("ultimo_retorno").is_null() | (pl.col("formation_date") > pl.col("ultimo_retorno")))
    first = cand.sort("formation_date").unique("company_id", keep="first")
    ends = pl.read_parquet(D23 / "encerramentos.parquet").filter(~pl.col("ativo_no_fim_da_base")).select("company_id", "tipo_saida").unique("company_id")
    first = first.join(ends, on="company_id", how="left")
    first.select("company_id", "formation_date", "primary_exclusion", "return_status_3m", "tipo_saida").write_csv(HERE / "h_deslistagem.csv")
    y = b[ "return_future_pct"]
    sens = {}
    for delta in (-30.0, -100.0):
        values = np.concatenate([y.to_numpy(), np.full(first.height, delta)])
        sens[str(int(delta))] = {"media_retorno_pct": round(float(values.mean()), 3)}
    return {"janelas_candidatas": first.height, "por_tipo_saida_ff3": first.group_by("tipo_saida").len().sort("tipo_saida").to_dicts(),
            "media_retorno_base_pct": round(float(y.mean()), 3), "media_com_deslistagem": sens,
            "nota": "as janelas candidatas não estão na base (sem retorno); a sensibilidade mostra só o efeito na média, porque as regressoras dessas linhas não passam pela winsorização da base"}


def main():
    b = base()
    results = {"base": str(BASE.relative_to(ROOT)), "linhas": b.height, "empresas": b["company_id"].n_unique(), "ff3": str(FF3)}
    for key, fn in [("A_valor_de_mercado", measure_market_value), ("B_setor_por_data", measure_sector), ("C_retorno_ajustado_por_fatores", measure_factor_adjusted),
                    ("D_correcoes_de_insumo_ff3", measure_input_corrections), ("E_convencao_de_proventos", measure_dividend_convention),
                    ("F_universo_sem_requisito_5_anos", measure_universe), ("G_primeira_entrega_enet", measure_enet), ("H_deslistagem", measure_delisting)]:
        try:
            results[key] = fn(b)
        except Exception as exc:  # each measure is independent; a missing input is reported, not hidden
            results[key] = {"erro": f"{type(exc).__name__}: {exc}"}
        print(key, json.dumps(results[key], ensure_ascii=False, default=str)[:600], flush=True)
    (HERE / "resultados.json").write_text(json.dumps(results, ensure_ascii=False, indent=2, default=str), encoding="utf8")


if __name__ == "__main__":
    main()
