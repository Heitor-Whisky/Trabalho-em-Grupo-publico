"""Formação v16: a da v15.5 (data/audits/formacao_v15_5_20261028/formacao_v15_5.json) com o painel contábil v16, o papel RUMO3 da Rumo
Logística e a correção 5 da Fase 1.

Executar da raiz, depois do release-panel v16: python data/audits/formacao_v16_20261028/preparar_formacao_v16.py
e depois: python -m marketdata formation data/audits/formacao_v16_20261028/formacao_v16.json
Muda, em relação à formação v15.5:
- inputs.panel: data/exports/v16_20261028/painel_fundamentos.parquet (o painel v16, com a Rumo Logística e as correções do motor);
- inputs.candidates, inputs.supplementary_prices e inputs.liquidity_volumes: os de preparar_insumos_formacao_v16.py (os da v15.5 mais
  a RUMO3, BRRUMOACNOR3, de 01/04/2015 a 10/03/2017, série RUMO3.B3 tirada do trecho RUMO3 da RAIL3.B3);
- market_signals.signal_previous_selection_predecessors (correção 5): o beta de uma emissora sucessora usa os meses dos papéis que a
  antecessora selecionou antes, nos pares da maturação da base (ABEV3 <- AMBV3, MEAL3 <- IMCH3, TIET <- GETI) e no da Rumo S.A. <- Rumo
  Logística (conversão de 1 para 1 da RUMO3 em RAIL3, documentada no IPE da CVM: sucessao_rumo3_rail3.json).
O resto é o da v15.5. Saída: formacao_v16.json nesta pasta (resultado/).
"""
import json
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SOURCE = ROOT / "data/audits/formacao_v15_5_20261028/formacao_v15_5.json"
EXPECTED = {"panel": "../../exports/v15_1_20261026/painel_fundamentos.parquet", "candidates": "../formacao_v14_20261019/candidatos_v14.csv",
            "supplementary_prices": "../../research/serie_b3_v15_20261024/series_b3_formacao_v15.parquet",
            "liquidity_volumes": "../formacao_v14_20261019/volumes_liquidez_v14.parquet"}
NEW = {"panel": "../../exports/v16_20261028/painel_fundamentos.parquet", "candidates": "candidatos_v16.csv",
       "supplementary_prices": "series_b3_formacao_v16.parquet", "liquidity_volumes": "volumes_liquidez_v16.parquet"}
PREDECESSORS = [{"company_id": "BR_CVM_023264", "predecessor": "BR_CVM_018112"}, {"company_id": "BR_CVM_023574", "predecessor": "BR_CVM_022438"},
                {"company_id": "BR_CVM_018970", "predecessor": "BR_CVM_018350"}, {"company_id": "BR_CVM_017450", "predecessor": "BR_CVM_023450"}]


def main():
    cfg = json.loads(SOURCE.read_text("utf8"))
    for k, v in EXPECTED.items():
        if cfg["inputs"][k] != v:
            raise SystemExit(f"insumo {k} da formação v15.5 inesperado: {cfg['inputs'][k]}")
    base = json.loads((ROOT / "examples/prepare_didactic_panel_v15_5.json").read_text("utf8"))["maturity_predecessors"]
    if base != PREDECESSORS[:3]:
        raise SystemExit("os pares de maturação da base v15.5 mudaram; revise os pares da correção 5")
    ms = cfg["market_signals"]
    if not ms.get("signal_previous_selection") or ms.get("signal_previous_selection_predecessors"):
        raise SystemExit("a formação v15.5 não tinha signal_previous_selection ou já tinha os pares")
    cfg["inputs"] |= NEW
    missing = [v for k, v in NEW.items() if k != "panel" and not (O / v).exists()]
    if missing:
        raise SystemExit(f"rode antes preparar_insumos_formacao_v16.py: faltam {missing}")
    ms["signal_previous_selection_predecessors"] = PREDECESSORS
    (O / "formacao_v16.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"insumos": NEW, "pares": len(PREDECESSORS), "saida": cfg.get("output")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
