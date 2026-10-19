"""Configuração do release-panel v14.1: release_panel_v14_1.json nesta pasta.

Executar da raiz, depois de copiar_para_o_projeto.py e comparar_v14_1_v14.py: python data/audits/v14_1_20261019/painel/gerar_config_release_v14_1.py
Parte da configuração do release v14 (data/audits/v14_20261019/painel/release_panel_v14.json), com:
- painel anterior: data/exports/v14_20261019 (19.211 linhas, 428 companhias) e as lacunas finais da v14;
- rodadas: as cópias conferidas da v14.1 em data/audits/v14_1_20261019 (PIT e ICPC 09 novos; o reapresentado é o da v14);
- allowed_changes: as companhias com diferença no comparador v14.1 × v14 (PIT e ICPC 09, nenhuma sem causa), com as causas;
- allowed_columns: nenhuma (a política de comparabilidade é a mesma da v14);
- aba Empresas: empresas_v14.parquet copiada como empresas_v14_1.parquet (mesmas companhias e chaves).
"""
import json
import os
from collections import defaultdict
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V141 = O.parent
V14 = ROOT / "data/audits/v14_20261019"
BASE_CFG = V14 / "painel/release_panel_v14.json"
DELIVERY_CHANGES = {}


def rel(p):
    return Path(os.path.relpath(p, O)).as_posix()


def main():
    cfg = json.loads(BASE_CFG.read_text("utf8"))
    causes = defaultdict(set)
    for run in ("pit", "icpc09"):
        d = pl.read_csv(V141 / f"diferencas_v14_1_v14_{run}.csv", infer_schema_length=0)
        if d.filter(pl.col("causa") == "outra").height:
            raise SystemExit(f"comparador com diferença sem causa em {run}")
        for company, cause in d.filter(pl.col("causa") != "politica").select("company_id", "causa").unique().iter_rows():
            causes[company].update(cause.split("+"))
    allowed = {c: "v14.1 (comparador v14.1 × v14, causas lidas das trilhas): " + ", ".join(sorted({x.split(":")[-1] for x in v}))
               for c, v in sorted(causes.items())}
    for company, cause in DELIVERY_CHANGES.items():
        allowed[company] = (allowed[company] + "; " if company in allowed else "v14.1: ") + cause
    prev = ROOT / "data/exports/v14_20261019"
    old = pl.read_parquet(prev / "painel_fundamentos.parquet", columns=["company_id"])
    at14 = lambda p: rel((V14 / "painel" / p).resolve())
    cfg.update({
        "release": "v14.1",
        "output": rel(ROOT / "data/exports/v14_1_20261019"),
        "previous_delivery": rel(prev),
        "previous_gap_cells": rel(V14 / "pit/lacunas_final/celulas.parquet"),
        "expected_previous": {"rows": old.height, "companies": old["company_id"].n_unique()},
        "runs": {"pit": rel(V141 / "pit/reintegrado"), "restated": rel(V141 / "restated/reintegrado"), "pit_gaps": rel(V141 / "pit/lacunas_final"),
                 "restated_gaps": rel(V141 / "restated/lacunas"), "icpc09": rel(V141 / "icpc09/regeneracao")},
        "documents": at14(cfg["documents"]), "selection": at14(cfg["selection"]), "universe": at14(cfg["universe"]),
        "allowed_changes": allowed,
        "labels": {"previous": "v14", "current": "v14.1", "previous_text": "v14", "current_text": "v14.1", "new_group": "nova_v12", "previous_group": "428_v14"},
        "workbook": "../../../PAINEL_FUNDAMENTOS_MESTRADO_v14_1.xlsx",
        "companies_sheet": "empresas_v14_1.parquet",
        "guide": {"assunto": "O que muda na v14.1",
                  "orientacao": ("O painel v14 com a regra uniforme da auditoria independente de 19/10/2026: um documento posterior da mesma "
                                 "referência, recebido depois do documento fixado da observação, supre uma conta ausente dele, com a data de "
                                 "recebimento real (Sinqia, FCO de 2021). Cada célula alterada tem a causa lida na trilha. {rows} observações, "
                                 "{companies} companhias.")},
        "allowed_columns": {},
        "quality_gate": {**cfg["quality_gate"], **{k: at14(v) for k, v in cfg["quality_gate"].items() if isinstance(v, str)}}})
    target = ROOT / "data/exports/v14_1_20261019"
    target.mkdir(parents=True, exist_ok=True)
    pl.read_parquet(prev / "empresas_v14.parquet").write_parquet(target / "empresas_v14_1.parquet")
    (O / "release_panel_v14_1.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"companhias_com_mudanca_documentada": len(allowed), "expected_previous": cfg["expected_previous"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
