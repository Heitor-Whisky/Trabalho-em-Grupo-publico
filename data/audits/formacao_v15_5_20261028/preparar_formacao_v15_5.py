"""Formação v15.5: a da v15.1 (data/audits/formacao_v15_1_20261026/formacao_v15_1.json) refeita com o código corrigido na revisão geral de
28/10/2026 e a capitalização v15.3.

Executar da raiz: python data/audits/formacao_v15_5_20261028/preparar_formacao_v15_5.py
e depois: python -m marketdata formation data/audits/formacao_v15_5_20261028/formacao_v15_5.json
Muda, em relação à formação v15.1:
- inputs.market_capitalization: a capitalização v15.3 (data/research/ff3_capitalizacao_v15_3_20261027), a que a formação v15.3 aplicava
  depois (só o valor de mercado);
- market_signals.signal_successions_single_month: o mês do sucessor que atravessa a data da sucessão sai da série do beta (ELPL3
  31/12/2017 tinha 61 meses, com nov/2017 duas vezes);
- market_signals.event_corrections.chain_same_bar_rules: o momento encadeado usa os negócios da B3 e o início da ocorrência, como o momento.
O resto (insumos, variantes de evento, corte estrito, B2, B6, B7) é o da v15.1. Saída: formacao_v15_5.json nesta pasta (resultado/). A
trava (trava_formacao_v15_5.py) confere, contra a formação v15.3, que só mudam as colunas de momento, beta e retorno ajustado por fatores.
"""
import json
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SOURCE = ROOT / "data/audits/formacao_v15_1_20261026/formacao_v15_1.json"
CAP_V15 = "../../research/ff3_capitalizacao_v15_20261024/capitalizacao_documental_contemporanea.parquet"
CAP_V15_3 = "../../research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"


def main():
    cfg = json.loads(SOURCE.read_text("utf8"))
    if cfg["inputs"]["market_capitalization"] != CAP_V15:
        raise SystemExit("capitalização da formação v15.1 inesperada")
    ms = cfg["market_signals"]
    if not (ms.get("signal_successions") and ms.get("signal_successions_by_date") and ms["event_corrections"].get("chain_documented_segments")):
        raise SystemExit("a formação v15.1 não tinha as sucessões por data ou o encadeamento ligados")
    if ms.get("signal_successions_single_month") or ms["event_corrections"].get("chain_same_bar_rules"):
        raise SystemExit("a formação v15.1 já tinha as chaves da v15.5")
    cfg["inputs"]["market_capitalization"] = CAP_V15_3
    ms["signal_successions_single_month"] = True
    ms["event_corrections"]["chain_same_bar_rules"] = True
    (O / "formacao_v15_5.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"capitalizacao": CAP_V15_3, "signal_successions_single_month": True, "chain_same_bar_rules": True,
                      "saida": cfg.get("output")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
