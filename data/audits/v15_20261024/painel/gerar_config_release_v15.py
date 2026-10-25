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
- allowed_changes também para as companhias cuja mudança está só nas colunas que o comparador não vê (documento e recebimento da
  observação, classes de rota, rótulos de lacuna, alertas de conhecimento), com as causas de metadata_causes, lidas no painel de uma
  tentativa anterior deste release (uma célula sem causa faz o script falhar: metadados_sem_causa.csv);
- allowed_columns: as colunas de identificação das políticas de comparabilidade (versão B v15) e de escopo (v15) e do dicionário;
- quality_gate.scale_explanations: escala/explicacao_escala_suspeita_v15.csv (escala/explicar_escala_v15.py, gerado sobre uma
  tentativa do release, que grava a lista de escala suspeita mesmo quando o portão para);
- aba Empresas: empresas_v14_1.parquet copiada como empresas_v15.parquet.
"""
import importlib.util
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
                  "dictionary_version": "v15: dicionário básico v15 (same_document_growth.zero_comparative_from_prior_document)",
                  "scope_policy_version": "v15: política de escopo v15 (scope_policy_v15.json = v12 + as 3 entradas da curadoria C2, c2/escopo_v15.json)",
                  "scope_policy_sha256": "v15: política de escopo v15 (scope_policy_v15.json = v12 + as 3 entradas da curadoria C2, c2/escopo_v15.json)"}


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


def metadata_causes(previous_panel, known):
    """Causes of the panel cells that the comparator does not see (it compares the variables of the PIT run): the observation metadata,
    the route classes, the gap labels and the knowledge alerts, for the companies without a cause in the comparator. Read on the panel
    of a previous attempt of this release (the release writes the panel before its checks). Per cell, in order:
    - versao_rad: the observation document of B is an RAD version, or the document (of A or B) has an earlier RAD version; for a
      column of variable X (X__route_class, X__gap_cause...), the lineage of X has a cause in causas_v15.cell_cause; for an observation
      column, any variable at the key has one; a gap whose cause in A was source_refiled_after_cutoff, absent in B, of a company with
      an RAD version of a document in the TTM window;
    - diagnostico_a5: the gap label went from basis_context_unwaived to scope_transition_blocked (precedence of the gap audit, fase 0);
    - anything else makes the script fail (metadados_sem_causa.csv)."""
    spec = importlib.util.spec_from_file_location("causas_v15", V15 / "causas_v15.py")
    C = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(C)
    current = ROOT / "data/exports/v15_20261024/painel_fundamentos.parquet"
    if not current.exists():
        raise SystemExit("rode uma tentativa do release-panel v15 antes (o painel dela é lido para as causas dos metadados)")
    key = ["company_id", "reference_date"]
    norm = lambda p: pl.read_parquet(p).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    a, b = norm(previous_panel), norm(current)
    a, b = a.filter(~pl.col("company_id").is_in(sorted(known))), b.filter(~pl.col("company_id").is_in(sorted(known)))
    skip = set(POLICY_COLUMNS) | set(C.POLICY_COLUMNS)
    j = a.join(b, on=key, suffix="__b")
    cells = []
    for c in [c for c in a.columns if c in b.columns and c not in key and c not in skip]:
        x, y = pl.col(c), pl.col(c + "__b")
        if isinstance(a.schema[c], pl.List):
            x, y = x.cast(pl.List(pl.String)).list.join(","), y.cast(pl.List(pl.String)).list.join(",")
        diff = (x.cast(pl.String) != y.cast(pl.String)).fill_null(True) & ~(x.is_null() & y.is_null())
        if a.schema[c] in (pl.Float64, pl.Float32):
            diff = diff & ~((x - y).abs() <= 1e-9 * (1 + x.abs())).fill_null(False)
        hit = j.filter(diff).select(key + ["observation_document", "observation_document__b"]
                                   + [x.cast(pl.String).alias("a"), y.cast(pl.String).alias("b")])
        cells += [r | {"coluna": c} for r in hit.iter_rows(named=True)]
    refs = C.references()
    rad_base = refs["rad_documents"]
    gaps = {s: pl.read_parquet(p, columns=key + ["variable", "causes"]).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
            for s, p in (("a", V141 / "pit/lacunas_final/celulas.parquet"), ("b", V15 / "pit/lacunas_final/celulas.parquet"))}
    long_a, long_b = V141 / "pit/reintegrado/analytical_long.parquet", V15 / "pit/reintegrado/analytical_long.parquet"
    variables = sorted(set(pl.scan_parquet(long_b).select("variable").unique().collect()["variable"].to_list()))
    lin = lambda p, company: {(str(k[0])[:10], k[1]): r for k, r in C.C13._lineage(p, company, variables).items()}
    out = []
    for (company,), g in pl.DataFrame(cells).partition_by("company_id", as_dict=True).items() if cells else []:
        la, lb = lin(long_a, company), lin(long_b, company)
        ga = {(r["reference_date"], r["variable"]): set(r["causes"] or []) for r in gaps["a"].filter(pl.col("company_id") == company).iter_rows(named=True)}
        gb = {(r["reference_date"], r["variable"]): set(r["causes"] or []) for r in gaps["b"].filter(pl.col("company_id") == company).iter_rows(named=True)}
        rad_company = sorted(d for d in rad_base if d.startswith(company + "|"))
        for r in g.iter_rows(named=True):
            d, col = r["reference_date"], r["coluna"]
            docs = {r["observation_document"], r["observation_document__b"]} - {None}
            found = set()
            if r["observation_document__b"] in refs["rad_docs"] or {k.rsplit("|", 2)[0] for k in docs} & rad_base:
                found.add("versao_rad")
            if "__" in col:
                v = col.split("__")[0]
                found |= set(C.cell_cause(la.get((d, v)), lb.get((d, v)), refs))
                if col.endswith(("__gap_cause", "__gap_operand")):
                    if (r["a"] or "").startswith("basis_context_unwaived") and (r["b"] or "").startswith("scope_transition_blocked") or (
                            col.endswith("__gap_operand") and "scope_transition_blocked" in gb.get((d, v), set())
                            and "basis_context_unwaived" in ga.get((d, v), set()) and "scope_transition_blocked" in ga.get((d, v), set())):
                        found.add("diagnostico_a5")
                    year = int(d[:4])
                    if "source_refiled_after_cutoff" in ga.get((d, v), set()) - gb.get((d, v), set()) and any(
                            year - 1 <= int(x.split("|")[2][:4]) <= year for x in rad_company):
                        found.add("versao_rad")
            else:
                for (dd, v) in set(la) | set(lb):
                    if dd == d:
                        found |= set(C.cell_cause(la.get((dd, v)), lb.get((dd, v)), refs))
            out.append({"company_id": company, "reference_date": d, "coluna": col, "a": r["a"], "b": r["b"],
                        "causa": "+".join(sorted(found)) or "outra"})
    schema = {"company_id": pl.String, "reference_date": pl.String, "coluna": pl.String, "a": pl.String, "b": pl.String, "causa": pl.String}
    res = pl.DataFrame(out, schema=schema)
    res.filter(pl.col("causa") == "outra").write_csv(O / "metadados_sem_causa.csv")
    if res.filter(pl.col("causa") == "outra").height:
        raise SystemExit(f"{res.filter(pl.col('causa') == 'outra').height} células de metadados sem causa (metadados_sem_causa.csv)")
    res.write_csv(O / "metadados_com_causa.csv")
    by = defaultdict(set)
    for company, cause in res.select("company_id", "causa").unique().iter_rows():
        by[company].update(cause.split("+"))
    return by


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
    prev = ROOT / "data/exports/v14_1_20261019"
    meta = metadata_causes(prev / "painel_fundamentos.parquet", set(causes))
    allowed = {c: "v15 (comparador v15 × v14.1, causas lidas das trilhas): " + ", ".join(sorted(v)) for c, v in sorted(causes.items())}
    allowed |= {c: "v15 (metadados da observação, rotas e rótulos de lacuna, causas lidas das trilhas): " + ", ".join(sorted(v))
                for c, v in sorted(meta.items())}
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
    print(json.dumps({"companhias_com_mudanca_documentada": len(allowed), "so_metadados": len(meta), "chaves_novas_permitidas": len(added),
                      "expected_previous": cfg["expected_previous"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
