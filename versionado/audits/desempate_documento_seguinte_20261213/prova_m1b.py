"""Prova do desempate pelo documento seguinte (decisão de 13/12/2026) contra a medição M1 estendida (m1b_desempate_todas.py, conferência E2).

1. Monta a trava ``route_conflict_next_document`` como o preparo monta (marketdata/live/update.py, ``_revenue_breaks``): as linhas do ITR das seis
   tabelas de contas da rodada (como os controles as deixam, se a regra do acumulado contraditado tem ``curated_rules_first``), as testemunhas
   (acumulado do ITR seguinte menos o trimestre isolado dele, cada versão datada) e as linhas das mesmas janelas que alguma delas contradiz.
2. Aplica ``next_document_verdict`` (marketdata/services/accepted_quarters.py) a cada célula da rota em conflito da visão reapresentada
   extraída por extrair_celulas.py (``m1_conflito_restated.parquet``), com as rotas do motor gravadas no calculation_json da célula, os
   componentes da soma (accepted_quarters_candidate) e o corte da célula (knowledge_date).
3. Cruza com o veredito do m1b (``m1b_desempate_celulas.csv``, visão restated). O que a regra muda é ``quarter_sum``: deve bater com ``soma_trimestres``.

Só leitura. Uso:
  python -m marketdata conferir --esperar --teto 4 prova_m1b.py <trilha> <extracao> <m1b_desempate_celulas.csv> <saida> [documentos] [documentos_reapresentados]
<trilha>: a pasta da rodada (as tabelas de contas em <trilha>/insumos); documentos: por padrão os de marketdata/live/update.py (DOCUMENTS, DOCUMENTS_RESTATED).
"""
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

import polars as pl

from marketdata.live import accumulated, next_document, update
from marketdata.services.accepted_quarters import _ttm_selection, next_document_verdict
from marketdata.utils.paths import localizar

M1B = {"acumulado": "accumulated", "soma_trimestres": "quarter_sum", "ambos": "both", "nenhum": "neither"}


def trava(trilha: Path, raiz: Path, documentos: Path, reapresentados: Path):
    acc_rule = accumulated.settings(raiz)
    rule = next_document.settings(raiz)
    if acc_rule is None or rule is None:
        raise SystemExit("faltam versionado/live/acumulado_contraditado.json ou conflito_rotas_desempate.json")
    tables = [trilha / "insumos" / f"{stage}_candidate_accounts_v17{suffix}.parquet" for suffix in update.VARIANTS.values() for stage in update.STAGES]
    missing = [str(t) for t in tables if not t.exists()]
    if missing:
        raise SystemExit(f"faltam tabelas de contas: {missing}")
    docs = pl.read_parquet(documentos, columns=["document_id", "company_id", "document_type", "reference_date", "filing_version", "document_key", "filing_date"])
    docs = update.with_restated_versions(docs, reapresentados)
    itr = accumulated.itr_rows(tables, docs, acc_rule)
    curated_rows = None
    if acc_rule.get("curated_rules_first"):
        curated_rows = accumulated.curated(tables, docs, update._curated_rules(raiz), acc_rule)
        itr = accumulated.apply_curated(itr, curated_rows)
    windows = next_document.witnesses(itr, docs, acc_rule)
    rows = next_document.candidate_rows(tables, windows, acc_rule["statements"], curated_rows)
    g = next_document.guard(rows, windows, rule)
    print(f"trava: {windows.height} janelas com testemunha, {rows.height} linhas nelas, {len(g['rows'])} com testemunha que discorda, "
          f"{len(g['lists'])} listas", flush=True)
    return g


def vereditos(extracao: Path, g: dict) -> pl.DataFrame:
    cells = pl.read_parquet(extracao / "m1_conflito_restated.parquet")
    out = []
    for r in cells.iter_rows(named=True):
        ref = str(r["reference_date"])[:10]
        calc = json.loads(r["calculation_json"] or "{}")
        selection = _ttm_selection(calc, ref) or {}
        components = (calc.get("accepted_quarters_candidate") or {}).get("components") or []
        values = [Decimal(str(c.get("value_decimal") if c.get("value_decimal") is not None else c.get("value"))) for c in components]
        v = (next_document_verdict(selection.get("accumulated_route"), components, values, r["knowledge_date"], g) if len(components) == 4
             else {"verdict": "sem_componentes"})
        out.append({"company_id": r["company_id"], "reference_date": ref, "variable": r["variable"], "A": r["value"],
                    **{k: (str(x) if x is not None else None) for k, x in v.items()}})
    return pl.DataFrame(out, infer_schema_length=None)


def main(trilha, extracao, m1b, saida, documentos=None, reapresentados=None):
    raiz = Path(__file__).resolve().parents[3]
    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=True)
    documentos = Path(documentos) if documentos else localizar(raiz / update.DOCUMENTS, raiz)
    reapresentados = Path(reapresentados) if reapresentados else localizar(raiz / update.DOCUMENTS_RESTATED, raiz)
    g = trava(Path(trilha), raiz, documentos, reapresentados)
    regra = vereditos(Path(extracao), g)
    medida = (pl.read_csv(m1b, infer_schema_length=None).filter(pl.col("visao") == "restated")
              .select("company_id", pl.col("reference_date").cast(pl.String).str.slice(0, 10), "variable", pl.col("veredito").alias("m1b"),
                      pl.col("documento").alias("documento_m1b"), pl.col("valor_documento").alias("valor_m1b")))
    regra = regra.with_columns(pl.col("company_id").cast(pl.String))
    medida = medida.with_columns(pl.col("company_id").cast(pl.String).str.zfill(6))
    regra = regra.with_columns(pl.col("company_id").str.zfill(6))
    t = regra.join(medida, on=["company_id", "reference_date", "variable"], how="full", coalesce=True)
    t.write_csv(saida / "prova_m1b_celulas.csv")
    cruz = t.group_by("m1b", "verdict").len().sort("m1b", "verdict")
    cruz.write_csv(saida / "prova_m1b_cruzamento.csv")
    soma_m1b = t.filter(pl.col("m1b") == "soma_trimestres")
    soma_regra = t.filter(pl.col("verdict") == "quarter_sum")
    diverge = t.filter((pl.col("m1b") == "soma_trimestres") != (pl.col("verdict") == "quarter_sum"))
    diverge.write_csv(saida / "prova_m1b_divergencias.csv")
    resumo = {"celulas_regra": regra.height, "celulas_m1b": medida.height, "soma_m1b": soma_m1b.height, "soma_regra": soma_regra.height,
              "divergencias": diverge.height, "por_veredito_da_regra": dict(Counter(regra["verdict"].to_list())),
              "trava": {"linhas": len(g["rows"]), "listas": len(g["lists"]), "versao": g["version"]}}
    (saida / "prova_m1b_resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1), encoding="utf8")
    pl.Config.set_tbl_rows(60)
    print(cruz)
    print(json.dumps(resumo, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
