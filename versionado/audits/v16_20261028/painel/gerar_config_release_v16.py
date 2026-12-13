"""Configuração do release-panel v16: release_panel_v16.json nesta pasta.

Executar da raiz, depois de copiar_para_o_projeto.py e comparar_v16_v15_1.py, e de novo depois de uma tentativa do release (as causas dos
metadados leem o painel dela): python data/audits/v16_20261028/painel/gerar_config_release_v16.py
Parte da configuração do release v15.1 (data/audits/v15_1_20261026/painel/release_panel_v15_1.json), com:
- painel anterior: data/exports/v15_1_20261026 e as lacunas finais da v15.1;
- rodadas: PIT, reapresentado e ICPC 09 da v16 (cópias conferidas na pasta da v16; o reapresentado também é refeito, com a Rumo
  Logística e o catálogo v7);
- seleção e universo v16 (data/research/round19), marca new_v16 (a Rumo Logística, BR_CVM_023450, cujas chaves são as únicas novas);
- documentos: documents_v16.parquet; contas e controles do portão de qualidade: os da v16 (controles v11);
- allowed_changes: as companhias com diferença no comparador v16 × v15.1 (nenhuma sem causa) e as de mudança só nas colunas que o
  comparador não vê (documento e recebimento da observação, rotas, rótulos de lacuna, alertas, crescimento de base única), com a causa
  lida nas trilhas (metadados_com_causa.csv; uma célula sem causa faz o script falhar: metadados_sem_causa.csv);
- allowed_new_keys: nenhuma (uma chave nova fora da Rumo Logística faz o script falhar);
- quality_gate.scale_explanations: escala/explicacao_escala_suspeita_v16.csv;
- aba Empresas: empresas_v15_1.parquet mais a linha da Rumo Logística (lida em companies_reference_v16), como empresas_v16.parquet.
"""
import importlib.util
import json
import os
from collections import defaultdict
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V16 = O.parent
V151 = ROOT / "data/audits/v15_1_20261026"
V15 = ROOT / "data/audits/v15_20261024"
R19 = ROOT / "data/research/round19"
BASE_CFG = V151 / "painel/release_panel_v15_1.json"
PREV = ROOT / "data/exports/v15_1_20261026"
CURRENT = ROOT / "data/exports/v16_20261028"
KEY = ["company_id", "reference_date"]
RUMO = "BR_CVM_023450"
_spec = importlib.util.spec_from_file_location("comparar_v16", V16 / "comparar_v16_v15_1.py")
CMP = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CMP)


def rel(p):
    return Path(os.path.relpath(p, O)).as_posix()


def at151(p):
    """A path of the v15.1 config (relative to its folder), rewritten relative to this folder."""
    return rel((V151 / "painel" / p).resolve())


def metadata_causes(known):
    """Cells of the panel the comparator does not see, for the companies without a comparator cause: their cause read in the lineage of
    A (v15.1; the v15 restated run) and B (v16). None of the release attempt's panel exists yet on the first run: then every company is
    left to the comparator."""
    current = CURRENT / "painel_fundamentos.parquet"
    if not current.exists():
        return {}, None
    norm = lambda p: pl.read_parquet(p).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    skip_ids = sorted(known | {RUMO})
    a, b = norm(PREV / "painel_fundamentos.parquet"), norm(current)
    a, b = a.filter(~pl.col("company_id").is_in(skip_ids)), b.filter(~pl.col("company_id").is_in(skip_ids))
    skip = {"comparability_policy_version", "comparability_policy_sha256", "dictionary_version", "scope_policy_version", "scope_policy_sha256"}
    j = a.join(b, on=KEY, suffix="__b")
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
    # the single-basis growth (panel_release.single_basis) marks a restated component as late when it was filed after the following
    # year's document of the same type, read in the document inventory: documents moving in or out of that set are cited by no lineage
    from marketdata.services.panel_release import late_refilings
    moved_late = set(late_refilings(V151 / "documents_v15_1.parquet")) ^ set(late_refilings(V16 / "documents_v16.parquet"))  # v16 adds only Rumo's 12
    restated_a, restated_b = V15 / "restated/reintegrado/analytical_long.parquet", V16 / "restated/reintegrado/analytical_long.parquet"
    long_a, long_b = V151 / "pit/reintegrado/analytical_long.parquet", V16 / "pit/reintegrado/analytical_long.parquet"
    variables = sorted(set(pl.scan_parquet(long_b).select("variable").unique().collect()["variable"].to_list()))
    lin = lambda p, company: {(str(k[0])[:10], k[1]): r for k, r in CMP.C._lineage(p, company, variables).items()}
    out = []
    for (company,), g in pl.DataFrame(cells).partition_by("company_id", as_dict=True).items() if cells else []:
        la, lb = lin(long_a, company), lin(long_b, company)
        growth = sorted({c.split("_ttm_yoy_single_basis")[0] + "_ttm_yoy" for c in g["coluna"].to_list() if "_ttm_yoy_single_basis" in c})
        ra = rb = {}
        if growth:  # the restated trails (2 GB each) are read only for the single-basis growth, one variable set per company
            lin_r = lambda p: {(str(k[0])[:10], k[1]): r for k, r in CMP.C._lineage(p, company, growth).items()}
            ra, rb = lin_r(restated_a), lin_r(restated_b)
        for r in g.iter_rows(named=True):
            d, col = r["reference_date"], r["coluna"]
            if "_ttm_yoy_single_basis" in col:
                k = (d, col.split("_ttm_yoy_single_basis")[0] + "_ttm_yoy")
                found = set(CMP.cell_cause(ra.get(k), rb.get(k), refs))
                cited = set((ra.get(k) or {}).get("component_documents") or []) | set((rb.get(k) or {}).get("component_documents") or [])
                if cited & moved_late:
                    found.add("documento_tardio_v16")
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


