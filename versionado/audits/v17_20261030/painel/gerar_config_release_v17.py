"""Configuração do release-panel v17: release_panel_v17.json nesta pasta.

Executar da raiz, depois de copiar_para_o_projeto.py e comparar_v17_v16_2.py, e de novo depois de uma tentativa do release (as causas dos
metadados leem o painel dela): python data/audits/v17_20261030/painel/gerar_config_release_v17.py
Parte da configuração do release v16.2, com:
- painel anterior: data/exports/v16_2_20261030 e as lacunas finais da v16.2;
- rodadas: PIT, reapresentado e ICPC 09 da v17 (cópias conferidas na pasta da v17);
- documentos, seleção e universo: os da v16 (a v17 não muda o universo); contas e controles do portão: os da v17;
- allowed_changes: as companhias com diferença no comparador v17 × v16.2 (nenhuma sem causa) e as de mudança só nas colunas que o comparador
  não vê, com a causa lida nas trilhas (metadados_com_causa.csv; uma célula sem causa faz o script falhar);
- dictionary_supplement: as 9 colunas da conta 2.03.09 (dicionario_suplemento_v17.csv);
- allowed_columns: as identificações das políticas e os rótulos *__gap_operand, renomeados pela chave accumulated_operand_naming (um rótulo que nasce ou some
  fora das companhias com causa faz o script falhar);
- allowed_new_keys: nenhuma, e nenhuma chave nova é aceita;
- explicacao_escala_suspeita_v17.csv: a lista da v16 sem as 6 linhas que deixaram de ser suspeitas, porque o valor foi corrigido na v17;
- aba Empresas: a da v16.2, como empresas_v17.parquet.
"""
import importlib.util
import json
import os
from collections import defaultdict
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V17 = O.parent
V162 = ROOT / "data/audits/v16_2_20261030"
V16 = ROOT / "data/audits/v16_20261028"
BASE_CFG = V162 / "painel/release_panel_v16_2.json"
PREV = ROOT / "data/exports/v16_2_20261030"
CURRENT = ROOT / "data/exports/v17_20261030"
KEY = ["company_id", "reference_date"]
SCALE_NOTES = V16 / "escala/explicacao_escala_suspeita_v16.csv"
SCALE_FIXED = {("BR_CVM_006815", "2011-03-31"), ("BR_CVM_006815", "2011-06-30"), ("BR_CVM_010960", "2020-03-31"), ("BR_CVM_018368", "2023-12-31"),
               ("BR_CVM_021393", "2026-03-31"), ("BR_CVM_021393", "2026-06-30")}
_spec = importlib.util.spec_from_file_location("comparar_v17", V17 / "comparar_v17_v16_2.py")
CMP = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CMP)


def rel(p):
    return Path(os.path.relpath(p, O)).as_posix()


