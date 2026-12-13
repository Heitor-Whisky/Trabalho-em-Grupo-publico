"""Prova do desempate pelo documento seguinte (decisão de 13/12/2026) contra a medição M1 estendida (m1b_desempate_todas.py, conferência E2).

1. Monta a trava ``route_conflict_next_document`` como o preparo monta (marketdata/live/update.py, ``_revenue_breaks``): as linhas do ITR das seis
   tabelas de contas da rodada (como os controles as deixam, se a regra do acumulado contraditado tem ``curated_rules_first``), as testemunhas
   (acumulado do ITR seguinte menos o trimestre isolado dele, cada versão datada) e as linhas das mesmas janelas que alguma delas contradiz.
2. Aplica ``next_document_verdict`` (marketdata/services/accepted_quarters.py) a cada célula da rota em conflito da visão reapresentada
   extraída por extrair_celulas.py (``m1_conflito_restated.parquet``), com as rotas do motor gravadas no calculation_json da célula, os
   componentes da soma (accepted_quarters_candidate) e o corte da célula (knowledge_date).
3. Cruza com o veredito do m1b (``m1b_desempate_celulas.csv``, visão restated). O que a regra muda é ``quarter_sum``: deve bater com ``soma_trimestres``
   menos as células que a revisão do PR 91 tirou de propósito: ``other_leg_unconfirmed`` (A2, a outra perna diverge sem testemunha; a revisão
   contou 32 no m1b) e ``same_document_as_quarter_sum``/``same_document_as_accumulated`` onde o m1b deu soma: testemunha que é outra versão
   de um documento da soma ou do acumulado (A3; a revisão estimou até 90).
4. Questão de método Q1 da revisão, para cada ``quarter_sum``: de que documento vem o anual anterior do acumulado (a DFP da própria data,
   ``anual_da_dfp_original``, ou o comparativo de uma DFP posterior) e de que documento vem o acumulado do ano anterior (Yp: o ITR da própria data
   ou o comparativo do ITR do ano seguinte); e se a linha original do período (no ITR da própria data, primeira e última versão) bate com a
   testemunha a 5%. Também ``outra_causa_dura``: evidência dura no cálculo fora das duas rotas (M1; as razões da célula não ficam na trilha).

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
from marketdata.services.accepted_quarters import _hard_evidence, _ttm_selection, next_document_near, next_document_verdict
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
    g = next_document.guard(rows, windows, rule, docs)
    if rule.get("only_original_annual"):
        # como o preparo (marketdata/live/update.py): a lista dos anuais lidos na DFP da própria data (decisão de 13/12/2026, 20:31 UTC)
        g["original_annual"] = next_document.original_annuals(tables, rows, g["rows"], docs, acc_rule["statements"])
    print(f"trava: {windows.height} janelas com testemunha, {rows.height} linhas nelas, {len(g['rows'])} com testemunha que discorda, "
          f"{len(g['lists'])} listas", flush=True)
    return g, tables, docs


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
        acc_route = selection.get("accumulated_route") or {}
        origins = ((acc_route.get("calculation") or {}).get("component_origins") or [[], [], []]) + [[], [], []]
        pruned = json.loads(json.dumps(calc))
        (_ttm_selection(pruned, ref) or {}).update(accumulated_route=None, quarter_sum_route=None)
        start = (selection.get("period_start") or ref)[:10]
        out.append({"company_id": r["company_id"], "reference_date": ref, "variable": r["variable"], "A": r["value"],
                    "origem_anual": (origins[0] or [None])[0], "origem_yp": (origins[2] or [None])[0],
                    "outra_causa_dura": _hard_evidence(pruned, start, ref),
                    **{k: (str(x) if x is not None else None) for k, x in v.items()}})
    return pl.DataFrame(out, infer_schema_length=None)


def metodo(regra: pl.DataFrame, tables: list, docs: pl.DataFrame, g: dict) -> pl.DataFrame:
    """Q1: o documento do anual e do Yp de cada quarter_sum, e a linha original do período de Yp contra a testemunha."""
    soma = regra.filter(pl.col("verdict") == "quarter_sum")
    ids = sorted({x for c in ("origem_anual", "origem_yp") for x in soma[c].drop_nulls().to_list()})
    cols = ["canonical_id", "document_key", "company_id", "consolidated", "statement_type", "account_code", "start_date", "end_date", "analytic_value"]
    linhas = pl.concat([pl.scan_parquet(t).filter(pl.col("canonical_id").is_in(ids)).select(cols).collect() for t in tables], how="vertical_relaxed")
    linhas = linhas.unique("canonical_id", keep="first").with_columns(pl.col("start_date").cast(pl.String).str.slice(0, 10),
                                                                       pl.col("end_date").cast(pl.String).str.slice(0, 10))
    d = docs.select("document_key", "document_type", pl.col("reference_date").cast(pl.String).str.slice(0, 10).alias("ref_doc"),
                    pl.col("filing_version").cast(pl.Int64), pl.col("filing_date").cast(pl.String).str.slice(0, 10)).unique("document_key")
    linhas = linhas.join(d, on="document_key", how="left")
    by_id = {r["canonical_id"]: r for r in linhas.iter_rows(named=True)}
    # as linhas originais (documento da própria data) das janelas de Yp
    janelas = [(by_id[i]["company_id"], by_id[i]["consolidated"], by_id[i]["statement_type"], by_id[i]["account_code"], by_id[i]["start_date"], by_id[i]["end_date"])
               for i in soma["origem_yp"].drop_nulls().to_list() if i in by_id]
    chave = ["company_id", "consolidated", "statement_type", "account_code", "start_date", "end_date"]
    alvo = pl.DataFrame(janelas, schema=chave, orient="row").unique()
    originais = pl.concat([pl.scan_parquet(t).select(cols).with_columns(pl.col("start_date").cast(pl.String).str.slice(0, 10),
                                                                        pl.col("end_date").cast(pl.String).str.slice(0, 10))
                           .join(alvo.lazy(), on=chave, how="semi").collect() for t in tables], how="vertical_relaxed").unique("canonical_id")
    originais = originais.join(d, on="document_key", how="left").filter(pl.col("ref_doc") == pl.col("end_date")).sort("filing_date", "filing_version")
    orig = {}
    for r in originais.iter_rows(named=True):
        orig.setdefault(tuple(r[k] for k in chave), []).append(r["analytic_value"])
    out = []
    for r in soma.iter_rows(named=True):
        an, yp = by_id.get(r["origem_anual"]), by_id.get(r["origem_yp"])
        vals = orig.get(tuple(yp[k] for k in chave), []) if yp else []
        w = Decimal(r["witness_value"]) if r.get("witness_value") else None
        perto = lambda x: None if x is None or w is None else next_document_near(w, Decimal(str(x)), g["confirm_tolerance"])
        out.append({"company_id": r["company_id"], "reference_date": r["reference_date"], "variable": r["variable"],
                    "anual_documento": an and an["document_key"], "anual_ref_doc": an and an["ref_doc"],
                    "anual_da_dfp_original": None if not an else an["ref_doc"] == an["end_date"],
                    "yp_documento": yp and yp["document_key"], "yp_ref_doc": yp and yp["ref_doc"],
                    "yp_do_itr_original": None if not yp else yp["ref_doc"] == yp["end_date"],
                    "original_primeira": vals[0] if vals else None, "original_ultima": vals[-1] if vals else None,
                    "original_primeira_bate_testemunha": perto(vals[0] if vals else None),
                    "original_ultima_bate_testemunha": perto(vals[-1] if vals else None)})
    return pl.DataFrame(out, infer_schema_length=None)


def main(trilha, extracao, m1b, saida, documentos=None, reapresentados=None):
    raiz = Path(__file__).resolve().parents[3]
    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=True)
    documentos = Path(documentos) if documentos else localizar(raiz / update.DOCUMENTS, raiz)
    reapresentados = Path(reapresentados) if reapresentados else localizar(raiz / update.DOCUMENTS_RESTATED, raiz)
    g, tables, docs = trava(Path(trilha), raiz, documentos, reapresentados)
    regra = vereditos(Path(extracao), g)
    q1 = metodo(regra, tables, docs, g)
    q1.write_csv(saida / "prova_q1_metodo.csv")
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
              "trava": {"linhas": len(g["rows"]), "listas": len(g["lists"]), "documentos": len(g["documents"]), "versao": g["version"],
                        "anuais_originais": None if "original_annual" not in g else len(g["original_annual"])},
              "anual_refeito": regra.filter(pl.col("verdict") == "annual_restated").height,
              "q1": {"soma": q1.height,
                     "anual_da_dfp_original": q1.group_by("anual_da_dfp_original").len().rows(),
                     "yp_do_itr_original": q1.group_by("yp_do_itr_original").len().rows(),
                     "original_primeira_bate_testemunha": q1.group_by("original_primeira_bate_testemunha").len().rows(),
                     "original_ultima_bate_testemunha": q1.group_by("original_ultima_bate_testemunha").len().rows()},
              "soma_com_outra_causa_dura": regra.filter((pl.col("verdict") == "quarter_sum") & pl.col("outra_causa_dura")).height,
              "outra_perna_sem_confirmacao": regra.filter(pl.col("verdict") == "other_leg_unconfirmed").height}
    (saida / "prova_m1b_resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1), encoding="utf8")
    pl.Config.set_tbl_rows(60)
    print(cruz)
    print(json.dumps(resumo, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
