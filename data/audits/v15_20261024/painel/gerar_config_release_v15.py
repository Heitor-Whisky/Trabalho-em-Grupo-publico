"""Configuração do release-panel v15: release_panel_v15.json nesta pasta.

Executar da raiz, depois de copiar_para_o_projeto.py e comparar_v15_v14_1.py: python data/audits/v15_20261024/painel/gerar_config_release_v15.py
Parte da configuração do release v14.1 (data/audits/v14_1_20261019/painel/release_panel_v14_1.json), com:
- painel anterior: data/exports/v14_1_20261019 e as lacunas finais da v14.1;
- rodadas: as cópias conferidas da v15 nesta pasta (PIT, reapresentado e ICPC 09, todos refeitos);
- documentos: documents_v15.parquet (as versões do RAD e a DFP 2026);
- allowed_changes: as companhias com diferença no comparador v15 × v14.1 (PIT e ICPC 09, nenhuma sem causa), com as causas. As colunas do
  reapresentado no painel (*_restated) mudam pelas mesmas causas (controles v10, curadoria C2, DFP 2026, dicionário v15; as versões do
  RAD não entram no reapresentado, que usa a última versão): uma companhia com mudança no reapresentado e sem causa no PIT nem no ICPC 09
  faz o script falhar (reapresentado_sem_causa.csv);
- allowed_new_keys: as observações novas de companhias que não são novas no universo, cada uma com a causa lida do documento da
  observação (só DFP 2026 de exercício não civil, A7; outra causa faz o script falhar);
- allowed_columns: as colunas de identificação da política de comparabilidade (versão B v15) e do dicionário;
- quality_gate.scale_explanations: escala/explicacao_escala_suspeita_v15.csv (escala/explicar_escala_v15.py, gerado sobre uma
  tentativa do release, que grava a lista de escala suspeita mesmo quando o portão para);
- aba Empresas: empresas_v14_1.parquet copiada como empresas_v15.parquet.
"""
import json
import os
from collections import defaultdict
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V15 = O.parent
V141 = ROOT / "data/audits/v14_1_20261019"
V14 = ROOT / "data/audits/v14_20261019"
BASE_CFG = V141 / "painel/release_panel_v14_1.json"
POLICY_COLUMNS = {"comparability_policy_version": "v15: política de comparabilidade B v15 (versão nova; regras iguais às da B v14)",
                  "comparability_policy_sha256": "v15: política de comparabilidade B v15 (versão nova; regras iguais às da B v14)",
                  "dictionary_version": "v15: dicionário básico v15 (same_document_growth.zero_comparative_from_prior_document)"}


def rel(p):
    return Path(os.path.relpath(p, O)).as_posix()


def restated_changes():
    """Companies whose restated wide panel differs between v14 (A, the restated used by v14.1) and v15 (B)."""
    a = pl.read_parquet(V14 / "restated/reintegrado/analytical_wide.parquet")
    b = pl.read_parquet(V15 / "restated/reintegrado/analytical_wide.parquet")
    key = ["company_id", "reference_date"]
    j = a.join(b, on=key, how="full", suffix="__b", coalesce=True)
    changed = set()
    for c in [c for c in a.columns if c in b.columns and c not in key and not c.endswith(("_version", "_sha256"))]:
        x, y = pl.col(c), pl.col(c + "__b")
        diff = (x.cast(pl.String) != y.cast(pl.String)).fill_null(True) & ~(x.is_null() & y.is_null())
        if a.schema[c] in (pl.Float64, pl.Float32):
            diff = diff & ~((x - y).abs() <= 1e-9 * (1 + x.abs())).fill_null(False)
        changed |= set(j.filter(diff)["company_id"].to_list())
    return changed


def new_keys(previous_panel, universe, new_flag):
    """Keys of the v15 PIT run absent from the previous panel, for companies not flagged as new: each must come from a DFP 2026."""
    key = ["company_id", "reference_date"]
    old = pl.read_parquet(previous_panel, columns=key).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    new_ids = pl.read_parquet(universe).filter(pl.col(new_flag))["company_id"].to_list()
    keys = (pl.read_parquet(V15 / "pit/reintegrado/analytical_wide.parquet", columns=key)
            .with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
            .join(old, on=key, how="anti").filter(~pl.col("company_id").is_in(new_ids)))
    docs = (pl.scan_parquet(V15 / "pit/reintegrado/analytical_long.parquet").select(*key, "observation_document")
            .with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10)).join(keys.lazy(), on=key, how="semi")
            .unique().collect())
    if docs.group_by(key).len()["len"].max() not in (None, 1) or docs.height != keys.height:
        raise SystemExit("chave nova sem um documento de observação único")
    other = docs.filter(~pl.col("observation_document").str.contains(r"\|DFP\|2026-"))
    if other.height:
        raise SystemExit(f"chave nova que não vem da DFP 2026: {other.head(5).rows()}")
    return [{"company_id": c, "reference_date": d, "cause": f"dfp_2026 (A7, exercício não civil): {doc}"} for c, d, doc in docs.sort(key).rows()]


