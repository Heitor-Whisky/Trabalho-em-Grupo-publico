"""Configuração do release-panel v16.2: release_panel_v16_2.json nesta pasta.

Executar da raiz, depois de copiar_para_o_projeto.py e comparar_v16_2_v16_1.py, e de novo depois de uma tentativa do release (as causas dos
metadados leem o painel dela): python data/audits/v16_2_20261030/painel/gerar_config_release_v16_2.py
Parte da configuração do release v16 (data/audits/v16_20261028/painel/release_panel_v16.json), como a da v16.1, com:
- painel anterior: data/exports/v16_1_20261029 e as lacunas finais da v16.1;
- rodadas: PIT, reapresentado e ICPC 09 da v16.2 (cópias conferidas na pasta da v16.2);
- documentos, seleção, universo, contas e controles: os da v16 (a v16.2 só troca a política de escopo);
- allowed_changes: as companhias com diferença no comparador v16.2 × v16.1 (nenhuma sem causa) e as de mudança só nas colunas que o
  comparador não vê, com a causa lida nas trilhas (metadados_com_causa.csv; uma célula sem causa faz o script falhar);
- allowed_new_keys: nenhuma, e nenhuma chave nova é aceita;
- aba Empresas: a da v16.1, como empresas_v16_2.parquet.
"""
import importlib.util
import json
import os
from collections import defaultdict
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V162 = O.parent
V161 = ROOT / "data/audits/v16_1_20261029"
V16 = ROOT / "data/audits/v16_20261028"
R19 = ROOT / "data/research/round19"
BASE_CFG = V16 / "painel/release_panel_v16.json"
PREV = ROOT / "data/exports/v16_1_20261029"
CURRENT = ROOT / "data/exports/v16_2_20261030"
KEY = ["company_id", "reference_date"]
_spec = importlib.util.spec_from_file_location("comparar_v16_2", V162 / "comparar_v16_2_v16_1.py")
CMP = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CMP)


def rel(p):
    return Path(os.path.relpath(p, O)).as_posix()


def at16(p):
    """A path of the v16 config (relative to its folder), rewritten relative to this folder."""
    return rel((V16 / "painel" / p).resolve())


def metadata_causes(known):
    """Cells of the panel the comparator does not see, for the companies without a comparator cause, with the cause read in the lineage
    of A (v16.1) and B (v16.2). Before the release attempt there is no v16.2 panel: then every company is left to the comparator."""
    current = CURRENT / "painel_fundamentos.parquet"
    if not current.exists():
        return {}, None
    norm = lambda p: pl.read_parquet(p).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    a, b = norm(PREV / "painel_fundamentos.parquet"), norm(current)
    a, b = a.filter(~pl.col("company_id").is_in(sorted(known))), b.filter(~pl.col("company_id").is_in(sorted(known)))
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
    restated_a, restated_b = V161 / "restated/reintegrado/analytical_long.parquet", V162 / "restated/reintegrado/analytical_long.parquet"
    long_a, long_b = V161 / "pit/reintegrado/analytical_long.parquet", V162 / "pit/reintegrado/analytical_long.parquet"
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
            if "_ttm_yoy_single_basis" in col:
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


def main():
    cfg = json.loads(BASE_CFG.read_text("utf8"))
    causes = defaultdict(set)
    for run in ("pit", "icpc09", "restated"):
        d = pl.read_csv(V162 / f"diferencas_v16_2_v16_1_{run}.csv", infer_schema_length=0)
        if d.filter(pl.col("causa") == "outra").height:
            raise SystemExit(f"comparador com diferença sem causa em {run}")
        for company, cause in d.filter(pl.col("causa") != "politica").select("company_id", "causa").unique().iter_rows():
            causes[company].update(x.split(":")[-1] for x in cause.split("+"))
    meta, meta_cells = metadata_causes(set(causes))
    allowed = {c: "v16.2 (comparador v16.2 × v16.1, causas lidas das trilhas): " + ", ".join(sorted(v)) for c, v in sorted(causes.items())}
    allowed |= {c: "v16.2 (metadados da observação, rotas e rótulos de lacuna, causas lidas das trilhas): " + ", ".join(sorted(v)) for c, v in sorted(meta.items())}
    old = pl.read_parquet(PREV / "painel_fundamentos.parquet", columns=KEY).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    wide = pl.read_parquet(V162 / "pit/reintegrado/analytical_wide.parquet", columns=KEY).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    if wide.join(old, on=KEY, how="anti").height:
        raise SystemExit("chaves novas na v16.2")
    cfg.update({
        "release": "v16.2",
        "output": rel(CURRENT),
        "previous_delivery": rel(PREV),
        "previous_gap_cells": rel(V161 / "pit/lacunas_final/celulas.parquet"),
        "expected_previous": {"rows": old.height, "companies": old["company_id"].n_unique()},
        "runs": {"pit": rel(V162 / "pit/reintegrado"), "restated": rel(V162 / "restated/reintegrado"), "pit_gaps": rel(V162 / "pit/lacunas_final"),
                 "restated_gaps": rel(V162 / "restated/lacunas"), "icpc09": rel(V162 / "icpc09/regeneracao")},
        "documents": at16(cfg["documents"]), "selection": at16(cfg["selection"]), "universe": at16(cfg["universe"]),
        "allowed_changes": allowed,
        "allowed_new_keys": [],
        "labels": {"previous": "v16_1", "current": "v16_2", "previous_text": "v16.1", "current_text": "v16.2", "new_group": "nova_v16",
                   "previous_group": "429_v16_1"},
        "workbook": "../../../PAINEL_FUNDAMENTOS_MESTRADO_v16_2.xlsx",
        "companies_sheet": "empresas_v16_2.parquet",
        "guide": cfg["guide"] | {"assunto": "Painel v16.2", "orientacao": (
            "Painel v16.2 (30/10/2026): o v16.1 com mais 7 entradas antigas de equivalência individual restritas à DRE estendidas às "
            "demonstrações de fluxo da mesma janela (ano comparativo só individual: Raia Drogasil, Locamerica, Bemobi, Boa Safra) e uma "
            "entrada nova (Raia Drogasil, ITR 1T16; consolidação desde 01/10/2015); o FCO TTM da Raia no 1T16 e no 3T16 e as comparações "
            "do FCO com o ano anterior voltam a ter valor. Cada célula alterada tem a causa lida na trilha. {rows} observações, "
            "{companies} companhias.")},
        "renamed_keys": [],
        "quality_gate": {**cfg["quality_gate"], **{k: at16(v) for k, v in cfg["quality_gate"].items() if isinstance(v, str)}},
    })
    cfg["allowed_columns"] = {k: "v16.2: política de escopo v16.2 (scope_policy_v16_2.json, 7 entradas estendidas aos fluxos e 1 nova)"
                              for k in ("scope_policy_version", "scope_policy_sha256")}
    CURRENT.mkdir(parents=True, exist_ok=True)
    pl.read_parquet(PREV / "empresas_v16_1.parquet").write_parquet(CURRENT / "empresas_v16_2.parquet")
    (O / "release_panel_v16_2.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"companhias_com_mudanca_documentada": len(allowed), "so_metadados": len(meta), "celulas_de_metadados": meta_cells,
                      "expected_previous": cfg["expected_previous"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
