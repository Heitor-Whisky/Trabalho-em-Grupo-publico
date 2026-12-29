"""Sete leituras do balanço por prova do próprio documento, cada uma por uma chave do dicionário e desligada sem ela.

- ``cash_from_cash_flow``: o caixa 1.01.01 passa ao saldo final da DFC (6.05.02) quando este é maior e a diferença é a linha de aplicações 1.01.02 inteira ou
  até três subcontas dela: aplicações que a companhia somou ao caixa na DFC. A troca exige ainda a nota explicativa lida, que as chama de equivalentes de caixa
  (decisão do pesquisador, 23/12/2026: Marfrig e YDUQS de 12/2019 não chamam): ``notes`` da chave traz, por companhia, ``{company_id, start, end, source}``, o
  período que a leitura cobre. Fora disso (operação à venda, conta garantida), ou com caixa restrito entre as linhas da prova, fica o do balanço.
- ``debt_from_children``: a conta-mãe da dívida (2.01.04 ou 2.02.01) que vem zerada passa à soma das contas abaixo dela, descendo até a primeira preenchida,
  quando o total do passivo do prazo (2.01 ou 2.02) só fecha com ela. As parcelas da dívida (empréstimos, debêntures, arrendamento) seguem a mesma leitura.
- ``debt_parts_not_reported``: o balanço que traz só a conta-mãe da dívida, com empréstimos, debêntures e arrendamento em zero abaixo dela, não diz de que tipo
  é a dívida: ``loans`` e ``debentures`` do prazo ficam vazias, com causa (decisão do pesquisador, 29/12/2026). ``lease_inside`` do prazo também, e com ela a
  dívida sem arrendamento, se nenhuma conta do passivo fora da dívida mostra arrendamento com valor. A dívida total não muda.
- ``debt_in_other_obligations``: ao saldo da conta-mãe da dívida somam-se as contas de "Outras obrigações" e "Outras provisões" do mesmo prazo cujo nome é de
  empréstimo, financiamento ou título de dívida (``words``, expressões regulares) e não de outra coisa (``exclude_words``: partes relacionadas, arrendamento, derivativo, tributo).
  A linha de nome errado, que o próprio documento desmente, sai por exceção: ``denied`` traz ``{company_id, start, end, code, source}``.
- ``debt_parts_by_name``: a linha que ``debt_in_other_obligations`` somou à dívida entra também na parcela que o nome dela diz: ``debentures`` (expressões
  regulares) nas debêntures, ``loans`` nos empréstimos e financiamentos. A linha que cita os dois não diz quanto é de cada um: as duas parcelas do prazo ficam vazias,
  com causa (decisão do pesquisador, 29/12/2026). O que entra pela nota (``debt_by_note``) não vai para parcela nenhuma.
- ``debt_by_note``: soma também a conta de "Outras obrigações" cujo nome não diz que é dívida, mas a nota explicativa lida diz: recebível vendido com o risco
  retido, cota de fundo que a companhia consolida, captação a juros do banco do grupo (decisões do pesquisador, 23/12/2026). Procura também nas provisões e no
  passivo ligado a ativo à venda, onde fica parte da carteira cedida. ``notes`` traz
  ``{company_id, start, end, name, source}``, com o nome da conta (expressão regular) e o período que a leitura cobre. ``amounts`` ({prazo: valor}) é para a
  conta que mistura naturezas: entra só o valor que a nota separa naquela data, e só quando uma única conta do prazo tem aquele nome.
- ``supplier_finance``: o risco sacado (o banco paga o fornecedor e a companhia paga o banco) fica fora da dívida, em ``supplier_finance_short`` e ``_long``: a
  soma das contas do passivo com esse nome, em fornecedores ou em outras obrigações (``supplier_words``: nomes comuns demais, que só valem em fornecedores). Sem conta com esse nome o valor é ausente, e não zero; a conta
  que só aparece zerada também fica ausente, com causa própria, porque o zero às vezes convive com outra conta que mistura fornecedores e risco sacado.

Tudo sai do documento e da data que deram a célula: nada posterior entra. Medição: versionado/audits/caixa_divida_20261223.
"""
import re
import unicodedata
from decimal import Decimal
from itertools import combinations

