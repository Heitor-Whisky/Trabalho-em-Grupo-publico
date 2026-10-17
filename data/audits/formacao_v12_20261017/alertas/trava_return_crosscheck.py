"""Trava do módulo marketdata/services/return_crosscheck.py (B2 da v12): refaz os alertas de janela da v11.2 pelo módulo.

Executar da raiz: python data/audits/formacao_v12_20261017/alertas/trava_return_crosscheck.py
Mesmos insumos de data/audits/revisao_v11_2_20261005/alertas/montar_alertas_janela_v11_2.py:
- alertas e janelas anteriores: os da v11.1 (alertas_janela_v11_1.parquet, retornos da formação v11.1 com correções);
- formação: data/audits/formacao_v11_2_20261005/resultado, com as correções da v11.2 e as da v11.1 como anteriores;
- séries B3: a lista do construtor da v11 (277, recuperadas, v11, sucessões e Fictor, nessa ordem);
- marcas nas janelas novas: subscricao_banda_maior_1pp pela função da v11.1 (E10 e E17c); janela_reorganizacao_gol falsa.
O resultado tem de ser igual, linha a linha, a data/audits/revisao_v11_2_20261005/alertas/alertas_janela_v11_2.parquet (11.301
janelas). Saída: trava_return_crosscheck.json.
"""
import importlib.util
import json
from pathlib import Path

import polars as pl

from marketdata.services import return_crosscheck as rc
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("alertas_v11_1", ROOT / "data/audits/revisao_v11_1_20261004/alertas/montar_alertas_janela_v11_1.py")
M1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M1)
ALERTS_V111 = ROOT / "data/audits/revisao_v11_1_20261004/alertas/alertas_janela_v11_1.parquet"
RETURNS_V111 = ROOT / "data/audits/formacao_v11_1_20261004/resultado/retornos_formacao.parquet"
CORRECTIONS_V111 = ROOT / "data/audits/revisao_v11_1_20261004/retornos/correcoes_v11_1.parquet"
FORMATION = ROOT / "data/audits/formacao_v11_2_20261005/resultado"
CORRECTIONS = ROOT / "data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet"
EXPECTED = ROOT / "data/audits/revisao_v11_2_20261005/alertas/alertas_janela_v11_2.parquet"
VISTA = str(ROOT / "data/research/cotahist_vista_v11_20261004/anos/*.parquet")


def main():
    previous = pl.read_parquet(ALERTS_V111)
    previous_windows = pl.read_parquet(RETURNS_V111).filter(pl.col("horizon_months") == 3)
    returns = pl.read_parquet(FORMATION / "retornos_formacao.parquet")
    panel = pl.read_parquet(FORMATION / "painel_formacao.parquet", columns=rc.KEY + ["ticker", "predecessor_ticker"])
    corrections, previous_corrections = pl.read_parquet(CORRECTIONS), pl.read_parquet(CORRECTIONS_V111)
    symbols = set((panel["ticker"].drop_nulls() + ".B3").to_list()) | set(returns["provider_symbol"].drop_nulls())
    tickers = {t for r in panel.iter_rows(named=True) if r["ticker"] for t in rc.lineage(r["ticker"], r["predecessor_ticker"])}
    bars = rc.series_bars([p for p in M1.V11.SERIES if p.exists()], symbols)
    vista = rc.vista_sessions(VISTA, tickers)
    flags = {"janela_reorganizacao_gol": pl.DataFrame(schema={"company_id": pl.String, "formation_date": pl.Date}),
             "subscricao_banda_maior_1pp": M1.uncertain_subscriptions()}
    alerts, details = rc.build(previous, previous_windows, returns, panel, corrections, previous_corrections, bars, vista, flags=flags)
    expected = pl.read_parquet(EXPECTED)
    equal = alerts.equals(expected)
    if not equal:
        diff = alerts.join(expected, on=rc.KEY, how="full", suffix="_v11_2", nulls_equal=True)
        cols = [c for c in expected.columns if c not in rc.KEY]
        bad = diff.filter(pl.any_horizontal([~pl.col(c).eq_missing(pl.col(c + "_v11_2")) for c in cols]))
        print(bad.head(10))
        raise ValueError(f"alertas do módulo diferentes dos da v11.2 em {bad.height} janelas")
    out = {"janelas": alerts.height, "herdadas": details["kept"].height, "refeitas_ou_novas": details["added"].height, "iguais_aos_da_v11_2": equal,
           "return_cross_check": dict(alerts.group_by("return_cross_check").len().sort("return_cross_check").iter_rows()),
           "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [ALERTS_V111, RETURNS_V111, CORRECTIONS_V111, CORRECTIONS,
                                                                                   FORMATION / "retornos_formacao.parquet", EXPECTED]},
           "modulo_sha256": compute_file_sha256(ROOT / "marketdata/services/return_crosscheck.py"), "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "trava_return_crosscheck.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in out.items() if k != "inputs"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
