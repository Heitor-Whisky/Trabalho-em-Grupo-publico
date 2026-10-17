"""Teste de provento repetido (método da v9) nas janelas da série B3 da formação v12.1 que nenhuma versão testou.

Executar da raiz: MKL_THREADING_LAYER=sequential PYTHONUTF8=1 python data/audits/formacao_v12_1_20261017/pendencias/provento_repetido_v12_1/testar_v12_1.py
Importa, sem mudança de regra, data/audits/formacao_v12_20261017/pendencias/provento_repetido_v12/testar_v12.py (as funções da v9
generalizadas para uma lista de construções) e acrescenta uma oitava construção, "v12_1" (data/research/serie_b3_v12_1_20261017: ALLL3 e
SNSL3M), com o mapa de códigos do seu construir.py (ALLL e RAIL > BR_CVM_017450; SNSL e SQIA > BR_CVM_022799) e os eventos da coleta das
277 (eventos_b3_20261002). Os eventos vinculados da construção são refeitos e conferidos contra eventos_vinculados.parquet.
Janelas: as da formação v12.1 (resultado/retornos_formacao.parquet, 3 meses, com retorno) cujo retorno usa a série B3 (somente_b3 ou
corrigido_para_b3, como em return_crosscheck.py) e que não são idênticas (companhia, formação, provider_symbol, entrada e saída) a uma
janela já testada: as da série B3 da v9, as 149 (provento_repetido_nao_testado) e as da v12 (provento_repetido_v12). Esperado: as
janelas novas do ALLL3 (Rumo) e as que a sucessão de liquidez trouxe à Somos e à Sinqia.
Conferências: (B) a reprodução da v9 com as oito construções e o calendário e o Ibovespa da formação v12.1; retorno usado = retorno da
série B3 nas pontas.
Saídas: resultado_teste_v12_1.parquet (uma linha por janela), proventos_repetidos_janelas_v12_1.csv e resultado.json.
"""
import importlib.util
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import polars as pl  # noqa: E402

from marketdata.utils.files import compute_file_sha256  # noqa: E402

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("testar_v12", ROOT / "data/audits/formacao_v12_20261017/pendencias/provento_repetido_v12/testar_v12.py")
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
R, A = ROOT / "data/research", ROOT / "data/audits"
F121 = A / "formacao_v12_1_20261017"
FORMATION = F121 / "resultado"
BUILD = dict(nome="v12_1", series=R / "serie_b3_v12_1_20261017/series_b3.parquet", bound=R / "serie_b3_v12_1_20261017/eventos_vinculados.parquet",
             events=R / "eventos_b3_20261002", codes={"ALLL": "BR_CVM_017450", "RAIL": "BR_CVM_017450", "SNSL": "BR_CVM_022799", "SQIA": "BR_CVM_022799"},
             rebuild_check=True)
BUILDS = T.BUILDS + [BUILD]
TESTED = [A / "formacao_v12_20261017/pendencias/provento_repetido_nao_testado/resultado_teste.parquet",
          A / "formacao_v12_20261017/pendencias/provento_repetido_v12/resultado_teste_v12.parquet"]
KEY, WINDOW = T.KEY, T.WINDOW