def metadata_causes(known):
    """Cells of the panel the comparator does not see, for the companies without a comparator cause, with the cause read in the lineage
    of A (v16.2) and B (v17). Before the release attempt there is no v17 panel: then every company is left to the comparator."""
    current = CURRENT / "painel_fundamentos.parquet"
    if not current.exists():
        return {}, None
    norm = lambda p: pl.read_parquet(p).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    a, b = norm(PREV / "painel_fundamentos.parquet"), norm(current)
    a, b = a.filter(~pl.col("company_id").is_in(sorted(known))), b.filter(~pl.col("company_id").is_in(sorted(known)))
    skip = {"comparability_policy_version", "comparability_policy_sha256", "dictionary_version", "scope_policy_version", "scope_policy_sha256"}
    labels = [c for c in a.columns if c.endswith("__gap_operand")]
    skip |= set(labels)
    j = a.join(b, on=KEY, suffix="__b")
    born = [c for c in labels if j.filter(pl.col(c).is_null() != pl.col(c + "__b").is_null()).height]
    if born:
        raise SystemExit(f"rótulo de operando nasceu ou sumiu fora das companhias com causa: {born}")
    cells = []
    for c in [c for c in a.columns if c in b.columns and c not in KEY and c not in skip]:
        x, y = pl.col(c), pl.col(c + "__b")
        if isinstance(a.schema[c], pl.List):
            x, y = x.cast(pl.List(pl.String)).list.join(","), y.cast(pl.List(pl.String)).list.join(",")
        diff = (x.cast(pl.String) != y.cast(pl.String)).fill_null(True) & ~(x.is_null() & y.is_null())
        if a.schema[c] in (pl.Float64, pl.Float32):
            diff = diff & ~((x - y).abs() <= 1e-9 * (1 + x.abs())).fill_null(False)
        cells += [r | {"coluna": c} for r in j.filter(diff).select(KEY + [x.cast(pl.String).alias("a"), y.cast(pl.String).alias("b")]).iter_rows(named=True)]
    refs = CMP.references()
    restated_a, restated_b = V162 / "restated/reintegrado/analytical_long.parquet", V17 / "restated/reintegrado/analytical_long.parquet"
    long_a, long_b = V162 / "pit/reintegrado/analytical_long.parquet", V17 / "pit/reintegrado/analytical_long.parquet"
    variables = sorted(set(pl.scan_parquet(long_b).select("variable").unique().collect()["variable"].to_list()))
    lin = lambda p, company: {(str(k[0])[:10], k[1]): r for k, r in CMP.C._lineage(p, company, variables).items()}
    out = []
    for (company,), g in pl.DataFrame(cells).partition_by("company_id", as_dict=True).items() if cells else []:
        la, lb = lin(long_a, company), lin(long_b, company)
        growth = sorted({c.split("_ttm_yoy_single_basis")[0] + "_ttm_yoy" for c in g["coluna"].to_list() if "_ttm_yoy_single_basis" in c})
        ra = rb = {}
        if growth:
            lin_r = lambda p: {(str(k[0])[:10], k[1]): r for k, r in CMP.C._lineage(p, company, growth).items()}
            ra, rb = lin_r(restated_a), lin_r(restated_b)
        for r in g.iter_rows(named=True):
            d, col = r["reference_date"], r["coluna"]
            before, after = set((r["a"] or "").split(",")), set((r["b"] or "").split(","))
            if col == "variables_known_later" and before <= after and after - before <= CMP.NEW_VARIABLES:
                found = {"conta_nova"}  # the 2.03.09 columns enter the list of variables known later; nothing else moves
            elif "_ttm_yoy_single_basis" in col:
                k = (d, col.split("_ttm_yoy_single_basis")[0] + "_ttm_yoy")
                found = set(CMP.cell_cause(ra.get(k), rb.get(k), refs))
            elif "__" in col:
                found = set(CMP.cell_cause(la.get((d, col.split("__")[0])), lb.get((d, col.split("__")[0])), refs))
            else:
                found = set().union(*[CMP.cell_cause(la.get(k), lb.get(k), refs) for k in set(la) | set(lb) if k[0] == d] or [set()])
            out.append({"company_id": company, "reference_date": d, "coluna": col, "a": r["a"], "b": r["b"], "causa": "+".join(sorted(found)) or "outra"})
    schema = {"company_id": pl.String, "reference_date": pl.String, "coluna": pl.String, "a": pl.String, "b": pl.String, "causa": pl.String}
    res = pl.DataFrame(out, schema=schema)
    res.filter(pl.col("causa") == "outra").write_csv(O / "metadados_sem_causa.csv")
    if res.filter(pl.col("causa") == "outra").height:
        raise SystemExit(f"{res.filter(pl.col('causa') == 'outra').height} células de metadados sem causa (metadados_sem_causa.csv)")
    res.write_csv(O / "metadados_com_causa.csv")
    by = defaultdict(set)
    for company, cause in res.select("company_id", "causa").unique().iter_rows():
        by[company].update(cause.split("+"))
    return by, res.height


def scale_notes():
    """The v16 explanations of the suspected rows, without the rows the v17 corrected; each of those must still be listed there."""
    notes = pl.read_csv(SCALE_NOTES, infer_schema_length=0)
    keys = pl.DataFrame(sorted(SCALE_FIXED), schema=KEY, orient="row")
    if notes.join(keys, on=KEY).height != len(SCALE_FIXED):
        raise SystemExit("linhas de escala corrigidas ausentes da lista da v16")
    notes.join(keys, on=KEY, how="anti").write_csv(O / "explicacao_escala_suspeita_v17.csv")


