"""Três leituras do balanço corrigidas por prova do próprio documento, cada uma por uma chave do dicionário e desligada sem ela.

- ``cash_from_cash_flow``: o caixa 1.01.01 passa ao saldo final da DFC (6.05.02) quando este é maior e a diferença é a linha de aplicações 1.01.02 inteira ou
  até três subcontas dela: aplicações que a companhia somou ao caixa na DFC. A troca exige ainda a nota explicativa lida, que as chama de equivalentes de caixa
  (decisão do pesquisador, 23/12/2026: Marfrig e YDUQS de 12/2019 não chamam): ``notes`` da chave traz, por companhia, ``{company_id, start, end, source}``, o
  período que a leitura cobre. Fora disso (operação à venda, conta garantida), ou com caixa restrito entre as linhas da prova, fica o do balanço.
- ``debt_from_children``: a conta-mãe da dívida (2.01.04 ou 2.02.01) que vem zerada passa à soma das contas abaixo dela, descendo até a primeira preenchida,
  quando o total do passivo do prazo (2.01 ou 2.02) só fecha com ela. As parcelas da dívida (empréstimos, debêntures, arrendamento) seguem a mesma leitura.
- ``debt_in_other_obligations``: ao saldo da conta-mãe da dívida somam-se as contas de "Outras obrigações" e "Outras provisões" do mesmo prazo cujo nome é de
  empréstimo, financiamento ou título de dívida (``words``, expressões regulares) e não de outra coisa (``exclude_words``: partes relacionadas, arrendamento, derivativo, tributo).
  A linha de nome errado, que o próprio documento desmente, sai por exceção: ``denied`` traz ``{company_id, start, end, code, source}``.

Tudo sai do documento e da data que deram a célula: nada posterior entra. Medição: versionado/audits/caixa_divida_20261223.
"""
import re
import unicodedata
from decimal import Decimal
from itertools import combinations

CASH, DEBT, OTHER = "cash_from_cash_flow", "debt_from_children", "debt_in_other_obligations"
CASH_FLOW, FINAL_BALANCE, INVESTMENTS = ("DFC_MD", "DFC_MI"), "6.05.02", "1.01.02"
MAX_LINES, MAX_SUM = 24, 3
DEBT_PARTS = ("debt", "loans", "debentures", "lease_inside")
DEBT_PARENTS = ("2.01.04", "2.02.01")
OTHER_PARENTS = {"2.01": ("2.01.05.02", "2.01.06.02"), "2.02": ("2.02.02.02", "2.02.04.02")}


def enabled(dictionary, key):
    return bool((dictionary.get(key) or {}).get("enabled"))


def projection(dictionary):
    """[(statements, prefix)] of the lines the enabled readings need, for the cache of candidate accounts."""
    out = [(CASH_FLOW, FINAL_BALANCE), (("BPA",), INVESTMENTS)] if enabled(dictionary, CASH) else []
    return out + ([(("BPP",), "2.01"), (("BPP",), "2.02")] if enabled(dictionary, DEBT) or enabled(dictionary, OTHER) else [])


def document_lines(engine, cell, statements, prefix):
    """{account code: row} of the document and end date that supply ``cell``; None when they are not one, or when a code has two values."""
    history = getattr(engine, "history_by_origin", None) or {r["canonical_id"]: r for r in engine.rows}
    if not cell.origins or any(o not in history for o in cell.origins):
        return None
    source = {(history[o]["document_key"], history[o]["end_date"]) for o in cell.origins}
    if len(source) != 1:
        return None
    lines = {}
    for r in history.values():
        code = r["account_code"]
        if (r["document_key"], r["end_date"]) in source and r["statement_type"] in statements and (code == prefix or code.startswith(prefix + ".")) and r["analytic_value"] is not None:
            if code in lines and lines[code]["analytic_value"] != r["analytic_value"]:
                return None
            lines[code] = r
    return lines


def _with(cell, value, rows, formula, policy, **evidence):
    from marketdata.analytics.knowledge_quarters import Cell

    return Cell(value, set(), cell.origins | {r["canonical_id"] for r in rows}, set(cell.signatures), formula,
                {"method": formula, "version": policy["version"], "source": policy["source"], "balance_value": str(cell.value), "inputs": [cell.calculation], **evidence})


def note_read(engine, policy, end):
    """The attestation that the notes of this company call the investments cash equivalents at ``end``; None without it."""
    company = engine.observation["company_id"]
    return next((n for n in policy.get("notes") or [] if n["company_id"] == company and n["start"] <= end <= n["end"] and n.get("source")), None)


def cash_from_cash_flow(engine, cell, policy, end, restricted_words=()):
    """``cell`` (1.01.01), or the final balance of the cash-flow statement when the short-term investments of the balance sheet explain the difference and
    the notes call them cash equivalents."""
    note = note_read(engine, policy, end)
    if cell.value is None or note is None:
        return cell
    final, investments = document_lines(engine, cell, CASH_FLOW, FINAL_BALANCE), document_lines(engine, cell, ("BPA",), INVESTMENTS)
    if not final or FINAL_BALANCE not in final or not investments:
        return cell
    total, limit = final[FINAL_BALANCE], Decimal(str(policy["tolerance"]))
    difference = total["analytic_value"] - cell.value
    if difference <= limit:
        return cell
    whole = investments.get(INVESTMENTS)
    parts = [(whole,)] if whole and abs(whole["analytic_value"] - difference) <= limit else []
    lines = [r for code, r in sorted(investments.items()) if code != INVESTMENTS and r["analytic_value"] > 0]
    if not parts and len(lines) <= MAX_LINES:
        disjoint = lambda rows: not any(b["account_code"].startswith(a["account_code"] + ".") for a in rows for b in rows)
        parts = [rows for n in range(1, MAX_SUM + 1) for rows in combinations(lines, n) if abs(sum(r["analytic_value"] for r in rows) - difference) <= limit and disjoint(rows)]
    # caixa restrito numa linha da prova, abaixo dela (preenchido) ou acima: ``stocks`` só o procura abaixo de 1.01.01
    restricted = [r["account_code"] for r in investments.values() if r["analytic_value"] != 0 and any(w in (r["account_name"] or "").casefold() for w in restricted_words)]
    related = lambda a, b: a == b or a.startswith(b + ".") or b.startswith(a + ".")
    if not parts or any(related(r["account_code"], code) for rows in parts for r in rows for code in restricted):
        return cell
    return _with(cell, total["analytic_value"], [total, *parts[0]], CASH, policy, investment_lines=[r["account_code"] for r in parts[0]], note=note["source"])