def pending():
    r = pl.read_parquet(FORMATION / "retornos_formacao.parquet", columns=WINDOW + ["return_yahoo_adj", "return_correction_type", "horizon_months"]
                        ).filter((pl.col("horizon_months") == 3) & pl.col("return_yahoo_adj").is_not_null()).drop("horizon_months")
    b3_symbol = pl.col("provider_symbol").fill_null("").str.ends_with(".B3")
    r = r.with_columns(pl.when(pl.col("return_correction_type") == "b3_series").then(pl.lit("corrigido_para_b3"))
                       .when(b3_symbol & pl.col("return_correction_type").is_null()).then(pl.lit("somente_b3")).otherwise(None).alias("return_cross_check"))
    w = r.filter(pl.col("return_cross_check").is_not_null()).drop("return_correction_type")
    v9_alerts = pl.read_parquet(T.V9 / "proventos/alertas_janela.parquet", columns=KEY + ["return_cross_check"])
    v9_returns = pl.read_parquet(T.V9_RETURNS, columns=WINDOW + ["horizon_months"]).filter(pl.col("horizon_months") == 3).drop("horizon_months")
    tested = [v9_alerts.filter(pl.col("return_cross_check").is_in(T.B3_SERIES)).join(v9_returns, on=KEY, how="left", validate="1:1").select(WINDOW)]
    tested += [pl.read_parquet(p, columns=WINDOW) for p in TESTED]
    tested = pl.concat([t.cast({c: w.schema[c] for c in WINDOW}) for t in tested]).unique()
    w = w.join(tested, on=WINDOW, how="anti")
    panel = pl.read_parquet(FORMATION / "painel_formacao.parquet", columns=KEY + ["ticker"])
    w = w.join(panel, on=KEY, how="left", validate="1:1").with_columns(
        pl.when(pl.col("provider_symbol").str.ends_with(".B3")).then(pl.col("provider_symbol")).otherwise(pl.col("ticker") + ".B3").alias("b3_symbol"),
        pl.when(pl.col("return_cross_check") == "corrigido_para_b3").then(pl.col("return_yahoo_adj")).otherwise(None).alias("b3_return"),
        pl.lit("nova_v12_1").alias("grupo"), pl.lit(None, pl.String).alias("motivo_nao_testada"))
    return w, {"janelas_b3_com_retorno": r.filter(pl.col("return_cross_check").is_not_null()).height, "ja_testadas": tested.height, "pendentes": w.height}


def main():
    cal, ibov = T.calendar(FORMATION / "calendario.parquet"), T.benchmark(T.YAHOO_V12)
    check_b = T.v9_check(BUILDS, cal, ibov)
    if not check_b["ok"]:
        raise ValueError("as funções generalizadas com a oitava construção não reproduzem a v9")
    w, selection = pending()
    print(json.dumps(selection, ensure_ascii=False))
    out, events, alternative, checks, bars, owner = T.run(w, BUILDS, cal, ibov)
    missing = sorted(s for s in w["b3_symbol"].unique().to_list() if s not in owner)
    if missing:
        raise ValueError(f"símbolo sem série em nenhuma construção: {missing}")
    out, used_diff = T.finish(w, out, bars, cal, owner)
    table = out.select(KEY + ["ticker", "provider_symbol", "b3_symbol", "construcao_serie", "entry", "exit", "return_cross_check", "grupo",
                              "retorno_usado_pct", "provento_repetido_na_janela", "ret_alt_prov_rep_pct", "ret_uma_vez_pct", "dif_alt_menos_usado_pp",
                              "provento_repetido_estado_novo"]).sort(KEY)
    if table.height != w.height or table.select(KEY).is_duplicated().any():
        raise ValueError("resultado fora de uma linha por janela")
    table.write_parquet(O / "resultado_teste_v12_1.parquet")
    (events.join(table.select(KEY + ["grupo"]), on=KEY, how="left") if events.height else events).write_csv(O / "proventos_repetidos_janelas_v12_1.csv")
    by = lambda frame, *cols: [dict(r) for r in frame.group_by(*cols).len().sort(*cols).iter_rows(named=True)]
    rel = lambda p: str(Path(p).resolve().relative_to(ROOT)).replace("\\", "/")
    result = {"janelas": table.height, "selecao": selection, "por_simbolo": by(table, "b3_symbol", "construcao_serie"),
              "por_classe": by(table, "provento_repetido_estado_novo"),
              "janelas_com_repeticao": table.filter(pl.col("provento_repetido_na_janela").is_not_null()).with_columns(
                  pl.col("formation_date", "entry", "exit").cast(pl.String)).to_dicts(),
              "conferencias": {**checks, "retorno_usado_igual_ao_da_serie_b3_max_abs": used_diff},
              "reproducao_v9_oito_construcoes": {k: v for k, v in check_b.items() if k != "eventos_vinculados_refeitos"},
              "inputs_sha256": {rel(p): compute_file_sha256(p) for p in [FORMATION / "retornos_formacao.parquet", FORMATION / "painel_formacao.parquet",
                                                                         FORMATION / "calendario.parquet", BUILD["series"], BUILD["bound"]] + TESTED},
              "code_sha256": {rel(p): compute_file_sha256(p) for p in [Path(__file__), Path(spec.origin)]},
              "outputs_sha256": {f: compute_file_sha256(O / f) for f in ["resultado_teste_v12_1.parquet", "proventos_repetidos_janelas_v12_1.csv"]}}
    (O / "resultado.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: result[k] for k in ["janelas", "por_simbolo", "por_classe", "janelas_com_repeticao"]}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
