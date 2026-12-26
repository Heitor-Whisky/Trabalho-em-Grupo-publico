"""Janelas que a busca de erros de conta propôs e o catálogo ainda não tinha, e as que têm o mesmo erro.

O mecanismo e os critérios estão em LEIA_ME.md. ``linhas.csv`` guarda uma linha por conta a corrigir, com o publicado, o valor certo e os números que o provam. Sem argumento, confere que
regras_curadas.json e datas_de_prova.json têm o que este script gera; com ``--gravar``, grava."""
from collections import Counter
import csv
from decimal import Decimal
import json
from pathlib import Path
import sys

AQUI = Path(__file__).resolve().parent
REGRAS = Path("versionado/live/regras_curadas.json")
PROVAS = Path("versionado/live/datas_de_prova.json")  # onde a regra de escala do catálogo da v17 já ocupa a linha, o valor certo entra aqui
PREFIXO = "WINDOW_READ_20261225_"
# JHSF, 2T24: a parte dos controladores continua a mesma, agora com regra daqui. A dos minoritários estava calculada sobre o total publicado errado, e a linha publicada (7.273) está certa.
# Eucatex: a divisão também partia do total publicado errado (o de 3.09 com a parte dos minoritários somada de novo), ou ficava vazia.
SUBSTITUI = {("OWNERS_CONFIRMED_BY_DOCUMENT_", documento, "2024-04-01", "2024-06-30") for documento in ("141217", "151437")} | {
    ("OWNERS_FROM_EQUITY_STATEMENT_", documento, f"{ano}-01-01", f"{ano}-03-31") for documento, ano in (("108323", 2021), ("115207", 2021), ("137650", 2024), ("147624", 2024), ("147624", 2025))} | {
    ("OWNERS_ZERO_CONTRADICTED_", documento, "2022-01-01", "2022-03-31") for documento in ("115207", "126383")}
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column", "exercise_order", "canonical_id")
MIL = Decimal(1000)
MOTIVOS = {"ZERO": "owners_profit_confirmed_by_individual_statement", "DIFERENCA": "owners_split_proven_by_accumulated_difference",
           "SINAL": "minority_share_sign_contradicted", "LEITURA": "documentary_window_read"}


def reais(texto):
    return Decimal(texto) if texto else None


def mil(valor):
    return f"R$ {(valor / MIL).normalize():f} mil"


def pelo_criterio(r):
    """O valor certo que o critério dá com os números guardados na linha; None quando o critério não se cumpre."""
    total, individual, minoritarios, publicado = (reais(r[c]) for c in ("total", "individual", "minoritarios", "publicado"))
    resto = {"3.11.01": individual, "3.11.02": total - individual}[r["account_code"]]
    if r["criterio"] == "ZERO":
        folga = MIL if abs(total) >= 1000 * MIL else Decimal(1)
        return total if r["account_code"] == "3.11.01" and publicado == minoritarios == 0 and total and abs(total - individual) <= folga else None
    if r["criterio"] == "SINAL":
        return resto if abs(minoritarios) >= 3 * MIL and abs(total - individual + minoritarios) <= MIL else None
    return resto if publicado == minoritarios == 0 and r["prova"] else None


def texto(r):
    if r["criterio"] == "LEITURA":
        return "Lido no documento, em R$ mil: " + r["prova"]
    total, individual, minoritarios = (mil(reais(r[c])) for c in ("total", "individual", "minoritarios"))
    if r["criterio"] == "ZERO":
        return (f"a DRE consolidada traz lucro de {total} e zero nas duas partes (3.11.01 e 3.11.02). O lucro da demonstração individual, que é a parte dos controladores, é de {individual}: "
                "somado ao zero dos minoritários, dá o total")
    if r["criterio"] == "SINAL":
        return (f"o lucro total é de {total}, o da individual, que é a parte dos controladores, de {individual}, e a parte dos minoritários foi publicada como {minoritarios}, a diferença entre os dois "
                "com o sinal trocado")
    return f"a DRE consolidada traz lucro de {total} e zero nas duas partes. O lucro da individual, {individual}, é a parte dos controladores que sai da diferença, em R$ mil: {r['prova']}"


def quadro(r):
    nome = {"DRE": "DRE", "DVA": "Valor adicionado"}.get(r["statement_type"])
    return f"{nome}, {r['start_date']} a {r['end_date']}" if nome else f"Balanço, {r['end_date']}"


def regra(r):
    certo = reais(r["certo"])
    if r["criterio"] != "LEITURA" and pelo_criterio(r) != certo:
        raise SystemExit(f"{r['document_id']} {r['start_date']} {r['end_date']} {r['account_code']}: o critério não dá o valor de linhas.csv")
    return {"rule_id": f"{PREFIXO}{r['document_id']}_{r['canonical_id'][:18]}",
            "match": {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True"},
            **({"action": "restrict"} if certo is None else {"action": "correct", "corrected_value": f"{certo:f}"}), "reason": MOTIVOS[r["criterio"]], "category": "documentary_statement_review",
            "review_status": "approved", "expected_normalized_value": r["publicado"], "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"],
            "source_location": f"{quadro(r)}: {texto(r)}. Regra {AQUI.name}", "evidence_available_date": r["evidence_date"], "review_date": "2026-12-25"}


def regras():
    with (AQUI / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        return [regra(r) for r in csv.DictReader(arquivo)]


def sai(r):
    m = r["match"]
    return any(r["rule_id"].startswith(prefixo) and (m["document_id"], m.get("start_date"), m.get("end_date")) == tuple(janela) for prefixo, *janela in SUBSTITUI)


def main(argumentos):
    catalogo, novas = json.loads(REGRAS.read_text(encoding="utf8")), regras()
    outras = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXO) and not sai(r)]
    repetidas = {r["match"].get("canonical_id") for r in outras} & {r["match"]["canonical_id"] for r in novas}
    if repetidas or len({r["match"]["canonical_id"] for r in novas}) != len(novas):
        raise SystemExit(f"{len(repetidas)} linhas já têm regra no catálogo, ou uma linha aparece duas vezes")
    provas, valores = json.loads(PROVAS.read_text(encoding="utf8")), json.loads((AQUI / "escala_valores.json").read_text(encoding="utf8"))
    faltam = [e for e in valores if e not in provas["documentos"]]
    if "--gravar" in argumentos:
        if faltam:  # as entradas da Schlosser ficam no fim, onde o gerador delas as escreve
            depois = [e for e in provas["documentos"] if e["reason"] == "quarter_column_repeats_year_to_date"]
            antes = [e for e in provas["documentos"] if e not in depois]
            PROVAS.write_text(json.dumps(provas | {"documentos": antes + faltam + depois}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
        REGRAS.write_text(json.dumps(catalogo | {"rules": outras + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXO)] != novas or faltam:
        raise SystemExit("regras_curadas.json ou datas_de_prova.json não têm as regras que este script gera")
    print(len(novas), "regras em", len({r["match"]["document_id"] for r in novas}), "documentos;", len(valores), "documentos em datas_de_prova.json;", dict(Counter(r["reason"] for r in novas)))


if __name__ == "__main__":
    main(sys.argv[1:])
