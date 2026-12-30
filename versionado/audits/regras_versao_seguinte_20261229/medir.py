"""Mede, no painel publicado (release rodada6), o que mudam as regras de 29/12/2026: as parcelas da dívida pelo nome, o roic_proxy da linha, as bases misturadas e o total da dívida sem parcelas.

    python versionado/audits/regras_versao_seguinte_20261229/medir.py <painel_fundamentos.parquet> <painel_reapresentado.parquet> <pasta com os zips da CVM> [--gravar]

Os zips são os de dados abertos (itr_cia_aberta_AAAA.zip e dfp_cia_aberta_AAAA.zip), que trazem a última versão de cada documento. Sem ``--gravar``, só mostra.
Os trimestres que o motor releu na versão em vigor (documento substituído) são achados por conta: a soma dos quatro trimestres publicados não dá os doze meses.
"""
import csv
import itertools
import json
import sys
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import polars as pl

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from marketdata.analytics import balance_evidence as be  # noqa: E402
from marketdata.analytics.knowledge_quarters import Cell  # noqa: E402

FLOWS = ("revenue", "ebit", "net_income_total", "cfo")


def read(job):
    """As linhas próprias de um zip: do passivo (2.0) e as janelas da DFC e da DRE que acabam na data do documento."""
    path, kind, year = job
    out = []
    archive = zipfile.ZipFile(path)
    for statement, prefix in (("BPP", "2.0"), ("DFC_MD", "6.01"), ("DFC_MI", "6.01"), ("DRE", "3.01")):
        for scope in ("con", "ind"):
            name = f"{kind}_cia_aberta_{statement}_{scope}_{year}.csv"
            if name not in archive.namelist():
                continue
            d = pl.read_csv(archive.read(name), separator=";", encoding="latin1", infer_schema=False, quote_char=None)
            d = d.filter((pl.col("ORDEM_EXERC") == "ÚLTIMO") & (pl.col("DT_FIM_EXERC") == pl.col("DT_REFER")) & pl.col("CD_CONTA").str.starts_with(prefix))
            if "DT_INI_EXERC" not in d.columns:
                d = d.with_columns(DT_INI_EXERC=pl.lit(None, dtype=pl.String))
            factor = pl.when(pl.col("ESCALA_MOEDA") == "MIL").then(1000.0).otherwise(1.0)
            out.append(d.select(company_id="BR_CVM_" + pl.col("CD_CVM").str.zfill(6), consolidado=pl.lit(scope == "con"), data="DT_REFER", inicio="DT_INI_EXERC",
                                conta="CD_CONTA", nome="DS_CONTA", valor=pl.col("VL_CONTA").cast(pl.Float64) * factor))
    return pl.concat(out)


