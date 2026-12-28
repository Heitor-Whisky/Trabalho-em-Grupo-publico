"""Regras do lucro dos controladores lidas em 28/12/2026 para a versão seguinte da base: Biomm, Springer e os ITR de setembro de 2026.

O mecanismo e a prova de cada valor estão em LEIA_ME.md; os números, em linhas.csv. Sem argumento, confere que regras_curadas.json tem o que este script gera; com ``--gravar``, grava."""
import csv
import json
from pathlib import Path
import sys

AQUI = Path(__file__).resolve().parent
REGRAS = Path("versionado/live/regras_curadas.json")
PREFIXO = "WINDOW_READ_20261228_"
MOTIVOS = {"LEITURA": "documentary_window_read", "ZERO": "owners_profit_confirmed_by_individual_statement",
           "SEM_PROVA": "minority_profit_contradicted_within_document"}
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"


def certo(r):
    """O valor certo, em reais; None quando o critério não se cumpre.

    LEITURA: a parte dos controladores é o lucro da individual, e a dos minoritários é o que falta para o total. ZERO: as duas partes vêm em zero e o lucro da individual é o total, com folga
    de R$ 1 mil (nenhuma abaixo de R$ 1 milhão): o lucro é todo dos controladores. É o critério 1 de janelas_fora_do_catalogo_20261225.
    SEM_PROVA: o documento se contradiz e nada decide; a conta fica vazia."""
    if r["criterio"] == "SEM_PROVA":
        return None
    total, individual = int(r["total"]), int(r["individual"])
    if r["criterio"] == "LEITURA":
        return {"3.11.01": individual, "3.11.02": total - individual}[r["account_code"]]
    folga = 1000 if abs(total) >= 1_000_000 else 1
    return total if r["account_code"] == "3.11.01" and int(r["publicado"]) == int(r["minoritarios"]) == 0 and total and abs(total - individual) <= folga else None


def mil(valor):
    return f"R$ {int(valor) // 1000 if int(valor) % 1000 == 0 else int(valor) / 1000} mil"


def texto(r):
    if r["criterio"] != "ZERO":
        return "Lido no documento, em R$ mil: " + r["prova"]
    return (f"a DRE consolidada traz lucro de {mil(r['total'])} e zero nas duas partes (3.11.01 e 3.11.02). O lucro da demonstração individual, que é a parte dos controladores, é de "
            f"{mil(r['individual'])}: somado ao zero dos minoritários, dá o total")


def regra(r):
    acao = {"action": "restrict"} if r["criterio"] == "SEM_PROVA" else {"action": "correct", "corrected_value": str(certo(r))}
    if acao.get("corrected_value") == "None":
        raise SystemExit(f"{r['document_id']} {r['start_date']} {r['end_date']}: o critério não dá valor")
    return {"rule_id": f"{PREFIXO}{r['document_id']}_{r['canonical_id'][:18]}",
            "match": {"company_id": r["company_id"], "document_id": r["document_id"], "filing_version": int(r["filing_version"]), "statement_type": "DRE", "account_code": r["account_code"],
                      "consolidated": True, "start_date": r["start_date"], "end_date": r["end_date"], "currency": "REAL", "scale": r["scale"], "equity_column": None,
                      "exercise_order": r["exercise_order"], "canonical_id": r["canonical_id"]},
            **acao, "reason": MOTIVOS[r["criterio"]], "category": "documentary_statement_review", "review_status": "approved",
            "expected_normalized_value": r["publicado"], "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"],
            "source_location": f"DRE, {r['start_date']} a {r['end_date']}: {texto(r)}. Regra {AQUI.name}",
            "evidence_available_date": r["evidence_date"], "review_date": "2026-12-28"}


def regras():
    with (AQUI / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        return [regra(r) for r in csv.DictReader(arquivo)]


def main(argumentos):
    catalogo, novas = json.loads(REGRAS.read_text(encoding="utf8")), regras()
    outras = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXO)]
    ids = {r["match"]["canonical_id"] for r in novas}
    if len(ids) != len(novas) or ids & {r["match"].get("canonical_id") for r in outras}:
        raise SystemExit("uma linha já tem regra no catálogo, ou aparece duas vezes")
    if "--gravar" in argumentos:
        REGRAS.write_text(json.dumps(catalogo | {"rules": outras + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXO)] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({r["match"]["document_id"] for r in novas}), "documentos")


if __name__ == "__main__":
    main(sys.argv[1:])