def companies_sheet(wide):
    """The v15.1 companies sheet plus the Rumo Logística row, read in the v16 company reference."""
    sheet = pl.read_parquet(PREV / "empresas_v15_1.parquet")
    ref = pl.read_parquet(R19 / "companies_reference_v16.parquet").filter(pl.col("internal_company_id") == RUMO)
    if ref.height != 1 or RUMO in sheet["company_id"].to_list():
        raise SystemExit("linha da Rumo Logística ausente da referência v16 ou já presente na aba Empresas")
    r = ref.row(0, named=True)
    row = pl.DataFrame([{"name": r["nome_empresarial"], "company_id": RUMO, "ticker": r["tickers_observados"], "codigo_cvm": r["codigo_cvm"],
                         "cnpj": r["cnpj_digits"], "sector": r["setor_atividade_cvm"], "situacao": r["situacao_registro_cvm"],
                         "observations": wide.filter(pl.col("company_id") == RUMO).height}], schema=sheet.schema)
    return pl.concat([sheet, row]).sort("name")


def main():
    cfg = json.loads(BASE_CFG.read_text("utf8"))
    causes = defaultdict(set)
    for run in ("pit", "icpc09", "restated"):
        d = pl.read_csv(V16 / f"diferencas_v16_v15_1_{run}.csv", infer_schema_length=0)
        if d.filter(pl.col("causa") == "outra").height:
            raise SystemExit(f"comparador com diferença sem causa em {run}")
        for company, cause in d.filter(pl.col("causa") != "politica").select("company_id", "causa").unique().iter_rows():
            causes[company].update(x.split(":")[-1] for x in cause.split("+"))
    meta, meta_cells = metadata_causes(set(causes))
    allowed = {c: "v16 (comparador v16 × v15.1, causas lidas das trilhas): " + ", ".join(sorted(v)) for c, v in sorted(causes.items())}
    allowed |= {c: "v16 (metadados da observação, rotas e rótulos de lacuna, causas lidas das trilhas): " + ", ".join(sorted(v)) for c, v in sorted(meta.items())}
    old = pl.read_parquet(PREV / "painel_fundamentos.parquet", columns=KEY).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    wide = pl.read_parquet(V16 / "pit/reintegrado/analytical_wide.parquet", columns=KEY).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    added = wide.join(old, on=KEY, how="anti")
    if added.filter(pl.col("company_id") != RUMO).height or not added.height:
        raise SystemExit(f"chaves novas fora da Rumo Logística (ou nenhuma da Rumo): {added.filter(pl.col('company_id') != RUMO).head(5).rows()}")
    cfg.update({
        "release": "v16",
        "output": rel(CURRENT),
        "previous_delivery": rel(PREV),
        "previous_gap_cells": rel(V151 / "pit/lacunas_final/celulas.parquet"),
        "expected_previous": {"rows": old.height, "companies": old["company_id"].n_unique()},
        "runs": {"pit": rel(V16 / "pit/reintegrado"), "restated": rel(V16 / "restated/reintegrado"), "pit_gaps": rel(V16 / "pit/lacunas_final"),
                 "restated_gaps": rel(V16 / "restated/lacunas"), "icpc09": rel(V16 / "icpc09/regeneracao")},
        "documents": rel(V16 / "documents_v16.parquet"), "selection": rel(R19 / "selecao_v16.parquet"), "universe": rel(R19 / "universo_v16.parquet"),
        "new_flag": "new_v16",
        "allowed_changes": allowed,
        "allowed_new_keys": [],
        "labels": {"previous": "v15_1", "current": "v16", "previous_text": "v15.1", "current_text": "v16", "new_group": "nova_v16", "previous_group": "428_v15_1"},
        "workbook": "../../../PAINEL_FUNDAMENTOS_MESTRADO_v16.xlsx",
        "companies_sheet": "empresas_v16.parquet",
        "guide": cfg["guide"] | {"assunto": "Painel v16", "orientacao": (
            "Painel v16 (28/10/2026): a v15.1 com a Rumo Logística (BR_CVM_023450, antecessora da Rumo S.A.), os comparativos consolidados "
            "zerados de primeira consolidação tratados como janela não apresentada (catálogo v7, com a equivalência pelo individual onde a "
            "receita corrente é igual), e as correções do motor da Fase 1 (invariância do DFC no escopo efetivo, janela substituída em todas "
            "as linhas, escopo da TIM 2026). Cada célula alterada tem a causa lida na trilha. {rows} observações, {companies} companhias.")},
        "renamed_keys": [],
        "quality_gate": {**cfg["quality_gate"], **{k: at151(v) for k, v in cfg["quality_gate"].items() if isinstance(v, str)},
                         "accounts": rel(V16 / "current_candidate_accounts_v16.parquet"),
                         "controls": rel(V16 / "account_controls_reviewed_v11.parquet"),
                         "scale_explanations": rel(V16 / "escala/explicacao_escala_suspeita_v16.csv")},
    })
    cfg["allowed_columns"] = {k: "v16: política de escopo v16 (scope_policy_v16.json, entradas da curadoria dos comparativos zerados)"
                              for k in ("scope_policy_version", "scope_policy_sha256")}
    CURRENT.mkdir(parents=True, exist_ok=True)
    companies_sheet(wide).write_parquet(CURRENT / "empresas_v16.parquet")
    (O / "release_panel_v16.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"companhias_com_mudanca_documentada": len(allowed), "so_metadados": len(meta), "celulas_de_metadados": meta_cells,
                      "chaves_novas_rumo": added.height, "expected_previous": cfg["expected_previous"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
