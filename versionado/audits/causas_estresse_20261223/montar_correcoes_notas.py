"""Monta versionado/live/correcoes_valor/correcoes_notas_20261223.csv: as correções dos cinco balanços em que a nota de empréstimos do próprio documento desmente
a conta do balanço (Blue Tech 03/2020, Pomifrutas 03/2018 e 09/2018, Tecblu 09/2013 e Auren Participações 12/2022).

    python versionado/audits/causas_estresse_20261223/montar_correcoes_notas.py

O que se lê no documento é um número só por balanço (``NOTAS``). As outras células são contas do painel que somam a dívida, e mudam pela mesma diferença: o programa
confere cada identidade no painel da formação da v17 antes de escrever, e não toca em média ou múltiplo que o painel deixou NA. O capital investido também é o
"do ano anterior" da mesma companhia doze meses depois. A cadeia da base lê a tabela pela chave ``correcoes_novas`` e só aplica a correção se o painel novo ainda
traz ``valor_original`` (marketdata/cadeia_base/base.py, add_corrections)."""
from pathlib import Path

import polars as pl

PANEL = Path("versionado/audits/formacao_v17_20261030/resultado/painel_formacao.parquet")
OUT = Path("versionado/live/correcoes_valor/correcoes_notas_20261223.csv")
TOTAL = ["gross_debt_reported", "gross_debt_without_leases", "gross_debt_with_leases", "financial_debt_identified", "financial_debt_identified_restated", "net_debt",
         "net_debt_with_leases", "net_debt_without_leases", "net_debt_identified", "net_debt_identified_restated", "net_debt_without_leases_restated", "invested_capital",
         "invested_capital_research"]
AVERAGE = {"invested_capital_average": "invested_capital", "invested_capital_research_average": "invested_capital_research"}
OMITTED = "empréstimo da nota explicativa fora da conta da dívida no balanço"
# valores em reais; "partes" são as contas do painel que o documento corrige, com o valor certo; "soma" diz se a dívida total muda junto
NOTAS = [
    {"company_id": "BR_CVM_012319", "reference_date": "2020-03-31", "partes": {"debt_short": 4_614_000.0, "loans_short": 4_614_000.0}, "soma": True, "reason": OMITTED,
     "evidence": "ITR 31/03/2020 v1, id 97170, arquivo 012319202003310301.itr sha256 80198d6e65bc8fe626a801d0dd379774974b5f600cd3385b9d4291ae12c84e1e (R$ mil): o BPP consolidado não traz a linha "
                 "2.01.04; o individual traz 4.614; nota 10, empréstimos = 4.614 no individual e no consolidado; trimestres vizinhos = 4.614"},
    {"company_id": "BR_CVM_019658", "reference_date": "2018-03-31", "partes": {"debt_short": 62_105_000.0, "loans_short": 62_105_000.0}, "soma": True, "reason": OMITTED,
     "evidence": "ITR 31/03/2018 v2, id 74858, arquivo 019658201803310302.itr sha256 ac748e2ee47e8e9042e9abaddffd86b116bdbd0298023546dcb0db6b85bf05ea (R$ mil, consolidado; a v1, id 74758, traz os mesmos valores): 2.01.04 = 2.551 e "
                 "2.02.01 = 0; empréstimos em outras obrigações, 2.01.05.02.04 = 59.554; nota 17: circulante = total = 62.105"},
    {"company_id": "BR_CVM_019658", "reference_date": "2018-09-30", "partes": {"debt_long": 45_739_000.0, "loans_long": 45_739_000.0}, "soma": True, "reason": OMITTED,
     "evidence": "ITR 30/09/2018 v2, id 79490, arquivo 019658201809300302.itr sha256 9c8b58346fd354ba9c73ae2b4dd274166126cd10f2bebafdf23e448ffb85cd2c (R$ mil, consolidado): 2.01.04 = 324 e "
                 "2.02.01 = 0; empréstimos em outras obrigações, 2.02.02.02.08 = 2.608 e 2.02.02.02.09 = 43.131; nota 17: longo prazo = 45.739, total = 46.063"},
    {"company_id": "BR_CVM_011215", "reference_date": "2013-09-30", "partes": {"debt_long": 1_441_000.0, "loans_long": 1_441_000.0}, "soma": True, "reason": OMITTED,
     "evidence": "ITR 30/09/2013 v1, id 32950, arquivo 011215201309300301.itr sha256 4296b666d46a37efe96a03c54c5608e3e3fce8934fd0fa9759c190b6875d697c (R$ mil, individual): 2.01.04 = 1 e "
                 "2.02.01 = 0; o mútuo está em partes relacionadas, 2.02.02.01 = 40.538; nota 7, empréstimos: longo prazo = 1.441, total = 1.442; nota 8, pessoas ligadas = 39.096"},
    {"company_id": "BR_CVM_025640", "reference_date": "2022-12-31", "partes": {"loans_long": 3_986_020_000.0}, "soma": False,
     "reason": "a linha de empréstimos repete o total da dívida de longo prazo",
     "evidence": "DFP 31/12/2022 v1, id 123748, arquivo 025640DFP31-12-2022v1.xml sha256 2e896cabd2d54fe5455f798950fb9b09591fe05c5d67918b533c8bef305c0029 (R$ mil, consolidado): 2.02.01 = 10.017.897; "
                 "2.02.01.01 = 10.017.897 com filhas 2.458.594 + 1.527.426 = 3.986.020; debêntures 2.02.01.02 = 6.031.877; 3.986.020 + 6.031.877 = 10.017.897"},
]


