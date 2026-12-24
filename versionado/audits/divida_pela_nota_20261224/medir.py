"""O que a chave ``debt_by_note`` soma à dívida, medido na base da v17. Não muda nada: só mede.

    python versionado/audits/divida_pela_nota_20261224/medir.py <pasta dos zips dfp_cia_aberta_AAAA.zip e itr_cia_aberta_AAAA.zip (dados abertos da CVM)>

Lê o balanço como a medição da chave vizinha (divida_outras_obrigacoes_20261223) e grava ``linhas.csv``, as linhas da base em que a chave soma algo, e ``fora.csv``, as que têm
conta de recebível vendido (contas.csv) e ficam fora, com a resposta da leitura mais próxima. Grava ainda ``sem_leitura.csv``: em toda companhia da base, as contas do passivo com
nome parecido (``ALIKE``: recebível vendido, cota de fundo, adiantamento de câmbio) que a chave não soma, que ``fora.csv`` não lista e que as chaves vizinhas não leem. Confere os anos com linha e sem leitura dentro de um período."""
import csv
import importlib.util
import json
import re
import sys
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

import polars as pl

from marketdata.analytics.balance_evidence import NOTE_PARENTS, TERMS, _plain, is_supplier_finance, name_matches

HERE = Path(__file__).resolve().parent


def _load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


neighbour, build = _load(HERE.parent / "divida_outras_obrigacoes_20261223/medir.py"), _load(HERE / "montar_chave.py")
neighbour.PARENTS = list(NOTE_PARENTS)  # o passivo inteiro, para achar a conta parecida que ninguém leu
PARENTS = tuple(p + "." for parents in NOTE_PARENTS.values() for p in parents)
ALIKE = re.compile(r"fidc|direitos? creditorio|coobriga|cotas? (senior|subordinada)|[cq]uotas? (senior|subordinada)|[cq]otistas|direito de regresso|securitiza"
                   r"|(cessao|cessoes|antecipac\w+|adiantamento|desconto|venda) (de |com |sobre |dos? )*(direitos sobre )?(recebive|creditos?\b|duplicata|carteira)|duplicatas? descontada|passivo de cessao"
                   r"|saques? cambia|(adiantamento|antecipac\w+).* cambio|\bacc\b|\bace\b|pre-?pagamentos? de exporta")
SAME = 0.86  # semelhança que faz de um nome a grafia errada de outro
POLICIES = [json.loads((HERE.parent / folder / "politica.json").read_text("utf-8")) for folder in ("divida_outras_obrigacoes_20261223", "risco_sacado_20261223")]


def counted(rows, end, company):
    """[(conta, nome, valor)] que a chave soma nas contas ``rows`` (código, nome, valor) de um documento; e as de recebível vendido que ficam fora."""
    named = lambda pattern: [r for r in rows if re.search(pattern, _plain(r[1]))]
    outer = lambda found: [r for r in found if not any(r[0].startswith(o[0] + ".") for o in found)]
    inside = {(r[0][:4], r[2]) for r in rows if r[0].startswith(("2.01.04.", "2.02.01."))}
    rows = [r for r in rows if r[2] > 0 and r[0].startswith(PARENTS) and (r[0][:4], r[2]) not in inside]
    out = []
    for n in NOTES.get(company, []):
        if n["start"] <= end <= n["end"]:
            for term in TERMS:
                found = [r for r in outer(named(n["name"])) if r[0].startswith(term)]
                if "amounts" not in n:
                    out += found
                elif len(found) == 1 and 0 < float(n["amounts"].get(TERMS[term], 0)) <= found[0][2]:
                    out.append((*found[0][:2], float(n["amounts"][TERMS[term]])))
    sold = outer(named(NAMES[company])) if company in NAMES else []
    return out, [r for r in sold if r[0] not in {o[0] for o in out}]


