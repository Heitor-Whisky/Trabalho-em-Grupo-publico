"""E9k, passo 8 (K3): por que a busca diferida não completa as 17 células PIT da 003190 em 2014-06-30 no estado C.
Regenera só a 003190, estado C, PIT (o passo 2 com a companhia), com deferred_knowledge.recover embrulhado para gravar a auditoria
(cortes tentados, células recusadas e o motivo) da observação de 2014-06-30, que o motor não grava no painel.
Uso: python e9k_8_diferido_003190.py <controles novos> <saida>"""
import json, runpy, sys
from pathlib import Path
import marketdata.analytics.deferred_knowledge as dk
saida = Path(sys.argv[2]); saida.mkdir(parents=True, exist_ok=True)
original = dk.recover
log = []
def recover(factory, compute, rows, docs, obs, engine, cells, config):
    rec, audit = original(factory, compute, rows, docs, obs, engine, cells, config)
    if obs.get("company_id") == "BR_CVM_003190" and obs.get("reference_date") == "2014-06-30":
        d2, r2 = dk.admitted(docs, rows, obs)
        refeito = {}
        for corte in audit.get("attempted") or []:
            cel = compute(factory(r2, d2, {**obs, "filing_date": corte}))
            refeito[corte] = {n: {"valor": None if cel[n].value is None else str(cel[n].value), "motivos": sorted(cel[n].reasons),
                                  "linhagem": json.dumps(cel[n].calculation, default=str)}
                              for n in ("revenue_ttm", "ebit_ttm", "net_income_total_ttm") if n in cel}
        log.append({"refeito_no_corte_diferido": refeito, "obs": {k: obs.get(k) for k in ("document_key", "filing_date", "reference_date")}, "recuperadas": sorted(rec),
                    "pendentes_no_corte": sorted(n for n, c in cells.items() if dk.deferrable(c)), "auditoria": audit})
        (saida / "auditoria_diferida_003190_20140630.json").write_text(json.dumps(log, ensure_ascii=False, indent=1, default=str), "utf8")
    return rec, audit
dk.recover = recover
sys.argv = [str(Path(__file__).with_name("e9k_2_regenerar.py")), "C", "pit", sys.argv[1], "BR_CVM_003190", str(saida / "estados")]
runpy.run_path(sys.argv[0], run_name="__main__")