CASH, DEBT, OTHER = "cash_from_cash_flow", "debt_from_children", "debt_in_other_obligations"
NOTE, SUPPLIER = "debt_by_note", "supplier_finance"
PARTS, ONLY_TOTAL = "debt_parts_by_name", "debt_parts_not_reported"
MIXED_NAME, OTHER_DOCUMENT = "debt_line_names_loans_and_debentures", "debt_part_from_another_document"
TOTAL_WITHOUT_PARTS, UNNAMED = "debt_total_reported_without_parts", "debt_line_does_not_say_which_debt"
TERMS = {"2.01": "short", "2.02": "long"}
CASH_FLOW, FINAL_BALANCE, INVESTMENTS = ("DFC_MD", "DFC_MI"), "6.05.02", "1.01.02"
MAX_LINES, MAX_SUM = 24, 3
DEBT_PARTS = ("debt", "loans", "debentures", "lease_inside")
DEBT_PARENTS = ("2.01.04", "2.02.01")
OTHER_PARENTS = {"2.01": ("2.01.05.02", "2.01.06.02"), "2.02": ("2.02.02.02", "2.02.04.02")}
# a leitura pela nota procura também nas provisões e no passivo ligado a ativo à venda, onde a Tenda lança a carteira cedida
NOTE_PARENTS = {"2.01": (*OTHER_PARENTS["2.01"], "2.01.06.01", "2.01.07.01"), "2.02": (*OTHER_PARENTS["2.02"], "2.02.04.01", "2.02.05.01")}


def enabled(dictionary, key):
    return bool((dictionary.get(key) or {}).get("enabled"))


def projection(dictionary):
    """[(statements, prefix)] of the lines the enabled readings need, for the cache of candidate accounts."""
    out = [(CASH_FLOW, FINAL_BALANCE), (("BPA",), INVESTMENTS)] if enabled(dictionary, CASH) else []
    return out + ([(("BPP",), "2.01"), (("BPP",), "2.02")] if any(enabled(dictionary, k) for k in (DEBT, ONLY_TOTAL, OTHER, NOTE, SUPPLIER)) else [])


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


def debt_parts_not_reported(engine, debt, parts, code):
    """``parts`` ({"loans": cell, "debentures": cell} of one term), unavailable where the document of ``debt`` (account ``code``) fills the parent and leaves every line
    below it at zero: the zero is not the balance of a part, only a line left blank."""
    if debt.value is None or debt.value <= 0 or any(cell.value for cell in parts.values()):
        return parts
    lines = document_lines(engine, debt, ("BPP",), code) or {}
    if code not in lines or lines[code]["analytic_value"] <= 0 or any(r["analytic_value"] != 0 for c, r in lines.items() if c != code):
        return parts
    from marketdata.analytics.advanced_indicators import unavailable

    return {part: cell if cell.value is None else unavailable(TOTAL_WITHOUT_PARTS, [cell, debt]) for part, cell in parts.items()}


def lease_not_reported(engine, dictionary, rules, cells, outside):
    """``lease_inside_short`` and ``lease_inside_long`` of ``cells``: the zero of a term that ``debt_parts_not_reported`` acted on is as blank as its parts, unless another
    account of the liabilities shows a lease with a value: ``outside``, or a line that ``lease_pattern`` names outside the debt. A lease in the debt of
    the other term proves the opposite: the company keeps its leases inside the debt, so the blank term may hold one."""
    from marketdata.analytics.advanced_indicators import unavailable

    out = {f"lease_inside_{term}": cells[f"lease_inside_{term}"] for term in ("short", "long")}
    pattern = dictionary.get(ONLY_TOTAL, {}).get("lease_pattern")
    if not enabled(dictionary, ONLY_TOTAL) or not pattern or (outside.value is not None and outside.value > 0):
        return out
    debts = tuple(rules[f"debt_{term}"]["code"] for term in ("short", "long"))
    for term in ("short", "long"):
        name, debt = f"lease_inside_{term}", cells[f"debt_{term}"]
        if out[name].value != 0 or not any(TOTAL_WITHOUT_PARTS in cells[f"{part}_{term}"].reasons for part in ("loans", "debentures")):
            continue
        lines = document_lines(engine, debt, ("BPP",), "2") or {}
        if not any(r["analytic_value"] > 0 and not c.startswith(debts) and re.search(pattern, _plain(r["account_name"])) for c, r in lines.items()):
            out[name] = unavailable(TOTAL_WITHOUT_PARTS, [out[name], debt])
    return out


def _plain(name):
    return "".join(c for c in unicodedata.normalize("NFKD", name or "") if not unicodedata.combining(c)).casefold()


def name_matches(name, policy):
    """Whether the name of a line has one of ``words`` and none of ``exclude_words`` of ``policy``."""
    name = _plain(name)
    return any(re.search(w, name) for w in policy["words"]) and not any(re.search(w, name) for w in policy.get("exclude_words") or [])


