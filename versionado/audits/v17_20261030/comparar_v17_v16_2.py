"""Comparador da rodada contábil v17 contra a v16.2: cada célula diferente do painel largo com a causa lida das trilhas.

Executar da raiz, depois de copiar_para_o_projeto.py: python data/audits/v17_20261030/comparar_v17_v16_2.py [pit|icpc09|restated ...]
A: a v16.2 (data/audits/v16_2_20261030, as três rodadas). B: a v17 (esta pasta). Uma companhia por vez, com leitura preguiçosa dos largos e
das trilhas: o comparador de painel inteiro já chegou a 19 GB. O piloto (piloto_v17.py) usa as mesmas funções.

Lista fechada de causas (mecanismo de causas_v13.py: célula direta, derivada, ano anterior e trimestre aceito):
- escopo_v17: um dos 24 documentos das entradas novas ou corrigidas da política de escopo está na trilha (componentes, documento da
  observação ou hipóteses), em A ou em B;
- regra_zero_v17: regra MECHANICAL_ZERO_WINDOW_ na trilha, componente de uma regra dessas ou documento delas entre os da célula;
- escala_v17: regra V17-SCALE-, documentos 94368 (Springer), 9734 e 10485 (IGB) entre os da célula ou citados na trilha (a v16.2 lia as linhas
  sem escala corrigida como reapresentação: IGB 2012-09), ou a guarda de escala declarada (declared_scale_guard);
- motor_v17: as chaves novas do motor: dfc_method_guard (accepted_quarters_dfc_methods_differ_in_excluded_scope), basis_status_evidence
  (trimestres aceitos bloqueados por conflito aninhado) e use_analytical_scale (documento com escala corrigida por regra). Este último é
  largo, porque só vê o documento: as células com motor_v17 como causa única vão para "motor_v17_so", para leitura uma a uma;
- conta_nova: as colunas novas, que só existem em B (declaradas em NEW_VARIABLES; contadas à parte, sem células de A para comparar);
- politica: as colunas da política (versão, hash e tolerância);
"outra" tem de ser zero, nenhuma observação pode entrar ou sair e nenhuma coluna pode sumir ou aparecer fora da lista.
A guarda de escala fica em escala_v17 porque corrige o mesmo erro que as regras de fator; o nome de operando (accumulated_operand_naming)
só muda os rótulos das lacunas, fora do painel largo.
Saídas: comparacao_v17_v16_2.json, diferencas_v17_v16_2_<rodada>.csv e companhias_com_causa_<rodada>.csv.
"""
import argparse
import importlib.util
import json
import os
import threading
from pathlib import Path

