"""Gera a configuração da base v15.5: examples/prepare_didactic_panel_v15_5.json, achatada (sem extends).

Executar da raiz, depois da formação v15.5 (data/audits/formacao_v15_5_20261028):
    python data/audits/didatico_v15_5_20261028/gerar_config_v15_5.py
A v15.5 executa as correções da revisão geral de 28/10/2026. A configuração parte da v15.4 resolvida (load_config_file, 15 níveis de
extends) e é gravada inteira, com os caminhos relativos à pasta examples/: é a raiz das versões seguintes, que não dependem mais da
cadeia (flattened_from registra de onde veio). Muda, em relação à v15.4:
- inputs.panel, returns e fallback_panel: a formação v15.5 (beta das sucessões ELPL3 e PCAR3 com cada mês uma vez; retornos e
  demonstrações anteriores idênticos aos da v15.1, conferidos pela trava da formação);
- inputs.previous_sample: a base v15.4;
- features.revenue_growth_pct.inconsistent_flags: revenue_growth_period_irregular (o crescimento comparado entre períodos de tamanhos
  diferentes sai dos conjuntos que o usam; 6 linhas do ampliado na v15.4);
- gretl_export.source_columns_as_na: as colunas brutas ao lado das regressoras (cfo_ttm, net_income_total_ttm, assets_average,
  revenue_ttm) NA no Gretl onde a regressora não é conhecida na data;
- collinearity_sets: colinearidade.csv por conjunto (básico, ampliado, mercado), sem as dependentes;
- dicionário: textos de ret_capm_pct (fim do NEFIN), return_future_pct (fontes do preço), revenue_growth_pct (1º trimestre de
  exercício não civil), revenue_growth_period_irregular (agora sai dos conjuntos) e beta_capm; saem três entradas sem coluna
  (b3_both_endpoints, ebit_margin_pct_known_at_signal, ebit_margin_pct_mixed_scope).
"""
import json
import os
from pathlib import Path

import polars as pl

from marketdata.utils.config_files import load_config_file

ROOT = Path.cwd()
EXAMPLES = ROOT / "examples"
BASE = EXAMPLES / "prepare_didactic_panel_v15_4.json"
TARGET = EXAMPLES / "prepare_didactic_panel_v15_5.json"
FORMATION = ROOT / "data/audits/formacao_v15_5_20261028/resultado"
TRAVA_FORMACAO = ROOT / "data/audits/formacao_v15_5_20261028/trava_formacao_v15_5.json"
NEFIN = ROOT / "data/research/nefin_20261018/nefin_factors.csv"
DROP_ENTRIES = {"b3_both_endpoints", "ebit_margin_pct_known_at_signal", "ebit_margin_pct_mixed_scope"}
SOURCE_COLUMNS = {"cfo_ttm": "cfo_assets_pct", "net_income_total_ttm": "roa_pct", "assets_average": "roa_pct", "revenue_ttm": "asset_turnover"}
SETS = {"basico": ["roa_pct_winsor", "equity_assets_pct_winsor", "ln_assets"],
        "ampliado": ["roa_pct_winsor", "equity_assets_pct_winsor", "ln_assets", "cfo_assets_pct_winsor", "revenue_growth_pct_winsor",
                     "debt_assets_pct_winsor"],
        "mercado": ["roa_pct_winsor", "equity_assets_pct_winsor", "ln_assets", "cfo_assets_pct_winsor", "revenue_growth_pct_winsor",
                    "debt_assets_pct_winsor", "ln_me", "bm_winsor", "mom_pct_winsor", "beta_capm_winsor"]}


def relative(value):
    """An absolute path inside the repository, rewritten relative to examples/ (the folder of the configuration)."""
    if isinstance(value, list):
        return [relative(v) for v in value]
    if isinstance(value, str) and os.path.isabs(value):
        return Path(os.path.relpath(value, EXAMPLES)).as_posix()
    return value


def nefin_end():
    d = pl.read_csv(NEFIN, columns=["Date"])["Date"].max()
    return f"{d[8:10]}/{d[5:7]}/{d[:4]}"


