# -*- coding: utf-8 -*-
"""E07 - verificação em memória do motor, com e sem as regras propostas (somente leitura; grava só nesta pasta).

Rodar da raiz do projeto (depois de 05 e 06):
    python data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos/08_verificar_motor.py

Reproduz, para as companhias com formações 'corrigir', o caminho do lucro TTM no painel v10g:
  1. estágio basic (round7, que produz net_income_total_quarter e net_income_total_ttm), com a configuração exata da
     rodada PIT da v10g (data/audits/v10g_20261003/pit/regeneracao/basic_config.json), saída redirecionada para uma
     pasta temporária desta pasta (o serviço só a cria);
       - base: controles congelados (account_controls_reviewed_v5) e catálogo de períodos da v10b;
       - proposta: controles das linhas dos documentos afetados recalculados por AccountingControls com o catálogo v2
         menos as regras substituídas mais regras_propostas.json, e catálogo de períodos da v10b mais
         regras_metadados_propostas.json;
  2. reintegração: todas as linhas de origem round7 (as 55 variáveis do estágio basic) da partição de integração da v10g
     (pit/regeneracao/integration_partitions) são trocadas pelas do passo 1 e o contrato de dependências da rodada
     (accepted_series_complete, receitas e razões entre linhas) é aplicado com analytical_contract.apply_contract.
Confere que a base reproduz o painel reintegrado da v10g em todas as variáveis e referências das companhias e compara a
proposta. As variáveis de origem 'current' (motor de convenções: capex, CFO, EBIT, EBITDA, IR, dívida etc.) não são
recalculadas aqui: usam os mesmos controles e metadados e podem mudar nas janelas corrigidas na rodada contábil.
Grava verificacao_motor.csv (lucro TTM das formações-alvo), verificacao_motor_todas.csv (lucro TTM de todas as
referências das companhias afetadas) e verificacao_motor_variaveis.csv (toda variável que muda, em qualquer referência)
e apaga a pasta temporária. Nada é preenchido à mão.
"""
import importlib.util
import json
import sys
import shutil
import time
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = ROOT / "data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos"
TMP = OUT / "verificacao_motor_tmp"
V10G = ROOT / "data/audits/v10g_20261003"
BASIC_CFG = V10G / "pit/regeneracao/basic_config.json"
ACCOUNTS = V10G / "basic_candidate_accounts_v10g.parquet"
DOCS = V10G / "documents_v10g.parquet"
INTEGRATION = V10G / "pit/regeneracao/integration_partitions"
PANEL = V10G / "pit/reintegrado/partitions"
CONTROLS_V5 = V10G / "account_controls_reviewed_v5.parquet"
META_V2 = ROOT / "data/audits/v10b_20260930/documentary_metadata_v2.json"
CONTRACT = ROOT / "data/audits/desempenho_20261003/contratos/dependency_contract_v10d_ref.json"
TTM, QUARTER = "net_income_total_ttm", "net_income_total_quarter"


sys.dont_write_bytecode = True  # não deixar __pycache__ nesta pasta


def sim_module():
    spec = importlib.util.spec_from_file_location("sim", OUT / "06_simular_controles.py")
    sim = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sim)
    return sim


def controls(companies):
    """v5 das companhias; na proposta, as linhas dos documentos afetados recalculadas com o catálogo proposto."""
    sim = sim_module()
    from marketdata.services.accounting_controls import AccountingControls
    v2 = json.loads(sim.RULES_V2.read_text(encoding="utf8"))
    prop = json.loads((OUT / "regras_propostas.json").read_text(encoding="utf8"))
    drop = {rid for r in prop["rules"] for rid in r.get("substitui_rule_id", [])}
    svc = AccountingControls({"rules": [r for r in v2["rules"] if r["rule_id"] not in drop] + prop["rules"]}, sim.policy())
    base = pl.read_parquet(CONTROLS_V5).filter(pl.col("company_id").is_in(companies))
    alvos = pl.read_csv(OUT / "regras_alvos.csv", infer_schema_length=0).filter(pl.col("tipo") == "controle")
    new = []
    for (cid, doc, key), _ in alvos.group_by(["company_id", "document_id", "document_key"], maintain_order=True):
        kind, ref = key.split("|")[1].lower(), key.split("|")[2]
        acc = svc.transform(sim.released(cid, doc, kind, ref[:4]))["accounts"]
        new.append(acc.select(["canonical_id", "company_id", "raw_analytic_value", "raw_quality_status", "treatment_timeline"])
                   .with_columns(pl.col("raw_analytic_value").cast(base.schema["raw_analytic_value"])))
    new = pl.concat(new)
    # Só linhas que já têm controle congelado (as demais seguem brutas no motor, como na rodada) e as linhas-alvo
    # (o 3.11.01 de 9M21 da Cemig não tem controle congelado e entra com o recalculado).
    new = new.filter(pl.col("canonical_id").is_in(base["canonical_id"].to_list() + alvos["canonical_id"].to_list()))
    return base, pl.concat([base.filter(~pl.col("canonical_id").is_in(new["canonical_id"].to_list())), new.select(base.columns)])


