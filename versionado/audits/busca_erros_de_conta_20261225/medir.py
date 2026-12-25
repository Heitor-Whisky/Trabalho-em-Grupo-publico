"""A busca de erros de conta (marketdata/live/regras_de_conta.py) medida contra o catálogo, com os dados abertos da CVM. Só leitura; roda fora do PC.

    python medir.py converter <pasta com os zips dfp_cia_aberta_AAAA e itr_cia_aberta_AAAA> <pasta das linhas>
    python medir.py catalogo <pasta das linhas> <pasta de saída>      # o que a busca ainda propõe com o catálogo inteiro que o repositório tem
    python medir.py reproduzir <pasta das linhas> <pasta de saída>    # tira do catálogo as famílias da busca e confere se elas saem de novo

``converter`` trata as linhas como o preparo as trata, mas sem a identidade histórica das companhias, que só existe no PC. Por isso o catálogo é ligado às linhas pelos
seletores, e não pelo canonical_id. As regras da v17 vêm de duas listas parciais: ``pr_contra_controles.csv`` (conferência de 09/12/2026), que tem o canonical_id, e, se dada em
``REGRAS_V17``, uma lista de regras no formato do catálogo.

``reproduzir`` faz duas passadas. Na primeira, tudo é procurado do zero. Na segunda, o que só a leitura decide, e o que está em versão que os dados abertos já não têm, entra como já
corrigido, porque a correção de um acumulado muda o que se prova no trimestre. A lista das janelas lidas e mantidas vale nos dois comandos.
"""
import csv
import json
import os
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import polars as pl

from marketdata.live import erros_de_conta as ec, ingest, notas_vencidas, regras_de_conta as rc

