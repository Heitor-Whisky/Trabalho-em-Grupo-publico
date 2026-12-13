"""Formação v17: a da v16.2 (data/audits/formacao_v16_2_20261030/formacao_v16_2.json) com o painel contábil v17, a capitalização v17, as correções de
retorno e as sucessões novas, e as chaves da v17 ligadas.

Executar da raiz, depois do release-panel v17 e de gerar_listas_formacao_v17.py: python data/audits/formacao_v17_20261030/preparar_formacao_v17.py
e depois: python -m marketdata formation data/audits/formacao_v17_20261030/formacao_v17.json
Mudam quatro insumos (panel, market_capitalization, liquidity_successions, return_corrections) e as chaves abaixo; os demais insumos são os da v16.2
(candidatos, série B3 e volumes ficam na pasta da v16). O texto de cada chave está nas docstrings de market_signals.py e formation_panel.py.
- market_signals: market_value_reference, signal_previous_selection_strict, momentum_compound_segments, e os 5 pares novos em
  signal_previous_selection_predecessors (curadoria/sucessoes/linhas_previstas_fase4.json);
- market_signals.event_corrections: single_window_factor, event_dates_strict;
- raiz: liquidity_successions_cross_issuer, return_to_last_trade, benchmark_asof_days = 5 (a sessão vazia do ^BVSP em 2012-01-02; o valor dos testes).
Ficam desligadas, para a medição: market_signals.signal_previous_selection_gaps e event_corrections.sibling_windows mudam betas existentes.
OPCOES_MEDICAO abaixo liga cada uma, numa configuração à parte: com qualquer uma ligada, a saída é formacao_v17_medicao.json, nunca a da entrega.
Saída: formacao_v17.json. Falha se a configuração da v16.2 não for a esperada, se uma chave já existir ou se faltar insumo.
"""
import json
import os
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V162 = ROOT / "data/audits/formacao_v16_2_20261030"
CURADORIA = ROOT / "data/audits/v17_20261030/curadoria/sucessoes/linhas_previstas_fase4.json"
EXPECTED_INPUTS = {"panel": "../../exports/v16_2_20261030/painel_fundamentos.parquet",
                   "market_capitalization": "../../research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet",
                   "liquidity_successions": "../formacao_v12_1_20261017/sucessoes_liquidez_v12_1.csv",
                   "return_corrections": "../formacao_v12_1_20261017/correcoes_retorno_v12_1.parquet"}
NEW_INPUTS = {"panel": ROOT / "data/exports/v17_20261030/painel_fundamentos.parquet",
              "market_capitalization": ROOT / "data/research/ff3_capitalizacao_v17_20261030/capitalizacao_documental_contemporanea.parquet",
              "liquidity_successions": O / "sucessoes_liquidez_v17.csv", "return_corrections": O / "correcoes_retorno_v17.parquet"}
TOP_KEYS = {"liquidity_successions_cross_issuer": True, "return_to_last_trade": True, "benchmark_asof_days": 5}
SIGNAL_KEYS = {"market_value_reference": True, "signal_previous_selection_strict": True, "momentum_compound_segments": True}
EVENT_KEYS = {"single_window_factor": True, "event_dates_strict": True}
PREDECESSORS_V16_2 = 4
# Só para medir, fora da entrega: mudam betas existentes (decisão de 30/10/2026).
OPCOES_MEDICAO = {"signal_previous_selection_gaps": False, "sibling_windows": False}


def add(block, keys, where):
    clash = [k for k in keys if k in block]
    if clash:
        raise SystemExit(f"chave já existente em {where}: {clash}")
    block.update(keys)


def configure(cfg):
    """The keys of the v17 formation, on a copy of a v16.2 configuration: also the variant so_chaves of gerar_variantes_v17.py, which keeps the v16.2
    inputs. ``liquidity_successions_cross_issuer`` changes nothing there: the v12.1 file has no predecessor_company_id."""
    cfg = json.loads(json.dumps(cfg))
    add(cfg, TOP_KEYS, "raiz")
    add(cfg["market_signals"], SIGNAL_KEYS, "market_signals")
    add(cfg["market_signals"]["event_corrections"], EVENT_KEYS, "event_corrections")
    return cfg


def main():
    cfg = configure(json.loads((V162 / "formacao_v16_2.json").read_text("utf8")))
    wrong = {k: cfg["inputs"].get(k) for k, v in EXPECTED_INPUTS.items() if cfg["inputs"].get(k) != v}
    if wrong:
        raise SystemExit(f"insumos da formação v16.2 inesperados: {wrong}")
    cfg["inputs"].update({k: Path(os.path.relpath(p, O)).as_posix() for k, p in NEW_INPUTS.items()})
    pairs = cfg["market_signals"]["signal_previous_selection_predecessors"]
    new = json.loads(CURADORIA.read_text("utf8"))["signal_previous_selection_predecessors"]
    if len(pairs) != PREDECESSORS_V16_2 or len(new) != 5 or {p["company_id"] for p in pairs} & {p["company_id"] for p in new}:
        raise SystemExit("pares de sucessão inesperados")
    pairs += new
    options = {k: v for k, v in OPCOES_MEDICAO.items() if v}
    if "signal_previous_selection_gaps" in options:
        cfg["market_signals"]["signal_previous_selection_gaps"] = True
    if "sibling_windows" in options:
        cfg["market_signals"]["event_corrections"]["sibling_windows"] = True
    missing = [x for k, v in cfg["inputs"].items() for x in (v if isinstance(v, list) else [v]) if not (O / x).exists()]
    if missing:
        raise SystemExit(f"insumos ausentes: {missing}")
    if options:
        cfg["output"] = "resultado_medicao"
    target = O / ("formacao_v17_medicao.json" if options else "formacao_v17.json")
    target.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"painel": cfg["inputs"]["panel"], "capitalizacao": cfg["inputs"]["market_capitalization"], "saida": cfg["output"], "pares": len(pairs),
                      "opcoes_de_medicao": sorted(options)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
