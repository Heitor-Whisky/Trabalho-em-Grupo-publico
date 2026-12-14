"""E9p, passo 1c: as linhas que as 4.937 regras MECHANICAL_COMPARATIVE_COPY_ do 3422548 marcam, com o bloco da E9o e o tipo de bloco:
copia (o comparativo repete o saldo de uma data posterior: 003174 nos ITR de 2011, 020036 3T17, 026077 3T22 v1), dia_errado (o 31/12 do exercício
anterior com outro dia: 01/12 ou 30/12) e trimestre_anterior (o saldo do fim do exercício anterior com a data do mesmo trimestre do ano anterior).
Uso: python e9p_1c_marcadas.py <regras_curadas.json do 3422548> <blocos.json da E9o> <saida.csv>"""
import csv, json, sys
regras = [r for r in json.load(open(sys.argv[1], encoding="utf8"))["rules"] if r["rule_id"].startswith("MECHANICAL_COMPARATIVE_COPY_")]
assert len(regras) == 4937
blocos = {(b["company_id"], b["document_id"], str(b["filing_version"]), b["end_date"]): b for b in json.load(open(sys.argv[2], encoding="utf8"))}
assert len(blocos) == 22
def tipo(b):
    if b["company_id"] in ("BR_CVM_003174", "BR_CVM_020036", "BR_CVM_026077"):
        return "copia"
    if b["end_date"][5:] in ("12-01", "12-30"):
        return "dia_errado"
    return "trimestre_anterior"
usados = set()
with open(sys.argv[3], "w", newline="", encoding="utf8") as f:
    w = csv.writer(f)
    w.writerow(["canonical_id", "rule_id", "company_id", "document_id", "filing_version", "statement_type", "account_code", "end_date", "exercise_order", "posterior_data", "tipo_bloco"])
    for r in regras:
        m = r["match"]
        k = (m["company_id"], m["document_id"], str(m["filing_version"]), m["end_date"])
        b = blocos[k]; usados.add(k)
        w.writerow([m["canonical_id"], r["rule_id"], m["company_id"], m["document_id"], m["filing_version"], m["statement_type"], m["account_code"], m["end_date"], m["exercise_order"], b["posterior_data"], tipo(b)])
assert usados == set(blocos)
print({t: sum(1 for k in blocos.values() if tipo(k) == t) for t in ("copia", "dia_errado", "trimestre_anterior")})
