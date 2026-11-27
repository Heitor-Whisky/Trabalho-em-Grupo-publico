"""Bloco 8, etapa 8.6: controle das camadas generalizadas. Cada função de marketdata/live/base.py, sobre as entradas da v17, tem de dar a saída da
v17, sem tolerância:
- lineage: metadados_v17.parquet (as variáveis vêm da configuração da base v17, lineage_variables);
- known_revisions: revisoes_conhecidas_por_linha_v17.csv (bytes do CSV);
- scope_equivalence: equivalencia_escopo_b3.csv e equivalencia_escopo_b3_teste.csv (bytes);
- row_flags: marcas_v17.csv (bytes). As tabelas curadas são as que a cadeia da v17 leu; os sucessores saem de sucessoes_liquidez_v17.csv.
- ttm_conflicts: as 1.503 células da trilha v16.2, o controle que montar_marcas_v17.py fazia.
Executar da raiz: python data/audits/bloco8_20261126/base/controle_camadas.py
Saída: controle_camadas.json nesta pasta. Termina com erro se alguma camada não reproduz a v17.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.live import base
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
D = ROOT / "data/audits/didatico_v17_20261030"
V17 = ROOT / "data/audits/v17_20261030"
PIT = V17 / "pit/reintegrado/analytical_long.parquet"
PIT_V162 = ROOT / "data/audits/v16_2_20261030/pit/reintegrado/analytical_long.parquet"
FORMATION = ROOT / "data/audits/formacao_v17_20261030/resultado/painel_formacao.parquet"
DOCUMENTS = ROOT / "data/audits/v16_20261028/documents_v16.parquet"
CONFIG = ROOT / "examples/prepare_didactic_panel_v17.json"
SOURCES = base.FlagSources(
    fixed=ROOT / "data/audits/didatico_v12_4_20261018/marcas_v12_4.csv",
    units=ROOT / "data/research/ff3_capitalizacao_v12_4_20261018/correcoes_capitalizacao_v12_4.csv",
    capitalization_v15=ROOT / "data/research/ff3_capitalizacao_v15_20261024/correcoes_capitalizacao_v15.csv",
    capitalization_v15_3=ROOT / "data/research/ff3_capitalizacao_v15_3_20261027/correcoes_capitalizacao_v15_3.csv",
    capitalization_v17=ROOT / "data/research/ff3_capitalizacao_v17_20261030/correcoes_capitalizacao_v17.csv",
    cfo_levels=D / "niveis_fco_v17.csv",
    successions=ROOT / "data/audits/formacao_v17_20261030/sucessoes_liquidez_v17.csv")
CONFLICT_CELLS_V16_2 = 1503


def same_csv(frame: pl.DataFrame, path: Path) -> dict:
    text = frame.write_csv()
    old = path.read_text("utf8")
    return {"igual": text == old, "linhas": frame.height, "linhas_v17": old.count("\n") - 1}


def main():
    cfg = json.loads(CONFIG.read_text("utf8"))
    res = {}
    variables = base.lineage_variables(cfg)
    lineage = base.lineage(PIT, variables)
    v17 = pl.read_parquet(D / "metadados_v17.parquet")
    res["lineage"] = {"igual": lineage.equals(v17), "linhas": lineage.height, "linhas_v17": v17.height, "variaveis": variables}
    revisions = base.known_revisions(FORMATION, lineage, DOCUMENTS)
    res["known_revisions"] = same_csv(revisions, D / "revisoes_conhecidas_por_linha_v17.csv")
    accounts = [V17 / f"{s}_candidate_accounts_v17.parquet" for s in ("basic", "legacy", "current")]
    catalog, tested = base.scope_equivalence(PIT, lineage, accounts, DOCUMENTS)
    res["scope_equivalence"] = same_csv(catalog, D / "equivalencia_escopo_b3.csv")
    res["scope_equivalence_teste"] = same_csv(tested, D / "equivalencia_escopo_b3_teste.csv")
    control = base.ttm_conflicts(PIT_V162)
    res["ttm_conflicts_v16_2"] = {"igual": control.height == CONFLICT_CELLS_V16_2, "celulas": control.height, "esperadas": CONFLICT_CELLS_V16_2}
    marks, report = base.row_flags(FORMATION, PIT, revisions, SOURCES)
    res["row_flags"] = same_csv(marks, D / "marcas_v17.csv") | {"chaves_curadas_sem_linha": {k: len(v) for k, v in report.items() if k != "sucessores"},
                                                                 "sucessores": report["sucessores"]}
    res["entradas"] = {str(p.relative_to(ROOT)).replace("\\", "/"): compute_file_sha256(p) for p in
                       [CONFIG, FORMATION, DOCUMENTS, *accounts, *[v for v in SOURCES.__dict__.values() if isinstance(v, Path)]]}
    res["aprovado"] = all(v["igual"] for k, v in res.items() if isinstance(v, dict) and "igual" in v)
    (O / "controle_camadas.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
    print(json.dumps({k: {i: v[i] for i in ("igual", "linhas", "linhas_v17", "celulas") if i in v} for k, v in res.items() if isinstance(v, dict) and "igual" in v}, ensure_ascii=False))
    if not res["aprovado"]:
        raise SystemExit("camada que não reproduz a v17 (controle_camadas.json)")


if __name__ == "__main__":
    main()
