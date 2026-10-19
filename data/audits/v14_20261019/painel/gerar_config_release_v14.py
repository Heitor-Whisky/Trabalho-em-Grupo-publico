"""Configuração do release-panel v14: release_panel_v14.json nesta pasta.

Executar da raiz, depois de copiar_para_o_projeto.py e comparar_v14_v13.py: python data/audits/v14_20261019/painel/gerar_config_release_v14.py
Parte da configuração do release v13 (data/audits/v13_20261018/painel/release_panel_v13.json), com:
- painel anterior: data/exports/v13_20261018 (19.211 linhas, 428 companhias) e as lacunas finais da v13;
- rodadas: as cópias conferidas da rodada v14 em data/audits/v14_20261019 (mesmos documentos, seleção e universo);
- allowed_changes: as companhias com diferença no comparador v14 × v13 (comparar_v14_v13.py, nenhuma sem causa), com as causas;
- allowed_columns: a identificação da política de comparabilidade B v14 em todas as linhas;
- aba Empresas: empresas_v13.parquet copiada como empresas_v14.parquet (mesmas companhias e chaves).
Mudanças de colunas montadas na entrega (rótulos de lacuna) conferidas uma a uma entram em DELIVERY_CHANGES.
"""
import json
import os
from collections import defaultdict
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V14 = O.parent
V13 = ROOT / "data/audits/v13_20261018"
BASE_CFG = V13 / "painel/release_panel_v13.json"
DELIVERY_CHANGES = {
    # rodada individual (icpc09/regeneracao), fora do comparador pit/restated: lucro TTM de 2022-09-30 NA -> 2.782.5 milhões, trilha com
    # restricted_context_superseded (a mesma chave da política B v14); conferido célula a célula em 19/10/2026
    "BR_CVM_025585": "ICPC 09 2022-09-30 (net_income_owners_icpc09_ttm, icpc09_agreement_ttm): contexto_restrito na rodada individual",
}


def rel(p):
    return Path(os.path.relpath(p, O)).as_posix()


def main():
    cfg = json.loads(BASE_CFG.read_text("utf8"))
    causes = defaultdict(set)
    for run in ("pit", "restated"):
        d = pl.read_csv(V14 / f"diferencas_v14_v13_{run}.csv", infer_schema_length=0)
        if d.filter(pl.col("causa") == "outra").height:
            raise SystemExit(f"comparador com diferença sem causa em {run}")
        for company, cause in d.filter(pl.col("causa") != "politica").select("company_id", "causa").unique().iter_rows():
            causes[company].update(cause.split("+"))
    allowed = {c: "v14 (comparador v14 × v13, causas lidas das trilhas): " + ", ".join(sorted({x.split(":")[-1] for x in v})) for c, v in sorted(causes.items())}
    for company, cause in DELIVERY_CHANGES.items():
        allowed[company] = (allowed[company] + "; " if company in allowed else "v14: ") + cause
    prev = ROOT / "data/exports/v13_20261018"
    old = pl.read_parquet(prev / "painel_fundamentos.parquet", columns=["company_id"])
    at13 = lambda p: rel((V13 / "painel" / p).resolve())
    cfg.update({
        "release": "v14",
        "output": rel(ROOT / "data/exports/v14_20261019"),
        "previous_delivery": rel(prev),
        "previous_gap_cells": rel(V13 / "pit/lacunas_final/celulas.parquet"),
        "expected_previous": {"rows": old.height, "companies": old["company_id"].n_unique()},
        "runs": {"pit": rel(V14 / "pit/reintegrado"), "restated": rel(V14 / "restated/reintegrado"), "pit_gaps": rel(V14 / "pit/lacunas_final"),
                 "restated_gaps": rel(V14 / "restated/lacunas"), "icpc09": rel(V14 / "icpc09/regeneracao")},
        "documents": at13(cfg["documents"]), "selection": at13(cfg["selection"]), "universe": at13(cfg["universe"]),
        "allowed_changes": allowed,
        "labels": {"previous": "v13", "current": "v14", "previous_text": "v13", "current_text": "v14", "new_group": "nova_v12", "previous_group": "428_v13"},
        "workbook": "../../../PAINEL_FUNDAMENTOS_MESTRADO_v14.xlsx",
        "companies_sheet": "empresas_v14.parquet",
        "guide": {"assunto": "O que muda na v14",
                  "orientacao": ("O painel v13 com as correções da avaliação dos gaps de 19/10/2026: uma linha restrita do mesmo período deixa de "
                                 "bloquear uma rota de operandos válidos (CELGPAR, CEB) e, por decisão do pesquisador, o ativo médio usa o saldo "
                                 "individual do ano anterior quando a companhia passa a consolidar (hipótese marcada). Cada célula alterada tem a "
                                 "causa lida na trilha. {rows} observações, {companies} companhias.")},
        "allowed_columns": {c: "v14: identificação da política de comparabilidade B v14 em todas as linhas"
                            for c in ["comparability_policy_version", "comparability_policy_sha256", "comparability_policy"]},
        "quality_gate": {**cfg["quality_gate"], **{k: at13(v) for k, v in cfg["quality_gate"].items() if isinstance(v, str)}}})
    target = ROOT / "data/exports/v14_20261019"
    target.mkdir(parents=True, exist_ok=True)
    pl.read_parquet(prev / "empresas_v13.parquet").write_parquet(target / "empresas_v14.parquet")
    (O / "release_panel_v14.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"companhias_com_mudanca_documentada": len(allowed), "expected_previous": cfg["expected_previous"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
