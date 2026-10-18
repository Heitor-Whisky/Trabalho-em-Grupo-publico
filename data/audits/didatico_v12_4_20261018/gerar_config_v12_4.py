"""Gera a configuração da base v12.4: examples/prepare_didactic_panel_v12_4.json, herdando da v12.3 ("extends").

Executar da raiz, depois de montar_marcas_v12_4.py: python data/audits/didatico_v12_4_20261018/gerar_config_v12_4.py
Muda em relação à v12.3 (investigação das ausências da v12.3, data/audits/ausencias_v12_3_20261018):
- insumos: formação v12.4 (pontas comprovadas pela B3, janelas corrigidas só quando já encerradas na formação, sucessões no beta,
  capitalização das units) e marcas v12.4;
- diagnostic_labels = "v12.4": a etapa no_listed_candidate (nenhum instrumento listado elegível) deixa de ser contada como
  invalid_liquidity_timing, e o rótulo de endpoint_not_observed diz que a B3 também é conferida;
- cenário sem_preco_bruto_abaixo_1 (marca de montar_marcas_v12_4.py, pelo fechamento bruto da COTAHIST);
- exportação e dicionário de entry/exit_traded_b3_3m e beta_months_predecessor.
"""
import json
from pathlib import Path

from marketdata.utils.config_files import load_config_file

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "examples/prepare_didactic_panel_v12_3.json"
TARGET = ROOT / "examples/prepare_didactic_panel_v12_4.json"
F = ROOT / "data/audits/formacao_v12_4_20261018"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()
SCENARIOS = [["sem_preco_bruto_abaixo_1", "preco_bruto_abaixo_1",
              "Sem as linhas cujo fechamento bruto da COTAHIST na entrada é menor que R$ 1 (papéis de centavos; v12.4, no lugar da marca pelo fechamento do provedor)"]]
EXPORT = ["entry_traded_b3_3m", "exit_traded_b3_3m", "beta_months_predecessor"]
DICTIONARY = {
    "preco_bruto_abaixo_1": ("Fechamento bruto da COTAHIST na entrada da janela menor que R$ 1 (v12.4)", "booleano",
                             "Papel da linhagem no último pregão com negócio até a entrada; corrige preco_abaixo_1, que lê o fechamento do provedor ajustado por grupamentos posteriores."),
    "entry_traded_b3_3m": ("A ponta de entrada foi comprovada por negócio na B3 (v12.4)", "booleano",
                           "endpoint_b3_trades: o volume do Yahoo é zero ou ausente, mas a COTAHIST registra negócio do papel no pregão."),
    "exit_traded_b3_3m": ("A ponta de saída foi comprovada por negócio na B3 (v12.4)", "booleano", "Como entry_traded_b3_3m, na saída."),
    "beta_months_predecessor": ("Meses da janela do beta com o retorno do antecessor da sucessão documentada (v12.4)", "contagem",
                                "signal_successions: meses anteriores à sucessão e ao primeiro mês próprio do sucessor; o mês da sucessão fica sem retorno."),
}
GRETL = {"preco_bruto_abaixo_1": "raw_price_lt_1", "entry_traded_b3_3m": "entry_b3_trade", "exit_traded_b3_3m": "exit_b3_trade",
         "beta_months_predecessor": "beta_months_pred"}


def main():
    base = load_config_file(BASE)
    entries = list(base["dictionary"])
    clash = {e["variable"] for e in entries} & set(DICTIONARY)
    if clash:
        raise SystemExit("entrada repetida no dicionário: " + ", ".join(sorted(clash)))
    entries += [dict(variable=v, definition=d, formula="", unit=u, limitation=l, gretl_name=GRETL[v]) for v, (d, u, l) in DICTIONARY.items()]
    cfg = {
        "extends": "prepare_didactic_panel_v12_3.json",
        "method_version": "didactic-panel-12.4",
        "output": "../data/exports/mestrado_didatico_v12_4_20261018",
        "inputs": {
            "panel": rel(F / "resultado/painel_formacao.parquet"),
            "returns": rel(F / "resultado/retornos_formacao.parquet"),
            "fallback_panel": rel(F / "resultado/demonstracoes_anteriores.parquet"),
            "previous_sample": "../data/exports/mestrado_didatico_v12_3_20261018/base_principal.parquet",
            "row_flags": rel(O / "marcas_v12_4.csv"),
        },
        "diagnostic_labels": "v12.4",
        "scenario_flags": base["scenario_flags"] + SCENARIOS,
        "export_columns": list(dict.fromkeys(base["export_columns"] + EXPORT)),
        "gretl_export": {"columns": {**base["gretl_export"]["columns"], **GRETL}},
        "dictionary": entries,
    }
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"saida": str(TARGET.relative_to(ROOT))}, ensure_ascii=False))


if __name__ == "__main__":
    main()
