"""Configuração da formação v15 (plano v15 de 24/10/2026): a formação v14.1 com as regras novas ligadas e as séries da B3 refeitas.

Executar da raiz, depois do release-panel v15: python data/audits/formacao_v15_20261024/preparar_formacao_v15.py
Parte de data/audits/formacao_v14_1_20261019/formacao_v14_1.json. Muda:
- painel: data/exports/v15_20261024/painel_fundamentos.parquet;
- séries da B3 (B8/C3): supplementary_prices = data/research/serie_b3_v15_20261024/series_b3_formacao_v15.parquet, e em
  signal_reference_series as três origens refeitas (serie_b3_20261002, serie_b3_v11_20261004 e serie_b3_v12_20261017) trocadas pelas
  versões v15, no mesmo lugar da lista (não acrescentadas: os 10 símbolos apareceriam duas vezes);
- capitalização: market_capitalization = data/research/ff3_capitalizacao_v15_20261024/capitalizacao_documental_contemporanea.parquet
  (a da v12.4 com as quantidades documentais da Azul em 2018-03 e 2026-03, curadoria aprovada em 24/10/2026; LEIA_ME da pasta);
- regras da fase 1, todas com teste e marca na linha:
  - B1: instrument_policy.presence_sessions = provider_or_b3_trade (presença pelos negócios da COTAHIST quando falta a barra do Yahoo);
  - B2: endpoint_roll_sessions = 3 (ponta sem negócio rolada até 3 pregões, entrada para frente e saída para trás);
  - A1 e A2: market_signals.event_corrections.event_dates_in_span e known_at_rolled_exit;
  - A3: market_signals.signal_successions_by_date;
  - B6: market_signals.signal_previous_selection (beta com os meses dos papéis selecionados antes pela companhia);
  - B7: market_signals.event_corrections.chain_documented_segments (momentum encadeado pela janela documentada que cobre a quebra).
Saídas: formacao_v15.json e preparar_formacao_v15.json.
"""
import json
import os
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SOURCE = ROOT / "data/audits/formacao_v14_1_20261019/formacao_v14_1.json"
PANEL = ROOT / "data/exports/v15_20261024/painel_fundamentos.parquet"
SERIES = ROOT / "data/research/serie_b3_v15_20261024"
CAPITALIZATION = ROOT / "data/research/ff3_capitalizacao_v15_20261024/capitalizacao_documental_contemporanea.parquet"
REPLACED = {ROOT / "data/research/serie_b3_20261002/series_b3.parquet": SERIES / "serie_b3_20261002/series_b3.parquet",
            ROOT / "data/research/serie_b3_v11_20261004/series_b3.parquet": SERIES / "serie_b3_v11_20261004/series_b3.parquet",
            ROOT / "data/research/serie_b3_v12_20261017/series_b3.parquet": SERIES / "serie_b3_v12_20261017/series_b3.parquet"}
POLICY = {"presence_sessions": "provider_or_b3_trade"}
SIGNALS = {"signal_successions_by_date": True, "signal_previous_selection": True}
EVENTS = {"event_dates_in_span": True, "known_at_rolled_exit": True, "chain_documented_segments": True}


def main():
    cfg = json.loads(SOURCE.read_text("utf8"))
    rel = lambda p: Path(os.path.relpath(p, O)).as_posix()
    absolute = lambda v: (SOURCE.parent / v).resolve()
    inputs = {k: ([rel(absolute(x)) for x in v] if isinstance(v, list) else rel(absolute(v))) for k, v in cfg["inputs"].items()}
    references = [absolute(x) for x in cfg["inputs"]["signal_reference_series"]]
    if not set(REPLACED) <= set(references):
        raise ValueError("origem refeita ausente das séries de referência da v14.1")
    inputs["signal_reference_series"] = [rel(REPLACED.get(p, p)) for p in references]
    inputs["supplementary_prices"] = rel(SERIES / "series_b3_formacao_v15.parquet")
    inputs["panel"] = rel(PANEL)
    inputs["market_capitalization"] = rel(CAPITALIZATION)
    signals = cfg["market_signals"] | SIGNALS
    signals["event_corrections"] = signals["event_corrections"] | EVENTS
    out = {**cfg, "inputs": inputs, "output": "resultado", "instrument_policy": cfg["instrument_policy"] | POLICY,
           "endpoint_roll_sessions": 3, "market_signals": signals}
    (O / "formacao_v15.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    summary = {"base": {str(SOURCE.relative_to(ROOT)): compute_file_sha256(SOURCE)},
               "painel": {"para": str(PANEL.relative_to(ROOT)), "sha256": compute_file_sha256(PANEL) if PANEL.exists() else None},
               "series": {str(k.relative_to(ROOT)): str(v.relative_to(ROOT)) for k, v in REPLACED.items()},
               "capitalizacao": {"de": str(absolute(cfg["inputs"]["market_capitalization"]).relative_to(ROOT)), "para": str(CAPITALIZATION.relative_to(ROOT)),
                                 "sha256": compute_file_sha256(CAPITALIZATION)},
               "chaves": {"instrument_policy": POLICY, "endpoint_roll_sessions": 3, "market_signals": SIGNALS, "event_corrections": EVENTS},
               "saida": compute_file_sha256(O / "formacao_v15.json"), "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "preparar_formacao_v15.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
