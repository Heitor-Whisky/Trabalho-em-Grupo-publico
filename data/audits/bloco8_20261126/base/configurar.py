"""Bloco 8, etapa 8.6: as configurações das rodadas da base viva, derivadas de examples/prepare_didactic_panel_v17.json (market.derive_configuration),
numa pasta de C:/motor_execucoes. Cada rodada isola uma classe de causa, como na formação (8.5):
- 1: a formação A de C:/motor_execucoes/bloco8_formacao_2 (mercado da v17, painel do bloco8_1, camadas decididas da Brisanet e da capitalização),
  o universo e a referência de round20 (com a 027693) e o painel contábil do bloco8_1 como escala. As camadas da base são as da v17, sem mudança.
  Contra a base v17, mostra o que as causas da formação fazem na base e o que quebra nas camadas congeladas.
  A linhagem já é a refeita (data/research/base_viva_bloco8_20261126): a preparação recusa valor do painel sem linhagem igual, e a da v17 não tem a 027693.
- 2: a 1 com as outras camadas da trilha refeitas por marketdata/live/base.py (documentos do bloco8_1, marcas, regra B3) e a regra D1 da Brisanet na
  configuração (d1_values).
- 3: a 2 com a formação B (a viva, mercado emendado) e as datas do corte novo (market_coverage_end no último pregão das safras, assessment_date no dia
  seguinte). É a base viva.
Executar da raiz: python data/audits/bloco8_20261126/base/configurar.py <rodada> [pasta] [--sem-arrendamento]   (pasta padrão C:/motor_execucoes/bloco8_base_2)
--sem-arrendamento (rodada inteira nova, decisão B2 de 08/12/2026, PENDENCIAS 0q): debt_assets_pct sobre gross_debt_without_leases
(marketdata.live.base.debt_without_leases), nas features e nos cenários. Use a mesma opção no montar.py da linhagem.
Depois: python -m marketdata prepare-estimation <pasta>/<rodada>/base.json, uma de cada vez.
"""
import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path

from marketdata.live import base, market

ROOT = Path.cwd()
BASE = ROOT / "examples/prepare_didactic_panel_v17.json"
FORMATION = Path("C:/motor_execucoes/bloco8_formacao_2")
NO_LEASES = "--sem-arrendamento" in sys.argv
ARGS = [a for a in sys.argv[1:] if a != "--sem-arrendamento"]
STAGING = Path(ARGS[1]) if len(ARGS) > 1 else Path("C:/motor_execucoes/bloco8_base_2")  # bloco8_base: as rodadas antes da correção da deslistagem
R = ROOT / "data/research"
LAYERS = R / "base_viva_bloco8_20261126"
SUCCESSIONS = R / "formacao_viva_bloco8_20261126/sucessoes_liquidez.csv"
MARKET = R / "mercado_vivo_bloco8_20261126/manifest.json"
PENDING = ["sem_curadoria_pendente", "curadoria_pendente",
           "Sem as linhas que as camadas curadas da v17 não examinaram: companhia ou data de formação novas no Bloco 8 (a 027693 e as linhas de 30/09/2026)"]


def formation(run: str) -> dict:
    out = FORMATION / run / "resultado"
    return {"panel": out / "painel_formacao.parquet", "returns": out / "retornos_formacao.parquet", "fallback_panel": out / "demonstracoes_anteriores.parquet"}


def d1_values(cfg: dict) -> dict:
    """The D1 rule of the base for every cross-issuer succession of the live formation (the Brisanet decision of 26/11/2026): the successor's
    maturity counts the predecessor's history (maturity_predecessors) and its rows with predecessor beta months leave in the succession
    scenario, whose text names the successors. Plus the scenario of the rows the curated layers never examined."""
    rows = [r for r in csv.DictReader(SUCCESSIONS.open(encoding="utf8")) if r["predecessor_company_id"]]
    known = {m["company_id"] for m in cfg["maturity_predecessors"]}
    maturity = cfg["maturity_predecessors"] + [{"company_id": r["company_id"], "predecessor": r["predecessor_company_id"]} for r in rows if r["company_id"] not in known]
    tickers = ", ".join(r["provider_symbol"].split(".")[0] for r in rows)
    flags = [[n, c, f"Sem as linhas dos {len(rows)} sucessores cujo beta usa meses da antecessora ({tickers})"] if c == "sucessao_v17" else [n, c, t]
             for n, c, t in cfg["scenario_flags"]]
    return {"maturity_predecessors": maturity, "scenario_flags": flags + [PENDING]}


def runs() -> dict:
    cfg = json.loads(BASE.read_text("utf8"))
    one = {**formation("A"), "universe": R / "round20/universo_20261103.parquet", "registry": R / "round20/companies_reference_20261103.parquet",
           "scale_panel": ROOT / "data/live/bloco8_1/painel_fundamentos.parquet", "lineage": LAYERS / "metadados.parquet"}
    two = {**one, "documents": ROOT / "data/live/bloco8_1/documentos.parquet", "row_flags": LAYERS / "marcas.csv", "scope_equivalence": LAYERS / "equivalencia_escopo_b3.csv"}
    end = date.fromisoformat(json.loads(MARKET.read_text("utf8"))["fim"])
    dates = {"market_coverage_end": end.isoformat(), "assessment_date": (end + timedelta(days=1)).isoformat()}
    return {"1": (one, {}), "2": (two, d1_values(cfg)), "3": ({**two, **formation("B")}, {**d1_values(cfg), **dates})}


def main():
    run = ARGS[0]
    inputs, values = runs()[run]
    if NO_LEASES:
        rule = base.debt_without_leases(json.loads(BASE.read_text("utf8")))
        values = {**values, "features": rule["features"], "sensitivity_scenarios": rule["sensitivity_scenarios"]}
    folder = STAGING / run
    if folder.exists():
        raise SystemExit(f"{folder} já existe")
    missing = [str(p) for v in inputs.values() for p in (v if isinstance(v, list) else [v]) if not Path(p).exists()]
    if missing:
        raise SystemExit(f"insumos ausentes: {missing}")
    folder.mkdir(parents=True)
    text = market.derive_configuration(BASE, folder / "base.json", inputs={k: [str(x) for x in v] if isinstance(v, list) else str(v) for k, v in inputs.items()},
                                       values=values, output=str(folder / "resultado"), absolute_paths=True)
    (folder / "base.json").write_bytes(text)
    print(json.dumps({"rodada": run, "configuracao": str(folder / "base.json")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
