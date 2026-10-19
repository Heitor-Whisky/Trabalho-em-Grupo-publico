"""Configuração do release-panel v13: release_panel_v13.json nesta pasta.

Executar da raiz, depois de copiar_para_o_projeto.py e comparar_v13_v12.py: python data/audits/v13_20261018/painel/gerar_config_release_v13.py
Parte da configuração do release v12 (data/audits/v12_20261016/painel/release_panel_v12.json), com:
- painel anterior: data/exports/v12_20261017 (19.211 linhas, 428 companhias) e as lacunas finais da v12;
- rodadas: as cópias conferidas da rodada v13 em data/audits/v13_20261018 (mesmos documentos, seleção e universo da v12; nenhuma companhia
  nova, nenhuma chave nova);
- allowed_changes: as companhias com diferença no comparador v13 × v12 (comparar_v13_v12.py, nenhuma sem causa), com as causas de cada uma;
- allowed_columns: as identificações das políticas (a política de comparabilidade B v13 muda em todas as linhas);
- renamed_keys: nenhuma (a chave da Camil já é 29/02/2024 na v12);
- quality_gate: contas candidatas da v12 e controles v9;
- aba Empresas: empresas_v12.parquet copiada como empresas_v13.parquet (mesmas companhias e chaves).
"""
import json
import os
from collections import defaultdict
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V13 = O.parent
V12 = ROOT / "data/audits/v12_20261016"
BASE_CFG = V12 / "painel/release_panel_v12.json"


DELIVERY_CHANGES = {
    "BR_CVM_012530": "rótulo da lacuna de ebit_ttm_yoy em 12/2014 e 03/2015 (valor continua NA): de basis_operand_restated para "
                     "ratio_undefined_nonpositive_denominator e basis_context_unwaived; com o waiver o operando reapresentado deixa de "
                     "bloquear e fica a causa da definição (EBIT do ano anterior não positivo)",
}


def rel(p):
    return Path(os.path.relpath(p, O)).as_posix()


def main():
    cfg = json.loads(BASE_CFG.read_text("utf8"))
    causes = defaultdict(set)
    for run in ("pit", "restated"):
        d = pl.read_csv(V13 / f"diferencas_v13_v12_{run}.csv", infer_schema_length=0)
        if d.filter(pl.col("causa") == "outra").height:
            raise SystemExit(f"comparador com diferença sem causa em {run}")
        for company, cause in d.filter(pl.col("causa") != "politica").select("company_id", "causa").unique().iter_rows():
            causes[company].update(x.split(":")[-1] for c in cause.split("+") for x in [c])
    allowed = {c: "v13 (comparador v13 × v12, causas lidas das trilhas): " + ", ".join(sorted({x for y in v for x in y.split("+")}))
               for c, v in sorted(causes.items())}
    # delivery columns (gap labels) are built at release and are not in the comparator: changes checked one by one
    for company, cause in DELIVERY_CHANGES.items():
        allowed[company] = (allowed[company] + "; " if company in allowed else "v13: ") + cause
    prev = ROOT / "data/exports/v12_20261017"
    old = pl.read_parquet(prev / "painel_fundamentos.parquet", columns=["company_id"])
    cfg.update({
        "release": "v13",
        "output": rel(ROOT / "data/exports/v13_20261018"),
        "previous_delivery": rel(prev),
        "previous_gap_cells": rel(V12 / "pit/lacunas_final/celulas.parquet"),
        "expected_previous": {"rows": old.height, "companies": old["company_id"].n_unique()},
        "runs": {"pit": rel(V13 / "pit/reintegrado"), "restated": rel(V13 / "restated/reintegrado"), "pit_gaps": rel(V13 / "pit/lacunas_final"),
                 "restated_gaps": rel(V13 / "restated/lacunas"), "icpc09": rel(V13 / "icpc09/regeneracao")},
        "documents": rel(V12 / "documents_v12.parquet"),
        "allowed_changes": allowed,
        "labels": {"previous": "v12", "current": "v13", "previous_text": "v12", "current_text": "v13", "new_group": "nova_v12",
                   "previous_group": "428_v12"},
        "workbook": "../../../PAINEL_FUNDAMENTOS_MESTRADO_v13.xlsx",
        "companies_sheet": "empresas_v13.parquet",
        "guide": {"assunto": "O que muda na v13",
                  "orientacao": ("O painel v12 com as correções contábeis da revisão de 18/10/2026: totais do DFC comparáveis entre os métodos "
                                 "direto e indireto (Allpark, Auren e outras), operando reapresentado aceito quando todos os operandos são "
                                 "posteriores à reapresentação (Engie, Santos Brasil), datas de janela corrigidas (Camil, Jalles), valores "
                                 "corrigidos por evidência documental (BrasilAgro, PetroRecôncavo) e controles do balanço pelo código vigente "
                                 "(Fleury, Vittia). Cada célula alterada tem a causa lida na trilha. {rows} observações, {companies} companhias.")},
        "allowed_columns": {c: "v13: identificação da política de comparabilidade B v13 em todas as linhas"
                            for c in ["comparability_policy_version", "comparability_policy_sha256", "comparability_policy"]},
        "renamed_keys": [],
        "quality_gate": {**cfg["quality_gate"], "controls": rel(V13 / "account_controls_reviewed_v9.parquet")}})
    for k in ("accounts", "scale_explanations"):
        cfg["quality_gate"][k] = rel((V12 / "painel" / cfg["quality_gate"][k]).resolve())
    cfg.pop("dictionary_supplement")  # the v12 dictionary already carries the v12 supplement; v13 adds no column
    # the "Empresas" sheet: the same 428 companies and the same keys as the v12 panel (no key changes), copied with the v13 name
    target = ROOT / "data/exports/v13_20261018"
    target.mkdir(parents=True, exist_ok=True)
    companies = pl.read_parquet(prev / "empresas_v12.parquet")
    companies.write_parquet(target / "empresas_v13.parquet")
    (O / "release_panel_v13.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"companhias_com_mudanca_documentada": len(allowed), "expected_previous": cfg["expected_previous"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
