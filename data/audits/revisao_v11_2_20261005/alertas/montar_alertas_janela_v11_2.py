"""Alertas por janela de retorno da v11.2 (inputs.window_alerts da base didática v11.2), a partir dos da v11.1.

Executar da raiz, depois da formação v11.2 com correções:
    python data/audits/revisao_v11_2_20261005/alertas/montar_alertas_janela_v11_2.py
Mesmas colunas e funções do construtor da v11.1 (data/audits/revisao_v11_1_20261004/alertas/montar_alertas_janela_v11_1.py, importado
sem mudança de regra) e da v11 (new_rows): a linha da v11.1 é herdada quando a janela da v11.2 é a mesma (mesmo provider_symbol, entrada e
saída); o rótulo muda só se a janela recebeu correção nova na v11.2 (succession_documental -> corrigido_documental). As outras janelas
com retorno (as da Smiles, as recuperadas pelas conversões PN em ON e as que mudaram de instrumento) são classificadas por new_rows, como as
janelas novas da v11: tipo de correção, comparação com a série B3 do papel ou somente_b3.
Saídas: alertas_janela_v11_2.parquet, janelas_refeitas_v11_2.csv (as janelas que não herdam a linha da v11.1), janelas_para_revisao_v11_2.csv
(rótulo não neutro entre as refeitas: entrada do tema E16c) e resumo_v11_2.json.
"""
import importlib.util
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("alertas_v11_1", ROOT / "data/audits/revisao_v11_1_20261004/alertas/montar_alertas_janela_v11_1.py")
M1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M1)
V11 = M1.V11
KEY, LABEL, NEUTRAL = M1.KEY, M1.LABEL, M1.NEUTRAL
ALERTS_V111 = ROOT / "data/audits/revisao_v11_1_20261004/alertas/alertas_janela_v11_1.parquet"
RETURNS_V111 = ROOT / "data/audits/formacao_v11_1_20261004/resultado/retornos_formacao.parquet"
CORRECTIONS_V111 = ROOT / "data/audits/revisao_v11_1_20261004/retornos/correcoes_v11_1.parquet"
FORMATION = ROOT / "data/audits/formacao_v11_2_20261005/resultado"
CORRECTIONS = ROOT / "data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet"


def main():
    base = pl.read_parquet(ALERTS_V111)
    returns = pl.read_parquet(FORMATION / "retornos_formacao.parquet")
    panel = pl.read_parquet(FORMATION / "painel_formacao.parquet", columns=KEY + ["ticker", "predecessor_ticker"])
    corr = pl.read_parquet(CORRECTIONS).select(KEY + ["correction_type"])
    old_corr = pl.read_parquet(CORRECTIONS_V111).select(KEY)
    w = (returns.filter(pl.col("return_yahoo_adj").is_not_null()).select(KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj"]).join(corr, on=KEY, how="left"))
    old_windows = pl.read_parquet(RETURNS_V111, columns=KEY + ["provider_symbol", "entry", "exit", "horizon_months"]).filter(pl.col("horizon_months") == 3).drop("horizon_months")
    same = w.join(old_windows, on=KEY + ["provider_symbol", "entry", "exit"], how="semi").select(KEY)
    new_corr = corr.join(old_corr, on=KEY, how="anti").filter(pl.col("correction_type") != "suspend")
    kept = (base.join(same, on=KEY, how="semi").join(new_corr, on=KEY, how="left")
            .with_columns(pl.col("correction_type").replace_strict(LABEL, default=None).fill_null(pl.col("return_cross_check")).alias("return_cross_check"))
            .drop("correction_type"))
    fresh = w.join(kept.select(KEY), on=KEY, how="anti")
    schema = pl.read_parquet(V11.V9).schema
    added = pl.DataFrame(V11.new_rows(fresh, panel), schema=schema) if fresh.height else pl.DataFrame(schema=schema)
    uncertain = M1.uncertain_subscriptions().with_columns(pl.lit(True).alias("subscricao_banda_maior_1pp"))
    added = (added.with_columns(pl.lit(False).alias("janela_reorganizacao_gol")).join(uncertain, on=KEY, how="left")
             .with_columns(pl.col("subscricao_banda_maior_1pp").fill_null(False)).select(base.columns))
    alerts = pl.concat([kept.select(base.columns), added]).sort(KEY)
    if alerts.select(KEY).is_duplicated().any() or alerts["return_cross_check"].null_count() or alerts.height != w.height:
        raise ValueError("alerta repetido, janela sem classificação ou janela com retorno sem alerta")
    target = O / "alertas_janela_v11_2.parquet"
    alerts.write_parquet(target)
    refeitas = (added.select(KEY + ["return_cross_check"]).join(w.select(KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj"]), on=KEY)
                .join(panel.select(KEY + ["ticker"]), on=KEY).join(base.select(KEY + [pl.col("return_cross_check").alias("rotulo_v11_1")]), on=KEY, how="left"))
    refeitas.sort(KEY).write_csv(O / "janelas_refeitas_v11_2.csv")
    review = refeitas.filter(~pl.col("return_cross_check").is_in(NEUTRAL))
    review.sort(KEY).write_csv(O / "janelas_para_revisao_v11_2.csv")
    count = lambda f: {r["return_cross_check"]: r["len"] for r in f.group_by("return_cross_check").len().sort("return_cross_check").iter_rows(named=True)}
    summary = {"janelas": alerts.height, "herdadas_da_v11_1": kept.height, "refeitas_ou_novas": added.height, "refeitas_por_classe": count(added),
               "novas_sem_linha_na_v11_1": int(refeitas["rotulo_v11_1"].null_count()), "janelas_para_revisao": review.height, "return_cross_check": count(alerts),
               "subscricoes_incertas": int(alerts["subscricao_banda_maior_1pp"].sum()),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [ALERTS_V111, RETURNS_V111, CORRECTIONS_V111, CORRECTIONS,
                                                                                       FORMATION / "retornos_formacao.parquet"]},
               "output_sha256": compute_file_sha256(target), "code": compute_file_sha256(Path(__file__))}
    (O / "resumo_v11_2.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