def from_cash_flow(cell):
    """Whether ``cell`` is the cash that ``cash_from_cash_flow`` took from the cash-flow statement, investments included."""
    return (cell.calculation or {}).get("method") == CASH


def debt_from_children(engine, cell, code, policy):
    """``cell`` (account ``code`` of the financial debt), or the sum of the lines below it when the debt parent came zeroed and the section only closes with them."""
    if cell.value is None or cell.value != 0:
        return cell
    parent, section = ".".join(code.split(".")[:3]), code[:4]
    lines = document_lines(engine, cell, ("BPP",), section)
    if not lines or parent not in lines or section not in lines or lines[parent]["analytic_value"] != 0:
        return cell

    def filled(key):
        """(value, rows): the line itself, or the sum of its children when it is zero."""
        own = lines[key]
        if own["analytic_value"] != 0:
            return own["analytic_value"], [own]
        below = [filled(c) for c in lines if c.startswith(key + ".") and c.count(".") == key.count(".") + 1]
        return sum((v for v, _ in below), Decimal(0)), [r for _, rows in below for r in rows]

    limit, total = Decimal(str(policy["tolerance"])), lines[section]["analytic_value"]
    accounts = sum((filled(c)[0] for c in lines if c.count(".") == 2), Decimal(0))
    missing, (value, rows) = filled(parent)[0], filled(code) if code in lines else (Decimal(0), [])
    if value <= 0 or abs(accounts - total) > limit or abs(accounts - missing - total) <= limit:
        return cell
    return _with(cell, value, rows, DEBT, policy, children=[r["account_code"] for r in rows], section_total=str(total))


def _plain(name):
    return "".join(c for c in unicodedata.normalize("NFKD", name or "") if not unicodedata.combining(c)).casefold()


def named_as_debt(policy, name):
    """Whether the name of a line is of a loan or a debt security (``words``) and not of something else (``exclude_words``)."""
    plain = _plain(name)
    return any(re.search(w, plain) for w in policy["words"]) and not any(re.search(w, plain) for w in policy["exclude_words"])


def debt_in_other_obligations(engine, cell, code, policy):
    """``cell`` (account ``code``, the financial debt of one term) plus the lines of the other obligations of that term whose name is of a loan or a debt security.
    A line below another that counts is part of it; a line with the value of an account below the debt parent repeats it and stays out, and so does everything when
    the lines do not fit in the account that holds them."""
    if cell.value is None:
        return cell
    lines = document_lines(engine, cell, ("BPP",), code[:4])
    if not lines:
        return cell
    limit = Decimal(str(policy["tolerance"]))
    company, end = engine.observation["company_id"], str(next(iter(lines.values()))["end_date"])[:10]
    denied = {d["code"] for d in policy.get("denied") or [] if d["company_id"] == company and d["start"] <= end <= d["end"]}
    named = lambda r: r["account_code"] not in denied and named_as_debt(policy, r["account_name"])
    inside = {r["analytic_value"] for c, r in lines.items() if c.startswith(code + ".")}
    chosen = []
    for parent in OTHER_PARENTS[code[:4]]:
        rows = [r for c, r in sorted(lines.items()) if c.startswith(parent + ".") and r["analytic_value"] > 0 and named(r)]
        rows = [r for r in rows if not any(r["account_code"].startswith(o["account_code"] + ".") for o in rows)]
        rows = [r for r in rows if r["analytic_value"] not in inside]  # depois das filhas: a mãe repetida leva as suas
        if rows and (parent not in lines or sum(r["analytic_value"] for r in rows) - lines[parent]["analytic_value"] > limit):
            return cell
        chosen += rows
    if not chosen:
        return cell
    return _with(cell, cell.value + sum(r["analytic_value"] for r in chosen), chosen, OTHER, policy, lines=[f"{r['account_code']} {r['account_name']}" for r in chosen])


def apply(engine, dictionary, rules, cells, end):
    """The balance cells of ``AdvancedIndicators.stocks`` with the readings the dictionary turns on."""
    if enabled(dictionary, CASH):
        cells["cash"] = cash_from_cash_flow(engine, cells["cash"], dictionary[CASH], end, dictionary["restricted_cash_words"])
    if enabled(dictionary, DEBT):
        for name in [f"{part}_{term}" for part in DEBT_PARTS for term in ("short", "long")]:
            if name in cells:
                cells[name] = debt_from_children(engine, cells[name], rules[name]["code"], dictionary[DEBT])
    if enabled(dictionary, OTHER):
        for name in ("debt_short", "debt_long"):
            cells[name] = debt_in_other_obligations(engine, cells[name], rules[name]["code"], dictionary[OTHER])
    return cells
