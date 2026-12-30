"""Receitas de companhias da base que uma nota ou outro quadro da companhia desmente, com o custo da mesma janela.

O mecanismo, o critério e as provas estão em LEIA_ME.md. ``linhas.csv`` guarda uma linha por conta a corrigir, com o publicado, o valor certo (em reais) e a prova. Sem argumento, confere que
regras_curadas.json tem o que este script gera; com ``--gravar``, grava. O prefixo começa por WINDOW_READ_, a marca que versionado/live/regras_release/janelas_fora_do_catalogo_20261225.json já cobre."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import sys

AQUI = Path(__file__).resolve().parent
REGRAS = Path("versionado/live/regras_curadas.json")
PREFIXO = "WINDOW_READ_REVENUE_20261228_"
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column", "exercise_order", "canonical_id")


def linhas():
    with (AQUI / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def conferir(lidas):
    """A receita e o custo mudam pelo mesmo valor, com o sinal contrário, e o resultado bruto fica o publicado; a subconta muda o que muda a conta dela."""
    janelas = defaultdict(dict)
    for r in lidas:
        janelas[r["document_id"], r["consolidated"], r["start_date"], r["end_date"]][r["account_code"]] = int(r["certo"]) - int(r["publicado"])
    for janela, muda in janelas.items():
        if not muda["3.01"] or muda["3.01"] + muda["3.02"] or any(valor != muda[conta[:4]] for conta, valor in muda.items()):
            raise SystemExit(f"{janela}: a correção muda o resultado bruto, ou a subconta não acompanha a conta")
    return janelas


def regra(r):
    return {"rule_id": f"{PREFIXO}{r['document_id']}_{r['canonical_id'][:18]}",
            "match": {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True"},
            "action": "correct", "corrected_value": r["certo"], "reason": "documentary_window_read", "category": "documentary_statement_review",
            "review_status": "approved", "expected_normalized_value": r["publicado"], "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"],
            "source_location": f"DRE, {r['start_date']} a {r['end_date']}: Lido no documento, em R$ mil: {r['prova']}. Regra {AQUI.name}", "evidence_available_date": r["evidence_date"],
            "review_date": "2026-12-28"}


def regras():
    lidas = linhas()
    conferir(lidas)
    return [regra(r) for r in lidas]


def main(argumentos):
    catalogo, novas = json.loads(REGRAS.read_text(encoding="utf8")), regras()
    outras = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXO)]
    ids = {r["match"]["canonical_id"] for r in novas}
    if ids & {r["match"].get("canonical_id") for r in outras} or len(ids) != len(novas):
        raise SystemExit("uma linha já tem regra no catálogo, ou aparece duas vezes")
    if "--gravar" in argumentos:
        REGRAS.write_text(json.dumps(catalogo | {"rules": outras + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXO)] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({r["match"]["document_id"] for r in novas}), "documentos")


if __name__ == "__main__":
    main(sys.argv[1:])