def main():
    cfg = json.loads(BASE_CFG.read_text("utf8"))
    scale_notes()
    causes = defaultdict(set)
    for run in ("pit", "icpc09", "restated"):
        d = pl.read_csv(V17 / f"diferencas_v17_v16_2_{run}.csv", infer_schema_length=0)
        if d.filter(pl.col("causa") == "outra").height:
            raise SystemExit(f"comparador com diferença sem causa em {run}")
        for company, cause in d.filter(pl.col("causa") != "politica").select("company_id", "causa").unique().iter_rows():
            causes[company].update(x.split(":")[-1] for x in cause.split("+"))
    meta, meta_cells = metadata_causes(set(causes))
    allowed = {c: "v17 (comparador v17 × v16.2, causas lidas das trilhas): " + ", ".join(sorted(v)) for c, v in sorted(causes.items())}
    allowed |= {c: "v17 (metadados da observação, rotas e rótulos de lacuna, causas lidas das trilhas): " + ", ".join(sorted(v)) for c, v in sorted(meta.items())}
    old = pl.read_parquet(PREV / "painel_fundamentos.parquet", columns=KEY).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    wide = pl.read_parquet(V17 / "pit/reintegrado/analytical_wide.parquet", columns=KEY).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    if wide.join(old, on=KEY, how="anti").height:
        raise SystemExit("chaves novas na v17")
    scope = json.loads((V17 / "preparar_v17.json").read_text("utf8"))["politica_de_escopo"]
    entries = len(scope["novas"]) + len(scope["correcoes"])
    cfg.update({
        "release": "v17",
        "output": rel(CURRENT),
        "previous_delivery": rel(PREV),
        "previous_gap_cells": rel(V162 / "pit/lacunas_final/celulas.parquet"),
        "expected_previous": {"rows": old.height, "companies": old["company_id"].n_unique()},
        "runs": {"pit": rel(V17 / "pit/reintegrado"), "restated": rel(V17 / "restated/reintegrado"), "pit_gaps": rel(V17 / "pit/lacunas_final"),
                 "restated_gaps": rel(V17 / "restated/lacunas"), "icpc09": rel(V17 / "icpc09/regeneracao")},
        "allowed_changes": allowed,
        "allowed_new_keys": [],
        "dictionary_supplement": "dicionario_suplemento_v17.csv",
        "labels": {"previous": "v16_2", "current": "v17", "previous_text": "v16.2", "current_text": "v17", "new_group": "nova_v16", "previous_group": "429_v16_2"},
        "workbook": "../../../PAINEL_FUNDAMENTOS_MESTRADO_v17.xlsx",
        "companies_sheet": "empresas_v17.parquet",
        "guide": cfg["guide"] | {"assunto": "Painel v17", "orientacao": (
            f"Painel v17 (30/10/2026): o v16.2 com {entries} entradas novas ou corrigidas da política de escopo, regras para janelas consolidadas zeradas por "
            "modelo de arquivo, correção de escala de Springer e IGB, guardas novas do motor e a conta 2.03.09 (patrimônio dos controladores e participação dos "
            "não controladores). Cada célula alterada tem a causa lida na trilha. {rows} observações, {companies} companhias.")},
        "renamed_keys": [],
    })
    cfg["quality_gate"] |= {"accounts": rel(V17 / "current_candidate_accounts_v17.parquet"), "controls": rel(V17 / "account_controls_reviewed_v12.parquet"),
                            "scale_explanations": "explicacao_escala_suspeita_v17.csv"}
    cfg["allowed_columns"] = {k: f"v17: política de escopo v17 (scope_policy_v17.json, {entries} entradas novas ou corrigidas)"
                              for k in ("scope_policy_version", "scope_policy_sha256")}
    cfg["allowed_columns"] |= {k: "v17: política de comparabilidade v17 (policy_B_v17.json)" for k in ("comparability_policy_version", "comparability_policy_sha256")}
    panel_columns = pl.scan_parquet(PREV / "painel_fundamentos.parquet").collect_schema().names()
    cfg["allowed_columns"] |= {k: "v17: rótulo do operando da lacuna renomeado (accumulated_operand_naming)" for k in panel_columns if k.endswith("__gap_operand")}
    CURRENT.mkdir(parents=True, exist_ok=True)
    pl.read_parquet(PREV / "empresas_v16_2.parquet").write_parquet(CURRENT / "empresas_v17.parquet")
    (O / "release_panel_v17.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"companhias_com_mudanca_documentada": len(allowed), "so_metadados": len(meta), "celulas_de_metadados": meta_cells,
                      "expected_previous": cfg["expected_previous"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