def is_supplier_finance(code, name, policy):
    """Whether the line is supplier finance: by ``words`` in any account, or by ``supplier_words``, names too common elsewhere, only among the suppliers (2.01.02)."""
    return name_matches(name, policy) or (code.startswith("2.01.02.") and name_matches(name, {**policy, "words": policy.get("supplier_words") or []}))


def _outermost(rows):
    """The rows without those below another of them: the detail is part of the line above."""
    return [r for r in rows if not any(r["account_code"].startswith(o["account_code"] + ".") for o in rows)]


def _add_other_obligations(engine, cell, code, policy, method, counts, parents=OTHER_PARENTS):
    """``cell`` (account ``code``, the financial debt of one term) plus the lines of the other obligations of that term that ``counts(row, end)`` accepts, by the amount
    it gives. A line below another that counts is part of it; a line with the value of an account below the debt parent repeats it and stays out, and so does
    everything when the lines do not fit in the account that holds them. A line that already is in ``cell`` does not count twice."""
    if cell.value is None:
        return cell
    lines = document_lines(engine, cell, ("BPP",), code[:4])
    if not lines:
        return cell
    limit, end = Decimal(str(policy["tolerance"])), str(next(iter(lines.values()))["end_date"])[:10]
    inside = {r["analytic_value"] for c, r in lines.items() if c.startswith(code + ".")}
    parents = parents[code[:4]]
    added = [c for c, r in lines.items() if c.startswith(parents) and r["canonical_id"] in cell.origins]
    nested = lambda a, b: a == b or a.startswith(b + ".") or b.startswith(a + ".")
    chosen = []
    for parent in parents:
        rows = _outermost([r for c, r in sorted(lines.items()) if c.startswith(parent + ".") and r["analytic_value"] > 0 and counts(r, end) is not None])
        rows = [r for r in rows if r["analytic_value"] not in inside and not any(nested(r["account_code"], c) for c in added)]  # depois das filhas: a mãe repetida leva as suas
        if rows and (parent not in lines or sum(r["analytic_value"] for r in rows) - lines[parent]["analytic_value"] > limit):
            return cell
        chosen += [(r, counts(r, end)) for r in rows]
    if not chosen:
        return cell
    return _with(cell, cell.value + sum(v for _, v in chosen), [r for r, _ in chosen], method, policy, lines=[f"{r['account_code']} {r['account_name']}" for r, _ in chosen])


def debt_in_other_obligations(engine, cell, code, policy):
    """The debt of one term plus the other obligations whose name is of a loan or a debt security, except the lines that ``denied`` lists."""
    company = engine.observation["company_id"]

    def counts(row, end):
        denied = any(d["company_id"] == company and d["code"] == row["account_code"] and d["start"] <= end <= d["end"] for d in policy.get("denied") or [])
        return row["analytic_value"] if not denied and name_matches(row["account_name"], policy) else None

    return _add_other_obligations(engine, cell, code, policy, OTHER, counts)


def debt_parts_by_name(engine, before, after, parts, code, policy):
    """``parts`` ({"loans": cell, "debentures": cell} of one term) with the lines that ``debt_in_other_obligations`` added to the debt (``before`` to ``after``), each in
    the part its name says. A line that names both, or none (``unnamed``: "encargos de dívidas"), leaves both parts unavailable: the document does not say how much is of each."""
    from marketdata.analytics.advanced_indicators import unavailable

    added = after.origins - before.origins
    if not added:
        return parts
    rows = [r for r in document_lines(engine, after, ("BPP",), code[:4]).values() if r["canonical_id"] in added]
    says = lambda r, part: any(re.search(w, _plain(r["account_name"])) for w in policy.get(part) or [])
    named = {part: [r for r in rows if says(r, part)] for part in parts}
    unnamed = any(says(r, "unnamed") or not any(r in lines for lines in named.values()) for r in rows)
    if unnamed or any(all(r in lines for lines in named.values()) for r in rows):
        return {part: unavailable(UNNAMED if unnamed else MIXED_NAME, [cell]) if cell.value is not None else cell for part, cell in parts.items()}
    out = {}
    for part, cell in parts.items():
        lines = named[part]
        if cell.value is None or not lines:
            out[part] = cell
        elif document_lines(engine, _joined(cell, lines), ("BPP",), code[:4]) is None:
            out[part] = unavailable(OTHER_DOCUMENT, [cell])
        else:
            out[part] = _with(cell, cell.value + sum(r["analytic_value"] for r in lines), lines, PARTS, policy, lines=[f"{r['account_code']} {r['account_name']}" for r in lines])
    return out