ROOT = Path(__file__).resolve().parents[3]
CURADAS = ROOT / "versionado/live/regras_curadas.json"
DA_V17 = ROOT / "versionado/audits/conferencia_20261209/pc/parte_p6/pr_contra_controles.csv"
SELETORES = ("document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "equity_column", "exercise_order")
SO_LEITURA = ("DFC_CONTRADICTS_", "DVA_CONTRADICTS_", "WRONG_PERIOD_")
FAMILIAS = tuple(sorted({p for p, *_ in ec.TIPOS.values()} | set(SO_LEITURA)))
FORA = "162721"  # as 16 regras DVA_CONTRADICTS_ deste documento são de outra busca
LOTES, PROCESSOS, FOLGA = 16, 4, 2500
SITUACOES = ("igual", "acusada_para_ler", "corrige_onde_o_catalogo_esvazia", "esvazia_onde_o_catalogo_corrige", "outro_valor", "nao_achada", "versao_fora_dos_dados_abertos")


def chave(m) -> tuple:
    return tuple(str(m[k]) if k != "equity_column" else (m[k] or "") for k in SELETORES)


def familia(regra) -> str:
    return max((p for p in FAMILIAS if regra["rule_id"].startswith(p)), key=len, default="")


def janela(k) -> tuple:
    return k[0], k[4], k[5], k[6]


def _converter(zip_, saida):
    from marketdata.services.accounting_treatment import AccountingTreatment
    from marketdata.sources.cvm.parser_statements import FinancialStatementsParser

    zip_, partes = Path(zip_), []
    codigos, ano = sorted({c[-6:] for c in pl.read_parquet(ROOT / ingest.SELECTION)["company_id"].to_list()}), zip_.stem[-4:]
    for lote in range(4):
        linhas = FinancialStatementsParser().parse(zip_, company_cvm_codes=codigos[lote::4], start_reference_date=f"{ano}-01-01", end_reference_date=f"{ano}-12-31")
        if not linhas.is_empty():
            linhas = linhas.filter(rc.account_rows() | notas_vencidas.balance_rows()).with_columns(pl.lit(zip_.name[:3].upper()).alias("document_type"))
            partes.append(AccountingTreatment().transform(linhas)["canonical"])
    if partes:
        pl.concat(partes, how="vertical_relaxed").write_parquet(Path(saida) / f"{zip_.stem}.parquet")
    return zip_.stem


def regras() -> tuple:
    """(regras no formato do catálogo, {canonical_id: regra} das que só têm o canonical_id)."""
    catalogo, por_id = json.loads(CURADAS.read_text("utf8"))["rules"], {}
    if caminho := os.environ.get("REGRAS_V17"):
        catalogo += json.loads(Path(caminho).read_text("utf8"))
    with open(DA_V17, encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            if r["rule_id"]:
                por_id[r["canonical_id"]] = {"rule_id": r["rule_id"], "evidence_available_date": r["evidence_available_date"]} | ({"corrected_value": r["after"]} if r["after"] else {})
    return catalogo, por_id


def _lote(linhas, lote, tiradas):
    """A busca num lote de companhias, sem as regras de ``tiradas`` (chaves) no catálogo."""
    selecao = [c[-6:] for c in pl.read_parquet(ROOT / ingest.SELECTION)["company_id"].to_list()]
    filtro = rc.account_rows() & pl.col("company_id").str.slice(-6).is_in(selecao) & (pl.col("company_id").hash(7) % LOTES == lote)
    rows = pl.concat([pl.scan_parquet(p).filter(filtro).select(rc.COLUMNS).collect() for p in sorted(Path(linhas).glob("*.parquet"))], how="vertical_relaxed")
    regras_, por_id = regras()
    quer, catalogo, presentes = {chave(r["match"]): r for r in regras_}, {}, set()
    for r in rows.select(*SELETORES, "canonical_id").iter_rows(named=True):
        k = chave(r)
        if k in quer and k in tiradas:
            presentes.add(k)
        elif k in quer or r["canonical_id"] in por_id:
            catalogo[r["canonical_id"]] = quer.get(k) or por_id[r["canonical_id"]]
    achado = rc.search(rows, catalogo, "2026-12-25", rc.already_read(ROOT))
    return achado | {"colunas": achado["colunas"].to_dicts(), "presentes": presentes}


def buscar(linhas, tiradas) -> dict:
    with ProcessPoolExecutor(PROCESSOS, mp_context=get_context("spawn")) as pool:
        partes = list(pool.map(_lote, [linhas] * LOTES, range(LOTES), [tiradas] * LOTES))
    return {k: [x for p in partes for x in p[k]] for k in ("regras", "a_ler", "ja_lidas", "colunas")} | {"presentes": set().union(*[p["presentes"] for p in partes])}


def gravar(caminho, linhas):
    linhas = list(linhas)
    with open(caminho, "w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, list(linhas[0]) if linhas else ["vazio"], lineterminator="\n")
        w.writeheader()
        w.writerows(linhas)


def catalogo(linhas, saida):
    """Uma linha por janela que a busca ainda propõe com o catálogo inteiro."""
    r, grupos = buscar(linhas, frozenset()), defaultdict(list)
    for x in r["regras"]:
        m = x["match"]
        grupos[familia(x), m["company_id"], m["document_id"], m["consolidated"], m["start_date"], m["end_date"], m["exercise_order"]].append(x)
    mil = lambda v: f"{float(v) / 1000:.0f}"
    novo = lambda x: "nao_informada" if x["action"] == "mark_not_reported_window" else mil(x["corrected_value"]) if "corrected_value" in x else "vazia"
    gravar(saida / "alem_do_catalogo.csv", (dict(zip(("familia", "company_id", "documento", "consolidado", "inicio", "fim", "ordem"), k)) | {
        "regras": len(g), "mudancas_mil": " ".join(f"{x['match']['account_code']}:{mil(x['expected_normalized_value'])}>{novo(x)}" for x in g[:12]), "texto": g[0]["source_location"]} for k, g in sorted(grupos.items())))
    gravar(saida / "a_ler.csv", r["a_ler"])
    gravar(saida / "ja_lidas.csv", r["ja_lidas"])
    print("regras", len(r["regras"]), "janelas", len(grupos), dict(Counter(k[0] for k in grupos)), "a ler", len(r["a_ler"]), "já lidas", len(r["ja_lidas"]))


def situacao(curada, nossa) -> str:
    if nossa is None:
        return "nao_achada"
    corrige = [r["action"] == "correct" for r in (curada, nossa)]
    if corrige == [False, False]:
        return "igual"
    if corrige == [True, True]:
        return "igual" if abs(float(curada["corrected_value"]) - float(nossa["corrected_value"])) <= FOLGA else "outro_valor"
    return "corrige_onde_o_catalogo_esvazia" if corrige[1] else "esvazia_onde_o_catalogo_corrige"


def reproduzir(linhas, saida):
    """A contagem por família e a lista das janelas que não saem iguais."""
    minhas = {chave(r["match"]): r for r in regras()[0] if familia(r) and not (r["rule_id"].startswith("DVA_CONTRADICTS_") and str(r["match"]["document_id"]) == FORA)}
    um = buscar(linhas, frozenset(minhas))
    acusadas = {(str(x["document_id"]), str(x["consolidado"]), x["inicio"], x["fim"]) for x in um["a_ler"]}
    colunas = {tuple(str(x[c])[:10] for c in ("document_id", "consolidated", "start_date", "end_date")) for x in um["colunas"]}
    n1 = {chave(r["match"]): r for r in um["regras"]}
    lidas = {k for k, r in minhas.items() if k not in um["presentes"] or familia(r) in SO_LEITURA and k not in n1 or k not in n1 and janela(k) in acusadas and familia(r) in ("STATEMENT_PROOF_", "SIGN_FLIP_")}
    dois = buscar(linhas, frozenset(set(minhas) - lidas))
    n2, conta, fora = {chave(r["match"]): r for r in dois["regras"]}, defaultdict(Counter), defaultdict(list)
    acusadas |= {(str(x["document_id"]), str(x["consolidado"]), x["inicio"], x["fim"]) for x in dois["a_ler"]}
    for k, r in minhas.items():
        f = familia(r)
        if k not in um["presentes"]:
            s = "versao_fora_dos_dados_abertos"
        elif f in SO_LEITURA:
            s = "acusada_para_ler" if janela(k) in acusadas | colunas else "igual" if situacao(r, n1.get(k)) == "igual" else "nao_achada"
        else:
            s = situacao(r, (n1 if k in lidas else n2).get(k))
            s = "acusada_para_ler" if s == "nao_achada" and janela(k) in acusadas else s
        conta[f][s] += 1
        if s not in ("igual", "versao_fora_dos_dados_abertos"):
            fora[f, s, r["match"]["company_id"], k[0], k[1], k[4], k[5], k[6], k[8]].append(k[3])
    gravar(saida / "reproducao.csv", ({"familia": f, "regras": sum(c.values())} | {s: c[s] for s in SITUACOES} for f, c in sorted(conta.items())))
    campos = ("familia", "situacao", "company_id", "documento", "versao", "consolidado", "inicio", "fim", "ordem")
    gravar(saida / "nao_reproduzidas_sem_motivo.csv", (dict(zip(campos, k)) | {"linhas": len(c), "contas": " ".join(c)} for k, c in sorted(fora.items())))
    print(sum(sum(c.values()) for c in conta.values()), dict(sum(conta.values(), Counter())), "janelas não iguais", len(fora))


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in ("converter", "catalogo", "reproduzir"):
        raise SystemExit(__doc__)
    comando, entrada, destino = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    destino.mkdir(parents=True, exist_ok=True)
    if comando == "converter":
        with ProcessPoolExecutor(2, mp_context=get_context("spawn")) as pool:
            for nome in pool.map(_converter, zips := sorted(map(str, Path(entrada).glob("*.zip"))), [str(destino)] * len(zips)):
                print(nome, flush=True)
    else:
        {"catalogo": catalogo, "reproduzir": reproduzir}[comando](entrada, destino)