def service(tag, controls_path, metadata_path):
    from marketdata.services.quarterly_research import QuarterlyResearch
    cfg = json.loads(BASIC_CFG.read_text(encoding="utf8"))
    cfg.update(output=str(TMP / tag / "saida"), account_controls=str(controls_path), documentary_metadata_catalog=str(metadata_path))
    path = TMP / tag / "basic_config.json"
    path.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf8")
    return QuarterlyResearch(path)


def reintegrate(cid, records, contract):
    """Partição de integração da v10g com as linhas round7 trocadas pelos registros do estágio basic; contrato aplicado."""
    from marketdata.services.analytical_contract import apply_contract
    frame = pl.read_parquet(INTEGRATION / f"{cid}.parquet")
    rows = frame.to_dicts()
    for r in rows:
        if r.get("integration_source") != "round7":
            continue
        rec = records.get((r["reference_date"], r.get("original_variable") or r["variable"]))
        if rec is None:
            raise ValueError(f"{cid} {r['reference_date']} {r['variable']}: sem registro do estágio basic")
        r.update({k: v for k, v in rec.items() if k in r and k != "variable"})  # mantém o nome integrado (ex.: round7__ebit_quarter)
        deferred = rec.get("deferred_cutoff")
        r["result_available_from"] = deferred
        r["result_known_at_observation_cutoff"] = False if deferred else None
    frame = pl.DataFrame(rows, schema=frame.schema)
    out, _ = apply_contract(frame, contract)
    return out.select(["reference_date", "variable", "value", "status", "reasons", "calculation_route"])


def same(a, b):
    return (a is None and b is None) or (a is not None and b is not None and abs(a - b) <= 1e-6 * max(1.0, abs(a)))