def main():
    if not json.loads(TRAVA_FORMACAO.read_text("utf8")).get("tudo_ok"):
        raise SystemExit("a trava da formação v15.5 não passou")
    cfg = load_config_file(BASE)
    chain = [Path(p).name for p in cfg.pop("extends_resolved", [])]
    cfg.pop("extends", None)
    cfg["inputs"] = {k: relative(v) for k, v in cfg["inputs"].items()}
    leftover = [k for k, v in cfg["inputs"].items() if isinstance(v, str) and os.path.isabs(v)]
    if leftover:
        raise SystemExit(f"caminhos absolutos que sobraram: {leftover}")
    cfg["inputs"].update({
        "panel": relative(str(FORMATION / "painel_formacao.parquet")),
        "returns": relative(str(FORMATION / "retornos_formacao.parquet")),
        "fallback_panel": relative(str(FORMATION / "demonstracoes_anteriores.parquet")),
        "previous_sample": "../data/exports/mestrado_didatico_v15_4_20261028/base_principal.parquet"})
    cfg["method_version"] = "didactic-panel-15.5"
    cfg["output"] = "../data/exports/mestrado_didatico_v15_5_20261028"
    growth = [f for f in cfg["features"] if f["name"] == "revenue_growth_pct"]
    if len(growth) != 1:
        raise SystemExit("revenue_growth_pct ausente ou repetida nas regressoras")
    growth[0]["inconsistent_flags"] = ["revenue_growth_period_irregular"]
    missing = [c for c in SOURCE_COLUMNS if c not in cfg["gretl_export"]["columns"]]
    if missing:
        raise SystemExit(f"colunas brutas fora do Gretl: {missing}")
    cfg["gretl_export"]["source_columns_as_na"] = SOURCE_COLUMNS
    cfg["collinearity_sets"] = SETS
    before = len(cfg["dictionary"])
    cfg["dictionary"] = [e for e in cfg["dictionary"] if e["variable"] not in DROP_ENTRIES]
    if before - len(cfg["dictionary"]) != len(DROP_ENTRIES):
        raise SystemExit("entradas do dicionário a retirar não encontradas")
    end = nefin_end()
    cfg["dictionary_overrides"] = {**cfg.get("dictionary_overrides", {}), **{
        "ret_capm_pct": {"limitation": "Beta CAPM estimado antes da formação; fatores do NEFIN compostos entre a entrada e a saída. Nulo sem "
                                       f"beta ou quando a saída passa de {end} (fim do NEFIN no arquivo usado)."},
        "return_future_pct": {"definition": "Retorno futuro percentual absoluto (não relativo a benchmark) pela série de preço da linha "
                                            "(price_source): Adjusted Close do Yahoo na maioria; COTAHIST da B3, reconstrução documental, OPA "
                                            "em dinheiro ou sucessão de código nas demais (cerca de 20% das linhas)"},
        "revenue_growth_pct": {"limitation": "Mesma base contábil por construção (período atual e comparativo do mesmo arquivo). No 1º trimestre "
                                             "do exercício a janela é de três meses; no 31/03 de companhias com exercício não civil (São Martinho, "
                                             "Brasilagro, Raízen, Cosan e outras) ela tem 9 ou 12 meses. Só definido com comparativo positivo; nulo "
                                             "em caso contrário. Com período comparado irregular (revenue_growth_period_irregular) não é admissível "
                                             "(v15.5)."},
        "revenue_growth_period_irregular": {"limitation": "Meses fora de 3/6/9/12, diferentes entre atual e comparativo ou do esperado pelo ano "
                                                          "fiscal vigente na referência. Desde a v15.5 o crescimento dessas linhas não é admissível: "
                                                          "fica NA na cópia winsorizada e a linha sai dos conjuntos que usam o crescimento "
                                                          "(features.revenue_growth_pct.inconsistent_flags)."},
        "beta_capm": {"limitation": "Até 60 meses antes da formação, mínimo de 24. Em sucessões documentadas, os meses do antecessor até a data "
                                    "da sucessão; desde a v15.5 o mês do sucessor que atravessa essa data sai da série, para que nenhum mês "
                                    "conte duas vezes (ELPL3 e PCAR3, 28 linhas da formação)."},
    }}
    cfg = {"flattened_from": {"configuration": BASE.name, "extends_chain": chain}, **cfg}
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps({"principal": TARGET.relative_to(ROOT).as_posix(), "niveis_achatados": len(chain), "nefin_fim": end,
                      "dicionario_retirado": sorted(DROP_ENTRIES)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
