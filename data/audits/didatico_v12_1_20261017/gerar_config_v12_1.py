"""Gera a configuração da base v12.1: examples/prepare_didactic_panel_v12_1.json, herdando da v12 ("extends").

Executar da raiz, depois de montar_marcas_v12_1.py, da curadoria v12.1 e dos alertas v12.1: python data/audits/didatico_v12_1_20261017/gerar_config_v12_1.py
O "extends" junta dicionários e substitui listas: as listas da v12 (cenários, dicionário, exportação ao Gretl) são lidas da configuração
resolvida da v12 e estendidas aqui. Muda em relação à v12 (plano: docs/pesquisa/PROXIMA_ETAPA_V12.md, decisões de 17/10/2026):
- insumos v12.1: formação v12.1 (painel, retornos e demonstrações anteriores), alertas de janela v12.1, alertas de comparabilidade v12.1
  com a curadoria v12.1 (os da v12 mais o CUR09, juntados pela regra da v12), marcas v12.1 e as janelas já testadas para provento repetido
  (v9, v12 e v12.1); amostra anterior = base v12;
- maturity_predecessors (D1, decisão do pesquisador: contar a antecessora): Ambev S.A. <- Ambev antiga, IMC Alimentação <- IMC Holdings
  e AES Tietê Energia <- AES Tietê SA; as linhas que só amadurecem assim têm maturity_via_predecessor, e o cenário
  sem_maturacao_antecessora é a mesma configuração sem a chave;
- scenario_flags: sem_transicao_ifrs16 (marca transicao_ifrs16, montar_marcas_v12_1.py);
- dicionário e Gretl: transicao_ifrs16 e maturity_via_predecessor.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.config_files import load_config_file

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "examples/prepare_didactic_panel_v12.json"
TARGET = ROOT / "examples/prepare_didactic_panel_v12_1.json"
F = ROOT / "data/audits/formacao_v12_1_20261017"
V12 = ROOT / "data/audits/didatico_v12_20261017"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()
KEY = ["company_id", "formation_date"]
PREDECESSORS = [{"company_id": "BR_CVM_023264", "predecessor": "BR_CVM_018112", "nota": "Ambev S.A. <- Companhia de Bebidas das Américas (Ambev antiga), incorporada em 2013"},
                {"company_id": "BR_CVM_023574", "predecessor": "BR_CVM_022438", "nota": "IMC Alimentação <- International Meal Company Holdings, incorporada em 01/12/2014"},
                {"company_id": "BR_CVM_018970", "predecessor": "BR_CVM_018350", "nota": "AES Tietê Energia <- AES Tietê SA, incorporada em 31/12/2015"}]
IFRS16 = ("sem_transicao_ifrs16", "transicao_ifrs16",
          "Sem as linhas em que a demonstração da formação e a de 12 meses antes estão em regimes de arrendamento diferentes (adoção do CPC 06 (R2)/IFRS 16)")
DICTIONARY = {
    "transicao_ifrs16": ("A demonstração da formação e a de 12 meses antes da mesma companhia estão em regimes de arrendamento diferentes (adoção do CPC 06 (R2)/IFRS 16)",
                         "booleano", "Mesma regra para todas as companhias (lease_regime do painel). O ativo médio e o ativo de 12 meses antes misturam as duas bases; só marca e cenário sem_transicao_ifrs16."),
    "maturity_via_predecessor": ("A linha só completa as quatro formações anteriores utilizáveis contando as da antecessora do D1 (Ambev antiga, IMC Holdings, AES Tietê SA)",
                                 "booleano", "Decisão do pesquisador de 17/10/2026 (continuidade econômica); cenário sem_maturacao_antecessora, a configuração sem maturity_predecessors."),
}
GRETL = {"transicao_ifrs16": "ifrs16_transition", "maturity_via_predecessor": "matur_pred"}


def tested_windows():
    """Windows already tested for repeated payments: those of the v12 delivery (v9 B3-series windows and the v12 tests) plus the v12.1 test."""
    previous = pl.read_parquet(V12 / "janelas_testadas_provento_retornos.parquet")
    new = pl.read_parquet(F / "pendencias/provento_repetido_v12_1/resultado_teste_v12_1.parquet").select(KEY + ["provider_symbol", "entry", "exit"]).with_columns(
        pl.lit(3, previous.schema["horizon_months"]).alias("horizon_months")).cast(previous.schema)
    if new.join(previous.select(KEY), on=KEY, how="semi").height:
        raise SystemExit("janela da v12.1 já entre as testadas da v12")
    windows = pl.concat([previous, new.select(previous.columns)]).sort(KEY)
    windows.write_parquet(O / "janelas_testadas_provento_retornos.parquet")
    windows.select(KEY).write_parquet(O / "janelas_testadas_provento_alertas.parquet")
    return {"v12": previous.height, "v12_1": new.height, "total": windows.height}


def comparability():
    alerts = pl.read_csv(O / "comparabilidade/alertas_comparabilidade_v12_1.csv", infer_schema_length=0)
    curated = pl.read_csv(O / "comparabilidade/curadoria_v12_1/alertas_curadoria_v12_1.csv", infer_schema_length=0)
    merged = pl.concat([alerts, curated], how="vertical")
    flags = ["quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel", "evento_conhecido_na_formacao"]
    texts = [c for c in merged.columns if c not in KEY + flags]
    merged = merged.group_by(KEY, maintain_order=True).agg(  # gerar_config_v12.py: flags by "or", texts side by side
        *[(pl.col(c) == "true").any().cast(pl.String).str.to_lowercase().alias(c) for c in flags],
        *[pl.col(c).filter(pl.col(c).fill_null("") != "").unique(maintain_order=True).str.join(" | ").alias(c) for c in texts]).select(merged.columns)
    target = O / "comparabilidade/alertas_comparabilidade_v12_1_com_curadoria.csv"
    merged.write_csv(target)
    return target


def main():
    base = load_config_file(BASE)
    counts = tested_windows()
    alerts = comparability()
    entries = list(base["dictionary"])
    clash = {e["variable"] for e in entries} & set(DICTIONARY)
    if clash:
        raise SystemExit("entrada repetida no dicionário: " + ", ".join(sorted(clash)))
    entries += [dict(variable=v, definition=d, formula="", unit=u, limitation=l, gretl_name=GRETL[v]) for v, (d, u, l) in DICTIONARY.items()]
    labels = [s[0] for s in base["scenario_flags"]] + [s[0] for s in base["sensitivity_scenarios"]]
    if IFRS16[0] in labels or "sem_maturacao_antecessora" in labels:
        raise SystemExit("cenário da v12.1 já na v12")
    cfg = {
        "extends": "prepare_didactic_panel_v12.json",
        "method_version": "didactic-panel-12.1",
        "output": "../data/exports/mestrado_didatico_v12_1_20261017",
        "inputs": {
            "panel": rel(F / "resultado/painel_formacao.parquet"),
            "returns": rel(F / "resultado/retornos_formacao.parquet"),
            "fallback_panel": rel(F / "resultado/demonstracoes_anteriores.parquet"),
            "previous_sample": "../data/exports/mestrado_didatico_v12_20261017/base_principal.parquet",
            "window_alerts": rel(F / "alertas/alertas_janela_v12_1.parquet"),
            "comparability_alerts": rel(alerts),
            "row_flags": rel(O / "marcas_v12_1.csv"),
            "v9_window_alerts": rel(O / "janelas_testadas_provento_alertas.parquet"),
            "v9_returns": rel(O / "janelas_testadas_provento_retornos.parquet"),
        },
        "maturity_predecessors": [{k: p[k] for k in ("company_id", "predecessor")} for p in PREDECESSORS],
        "scenario_flags": base["scenario_flags"] + [list(IFRS16)],
        "sensitivity_scenarios": base["sensitivity_scenarios"] + [["sem_maturacao_antecessora", {"maturity_predecessors": []}]],
        "gretl_export": {"columns": {**base["gretl_export"]["columns"], **GRETL}},
        "dictionary": entries,
    }
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"saida": str(TARGET.relative_to(ROOT)), "janelas_testadas": counts, "comparabilidade": str(alerts.relative_to(ROOT)),
                      "antecessoras": PREDECESSORS}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
