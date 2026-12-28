"""Regras da dívida em que a conta-mãe e as contas abaixo dela se desmentem, para a versão seguinte da base.

O critério e a prova estão em LEIA_ME.md; os números, em linhas.csv. Sem argumento, confere que regras_curadas.json tem o que este script gera; com ``--gravar``, grava."""
import csv
import json
from pathlib import Path
import sys

AQUI = Path(__file__).resolve().parent
REGRAS = Path("versionado/live/regras_curadas.json")
PREFIXO = "DEBT_PARENT_CHILDREN_"
MOTIVOS = {"MAE": "debt_parent_contradicted_by_its_children", "FILHA": "loans_line_repeats_debt_parent"}
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"


def certo(r):
    """O valor certo, em reais; None quando a prova não fecha.

    MAE: as três contas abaixo da mãe não somam o que ela traz, e a mãe da demonstração individual do mesmo documento é igual à soma delas.
    FILHA: a linha de empréstimos repete a mãe, com debêntures ou arrendamento preenchidos ao lado; a soma das contas abaixo dela, com essas outras, dá a mãe."""
    mae, emprestimos, outras = int(r["mae"]), int(r["emprestimos"]), int(r["debentures"]) + int(r["arrendamento"])
    if r["criterio"] == "MAE":
        soma = emprestimos + outras
        return soma if int(r["publicado"]) == mae != soma == int(r["mae_individual"]) else None
    netas = int(r["netas"])
    return netas if int(r["publicado"]) == emprestimos == mae and outras and netas and netas + outras == mae else None


def mil(valor):
    return f"{int(valor) // 1000:,}".replace(",", ".")


def texto(r):
    partes = f"debêntures {mil(r['debentures'])} e arrendamento {mil(r['arrendamento'])}"
    if r["criterio"] == "MAE":
        return (f"a conta-mãe da dívida traz {mil(r['mae'])}, e as contas abaixo dela (empréstimos {mil(r['emprestimos'])}, {partes}) somam {mil(certo(r))}; "
                f"a mãe da demonstração individual do mesmo documento traz {mil(r['mae_individual'])}")
    return (f"a linha de empréstimos repete o total da mãe ({mil(r['mae'])}), com {partes} ao lado; as contas abaixo dela somam {mil(r['netas'])}, "
            f"e só com esse valor as parcelas dão o total")


def regra(r):
    valor = certo(r)
    if valor is None:
        raise SystemExit(f"{r['document_id']} {r['end_date']} {r['account_code']}: a prova não fecha")
    return {"rule_id": f"{PREFIXO}{r['document_id']}_{r['canonical_id'][:18]}",
            "match": {"company_id": r["company_id"], "document_id": r["document_id"], "filing_version": int(r["filing_version"]), "statement_type": "BPP", "account_code": r["account_code"],
                      "consolidated": True, "start_date": None, "end_date": r["end_date"], "currency": "REAL", "scale": r["scale"], "equity_column": None,
                      "exercise_order": r["exercise_order"], "canonical_id": r["canonical_id"]},
            "action": "correct", "corrected_value": str(valor), "review_status": "approved", "reason": MOTIVOS[r["criterio"]], "category": "documentary_statement_review",
            "expected_normalized_value": r["publicado"], "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"],
            "source_location": f"BPP consolidado, {r['end_date']}, em R$ mil: {texto(r)}. Regra {AQUI.name}",
            "evidence_available_date": r["filing_date"], "review_date": "2026-12-28"}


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