def parts(panel, lines, dictionary):
    """As linhas do painel em que a dívida leva conta de "Outras obrigações", com as parcelas antes e depois da regra do nome."""
    names = ["debt_short", "debt_long", "loans_short", "loans_long", "debentures_short", "debentures_long"]
    balance = defaultdict(dict)
    wanted = {r[:2]: r[2] for r in panel.select("company_id", "reference_date", "source_consolidated").iter_rows()}
    for r in lines.filter(pl.col("conta").str.starts_with("2.0")).iter_rows(named=True):
        if wanted.get((r["company_id"], r["data"])) == r["consolidado"]:
            balance[(r["company_id"], r["data"])].setdefault(r["conta"], (r["nome"], r["valor"]))
    out, only_total, leases = [], [], []
    for r in panel.select("company_id", "reference_date", "lease_inside", "lease_outside", *names).iter_rows(named=True):
        own = balance.get((r["company_id"], r["reference_date"]))
        if not own:
            continue
        rows = [dict(canonical_id=c, document_key="d", end_date=r["reference_date"], statement_type="BPP", account_code=c, account_name=n, analytic_value=Decimal(str(v)))
                for c, (n, v) in own.items() if v is not None]
        engine, by_code = SimpleNamespace(rows=rows, observation={"company_id": r["company_id"]}), {x["account_code"]: x for x in rows}
        cells, codes = {}, {"debt_short": {"code": "2.01.04"}, "debt_long": {"code": "2.02.01"}}
        for term, code in (("short", "2.01.04"), ("long", "2.02.01")):
            def cell(c):
                found = Cell(by_code[c]["analytic_value"], set(), {c}) if c in by_code else Cell(None, {"ausente"})
                return be.debt_from_children(engine, found, c, dictionary[be.DEBT])
            debt = cell(code)
            whole = be.debt_parts_not_reported(engine, debt, {"loans": cell(code + ".01"), "debentures": cell(code + ".02")}, code)
            cells.update({f"debt_{term}": debt, f"loans_{term}": whole["loans"], f"debentures_{term}": whole["debentures"], f"lease_inside_{term}": cell(code + ".03")})
            if be.TOTAL_WITHOUT_PARTS in whole["loans"].reasons:
                only_total.append({"company_id": r["company_id"], "reference_date": r["reference_date"], "prazo": {"short": "curto", "long": "longo"}[term],
                                   "divida_mil": round(float(debt.value) / 1000), "divida_painel_mil": None if r["debt_" + term] is None else round(r["debt_" + term] / 1000),
                                   "emprestimos_painel_mil": None if r["loans_" + term] is None else round(r["loans_" + term] / 1000)})
            after = be.debt_in_other_obligations(engine, debt, code, dictionary[be.OTHER])
            if after is debt:
                continue
            new = be.debt_parts_by_name(engine, debt, after, whole, code, dictionary[be.PARTS])
            thousand = lambda v: "" if v is None else round(float(v) / 1000)
            out.append({"company_id": r["company_id"], "reference_date": r["reference_date"], "prazo": {"short": "curto", "long": "longo"}[term],
                        "divida_painel_mil": thousand(r["debt_" + term]), "divida_medida_mil": thousand(after.value),
                        "emprestimos_painel_mil": thousand(r["loans_" + term]), "emprestimos_novo_mil": thousand(new["loans"].value),
                        "debentures_painel_mil": thousand(r["debentures_" + term]), "debentures_novo_mil": thousand(new["debentures"].value),
                        "vazio_por_citar_os_dois": int(be.MIXED_NAME in new["loans"].reasons | new["debentures"].reasons), "vazio_por_nome_sem_tipo": int(be.UNNAMED in new["loans"].reasons | new["debentures"].reasons), "contas": " | ".join(after.calculation["lines"])})
        acted = [t for t in ("short", "long") if be.TOTAL_WITHOUT_PARTS in cells[f"loans_{t}"].reasons]
        if acted:
            outside = Cell(None if r["lease_outside"] is None else Decimal(str(r["lease_outside"])), set())
            new = be.lease_not_reported(engine, dictionary, codes, cells, outside)
            blank = [t for t in acted if be.TOTAL_WITHOUT_PARTS in new[f"lease_inside_{t}"].reasons]
            leases.append({"company_id": r["company_id"], "reference_date": r["reference_date"], "prazo": "+".join({"short": "curto", "long": "longo"}[t] for t in acted),
                           "arrendamento_dentro_painel_mil": None if r["lease_inside"] is None else round(r["lease_inside"] / 1000),
                           "arrendamento_fora_painel_mil": None if r["lease_outside"] is None else round(r["lease_outside"] / 1000), "resultado": "vazio" if blank else "zero"})
    return out, only_total, leases


def ratio(frame, label):
    x = frame.filter(pl.col("nopat_proxy").is_not_null() & pl.col("invested_capital_average").is_not_null() & (pl.col("invested_capital_average") != 0))
    x = x.with_columns(conta=pl.col("nopat_proxy") / pl.col("invested_capital_average"))
    full = x.filter(pl.col("roic_proxy").is_not_null())
    gap = (full["conta"] - full["roic_proxy"]).abs()
    return {"visao": label, "vazias_com_os_dois_numeros": x.height - full.height, "companhias": x.filter(pl.col("roic_proxy").is_null())["company_id"].n_unique(),
            "preenchidas": full.height, "preenchidas_que_mudam": int((gap > 1e-6).sum()), "mais_de_1_ponto": int((gap > 0.01).sum())}