def _joined(cell, rows):
    from marketdata.analytics.knowledge_quarters import Cell

    return Cell(cell.value, set(), cell.origins | {r["canonical_id"] for r in rows})


def debt_by_note(engine, cell, code, policy):
    """The debt of one term plus the other obligations that a note read says are debt: the whole line, or the amount that the note separates in it."""
    company, term = engine.observation["company_id"], TERMS[code[:4]]
    lines = (document_lines(engine, cell, ("BPP",), code[:4]) if cell.value is not None else None) or {}  # sem um documento só, não há o que ler
    others = [r for c, r in sorted(lines.items()) if c.startswith(NOTE_PARENTS[code[:4]]) and r["analytic_value"] > 0]
    named = lambda note: _outermost([r for r in others if re.search(note["name"], _plain(r["account_name"]))])

    def counts(row, end):
        for note in policy.get("notes") or []:
            if note["company_id"] == company and note["start"] <= end <= note["end"] and note.get("source") and re.search(note["name"], _plain(row["account_name"])):
                if "amounts" not in note:
                    return row["analytic_value"]
                amount = Decimal(str(note["amounts"].get(term, 0)))
                if len(named(note)) != 1:  # o valor da nota é um só: em duas contas, somaria duas vezes
                    return None
                return amount if 0 < amount <= row["analytic_value"] else None
        return None

    return _add_other_obligations(engine, cell, code, policy, NOTE, counts, NOTE_PARENTS)


def supplier_finance(engine, cell, code, policy):
    """The lines of supplier finance in the liabilities of the term of ``cell`` (account ``code``, the financial debt), outside the debt; unavailable without them."""
    from marketdata.analytics.advanced_indicators import unavailable

    lines = document_lines(engine, cell, ("BPP",), code[:4])
    if not lines:
        return unavailable("supplier_finance_document_unresolved", [cell])
    named = [r for c, r in sorted(lines.items()) if not c.startswith(code) and is_supplier_finance(c, r["account_name"], policy)]
    rows = _outermost([r for r in named if r["analytic_value"] > 0])
    if not rows:
        return unavailable("supplier_finance_shown_as_zero" if named else "supplier_finance_not_shown_in_balance", [cell])
    return _with(cell, sum(r["analytic_value"] for r in rows), rows, SUPPLIER, policy, lines=[f"{r['account_code']} {r['account_name']}" for r in rows])


def apply(engine, dictionary, rules, cells, end):
    """The balance cells of ``AdvancedIndicators.stocks`` with the readings the dictionary turns on."""
    base = {term: cells[f"debt_{term}"] for term in ("short", "long") if f"debt_{term}" in cells}
    if enabled(dictionary, CASH):
        cells["cash"] = cash_from_cash_flow(engine, cells["cash"], dictionary[CASH], end, dictionary["restricted_cash_words"])
    if enabled(dictionary, DEBT):
        for name in [f"{part}_{term}" for part in DEBT_PARTS for term in ("short", "long")]:
            if name in cells:
                cells[name] = debt_from_children(engine, cells[name], rules[name]["code"], dictionary[DEBT])
    if enabled(dictionary, ONLY_TOTAL):
        for term in ("short", "long"):
            parts = {part: cells[f"{part}_{term}"] for part in ("loans", "debentures")}
            cells.update({f"{part}_{term}": cell for part, cell in debt_parts_not_reported(engine, cells[f"debt_{term}"], parts, rules[f"debt_{term}"]["code"]).items()})
    if enabled(dictionary, OTHER):
        for term in ("short", "long"):
            name = f"debt_{term}"
            before, code = cells[name], rules[name]["code"]
            cells[name] = debt_in_other_obligations(engine, before, code, dictionary[OTHER])
            if enabled(dictionary, PARTS):
                parts = {part: cells[f"{part}_{term}"] for part in ("loans", "debentures")}
                cells.update({f"{part}_{term}": cell for part, cell in debt_parts_by_name(engine, before, cells[name], parts, code, dictionary[PARTS]).items()})
    if enabled(dictionary, NOTE):
        for name in ("debt_short", "debt_long"):
            cells[name] = debt_by_note(engine, cells[name], rules[name]["code"], dictionary[NOTE])
    if enabled(dictionary, SUPPLIER):
        for term in ("short", "long"):
            cells[f"supplier_finance_{term}"] = supplier_finance(engine, base[term], rules[f"debt_{term}"]["code"], dictionary[SUPPLIER])
    return cells