def unread(rows, known):
    """As contas de nome parecido que nem a chave, nem a lista do que fica fora (``known``, os códigos), nem as chaves vizinhas leem."""
    near = lambda code, other: code == other or code.startswith(other + ".") or other.startswith(code + ".")
    found = [r for r in rows if r[2] > 0 and ALIKE.search(_plain(r[1])) and not r[0].startswith(("2.01.04", "2.02.01")) and not any(near(r[0], k) for k in known)
             and not by_name(r)]
    return [r for r in found if not any(r[0].startswith(o[0] + ".") for o in found)]


def by_name(row):
    """Se uma das chaves vizinhas lê a conta pelo nome."""
    return _by_name(row[0].startswith("2.01.02."), row[1])


@lru_cache(None)
def _by_name(supplier, name):
    return name_matches(name, POLICIES[0]) or is_supplier_finance("2.01.02.01" if supplier else "2.01.05.02", name, POLICIES[1])


@lru_cache(None)
def alike(a, b):
    m = SequenceMatcher(None, a, b)
    return m.real_quick_ratio() >= SAME and m.quick_ratio() >= SAME and m.ratio() >= SAME


def misspelled(rows, names):
    """As contas que nenhuma chave lê, de nome quase igual ao de uma conta lida (``names``) na mesma companhia: erro de digitação a conferir."""
    known = {_plain(n).strip() for n in names}
    rows = [r for r in rows if known and r[2] > 0 and not r[0].startswith(("2.01.04", "2.02.01")) and not by_name(r)]
    return [r for r in rows if (name := _plain(r[1]).strip()) not in known and any(alike(name, n) for n in known)]


NOTES = {}
for note in build.notes():
    NOTES.setdefault(note["company_id"], []).append(note)
NAMES = {r["company_id"]: r["nome"] for r in build.table("contas.csv")}
READINGS = build.table("leituras.csv")


def nearest(company, end):
    """(resposta, o que diz) da leitura mais próxima da data; uma ``sim`` aqui quer dizer que a data está fora do período lido."""
    own = [r for r in READINGS if r["company_id"] == company]
    r = min(own, key=lambda r: abs(int(r["reference_date"][:4]) * 12 + int(r["reference_date"][5:7]) - int(end[:4]) * 12 - int(end[5:7])))
    return ("data sem leitura", "") if r["ainda_responde"] == "sim" else (r["ainda_responde"], r["o_que_diz"])