def back(day, n):
    """O fim de trimestre ``n`` trimestres antes de ``day``."""
    year, month = divmod(int(day[:4]) * 12 + int(day[5:7]) - 1 - 3 * n, 12)
    return f"{year}-{month + 1:02d}-" + {3: "31", 6: "30", 9: "30", 12: "31"}[month + 1]


def mixed(panel, restated, lines, rule):
    """As células de doze meses que somam trimestres aceitos cujo exercício não fecha com o acumulado do próprio documento."""
    start = {}
    for r in lines.filter(pl.col("inicio").is_not_null()).group_by("company_id", "data").agg(pl.col("inicio").min()).iter_rows():
        start[r[:2]] = r[2]
    out = []
    for name in FLOWS:
        quarter = {r[:2]: r[2] for r in panel.select("company_id", "reference_date", name + "_quarter").iter_rows()}
        later = {r[:2]: r[2] for r in restated.select("company_id", "reference_date", name + "_quarter").iter_rows()}
        final = {r[:2]: r[2] for r in restated.select("company_id", "reference_date", name + "_ttm").iter_rows()}
        columns = ["company_id", "reference_date", name + "_ttm", name + "_ytd_same_doc", name + "_ttm__route_class"]
        for company, day, twelve, published, route in panel.select(columns).iter_rows():
            first = start.get((company, day))
            if twelve is None or published is None or route != "accepted_vintages" or first is None or day[5:7] not in ("03", "06", "09", "12"):
                continue
            days = [back(day, i) for i in (3, 2, 1, 0)]
            values, others = [quarter.get((company, d)) for d in days], [later.get((company, d)) for d in days]
            n = sum(d > first for d in days)
            if n < 2 or None in values:
                continue
            total, reread, unknown = sum(values[-n:]), False, False
            if abs(sum(values) - twelve) > 1e4:  # um trimestre foi relido na versão em vigor
                reread = unknown = True
                for pick in itertools.product((0, 1), repeat=4):
                    used = [o if p else v for p, v, o in zip(pick, values, others)]
                    if None not in used and abs(sum(used) - twelve) <= 1e4:
                        total, unknown = sum(used[-n:]), False
                        break
                if unknown:  # a releitura do exercício explica a diferença inteira, sozinha ou com a do quarto trimestre anterior
                    gap = published - total
                    old = [0.0] + [o - v for v, o in zip(values[:-n], others[:-n]) if o is not None]
                    if any(abs(twelve - sum(values) - gap - x) <= 1e4 for x in old):
                        total, unknown = published, False
            size = abs(published - total)
            if size <= rule["tolerance_units"] or size <= rule["mark_from"] * abs(twelve):
                continue
            above = size > rule["limit"] * abs(twelve)
            restated_twelve = final.get((company, day))
            near = lambda v: restated_twelve is not None and abs(v - restated_twelve) <= 0.001 * abs(restated_twelve)
            out.append({"company_id": company, "reference_date": day, "variavel": name + "_ttm", "doze_meses_mil": round(twelve / 1000), "acumulado_do_documento_mil": round(published / 1000),
                        "soma_dos_trimestres_mil": round(total / 1000), "diferenca_mil": round((published - total) / 1000), "diferenca_pct": round(100 * size / max(abs(twelve), 1), 2),
                        "doze_meses_reapresentado_mil": "" if restated_twelve is None else round(restated_twelve / 1000),
                        "reapresentado_confirma": "soma" if near(twelve) else "acumulado" if near(twelve + published - total) else "",
                        "trimestre_relido": "indefinido" if unknown else "sim" if reread else "",
                        "resultado": "vazio" if above and name + "_ttm" in rule["empty"] else "aviso"})
    return sorted(out, key=lambda r: (r["variavel"], r["company_id"], r["reference_date"]))