def correct(row: dict, nota: dict) -> tuple:
    """({variável: valor certo}, diferença da dívida) de uma linha do painel."""
    new = dict(nota["partes"])
    if not nota["soma"]:
        return new, 0.0
    part = next(k for k in new if k.startswith("debt_"))
    delta = new[part] - row[part]
    debt, net = row["debt_short"] + row["debt_long"], row["financial_debt_identified"] - row["cash"]
    assert row["lease_total"] == 0 and all(row[c] == debt for c in TOTAL[:5]), row["company_id"]
    assert all(row[c] == net for c in TOTAL[5:11]) and all(row[c] == row["equity_total"] + net for c in TOTAL[11:]), row["company_id"]
    new |= {c: row[c] + delta for c in TOTAL}
    new |= {c: row[c] + delta / 2 for c in AVERAGE if row[c] is not None}
    return new, delta


def table(panel: pl.DataFrame) -> pl.DataFrame:
    panel = panel.with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    statement = lambda c, d: panel.filter((pl.col("company_id") == c) & (pl.col("reference_date") == d))
    out = []

    def add(rows, nota, variable, value, evidence):
        originals = rows[variable].unique().to_list()
        assert len(originals) == 1, (nota["company_id"], variable, originals)
        out.append({"company_id": nota["company_id"], "reference_date": rows["reference_date"][0], "variable": variable, "action": "documented_value", "reason": nota["reason"],
                    "evidence": evidence, "formation_date": str(rows["formation_date"].min())[:10], "valor_original": originals[0],
                    "evidence_available_date": str(rows["knowledge_date"].min())[:10], "new_value": value})

    for nota in NOTAS:
        rows = statement(nota["company_id"], nota["reference_date"])
        new, delta = correct(rows.row(0, named=True), nota)
        for variable, value in new.items():
            add(rows, nota, variable, value, nota["evidence"])
        year, rest = nota["reference_date"].split("-", 1)
        following = statement(nota["company_id"], f"{int(year) + 1}-{rest}")
        if delta and following.height:
            assert following["invested_capital_average"].null_count() == following.height
            assert new["invested_capital"] <= 0  # e continua negativo depois da correção: a média segue NA
            add(following, nota, "invested_capital_prior_year", new["invested_capital"], f"capital investido de {nota['reference_date']} corrigido: {nota['evidence']}")
    return pl.DataFrame(out)


def main() -> None:
    result = table(pl.read_parquet(PANEL))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(result.write_csv(), encoding="utf8", newline="")
    print({"linhas": result.height, "balancos": len(NOTAS), "saida": OUT.as_posix()})


if __name__ == "__main__":
    main()