if __name__ == "__main__":
    t = neighbour.balance(sys.argv[1])
    base = pl.read_parquet(neighbour.BASE).select("company_id", "ticker", pl.col("formation_date").cast(pl.String).str.slice(0, 10),
                                                  pl.col("reference_date").cast(pl.String).str.slice(0, 10).alias("end"), "debt_assets_pct")
    documents = {}
    for (cvm, end, kind, scope), g in t.group_by("cvm", "DT_REFER", "tipo", "escopo"):
        rows = list(g.select("CD_CONTA", "DS_CONTA", "valor").iter_rows())
        documents.setdefault(("BR_CVM_" + cvm, end), []).append((kind, scope, rows))
    lines, left, unknown = [], [], []
    for company, ticker, formation, end, debt in base.sort("company_id", "formation_date").iter_rows():
        for kind, scope, rows in sorted(documents.get((company, end), []), reverse=True)[:1]:  # a Tenda tem 03/2023 também no arquivo das DFPs: vale o ITR
            total = next(v for c, _, v in rows if c == "2")
            inside, outside = counted(rows, end, company)
            show = lambda found: " | ".join(f"{c} {n}" for c, n, _ in found)
            if inside:
                value = sum(v for *_, v in inside)
                lines.append([company, ticker, formation, end, kind, scope, round(debt, 4), round(100 * value / total, 4), value, show(inside)])
            if outside:
                value = sum(v for *_, v in outside)
                left.append([company, ticker, formation, end, round(100 * value / total, 4), value, *nearest(company, end), show(outside)])
            if new := unread(rows, [r[0] for r in inside + outside]):
                value = sum(v for *_, v in new)
                unknown.append([company, ticker, formation, end, round(100 * value / total, 4), value, show(new)])
    # os balanços que a base não tem e a rodada também lê, antes, no meio ou depois dela, e os nomes quase iguais ao de uma conta lida
    companies = {r[0]: r[1] for r in base.sort("formation_date").select("company_id", "ticker").iter_rows()}
    read_names = {}
    for (company, end), found in documents.items():
        for kind, scope, rows in found:
            read_names.setdefault(company, set()).update(n for c, n, v in rows if by_name((c, n)) or company in NAMES and re.search(NAMES[company], _plain(n)))
    dates, typos = {(r[0], r[3]) for r in base.select("company_id", "ticker", "formation_date", "end").iter_rows()}, {}
    for (company, end), found in sorted(documents.items()):
        if company not in companies:
            continue
        kind, scope, rows = max(found)
        total = next(v for c, _, v in rows if c == "2")
        near = misspelled(rows, read_names.get(company, set()))
        if near:
            for _, name, value in near:
                typos.setdefault((company, name), []).append((round(100 * value / total, 2), end))
        if (company, end) not in dates:
            inside, outside = counted(rows, end, company)
            unclear = [r for r in outside if nearest(company, end)[0] == "data sem leitura"]
            if new := unclear + unread(rows, [r[0] for r in inside + outside]):
                value = sum(v for *_, v in new)
                unknown.append([company, companies[company], "", end, round(100 * value / total, 4), value, " | ".join(f"{c} {n}" for c, n, _ in new)])
    for name, header, found in (("linhas.csv", "company_id ticker formation_date reference_date tipo escopo debt_assets_pct soma_pct soma contas", lines),
                                ("fora.csv", "company_id ticker formation_date reference_date pct_ativo valor resposta o_que_diz contas", left),
                                ("sem_leitura.csv", "company_id ticker formation_date reference_date pct_ativo valor contas", unknown)):
        with open(HERE / name, "w", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows([header.split(), *found])
    print({"linhas": len(lines), "companhias": len({r[0] for r in lines}), "5% do ativo ou mais": sum(r[7] >= 5 for r in lines), "com dívida zero": sum(r[6] < 0.001 for r in lines),
           "chaves repetidas": len(lines) - len({(r[0], r[2]) for r in lines})})
    print("nome quase igual ao de uma conta lida, sem leitura (maior % do ativo e data, balanços):", *((*k, max(v), len(v)) for k, v in typos.items()), sep="\n  ")
    causes = sorted({r[6] for r in left})
    print("fora:", {c: (sum(r[6] == c for r in left), len({r[0] for r in left if r[6] == c})) for c in causes})
    read = {(r["company_id"], r["reference_date"][:4]) for r in READINGS if r["ainda_responde"] == "sim"} | {(r["company_id"], r["reference_date"][:4]) for r in build.table("letras_carrefour.csv")}
    print("anos com linha e sem leitura:", sorted({(r[0], r[3][:4]) for r in lines} - read))
    for company in sorted({r[0] for r in lines}):
        own = [r for r in lines if r[0] == company]
        print(company, own[-1][1], len(own), own[0][3], own[-1][3], "mediana", sorted(r[7] for r in own)[len(own) // 2], "máximo", max(r[7] for r in own))
    for company in sorted({r[0] for r in left}):
        own = [r for r in left if r[0] == company]
        print("fora", company, own[-1][1], len(own), own[0][3], own[-1][3], "máximo", max(r[4] for r in own), sorted({r[6] for r in own}))
    for company in sorted({r[0] for r in unknown}):
        own = [r for r in unknown if r[0] == company]
        print("sem leitura", company, own[-1][1], len(own), own[0][3], own[-1][3], "máximo", max(r[4] for r in own), sorted({re.sub(r"[\d.]+ ", "", r[6]) for r in own})[:3])