def save(name, rows):
    with open(HERE / name, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(pit, restated, folder, write):
    jobs = [(p, p.name[:3], p.name[-8:-4]) for p in sorted(Path(folder).glob("*_cia_aberta_*.zip"))]
    with ProcessPoolExecutor(3) as pool:
        lines = pl.concat(list(pool.map(read, jobs)))
    day = pl.col("reference_date").cast(pl.String)
    panel, latest = (pl.read_parquet(p).with_columns(day) for p in (pit, restated))
    dictionary = json.loads((ROOT / "versionado/live/dicionario_rodada6.json").read_text("utf8"))
    rule = json.loads((ROOT / "versionado/live/bases_misturadas.json").read_text("utf8"))
    (split, only_total, leases), cells, ratios = parts(panel, lines, dictionary), mixed(panel, latest, lines, rule), [ratio(panel, "epoca"), ratio(latest, "reapresentada")]
    count = lambda rows: (len(rows), len({r["company_id"] for r in rows}))
    unnamed, both = ([r for r in split if r[k]] for k in ("vazio_por_nome_sem_tipo", "vazio_por_citar_os_dois"))
    blank = [r for r in split if r["emprestimos_novo_mil"] == "" and r not in unnamed and r not in both]
    named = [r for r in split if r not in unnamed and r not in both and r not in blank]
    print("parcelas (linhas, companhias):", count(split), "| com o nome claro", count(named), "| cita os dois", count(both), "| o nome não diz de qual dívida é", count(unnamed), sorted({r["company_id"][-6:] for r in unnamed}))
    print("  com parcela vazia porque o balanço só traz o total:", count(blank))
    print("só o total da dívida:", count(only_total), {t: count([r for r in only_total if r["prazo"] == t]) for t in ("curto", "longo")},
          "| as duas parcelas em zero no painel:", count([r for r in only_total if r["emprestimos_painel_mil"] == 0]))
    gone = [r for r in leases if r["resultado"] == "vazio"]
    print("arrendamento em zero onde só há o total (datas, companhias): vazio", count(gone), "| desde 2019", count([r for r in gone if r["reference_date"] >= "2019"]), "| o zero fica", count([r for r in leases if r["resultado"] == "zero"]))
    base = pl.read_parquet(ROOT / "versionado/exports/mestrado_didatico_v17_20261030/base_principal.parquet").with_columns(day)
    lost = base.join(pl.DataFrame(gone).select("company_id", "reference_date"), on=["company_id", "reference_date"])
    print("  linhas da base principal da v17 nessas datas:", lost.height, "de", base.height, "| companhias", lost["company_id"].n_unique())
    closes = lambda r, v: abs(r["divida_painel_mil"] - r["emprestimos_" + v] - r["debentures_" + v]) <= 2
    print("  com o nome claro, a soma das duas parcelas fecha com a dívida do painel: antes", sum(closes(r, "painel_mil") for r in named), "depois", sum(closes(r, "novo_mil") for r in named))
    print("roic_proxy:", ratios)
    print("bases misturadas:", count(cells), dict(sorted(Counter((r["variavel"], r["resultado"]) for r in cells).items())))
    print("  por mês:", dict(sorted(Counter(r["reference_date"][5:7] for r in cells).items())), "| relido sem definição:", sum(r["trimestre_relido"] == "indefinido" for r in cells))
    print("  vazias, o que a visão reapresentada confirma:", dict(Counter(r["reapresentado_confirma"] or "nenhum" for r in cells if r["resultado"] == "vazio")))
    if write:
        save("parcelas.csv", split)
        save("so_o_total.csv", only_total)
        save("arrendamento_em_zero.csv", leases)
        save("bases_misturadas.csv", cells)


if __name__ == "__main__":
    main(*sys.argv[1:4], "--gravar" in sys.argv)
