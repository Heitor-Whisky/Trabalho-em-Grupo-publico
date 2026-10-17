"""Alertas por janela de retorno da v12 (inputs.window_alerts da base v12), pelo módulo marketdata/services/return_crosscheck.py.

Executar da raiz, depois da formação v12 com correções: python data/audits/formacao_v12_20261017/alertas/montar_alertas_janela_v12.py
Regras do módulo (as da cadeia v11 → v11.2, conferidas na trava trava_return_crosscheck.py contra as 11.301 janelas da v11.2):
- anteriores: os alertas da v11.2 (data/audits/revisao_v11_2_20261005/alertas/alertas_janela_v11_2.parquet) com as janelas da formação
  v11.2 com correções; a linha é herdada quando a janela da v12 é a mesma (papel, entrada e saída) e muda de rótulo só com correção nova;
- janelas novas (companhias novas, janelas que mudaram de papel ou de pontas, D1, Eletropaulo e Contax): pelo tipo da correção, somente_b3
  ou a comparação com a série B3 do papel;
- séries B3: todas as construções, na ordem 277, recuperadas, v11, sucessões, Fictor, Smiles e v12 (a primeira que tem o pregão vale);
- marcas das janelas novas: subscricao_banda_maior_1pp pela função da v11.1 (E10 e E17c) e janela_reorganizacao_gol falsa;
- teste de provento repetido (método da v9): onde a pendência o fez (pendencias/provento_repetido_nao_testado e, quando existir,
  pendencias/provento_repetido_v12), provento_repetido_na_janela e ret_alt_prov_rep_pct passam a ser os do teste, para a mesma janela
  (papel, entrada e saída); a lista das janelas testadas vai para janelas_testadas_provento_v12.parquet (entrada do estado do teste na base).
Saídas: alertas_janela_v12.parquet, janelas_refeitas_v12.csv, janelas_para_revisao_v12.csv (rótulo não neutro entre as refeitas),
janelas_testadas_provento_v12.parquet e resumo_v12.json.
"""
import importlib.util
import json
from pathlib import Path

import polars as pl

from marketdata.services import return_crosscheck as rc
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
F = O.parent
_spec = importlib.util.spec_from_file_location("alertas_v11_1", ROOT / "data/audits/revisao_v11_1_20261004/alertas/montar_alertas_janela_v11_1.py")
M1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M1)
PREVIOUS = ROOT / "data/audits/revisao_v11_2_20261005/alertas/alertas_janela_v11_2.parquet"
PREVIOUS_RETURNS = ROOT / "data/audits/formacao_v11_2_20261005/resultado/retornos_formacao.parquet"
PREVIOUS_CORRECTIONS = ROOT / "data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet"
FORMATION = F / "resultado"
CORRECTIONS = F / "correcoes_retorno_v12.parquet"
SERIES = [ROOT / f"data/research/{n}/series_b3.parquet" for n in ("serie_b3_20261002", "serie_b3_recuperadas_20261003", "serie_b3_v11_20261004",
                                                                    "serie_b3_sucessoes_v11_20261004", "serie_b3_fictor_v11_20261004",
                                                                    "serie_b3_smiles_v11_2_20261005", "serie_b3_v12_20261017")]
VISTA = str(ROOT / "data/research/cotahist_vista_v11_20261004/anos/*.parquet")
TESTS = [F / "pendencias/provento_repetido_nao_testado/resultado_teste.parquet", F / "pendencias/provento_repetido_v12/resultado_teste_v12.parquet"]
WINDOW = rc.KEY + ["provider_symbol", "entry", "exit"]


