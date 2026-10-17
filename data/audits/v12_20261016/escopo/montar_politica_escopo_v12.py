"""Política de escopo v12: a v11 mais a lista de operandos do tema E06 (escopo individual equivalente no nível do operando).

Executar da raiz: python data/audits/v12_20261016/escopo/montar_politica_escopo_v12.py
Saídas nesta pasta: scope_policy_v12.json e montagem.json (sha256 das entradas, contagens e conferências).

Conferências antes de gravar:
- cada documento da lista existe em documents_v11_2 e a evidência não é anterior à entrega do documento;
- em cada janela listada, as linhas consolidadas do documento são zero ou restritas e há linhas individuais;
- o ITR 2T11 da Mills (doc. 10588): o consolidado de 2011 não é modelo zerado (ver montagem.json), por isso não entra em nenhuma
  das duas listas do E06. Por decisão do pesquisador (17/10/2026), entra em individual_for_series_consistency: a série da Mills em
  2010–2011 é só individual e o consolidado do 2T11 difere do individual em 0,05% da receita (lucro igual); a observação lê o
  individual, com a hipótese individual_equivalent_for_series_consistency.
"""
import hashlib
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
BASE = ROOT / "data/audits/v11_20261004/scope_policy_v11.json"
PROPOSTA = ROOT / "data/audits/revisao_v11_20261004/evidencias/E06_escopo_tenda_rni_schulz/escopo_proposto.json"
DOCS = ROOT / "data/audits/v11_2_20261005/documents_v11_2.parquet"
CONTAS = ROOT / "data/audits/v11_2_20261005/current_candidate_accounts_v11_2.parquet"
MILLS = "BR_CVM_022012|ITR|2011-06-30|1|10588"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    base = json.loads(BASE.read_text("utf8"))
    proposta = json.loads(PROPOSTA.read_text("utf8"))
    lista = proposta["operand_level_individual_equivalent"]["documents"]
    docs = dict(pl.read_parquet(DOCS).select("document_key", "filing_date").iter_rows())
    chaves = [d["document_key"] for d in lista]
    contas = (pl.scan_parquet(CONTAS).filter(pl.col("document_key").is_in(chaves + [MILLS]))
              .select("document_key", "statement_type", "consolidated", "start_date", "end_date", "exercise_order",
                      "account_code", "quality_status", "analytic_value").collect())
    janelas = []
    for d in lista:
        assert d["document_key"] in docs, d["document_key"]
        assert d["evidence_available_date"] >= docs[d["document_key"]][:10], d["document_key"]
        for w in d["restricted_windows"]:
            tipos = [p.split(":")[0] for p in w["statements"].split(",")]
            parte = contas.filter(pl.col("document_key") == d["document_key"], pl.col("statement_type").is_in(tipos),
                                  pl.col("end_date") == w["end_date"], pl.col("exercise_order") == w["exercise_order"],
                                  (pl.col("start_date") == w["start_date"]) if w["start_date"] else pl.col("start_date").is_null())
            con, ind = parte.filter(pl.col("consolidated")), parte.filter(~pl.col("consolidated"))
            nao_zero = con.filter(pl.col("analytic_value").is_not_null() & (pl.col("analytic_value") != 0)).height
            janelas.append({"document_key": d["document_key"], **w, "consolidadas": con.height, "consolidadas_nao_zero": nao_zero,
                            "individuais": ind.height})
    problemas = [j for j in janelas if j["consolidadas_nao_zero"] or not j["individuais"]]
    assert not problemas, problemas

    m = contas.filter(pl.col("document_key") == MILLS, pl.col("exercise_order") == "ÚLTIMO")
    par = m.filter(pl.col("consolidated")).join(m.filter(~pl.col("consolidated")), on=["statement_type", "account_code", "start_date", "end_date"], suffix="_ind")
    receita = par.filter(pl.col("statement_type") == "DRE", pl.col("account_code") == "3.01", pl.col("start_date") == "2011-01-01").row(0, named=True)
    lucro = par.filter(pl.col("statement_type") == "DRE", pl.col("account_code") == "3.11", pl.col("start_date") == "2011-01-01").row(0, named=True)
    mills = {"document_key": MILLS, "decisao": "individual_for_series_consistency (decisão do pesquisador, 2026-10-17)",
             "motivo": ("o consolidado de 2011 do ITR 2T11 não é modelo zerado: há controlada pequena consolidada. Não cabe a ausência documentada "
                        "de consolidado nem o operando individual equivalente (a janela que falta é o exercício 2010 consolidado, e a DFP 2010 "
                        "só tem individual). Os demais documentos da Mills de 2010 a 2011 são só individuais; a observação lê o individual "
                        "por consistência da série. A formação de 30/09/2011 fica fora das datas da base e conta só para a maturação"),
             "outros_documentos_2010_2011": sorted(k for k, v in docs.items() if k.startswith("BR_CVM_022012|") and k[17:21] in ("2010", "2011") and k != MILLS),
             "pares_consolidado_individual_2011": par.height,
             "pares_iguais": par.filter(pl.col("analytic_value") == pl.col("analytic_value_ind")).height,
             "receita_6m11_consolidada_mil": str(receita["analytic_value"] / 1000), "receita_6m11_individual_mil": str(receita["analytic_value_ind"] / 1000),
             "lucro_6m11_consolidado_mil": str(lucro["analytic_value"] / 1000), "lucro_6m11_individual_mil": str(lucro["analytic_value_ind"] / 1000)}

    campos = ("document_key", "company_id", "empresa", "restricted_windows", "equivalence", "basis", "comparability_alert",
              "evidence_available_date", "evidence")
    politica = {**base, "version": "individual-inheritance-documented-absence-v2+operand-equivalent-v12",
                "assumption": base["assumption"] + (" v12 (tema E06, nível do operando): nos documentos de operand_level_individual_equivalent, e só nas "
                    "janelas listadas, o comparativo consolidado é modelo zerado e o individual do mesmo documento é equivalente (sem controladas "
                    "naquela janela, conforme as notas citadas em evidence); uma observação consolidada lê ali o individual, com a marca "
                    "scope_operand_individual_equivalent. Fora da lista, os escopos nunca se misturam."),
                "operand_level_individual_equivalent": [{k: d[k] for k in campos} for d in lista],
                "individual_for_series_consistency": [{
                    "document_key": MILLS, "company_id": "BR_CVM_022012", "empresa": "MILLS LOCAÇÃO, SERVIÇOS E LOGÍSTICA S.A.",
                    "evidence_available_date": docs[MILLS][:10],
                    "basis": (f"Série da Mills em 2010–2011 só individual (DFP 2010, ITR 1T11 e 3T11, DFP 2011); o ITR 2T11 traz também "
                              f"consolidado, com receita do 6M11 de {mills['receita_6m11_consolidada_mil'].split('.')[0]} mil contra "
                              f"{mills['receita_6m11_individual_mil'].split('.')[0]} mil no individual e lucro igual "
                              f"({mills['lucro_6m11_consolidado_mil'].split('.')[0]} mil); comparativos consolidados de 2010 zerados"),
                    "decision": "pesquisador, 2026-10-17 (plano v12, item 1.4)",
                    "evidence": {"mechanical": "data/audits/v12_20261016/escopo/montagem.json (mills_10588)", "source": "dados abertos da CVM, ITR 2011"}}]}
    destino = HERE / "scope_policy_v12.json"
    destino.write_text(json.dumps(politica, ensure_ascii=False, indent=1), encoding="utf8")
    from marketdata.analytics.scope_policy import ScopePolicy
    carregada = ScopePolicy.load(destino)
    registro = {"entradas": {str(p.relative_to(ROOT)): sha(p) for p in (BASE, PROPOSTA, DOCS, CONTAS)},
                "saida": {"arquivo": str(destino.relative_to(ROOT)), "sha256": sha(destino), "policy_digest": carregada.digest},
                "documentos": len(lista), "companhias": len({d["company_id"] for d in lista}), "janelas": len(janelas),
                "janelas_conferidas": janelas, "documented_consolidated_absence": len(politica["documented_consolidated_absence"]),
                "mills_10588": mills}
    (HERE / "montagem.json").write_text(json.dumps(registro, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: registro[k] for k in ("documentos", "companhias", "janelas", "saida")}, ensure_ascii=False))
    print(json.dumps(mills, ensure_ascii=False))


if __name__ == "__main__":
    main()
