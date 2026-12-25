"""Procura contas que os documentos desmentem na v17 e na safra nova, e propõe as regras curadas (critérios: marketdata/live/erros_de_conta.py).

As buscas de 24 e 25/12/2026 foram feitas uma vez, sobre a v17 e a safra de 07/12/2026: um documento novo ficava sem elas. Aqui a leitura é a de
marketdata/live/regras_comparativo.py (as linhas liberadas da v17 mais as de cada safra, tratadas como o preparo as trata, em lotes de companhias).

Nada aqui escreve em regras_curadas.json. A pasta de saída traz, para ler antes:
- ``regras_propostas.json``: as regras com a prova completa, no formato do catálogo, só para linhas que ainda não têm regra;
- ``a_ler.csv``: as janelas em que a conta não fecha, mas a máquina não separa o erro da coincidência ou da reapresentação, com o motivo;
- ``ja_lidas.csv``: janelas acusadas que alguém já leu e deixou como publicadas (``LIDAS``), com o motivo. Se o motivo diz que falta ler um documento, ou se um documento posterior à leitura traz a mesma janela, ela volta para ``a_ler.csv``;
- ``colunas_a_ler.csv``: colunas da DRE com os números de outro período (marketdata/live/coluna_de_outro_periodo.py, que só acusa);
- ``notas_vencidas.csv``: contas que só somam à dívida ou ao caixa com a nota lida, em balanço posterior à última leitura (marketdata/live/notas_vencidas.py);
- ``resumo.json``.

As regras saem com ``review_status`` igual a ``proposed``: a leitura do catálogo (``vintage.release_catalog``) recusa uma curada que não esteja ``approved``, e quem lê é que troca.
PR de regra: o que sai daqui entra em regras_curadas.json só depois de lido e com revisão independente (decisão de 12/12/2026).
"""
import csv
import json
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.live import coluna_de_outro_periodo, erros_de_conta, notas_vencidas, regras_comparativo, vintage
from marketdata.live.zero_comparativo import RAD, SELECTORS
from marketdata.utils.insumos import insumo

VERSION = "regras_de_conta_20261225"
COLUMNS = [*SELECTORS, "canonical_id", "filing_date", "account_name", "analytic_value", "source_sha256"]
STATEMENTS = ["DRE", "DVA", "DFC_MI", "DFC_MD", "DMPL", "BPP", "BPA"]
BUCKETS = 64
TYPES = {reason: tipo for tipo, (_, reason, *_) in erros_de_conta.TIPOS.items()}  # a regra já catalogada vale como o achado do mesmo tipo
PROPOSED = "proposed"
LIDAS = (("lucro", ("lucro", "trimestre_isolado"), "motivo", "2026-12-24"),
         ("casos_de_lucro", ("lucro", "trimestre_isolado"), "motivo_fora", "2026-12-24"),
         ("trimestre_isolado", ("trimestre_isolado",), "motivo", "2026-12-25"))  # (lista de contas_lidas_e_mantidas em config/insumos.json, tipos que ela decidiu, coluna do motivo, dia da leitura)
REPORT = ("tipo", "company_id", "document_id", "filing_version", "consolidado", "inicio", "fim", "ordem", "entregue", "contas", "leitura", "texto")


def account_rows() -> pl.Expr:
    """As linhas que os critérios leem."""
    quadro, conta = pl.col("statement_type"), pl.col("account_code")
    return ((quadro == "DRE") & ~conta.str.starts_with("3.99") | quadro.str.starts_with("DFC") & conta.str.contains(r"^6\.0[1-5]")
            | (quadro == "DVA") & conta.str.contains(r"^7\.(04|08\.04)(\.|$)") | (quadro == "DMPL") & conta.is_in(["5.01", "5.03", "5.05.01", "5.07"]) | (quadro == "BPP") & (conta == "2.03.09"))


def prepared(rows: pl.DataFrame, catalog: dict) -> list:
    """As linhas como dicts, com o valor que vale depois do catálogo ({canonical_id: regra}) e a data da prova dele."""
    day = [pl.col(c).cast(pl.String).str.slice(0, 10) for c in ("start_date", "end_date", "filing_date")]
    rows = rows.with_columns(*day, pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64), pl.col("analytic_value").cast(pl.Float64).alias("publicado"))
    out = []
    for r in rows.sort("canonical_id").iter_rows(named=True):
        rule, r["valor"], r["regra"], r["desde"] = catalog.get(r["canonical_id"]), r["publicado"], "", ""
        if rule:
            r["regra"], r["desde"] = TYPES.get(rule.get("reason"), rule["rule_id"]), rule.get("evidence_available_date") or ""
            if "corrected_value" in rule:
                r["valor"] = float(rule["corrected_value"])
            elif "factor" in rule:
                r["valor"] = None if r["publicado"] is None else r["publicado"] * float(rule["factor"])
            else:
                r["valor"] = None
        out.append(r)
    return out