def main():
    previous = pl.read_parquet(PREVIOUS)
    previous_windows = pl.read_parquet(PREVIOUS_RETURNS).filter(pl.col("horizon_months") == 3)
    returns = pl.read_parquet(FORMATION / "retornos_formacao.parquet")
    panel = pl.read_parquet(FORMATION / "painel_formacao.parquet", columns=rc.KEY + ["ticker", "predecessor_ticker"])
    corrections, previous_corrections = pl.read_parquet(CORRECTIONS), pl.read_parquet(PREVIOUS_CORRECTIONS)
    symbols = set((panel["ticker"].drop_nulls() + ".B3").to_list()) | set(returns["provider_symbol"].drop_nulls().to_list())
    tickers = {t for r in panel.iter_rows(named=True) if r["ticker"] for t in rc.lineage(r["ticker"], r["predecessor_ticker"])}
    bars = rc.series_bars([p for p in SERIES if p.exists()], symbols)
    vista = rc.vista_sessions(VISTA, tickers)
    flags = {"janela_reorganizacao_gol": pl.DataFrame(schema={"company_id": pl.String, "formation_date": pl.Date}),
             "subscricao_banda_maior_1pp": M1.uncertain_subscriptions()}
    alerts, details = rc.build(previous, previous_windows, returns, panel, corrections, previous_corrections, bars, vista, flags=flags)
    # repeated-payment test of the v12 pendings, on the same window (security and endpoints)
    windows = details["windows"].select(WINDOW)
    tested = []
    for path in TESTS:
        if path.exists():
            t = pl.read_parquet(path).select(WINDOW + ["provento_repetido_na_janela", "ret_alt_prov_rep_pct"]).with_columns(
                pl.col("formation_date").cast(pl.Date), pl.col("entry").cast(pl.Date), pl.col("exit").cast(pl.Date), pl.lit(path.parent.name).alias("teste"))
            tested.append(t.join(windows, on=WINDOW, how="semi"))
    tested = pl.concat(tested).unique(rc.KEY, keep="last") if tested else None
    if tested is not None:
        alerts = (alerts.join(tested.select(rc.KEY + [pl.col("provento_repetido_na_janela").alias("_cls"), pl.col("ret_alt_prov_rep_pct").alias("_alt")]),
                              on=rc.KEY, how="left")
                  .with_columns(pl.coalesce("_cls", "provento_repetido_na_janela").alias("provento_repetido_na_janela"),
                                pl.coalesce("_alt", "ret_alt_prov_rep_pct").alias("ret_alt_prov_rep_pct")).drop("_cls", "_alt"))
        tested.select(WINDOW + ["teste"]).write_parquet(O / "janelas_testadas_provento_v12.parquet")
    target = O / "alertas_janela_v12.parquet"
    alerts.write_parquet(target)
    redone = details["redone"]
    redone.write_csv(O / "janelas_refeitas_v12.csv")
    review = redone.filter(~pl.col("return_cross_check").is_in(rc.NEUTRAL))
    review.write_csv(O / "janelas_para_revisao_v12.csv")
    count = lambda f, c="return_cross_check": dict(f.group_by(c).len().sort(c).iter_rows())
    summary = {"janelas": alerts.height, "herdadas_da_v11_2": details["kept"].height, "refeitas_ou_novas": details["added"].height,
               "refeitas_por_classe": count(details["added"]), "novas_sem_linha_na_v11_2": int(redone["rotulo_anterior"].null_count()),
               "janelas_para_revisao": review.height, "return_cross_check": count(alerts),
               "teste_provento_aplicado": tested.height if tested is not None else 0,
               "provento_repetido_na_janela": count(alerts.filter(pl.col("provento_repetido_na_janela").is_not_null()), "provento_repetido_na_janela"),
               "subscricoes_incertas": int(alerts["subscricao_banda_maior_1pp"].sum()),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [PREVIOUS, PREVIOUS_RETURNS, PREVIOUS_CORRECTIONS, CORRECTIONS,
                                                                                   FORMATION / "retornos_formacao.parquet"] + [t for t in TESTS if t.exists()]},
               "series": [str(p.relative_to(ROOT)) for p in SERIES if p.exists()],
               "output_sha256": compute_file_sha256(target), "code": compute_file_sha256(Path(__file__)),
               "modulo": compute_file_sha256(ROOT / "marketdata/services/return_crosscheck.py")}
    (O / "resumo_v12.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs", "series")}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
