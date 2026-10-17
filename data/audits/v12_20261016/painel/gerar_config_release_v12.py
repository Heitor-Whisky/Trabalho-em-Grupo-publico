"""Configuração do release-panel v12 (fase 4): release_panel_v12.json nesta pasta.

Executar da raiz: python data/audits/v12_20261016/painel/gerar_config_release_v12.py
Parte da configuração do release v11.2 (data/audits/melhorias_20261016/release/release_panel_v11_2.json), com:
- painel anterior: data/exports/v11_2_20261005 (18.591 linhas, 369 companhias) e as lacunas finais da v11.2;
- rodadas: as cópias conferidas da rodada v12 nesta pasta (copiar_para_o_projeto.py); documentos, seleção e universo da v12 (new_v12);
- allowed_changes: as companhias antigas com diferença no comparador v12 × v11.2 (comparar_v12_v11_2.py, nenhuma sem causa), com as causas
  provadas de cada uma (PIT e reapresentado);
- allowed_columns: as identificações das políticas (versão e sha256), que mudam em todas as linhas;
- as mudanças das colunas montadas na entrega provadas por provar_mudancas_release.py (mudancas_release_provadas.csv) entram em
  allowed_changes;
- renamed_keys: a chave da Camil de 28/02/2024 passa a 29/02/2024 (data de referência corrigida no E07);
- chaves novas do release: dictionary_supplement (painel/dicionario_suplemento_v12.csv, 189 colunas), csv_outputs (painel reapresentado só
  em Parquet) e quality_gate (contas candidatas e controles v8; exigidas sem alerta: chaves, dicionário e escala suspeita, esta com cada linha explicada em
  escala/explicacao_escala_suspeita_v12.csv).
"""
import json
from collections import defaultdict
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V12 = O.parent
BASE_CFG = ROOT / "data/audits/melhorias_20261016/release/release_panel_v11_2.json"


def rel(p):
    import os
    return Path(os.path.relpath(p, O)).as_posix()


def main():
    cfg = json.loads(BASE_CFG.read_text("utf8"))
    causes = defaultdict(set)
    for run in ("pit", "restated"):
        d = pl.read_csv(V12 / f"diferencas_v12_v11_2_{run}.csv", infer_schema_length=0)
        if d.filter(pl.col("causa") == "outra").height:
            raise SystemExit(f"comparador com diferença sem causa em {run}")
        for company, cause in d.select("company_id", "causa").unique().iter_rows():
            causes[company].update(c.split(":")[-1] for c in cause.split("+"))
    proved = O / "mudancas_release_provadas.csv"  # columns built at delivery (route label, ICPC 09), proved by provar_mudancas_release.py
    if proved.exists():
        for company, cause in pl.read_csv(proved, infer_schema_length=0).select("company_id", "causa").unique().iter_rows():
            causes[company].update(cause.split("+"))
    allowed = {c: "v12 (comparador v12 × v11.2 e colunas da entrega, causas provadas na trilha): " + ", ".join(sorted({x for y in v for x in y.split("+")}))
               for c, v in sorted(causes.items())}
    prev = ROOT / "data/exports/v11_2_20261005"
    cfg.update({
        "release": "v12",
        "output": rel(ROOT / "data/exports/v12_20261017"),
        "previous_delivery": rel(prev),
        "previous_gap_cells": rel(ROOT / "data/audits/v11_2_20261005/pit/lacunas_final/celulas.parquet"),
        "expected_previous": {"rows": pl.read_parquet(prev / "painel_fundamentos.parquet", columns=["company_id"]).height,
                              "companies": pl.read_parquet(prev / "painel_fundamentos.parquet", columns=["company_id"])["company_id"].n_unique()},
        "runs": {"pit": rel(V12 / "pit/reintegrado"), "restated": rel(V12 / "restated/reintegrado"), "pit_gaps": rel(V12 / "pit/lacunas_final"),
                 "restated_gaps": rel(V12 / "restated/lacunas"), "icpc09": rel(V12 / "icpc09/regeneracao")},
        "documents": rel(V12 / "documents_v12.parquet"),
        "selection": rel(ROOT / "data/research/round17/selecao_v12.parquet"),
        "universe": rel(ROOT / "data/research/round17/universo_v12.parquet"),
        "new_flag": "new_v12",
        "allowed_changes": allowed,
        "labels": {"previous": "v11_2", "current": "v12", "previous_text": "v11.2", "current_text": "v12", "new_group": "nova_v12",
                   "previous_group": "369_v11_2"},
        "workbook": "../../../PAINEL_FUNDAMENTOS_MESTRADO_v12.xlsx",
        "companies_sheet": "empresas_v12.parquet",
        "guide": {"assunto": "O que muda na v12",
                  "orientacao": ("O painel v11.2 com as correções contábeis da v12 (escala, lucro dos controladores, escopo por operando, tolerância "
                                 "relativa de 0,5%, rota fiscal de exercício em março, Cemig, Camil e Mills), cada célula alterada com a causa "
                                 "provada na trilha, mais as 59 companhias novas do universo sem o requisito de 5 anos: {new_rows} observações "
                                 "novas, {rows} no total, {companies} companhias. Nas linhas novas, as colunas de instrumento e liquidez da v4 e "
                                 "as de retorno ficam vazias: a liquidez e o retorno são medidos na formação.")},
        "allowed_columns": {c: "v12: identificação das políticas da v12 (comparabilidade B v12 e escopo v12) em todas as linhas"
                            for c in ["comparability_policy_version", "comparability_policy_sha256", "scope_policy_version", "scope_policy_sha256"]},
        "renamed_keys": [{"company_id": "BR_CVM_024228", "from": "2024-02-28", "to": "2024-02-29",
                          "motivo": "Camil: data de referência do documento corrigida (E07, data/audits/v12_20261016/e07/correcao_referencia_camil.json)"}],
        "dictionary_supplement": rel(O / "dicionario_suplemento_v12.csv"),
        "csv_outputs": {"parquet_only": ["painel_reapresentado"]},
        "quality_gate": {"accounts": rel(V12 / "current_candidate_accounts_v12.parquet"),
                         "controls": rel(V12 / "account_controls_reviewed_v8.parquet"),
                         "require_ok": ["chaves_painel", "dicionario_painel", "escala_suspeita"],
                         "scale_explanations": rel(V12 / "escala/explicacao_escala_suspeita_v12.csv")}})
    (O / "release_panel_v12.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"companhias_com_mudanca_documentada": len(allowed), "expected_previous": cfg["expected_previous"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