def main():
    cfg = json.loads(BASE_CFG.read_text("utf8"))
    causes = defaultdict(set)
    for run in ("pit", "icpc09"):
        d = pl.read_csv(V15 / f"diferencas_v15_v14_1_{run}.csv", infer_schema_length=0)
        if d.filter(pl.col("causa") == "outra").height:
            raise SystemExit(f"comparador com diferença sem causa em {run}")
        for company, cause in d.filter(pl.col("causa") != "politica").select("company_id", "causa").unique().iter_rows():
            causes[company].update(x.split(":")[-1] for x in cause.split("+"))
    orphan = sorted(restated_changes() - set(causes))
    pl.DataFrame({"company_id": orphan}, schema={"company_id": pl.String}).write_csv(O / "reapresentado_sem_causa.csv")
    if orphan:
        raise SystemExit(f"{len(orphan)} companhias com mudança no reapresentado e sem causa no PIT nem no ICPC 09 (reapresentado_sem_causa.csv)")
    allowed = {c: "v15 (comparador v15 × v14.1, causas lidas das trilhas): " + ", ".join(sorted(v)) for c, v in sorted(causes.items())}
    prev = ROOT / "data/exports/v14_1_20261019"
    old = pl.read_parquet(prev / "painel_fundamentos.parquet", columns=["company_id"])
    at141 = lambda p: rel((V141 / "painel" / p).resolve())
    added = new_keys(prev / "painel_fundamentos.parquet", (V141 / "painel" / cfg["universe"]).resolve(), cfg["new_flag"])
    cfg.update({
        "release": "v15",
        "output": rel(ROOT / "data/exports/v15_20261024"),
        "previous_delivery": rel(prev),
        "previous_gap_cells": rel(V141 / "pit/lacunas_final/celulas.parquet"),
        "expected_previous": {"rows": old.height, "companies": old["company_id"].n_unique()},
        "runs": {"pit": rel(V15 / "pit/reintegrado"), "restated": rel(V15 / "restated/reintegrado"), "pit_gaps": rel(V15 / "pit/lacunas_final"),
                 "restated_gaps": rel(V15 / "restated/lacunas"), "icpc09": rel(V15 / "icpc09/regeneracao")},
        "documents": rel(V15 / "documents_v15.parquet"), "selection": at141(cfg["selection"]), "universe": at141(cfg["universe"]),
        "allowed_changes": allowed,
        "allowed_new_keys": added,
        "labels": {"previous": "v14_1", "current": "v15", "previous_text": "v14.1", "current_text": "v15", "new_group": "nova_v12", "previous_group": "428_v14_1"},
        "workbook": "../../../PAINEL_FUNDAMENTOS_MESTRADO_v15.xlsx",
        "companies_sheet": "empresas_v15.parquet",
        "guide": {"assunto": "Painel v15", "drop_subject_prefixes": ["O que muda na ", "O que mudou nesta entrega"],
                  "orientacao": ("Painel v15 (plano de 24/10/2026): as versões anteriores dos ITR/DFP reapresentados, baixadas do RAD da CVM, "
                                 "entram com a data de entrega de cada versão (o lucro, a receita e os demais operandos passam a ser conhecidos "
                                 "na data em que foram publicados, e não só na reapresentação); DFP 2026 dos exercícios não civis; PL mantido "
                                 "quando fecha com as subcontas; curadoria documental (PL, escala e escopo com prova no próprio documento); comparativo zero "
                                 "substituído pelo documento do próprio período. Cada célula alterada tem a causa lida na trilha. {rows} "
                                 "observações, {companies} companhias.")},
        "allowed_columns": POLICY_COLUMNS,
        "quality_gate": {**cfg["quality_gate"], **{k: at141(v) for k, v in cfg["quality_gate"].items() if isinstance(v, str)},
                         "scale_explanations": rel(V15 / "escala/explicacao_escala_suspeita_v15.csv"),
                         "controls": rel(V15 / "account_controls_reviewed_v10.parquet"),
                         "accounts": rel(V15 / "current_candidate_accounts_v15.parquet")}})
    target = ROOT / "data/exports/v15_20261024"
    target.mkdir(parents=True, exist_ok=True)
    pl.read_parquet(prev / "empresas_v14_1.parquet").write_parquet(target / "empresas_v15.parquet")
    (O / "release_panel_v15.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"companhias_com_mudanca_documentada": len(allowed), "chaves_novas_permitidas": len(added),
                      "expected_previous": cfg["expected_previous"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