import polars as pl
import psutil

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("causas_v13", ROOT / "data/audits/v13_20261018/causas_v13.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)
C.LINEAGE = C.LINEAGE + ["observation_document", "hypotheses_json"]
C.POLICY_COLUMNS = C.POLICY_COLUMNS | {"comparability_policy"}
A_ROOT = ROOT / "data/audits/v16_2_20261030"
FLOOR_GB = 4.0
SCALE_DOCS = {"94368", "9734", "10485"}
ZERO_PREFIX = "MECHANICAL_ZERO_WINDOW_"
SCALE_REASON = "declared_scale_contradicted"
GATE = "equity_noncontrolling_gate"
NEW_VARIABLES = {"equity_noncontrolling", "equity_noncontrolling_prior_year_at_current_cutoff", "equity_noncontrolling_average",
                 "equity_controlling", "equity_controlling_prior_year_at_current_cutoff", "equity_controlling_average",
                 GATE, f"{GATE}_prior_year_at_current_cutoff", f"{GATE}_average"}
CAUSES = {"escopo_v17", "regra_zero_v17", "escala_v17", "motor_v17", "conta_nova", "politica"}


def references():
    scope = json.loads((HERE / "preparar_v17.json").read_text("utf8"))["politica_de_escopo"]
    docs = {k.rsplit("|", 1)[-1] for part in ("novas", "correcoes") for k in scope[part]}
    if len(docs) != 24:
        raise SystemExit(f"esperados 24 documentos de escopo, vieram {len(docs)}")
    zero = json.loads((HERE / "curadoria/escopo/regras_zero_v17.json").read_text("utf8"))["rules"]
    catalog = json.loads((HERE / "documentary_control_rules_v8.json").read_text("utf8"))["rules"]
    return {"docs": docs, "zero_ids": {r["match"]["canonical_id"] for r in zero}, "zero_docs": {r["match"]["document_id"] for r in zero},
            "scale_rule_docs": {r["match"]["document_id"] for r in catalog if r.get("corrected_scale") and r.get("corrected_scale") != r["match"].get("scale")}}


def cell_cause(ra, rb, refs):
    ra, rb = ra or {}, rb or {}
    documents = set(ra.get("component_documents") or []) | set(rb.get("component_documents") or []) | {ra.get("observation_document"), rb.get("observation_document")}
    ids = {d.rsplit("|", 1)[-1] for d in documents if d}
    comps = set(ra.get("canonical_components") or []) | set(rb.get("canonical_components") or [])
    hypotheses = (ra.get("hypotheses_json") or "") + (rb.get("hypotheses_json") or "")
    text_a, text_b = ra.get("calculation_json") or "", rb.get("calculation_json") or ""
    text = text_a + text_b
    reasons = set(ra.get("reasons") or []) | set(rb.get("reasons") or [])
    found = []
    if ids & refs["docs"] or any(f'|{d}"' in hypotheses for d in refs["docs"]):
        found.append("escopo_v17")
    if ZERO_PREFIX in text or comps & refs["zero_ids"] or ids & refs["zero_docs"]:
        found.append("regra_zero_v17")
    if ("V17-SCALE-" in text or ids & SCALE_DOCS or any(f'|{d}"' in text for d in SCALE_DOCS) or "declared_scale_contradiction" in text or SCALE_REASON in reasons):
        found.append("escala_v17")
    guard = "accepted_quarters_dfc_methods_differ_in_excluded_scope" in text
    nested = "existing_ttm_scope_or_conflict_requires_resolution" in text_b and "existing_ttm_scope_or_conflict_requires_resolution" not in text_a
    if guard or nested or ids & refs["scale_rule_docs"]:
        found.append("motor_v17")
    return found


C.cell_cause = cell_cause


def watchdog():
    while True:
        if psutil.virtual_memory().available / 2**30 < FLOOR_GB:
            print(f"memória livre abaixo de {FLOOR_GB} GB: interrompendo", flush=True)
            os._exit(3)
        threading.Event().wait(1.0)


def wide_company(path, company):
    return pl.scan_parquet(path).filter(pl.col("company_id") == company).collect()


def companies_of(path):
    return set(pl.scan_parquet(path).select("company_id").unique().collect()["company_id"].to_list())


def compare_company(company, wide_a, wide_b, long_a, long_b, refs):
    """(células com causa, observações só em A, só em B) de uma companhia. Células: as colunas comuns aos dois largos."""
    a, b = wide_company(wide_a, company), wide_company(wide_b, company)
    only_a, only_b = a.join(b, on=C.KEYS, how="anti").height, b.join(a, on=C.KEYS, how="anti").height
    common = [c for c in a.columns if c in b.columns]
    d = C.differences(a.select(common), b.select(common))
    return (C.classify(d, long_a, long_b, refs) if d.height else None), only_a, only_b


def causes_of(frame):
    """As causas elementares de uma coluna 'causa' (sem os prefixos derivada:, ano_anterior: e trimestre_aceito:)."""
    return frame.with_columns(pl.col("causa").str.split("+").list.eval(pl.element().str.split(":").list.last())).explode("causa")


def columns(wide_a, wide_b):
    a, b = (set(pl.scan_parquet(p).collect_schema().names()) for p in (wide_a, wide_b))
    return sorted(a - b), sorted(b - a)


def summarize(frames, only_a, only_b, rows_a, rows_b, gone, extra, wide_b):
    schema = {"company_id": pl.String, "reference_date": pl.String, "a": pl.String, "b": pl.String, "variable": pl.String, "sentido": pl.String, "causa": pl.String}
    d = pl.concat(frames, how="vertical_relaxed") if frames else pl.DataFrame(schema=schema)
    v = d.filter(pl.col("causa") != "politica")
    elementary = set(causes_of(v)["causa"].unique().to_list()) if v.height else set()
    new_cells = pl.scan_parquet(wide_b).select([pl.col(c).is_not_null().sum().alias(c) for c in extra]).collect().to_dicts()[0] if extra else {}
    return d, v, {
        "linhas_A": rows_a, "linhas_B": rows_b, "observacoes_so_em_A": only_a, "observacoes_so_em_B": only_b, "celulas_de_politica": d.height - v.height,
        "celulas_de_variavel": v.height, "por_sentido": dict(v.group_by("sentido").len().sort("sentido").iter_rows()),
        "por_causa": dict(v.group_by("causa").len().sort("len", descending=True).head(40).iter_rows()), "causas_elementares": sorted(elementary),
        "fora_da_lista": sorted(elementary - CAUSES - {"outra"}), "companhias": sorted(v["company_id"].unique().to_list()),
        "outra": v.filter(pl.col("causa") == "outra").height, "outras": v.filter(pl.col("causa") == "outra").head(30).to_dicts(),
        "motor_v17_so": v.filter(pl.col("causa") == "motor_v17").height, "motor_v17_so_celulas": v.filter(pl.col("causa") == "motor_v17").head(50).to_dicts(),
        "colunas_so_em_A": gone, "colunas_novas": extra, "colunas_novas_fora_da_lista": sorted(set(extra) - NEW_VARIABLES), "conta_nova_celulas": new_cells}


def compare(run, refs):
    stage = "regeneracao" if run == "icpc09" else "reintegrado"
    a_dir, b_dir = A_ROOT / run / stage, HERE / run / stage
    wide_a, wide_b, long_a, long_b = a_dir / "analytical_wide.parquet", b_dir / "analytical_wide.parquet", a_dir / "analytical_long.parquet", b_dir / "analytical_long.parquet"
    names_a, names_b = companies_of(wide_a), companies_of(wide_b)
    frames, only_a, only_b, rows_a, rows_b = [], 0, 0, 0, 0
    for company in sorted(names_a | names_b):
        d, oa, ob = compare_company(company, wide_a, wide_b, long_a, long_b, refs)
        only_a, only_b = only_a + oa, only_b + ob
        if d is not None:
            frames.append(d)
    rows_a = pl.scan_parquet(wide_a).select(pl.len()).collect().item()
    rows_b = pl.scan_parquet(wide_b).select(pl.len()).collect().item()
    gone, extra = columns(wide_a, wide_b)
    d, v, result = summarize(frames, only_a, only_b, rows_a, rows_b, gone, extra, wide_b)
    d.sort("company_id", "reference_date", "variable").write_csv(HERE / f"diferencas_v17_v16_2_{run}.csv")
    (causes_of(v).group_by("company_id").agg(pl.col("causa").unique().sort().str.join("+").alias("causas"), pl.len().alias("celulas"))
     .sort("company_id").write_csv(HERE / f"companhias_com_causa_{run}.csv"))
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="*", default=["pit", "icpc09", "restated"])
    args = ap.parse_args()
    threading.Thread(target=watchdog, daemon=True).start()
    refs = references()
    out = HERE / "comparacao_v17_v16_2.json"
    record = json.loads(out.read_text("utf8")) if out.exists() else {}
    for run in args.runs:
        record[run] = compare(run, refs)
        out.write_text(json.dumps(record, ensure_ascii=False, indent=1, default=str), encoding="utf8")
        print(run, json.dumps({k: v for k, v in record[run].items() if k != "outras"}, ensure_ascii=False, indent=1, default=str), flush=True)
    if any(r["outra"] or r["observacoes_so_em_A"] or r["observacoes_so_em_B"] or r["fora_da_lista"] or r["colunas_so_em_A"] or r["colunas_novas_fora_da_lista"]
           for r in record.values()):
        raise SystemExit("diferença sem causa: a rodada para até explicar")


if __name__ == "__main__":
    main()