def exact(value) -> str:
    """O número com as casas que ele tem, sem expoente."""
    d = Decimal(str(value)).normalize()
    return format(d.quantize(Decimal(1)) if d == d.to_integral_value() else d, "f")


def already_read(root: Path) -> dict:
    """{(documento, início, fim): (tipos, motivo, dia)} das janelas lidas e mantidas (``LIDAS``). A lista dos trimestres não traz o fim."""
    paths, out = insumo("contas_lidas_e_mantidas"), {}
    for name, types, column, day in LIDAS:
        with open(Path(root) / paths[name], encoding="utf8", newline="") as f:
            for r in csv.DictReader(f):
                if r[column] and r[column] != "em_branco":  # em branco: ficou para o critério do trimestre em branco, ninguém a manteve
                    start = date.fromisoformat(r["inicio"])
                    end = r.get("fim") or (date(start.year + (start.month + 2) // 12, (start.month + 2) % 12 + 1, 1) - timedelta(1)).isoformat()
                    out[r["documento"], r["inicio"], end] = (types, r[column], day)
    return out


def rules(found: list, review_date: str) -> list:
    """As regras dos achados com a prova completa, no formato de marketdata/services/accounting_controls.py."""
    out = []
    for a in found:
        if a.leitura or a.mantida:
            continue
        prefix, reason, category, folder = erros_de_conta.TIPOS[a.tipo]
        for r, value in a.mudancas:
            action = {"action": "mark_not_reported_window"} if a.marca else {"action": "restrict"} if value is None else {"action": "correct", "corrected_value": exact(round(value, 2))}
            why, kind = erros_de_conta.VAZIAS.get(a.tipo, (reason, category)) if value is None and not a.marca else (reason, category)
            scope = "consolidado" if r["consolidated"] else "individual"
            out.append({"rule_id": f"{prefix}{r['document_id']}_{r['canonical_id'][:18]}", "match": {k: r[k] for k in SELECTORS} | {"canonical_id": r["canonical_id"]}, **action,
                        "review_status": PROPOSED, "reason": why, "category": kind, "expected_normalized_value": exact(r["analytic_value"]), "source_url": RAD.format(r["document_id"]),
                        "source_sha256": r["source_sha256"], "source_location": f"{r['statement_type']} {scope}, {a.janela.inicio} a {a.janela.fim}: {a.texto}. Critério {folder}, busca {VERSION}",
                        "evidence_available_date": a.desde, "review_date": review_date})
    return out


def report(company: str, found: list) -> list:
    """Uma linha por janela que pede leitura, ou que já foi lida e mantida."""
    return [dict(zip(REPORT, (a.tipo, company, a.janela.documento, a.janela.versao, a.mudancas[0][0]["consolidated"], a.janela.inicio, a.janela.fim, a.janela.ordem, a.janela.entregue,
                              " ".join(f"{r['account_code']}={'vazia' if v is None else exact(round(v, 2))}" for r, v in a.mudancas), a.leitura or a.mantida, a.texto))) for a in found if a.leitura or a.mantida]


def search(rows: pl.DataFrame, catalog: dict, review_date: str, read: Optional[dict] = None) -> dict:
    """Os critérios sobre as linhas de algumas companhias. ``rows``: todas as versões de todos os documentos delas (``COLUMNS``); ``read``: ``already_read``."""
    result = {"regras": [], "a_ler": [], "ja_lidas": [], "colunas": coluna_de_outro_periodo.suspects(rows)}
    for (company,), part in rows.filter(account_rows() & pl.col("analytic_value").is_not_null()).partition_by("company_id", as_dict=True, maintain_order=True).items():
        found = erros_de_conta.procurar(erros_de_conta.Companhia(prepared(part, catalog), read))
        result["regras"] += rules(found, review_date)
        result["a_ler"] += report(company, [a for a in found if not a.mantida])
        result["ja_lidas"] += report(company, [a for a in found if a.mantida])
    return result


def _bucket(paths: list, bucket: int, buckets: int):
    parts = [f for p in paths if (f := pl.scan_parquet(p).filter(account_rows() & (pl.col("company_id").hash(7) % buckets == bucket)).select(COLUMNS)
                                  .with_columns(pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64)).collect()).height]
    return pl.concat(parts, how="vertical_relaxed").unique("canonical_id", keep="first", maintain_order=True) if parts else None


def _search_bucket(released: list, fresh: list, bucket: int, buckets: int, catalog: dict, review_date: str, read: dict):
    # a mesma linha nas duas fontes fica a da v17 (regras_comparativo.py conta as divergentes)
    rows = _bucket([*released, *fresh], bucket, buckets)
    if rows is None:
        return None
    ids = set(rows["canonical_id"].to_list())
    return search(rows, {k: v for k, v in catalog.items() if k in ids}, review_date, read) | {"lidas": rows.height}


def _write_csv(path: Path, header, rows: list):
    with open(path, "w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def generate(root: Path, released: list, fresh: list, out: Path, buckets: int = BUCKETS, separate: bool = False, review_date: str = "") -> dict:
    """Lê as linhas da v17 (``released``) e as das safras (``fresh``) e grava os arquivos de leitura em ``out``."""
    root, out = Path(root), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for path in [*released, *fresh]:
        if missing := sorted(set(COLUMNS) - set(pl.scan_parquet(path).collect_schema().names())):
            raise SystemExit(f"{path}: faltam {missing}")
    catalog = {r["match"]["canonical_id"]: r for r in vintage.release_catalog(root)["rules"] if r["match"].get("canonical_id")}
    review_date, read = review_date or date.today().isoformat(), already_read(root)
    tasks = [(released, fresh, b, buckets, catalog, review_date, read) for b in range(buckets)]
    if separate:  # troca de processo, para devolver a memória do polars
        with ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn"), max_tasks_per_child=regras_comparativo.BUCKETS_PER_PROCESS) as pool:
            parts = [p for p in pool.map(_search_bucket, *zip(*tasks)) if p]
    else:
        parts = [p for t in tasks if (p := _search_bucket(*t))]
    proposed = sorted((r for p in parts for r in p["regras"]), key=lambda r: (r["match"]["company_id"], r["match"]["document_id"], r["rule_id"]))
    to_read, kept = (sorted((r for p in parts for r in p[name]), key=lambda r: tuple(str(r[c]) for c in REPORT[:8])) for name in ("a_ler", "ja_lidas"))
    columns = pl.concat([p["colunas"] for p in parts]) if parts else pl.DataFrame(schema=coluna_de_outro_periodo.OUTPUT)
    columns = _without_rule(columns, catalog, released + fresh)
    notes = notas_vencidas.expired(fresh, notas_vencidas.load(root), notas_vencidas.readings(root))
    if len({r["match"]["canonical_id"] for r in proposed}) != len(proposed):
        raise ValueError("duas regras propostas para a mesma linha")
    (out / "regras_propostas.json").write_text(json.dumps({"version": VERSION, "rules": proposed}, ensure_ascii=False, indent=1), encoding="utf8")
    _write_csv(out / "a_ler.csv", REPORT, to_read)
    _write_csv(out / "ja_lidas.csv", REPORT, kept)
    columns.write_csv(out / "colunas_a_ler.csv")
    notes.write_csv(out / "notas_vencidas.csv")
    by_type = {}
    for tipo, (_, reason, *_) in erros_de_conta.TIPOS.items():
        reasons = {reason, erros_de_conta.VAZIAS.get(tipo, (reason,))[0]}
        mine, reading = [r for r in proposed if r["reason"] in reasons], [r for r in to_read if r["tipo"] == tipo]
        by_type[tipo] = {"regras": len(mine), "documentos": len({r["match"]["document_id"] for r in mine}), "companhias": len({r["match"]["company_id"] for r in mine}), "janelas_a_ler": len(reading)}
    summary = {"versao": VERSION, "arquivos_v17": len(released), "arquivos_safra": len(fresh), "linhas_lidas": sum(p["lidas"] for p in parts), "regras_propostas": len(proposed),
               "janelas_a_ler": len(to_read), "janelas_ja_lidas": len(kept), "colunas_a_ler": columns.height, "notas_vencidas": notes.height, "tipos": by_type}
    (out / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf8")
    return summary


def _without_rule(columns: pl.DataFrame, catalog: dict, paths: list) -> pl.DataFrame:
    """As colunas suspeitas sem regra curada em nenhuma linha da DRE delas."""
    keys = ["document_id", "consolidated", "start_date", "end_date"]
    done = {tuple(r["match"].get(k) for k in keys) for r in catalog.values() if r["match"].get("statement_type") == "DRE"}
    return columns.filter(pl.Series([k not in done for k in columns.select(keys).iter_rows()], dtype=pl.Boolean)) if columns.height else columns


def run(root: Path, vintages: list, out: Path, buckets: int = BUCKETS) -> dict:
    from marketdata.live.update import RELEASED_FILES, released_paths

    root, out = Path(root), Path(out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} já tem arquivos: use uma pasta nova")
    released = released_paths(root)
    if len(released) != RELEASED_FILES:
        raise SystemExit(f"accounting_released: {len(released)} arquivos, esperados {RELEASED_FILES}")
    fresh = regras_comparativo.fresh_rows(root, vintages, out, STATEMENTS, COLUMNS, account_rows() | notas_vencidas.balance_rows())
    summary = generate(root, released, fresh, out, buckets, separate=True)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary
