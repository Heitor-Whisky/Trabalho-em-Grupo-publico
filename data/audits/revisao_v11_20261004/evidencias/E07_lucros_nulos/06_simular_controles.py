# -*- coding: utf-8 -*-
"""E07 - simulação em memória das regras propostas (somente leitura; grava só nesta pasta).

Rodar da raiz do projeto (depois de 05_gerar_regras.py):
    python data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos/06_simular_controles.py

1. Controles contábeis (marketdata.services.accounting_controls.AccountingControls), com a mesma política da v11
   (precision_evidence do estágio basic e comparison_allowance da política de comparabilidade, como
   data/audits/v11_20261004/preparar_v11.controls_for), sobre as linhas liberadas (round5/accounting_released) dos
   documentos afetados:
     a) catálogo v2 (como está): confere que reproduz os controles congelados da v10g (account_controls_reviewed_v5);
     b) catálogo v2 sem as regras substituídas + regras_propostas.json.
   Grava simulacao_controles.csv com o estado final (valor analítico, status e restrições) de cada linha da ponte da DRE
   (3.07, 3.08, 3.09, 3.10, 3.11, 3.11.01, 3.11.02) das janelas afetadas, antes e depois.
2. Metadados de período (marketdata.services.documentary_metadata.DocumentaryMetadata): carrega
   regras_metadados_propostas.json (valida esquema e sha256 das fontes), aplica na data de recebimento do documento e
   confere que a janela corrigida do 3.11 é exatamente o período que o motor pediu e não achou (operandos_nulos.csv).
   Grava simulacao_periodos.csv.
Nada aqui recalcula o lucro TTM nem preenche valores; o efeito final depende da rodada contábil da v11.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = ROOT / "data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos"
RUN = json.loads((ROOT / "data/audits/v10f_20261002/run_pit_completo2.json").read_text(encoding="utf8"))
RULES_V2 = ROOT / "data/audits/heranca_escopo_final_B_20260926/documentary_control_rules_v2.json"
CONTROLS_V5 = ROOT / "data/audits/v10g_20261003/account_controls_reviewed_v5.parquet"
RELEASED = [ROOT / "data/research/round5/accounting_released",  # as 277 (2011-2025)
            ROOT / "data/research/round14/contabil_2011_2025/accounting_released"]  # as 58 recuperadas
BRIDGE = ["3.07", "3.08", "3.09", "3.10", "3.11", "3.11.01", "3.11.02"]


def policy():
    basic = next(s for s in RUN["stages"] if s["engine"] == "basic")
    cfg = json.loads(Path(basic["config"]).read_text(encoding="utf8"))
    comp = json.loads(Path(RUN["comparability_policy"]).read_text(encoding="utf8"))
    return {"precision_evidence": cfg.get("precision_evidence", {}), "comparison_allowance": comp["comparison_allowance"]}


def released(company_id, document_id, kind, year):
    from marketdata.services.accounting_controls import EQUATIONS
    codes = sorted({c for terms in EQUATIONS.values() for _, c, _ in terms} | {"1.01", "1.02", "1.01.01", "1.01.02"})
    frames = [pl.scan_parquet(d / f"{kind}_{year}.parquet")
              .filter((pl.col("company_id") == company_id) & (pl.col("document_id") == document_id)
                      & pl.col("account_code").is_in(codes)).collect() for d in RELEASED if (d / f"{kind}_{year}.parquet").exists()]
    frames = [f for f in frames if f.height]
    assert len(frames) == 1, (company_id, document_id, len(frames))
    return frames[0]


def final_state(accounts):
    rows = []
    for r in accounts.filter((pl.col("statement_type") == "DRE") & pl.col("account_code").is_in(BRIDGE)).iter_rows(named=True):
        tl = json.loads(r["treatment_timeline"])
        last = tl[-1]
        rows.append({"canonical_id": r["canonical_id"], "account_code": r["account_code"], "consolidated": r["consolidated"],
                     "start_date": r["start_date"], "end_date": r["end_date"], "raw": str(r["raw_analytic_value"]),
                     "available_date": last["available_date"], "analytic_value": last["analytic_value"],
                     "quality_status": last["quality_status"], "restrictions": "|".join(last["control_restrictions"] or []),
                     "rules": "|".join(last["applied_rule_ids"] or []), "timeline": r["treatment_timeline"]})
    return pl.DataFrame(rows, infer_schema_length=None)


def controls():
    from marketdata.services.accounting_controls import AccountingControls
    pol = policy()
    v2 = json.loads(RULES_V2.read_text(encoding="utf8"))
    prop = json.loads((OUT / "regras_propostas.json").read_text(encoding="utf8"))
    drop = {rid for r in prop["rules"] for rid in r.get("substitui_rule_id", [])}
    v3 = {"rules": [r for r in v2["rules"] if r["rule_id"] not in drop] + prop["rules"]}
    svc2, svc3 = AccountingControls(v2, pol), AccountingControls(v3, pol)
    frozen = pl.scan_parquet(CONTROLS_V5)
    targets = pl.read_csv(OUT / "regras_alvos.csv", infer_schema_length=0).filter(pl.col("tipo") == "controle")
    out = []
    for (cid, doc, key), grp in targets.group_by(["company_id", "document_id", "document_key"], maintain_order=True):
        kind, ref = key.split("|")[1].lower(), key.split("|")[2]
        rows = released(cid, doc, kind, ref[:4])
        windows = set(zip(grp["start_date"], grp["end_date"], grp["consolidated"]))
        before = final_state(svc2.transform(rows)["accounts"])
        after = final_state(svc3.transform(rows)["accounts"])
        fz = frozen.filter(pl.col("canonical_id").is_in(before["canonical_id"].to_list())).select(
            ["canonical_id", "treatment_timeline"]).collect().rename({"treatment_timeline": "timeline_v5"})
        def strip(tl):  # o v5 foi gravado antes do campo control_warnings; compara o conteúdo, não a serialização
            return None if tl is None else [{k: v for k, v in e.items() if k != "control_warnings"} for e in json.loads(tl)]
        same = before.join(fz, on="canonical_id", how="left")
        same = same.with_columns(pl.Series("v2_reproduz_v5", [None if b is None else strip(a) == strip(b) for a, b in
                                                              zip(same["timeline"], same["timeline_v5"])], dtype=pl.Boolean))
        merged = same.drop(["timeline", "timeline_v5"]).join(
            after.select(["canonical_id", "available_date", "analytic_value", "quality_status", "restrictions", "rules"]),
            on="canonical_id", suffix="_proposto")
        merged = merged.filter(pl.struct(["start_date", "end_date", "consolidated"]).map_elements(
            lambda s: (s["start_date"], s["end_date"], str(s["consolidated"]).lower()) in windows, return_dtype=pl.Boolean))
        out.append(merged.with_columns(pl.lit(cid).alias("company_id"), pl.lit(key).alias("document_key")))
    res = pl.concat(out, how="diagonal_relaxed")
    lead = ["company_id", "document_key", "account_code", "consolidated", "start_date", "end_date", "raw"]
    res = res.select(lead + [c for c in res.columns if c not in lead]).sort(lead)
    res.write_csv(OUT / "simulacao_controles.csv")
    ok_repro = res["v2_reproduz_v5"].drop_nulls().all()
    sem_v5 = res["v2_reproduz_v5"].null_count()
    target_311 = res.filter(pl.col("account_code") == "3.11")
    print("controles: v2 reproduz v5 nas linhas com controle congelado:", ok_repro, "| linhas", res.height,
          "| sem linha no v5 (fora das equações congeladas):", sem_v5)
    for r in target_311.iter_rows(named=True):
        print("  ", r["document_key"].split("|")[0], r["document_key"].split("|")[-1], r["consolidated"], r["start_date"], r["end_date"],
              r["quality_status"], "->", r["quality_status_proposto"], r["analytic_value_proposto"])
    return res


def periods():
    from marketdata.services.documentary_metadata import DocumentaryMetadata
    path = OUT / "regras_metadados_propostas.json"
    md = DocumentaryMetadata(path)  # valida esquema e sha256 de cada fonte
    cat = json.loads(path.read_text(encoding="utf8"))
    nulls = pl.read_csv(OUT / "operandos_nulos.csv", infer_schema_length=0)
    wanted = set(nulls.filter(pl.col("reasons").str.contains("account_period_not_available_at_cutoff")
                              & pl.col("operand_period").is_not_null())
                 .select(["company_id", "operand_period"]).unique().iter_rows())
    rows = []
    for rule in cat["rules"]:
        m = rule["match"]
        row = {**m, "quality_status": "available", "analytic_value": 1}
        attached = md.attach([row])
        before = md.apply_at_cutoff(attached, "0001-01-02")[0]  # nenhuma evidência conhecida: período original
        after = md.apply_at_cutoff(attached, rule["evidence_available_date"])[0]
        period = f"{after['start_date']}..{after['end_date']}"
        rows.append({"rule_id": rule["rule_id"], "company_id": m["company_id"], "document_key": m["document_key"],
                     "statement_type": m["statement_type"], "account_code": m["account_code"], "consolidated": m["consolidated"],
                     "periodo_original": f"{m['start_date']}..{m['end_date']}", "periodo_antes_da_evidencia":
                     f"{before['start_date']}..{before['end_date']}", "periodo_na_disponibilidade": period,
                     "disponivel_em": rule["evidence_available_date"], "regra_aplicada": "|".join(after["metadata_applied_rule_ids"]),
                     "periodo_pedido_pelo_motor": (m["company_id"], period) in wanted})
    res = pl.DataFrame(rows, infer_schema_length=None)
    res.write_csv(OUT / "simulacao_periodos.csv")
    chk = res.filter((pl.col("statement_type") == "DRE") & (pl.col("account_code") == "3.11"))
    print("períodos: regras", res.height, "| 3.11 com período pedido pelo motor:",
          chk.filter(pl.col("periodo_pedido_pelo_motor")).select(["document_key", "consolidated", "periodo_na_disponibilidade"]).rows())
    return res


if __name__ == "__main__":
    controls()
    periods()
