from pathlib import Path

p = Path('data/audits/formacao_v11_1_20261004/preparar_formacao_v11_1.py')
s = p.read_text('utf8')
rep = [('''- liquidity_volume_basis_label: volume_basis = b3_cotahist_financial_volume (o volume que a liquidez usa desde o E14).
Saídas: sucessoes_liquidez_v11_1.csv, formacao_v11_1.json e formacao_v11_1_sem_correcoes.json.''',
'''- liquidity_volume_basis_label: volume_basis = b3_cotahist_financial_volume (o volume que a liquidez usa desde o E14).
E, se o verificador do E19 confirmar o achado E19-GETI (decisão final retirar_candidatos_geti), os candidatos da v11 com a regra do
SMLE3 (não ligar emissores diferentes) aplicada à AES Tietê Energia (BR_CVM_018970): sai o candidato GETI3 (ação da AES Tietê S.A.,
CVM 18350, incorporada em 2015, cujo preço era combinado com as demonstrações da Brasiliana) e o TIET4 perde o antecessor GETI4 e
passa a valer do seu primeiro pregão (04/01/2016, COTAHIST), sem censura à esquerda. Nenhum outro candidato muda.
Saídas: sucessoes_liquidez_v11_1.csv, candidatos_formacao_v11_1.csv (só com o achado confirmado), formacao_v11_1.json e
formacao_v11_1_sem_correcoes.json.'''),
('''def main():
    table, dropped = successions()''', '''GETI = {"company_id": "BR_CVM_018970", "drop": "GETI3", "relink": "TIET4", "relink_from": "2016-01-04"}


def candidates_v11_1():
    """v11 candidates, or the copy without the other issuer's GETI3/GETI4 when the E19 verifier confirms E19-GETI."""
    items = {i["id"]: i for i in json.loads((E19 / "verificacao.json").read_text("utf8"))["itens"]}
    item = items.get("E19-GETI")
    if not item or item["decisao_final"] != "retirar_candidatos_geti" or item["veredito"] not in ("confirmado", "corrigido"):
        return None
    lines = CANDIDATES.read_text("utf8").splitlines(keepends=True)
    col = {c: i for i, c in enumerate(lines[0].rstrip("\\r\\n").split(","))}
    out, dropped, relinked = [lines[0]], 0, 0
    for line in lines[1:]:
        cells = line.rstrip("\\r\\n").split(",")
        if cells[col["company_id"]] == GETI["company_id"] and cells[col["ticker"]] == GETI["drop"]:
            dropped += 1
            continue
        if cells[col["company_id"]] == GETI["company_id"] and cells[col["ticker"]] == GETI["relink"]:
            if cells[col["predecessor_ticker"]] != "GETI4":
                raise ValueError("TIET4 sem o antecessor GETI4 esperado")
            cells[col["predecessor_ticker"]], cells[col["valid_from"]], cells[col["left_censored"]] = "", GETI["relink_from"], "false"
            line = ",".join(cells) + line[len(line.rstrip("\\r\\n")):]
            relinked += 1
        out.append(line)
    if (dropped, relinked) != (1, 1):
        raise ValueError(f"candidatos da AES Tietê fora do esperado: {dropped} retirados, {relinked} religados")
    target = O / "candidatos_formacao_v11_1.csv"
    target.write_text("".join(out), encoding="utf8", newline="")
    load_candidates(target)
    return target


def main():
    table, dropped = successions()'''),
('''    inputs["liquidity_successions"] = "sucessoes_liquidez_v11_1.csv"''', '''    inputs["liquidity_successions"] = "sucessoes_liquidez_v11_1.csv"
    geti = candidates_v11_1()
    if geti is not None:
        inputs["candidates"] = geti.name'''),
('''    print(table, f"\\nsucessões não ligadas pelo verificador: {dropped}")''',
 '''    print(table, f"\\nsucessões não ligadas pelo verificador: {dropped}", "\\ncandidatos:", inputs["candidates"])'''),
]
for a, b in rep:
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)
p.write_text(s, 'utf8')
print("ok")