def main():
    cls = pl.read_csv(OUT / "classificacao.csv", infer_schema_length=0)
    targets = set(cls.filter(pl.col("decisao") == "corrigir").select(["company_id", "reference_date"]).iter_rows())
    companies = sorted({c for c, _ in targets})
    contract = json.loads(CONTRACT.read_text(encoding="utf8"))
    TMP.mkdir(exist_ok=True)
    for tag in ("base", "proposta"):
        (TMP / tag).mkdir(exist_ok=True)
    base_ctl, prop_ctl = controls(companies)
    base_ctl.write_parquet(TMP / "base" / "controles.parquet")
    prop_ctl.write_parquet(TMP / "proposta" / "controles.parquet")
    meta = json.loads(META_V2.read_text(encoding="utf8"))
    shutil.copyfile(META_V2, TMP / "base" / "metadados.json")
    extra = json.loads((OUT / "regras_metadados_propostas.json").read_text(encoding="utf8"))["rules"]
    (TMP / "proposta" / "metadados.json").write_text(json.dumps(
        {**meta, "version": meta["version"] + "+e07", "rules": meta["rules"] + extra}, ensure_ascii=False), encoding="utf8")
    svcs = {tag: service(tag, TMP / tag / "controles.parquet", TMP / tag / "metadados.json") for tag in ("base", "proposta")}
    rows, var_checks, var_changes = [], [], []
    for cid in companies:
        t0 = time.perf_counter()
        acc = pl.scan_parquet(ACCOUNTS).filter(pl.col("company_id") == cid).collect().to_dicts()
        docs = pl.scan_parquet(DOCS).filter(pl.col("company_id") == cid).collect().to_dicts()
        panel = {r["reference_date"]: r for r in pl.scan_parquet(PANEL / f"{cid}.parquet").filter(pl.col("variable") == TTM)
                 .select(["reference_date", "value"]).collect().iter_rows(named=True)}
        records = {"base": {}, "proposta": {}}
        stage = {"base": {}, "proposta": {}}
        for obs in svcs["base"].select_observations(docs):
            for tag, svc in svcs.items():
                for o in svc.transform(acc, docs, obs):
                    records[tag][(o["reference_date"], o["variable"])] = o
                    if o["variable"] == TTM:
                        stage[tag][o["reference_date"]] = o
        outs = {tag: reintegrate(cid, records[tag], contract) for tag in records}
        del records
        full = pl.read_parquet(PANEL / f"{cid}.parquet", columns=["reference_date", "variable", "value"])
        cmp = (full.join(outs["base"].select(["reference_date", "variable", pl.col("value").alias("base")]),
                         on=["reference_date", "variable"], how="full", coalesce=True)
               .join(outs["proposta"].select(["reference_date", "variable", pl.col("value").alias("proposta"),
                                              pl.col("calculation_route").alias("rota_proposta")]),
                     on=["reference_date", "variable"], how="full", coalesce=True))
        cmp = cmp.with_columns(
            pl.Series("base_reproduz_painel", [same(a, b) for a, b in zip(cmp["value"], cmp["base"])]),
            pl.Series("muda", [not same(a, b) for a, b in zip(cmp["base"], cmp["proposta"])]))
        var_checks.append({"company_id": cid, "linhas": cmp.height, "base_reproduz_painel": bool(cmp["base_reproduz_painel"].all())})
        var_changes.append(cmp.filter(pl.col("muda")).with_columns(pl.lit(cid).alias("company_id")))
        final = {tag: {r["reference_date"]: r for r in outs[tag].filter(pl.col("variable") == TTM).iter_rows(named=True)}
                 for tag in outs}
        for ref in sorted(final["base"]):
            b, p, pn = final["base"][ref], final["proposta"][ref], panel.get(ref, {})
            sb, sp = stage["base"].get(ref), stage["proposta"].get(ref)
            rows.append({"company_id": cid, "reference_date": ref, "alvo": (cid, ref) in targets,
                         "valor_painel_v10g": pn.get("value"),
                         "basic_sem_regras": sb["value"] if sb else None, "basic_com_regras": sp["value"] if sp else None,
                         "motivos_basic_com_regras": "|".join(sp["reasons"]) if sp else None,
                         "valor_final_sem_regras": b["value"], "valor_final_com_regras": p["value"],
                         "status_sem_regras": b["status"], "status_com_regras": p["status"],
                         "motivos_final_com_regras": "|".join(p["reasons"] or []), "rota_final_com_regras": p["calculation_route"],
                         "base_reproduz_painel": same(pn.get("value"), b["value"]),
                         "muda_com_regras": not same(b["value"], p["value"])})
        print(cid, "referências", len(final["base"]), f"{time.perf_counter() - t0:.0f}s", flush=True)
    checks = pl.DataFrame(var_checks)
    changes = pl.concat(var_changes, how="diagonal_relaxed").rename({"value": "valor_painel_v10g", "base": "valor_sem_regras",
                                                                       "proposta": "valor_com_regras"})
    changes = changes.with_columns(pl.struct(["company_id", "reference_date"]).map_elements(
        lambda s: (s["company_id"], s["reference_date"]) in targets, return_dtype=pl.Boolean).alias("formacao_alvo"))
    lead = ["company_id", "reference_date", "variable", "formacao_alvo"]
    changes.select(lead + [c for c in changes.columns if c not in lead]).sort(lead).write_csv(OUT / "verificacao_motor_variaveis.csv")
    print("todas as variáveis: base reproduz painel em", checks["base_reproduz_painel"].sum(), "de", checks.height,
          "companhias (", checks["linhas"].sum(), "linhas ) | variáveis x referências que mudam:", changes.height,
          "| fora das referências-alvo:", changes.filter(~pl.col("formacao_alvo")).height, flush=True)
    todas = pl.DataFrame(rows, infer_schema_length=None)
    todas.write_csv(OUT / "verificacao_motor_todas.csv")
    alvo = todas.filter(pl.col("alvo"))
    alvo.write_csv(OUT / "verificacao_motor.csv")
    print("alvos", alvo.height, "| base reproduz painel (alvos):", alvo["base_reproduz_painel"].all(),
          "| base reproduz painel (todas):", todas["base_reproduz_painel"].all(),
          "| alvos com valor:", alvo.filter(pl.col("status_com_regras") == "available").height,
          "| outras referências que mudam:", todas.filter(~pl.col("alvo") & pl.col("muda_com_regras")).height, flush=True)
    shutil.rmtree(TMP)


if __name__ == "__main__":
    main()
