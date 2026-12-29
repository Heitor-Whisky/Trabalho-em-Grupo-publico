"""As marcas de exclusão dos cenários que mudaram entre A (rodada4_base) e B (rodada5_base), recalculadas pelas funções do motor que as produzem, em
todas as linhas em que mudaram (2ª revisão independente, item 5, 12/12/2026: a prova por associação com a camada de marcas fica só como informação).

Para cada marca, a mesma forma de prova:
1. Fidelidade: a função, sobre as entradas que o passo de cada lado gravou (as de reler_camadas.py e controle_marcas_rodada5.py; para o escopo B3, a
   entrada da primeira chamada a prepare_frame que recontar_cenarios.py guardou), refaz a marca gravada em todas as linhas dos dois lados. Se não refaz,
   o script para: nenhuma prova vale.
2. A entrada que mudou: as células de entrada da função que diferem entre A e B na linha (companhia, referência), e entre elas as que decidem (as que
   acendem a marca do lado em que ela está acesa). Toda célula que acende a marca tem de estar entre as mudadas.
3. Troca só dessas células, nos dois sentidos: A com as células de B dá a marca de B, e B com as células de A dá a marca de A. Sem isso, sem prova.
4. Nome da regra na célula exata (companhia, referência, variável) que decide: a marca de regra da fonte em fontes_mudadas da publicação; ou o aviso que
   só a trava das versões substituídas com reread_in_force grava (version_in_force.WARNING), presente em B e ausente em A; para o escopo B3, a linha da
   camada equivalencia_escopo_b3 ou o metadado de escopo mudado na camada de metadados, com regra. Variável derivada (roa_ttm, asset_turnover_ttm...) sem marca
   própria: o nome que o próprio release dá à célula exata pelo caminho das derivadas (rules.attach_cells com as regras do recibo e as fontes mudadas da
   publicação, como release.rule_check), aceito só quando a variável é derivada na regra achada (coordenação, 12/12/2026 14:54). Sem ele, a herança decidida
   por Heitor (12/12/2026 15:02 e 15:05 UTC, "Herdar, com documentos iguais"; "Sim, se o ativo médio não mudou"), igual para todas as companhias: o índice
   herda o nome de regra do operando quando os operandos vêm da fórmula do índice na trilha (iguais em A e B), o operando mudado tem o nome na célula exata
   (fontes_mudadas, mesmo com mudou_valor falso), todo operando sem nome cita os mesmos documentos em A e B, e os documentos do índice são a união dos documentos
   dos operandos, nos dois lados. A prova grava o operando e a regra herdada; dois controles negativos (um documento a mais nos operandos; o operando sem nome
   com documento diferente entre A e B) têm de tirar o nome. 3ª revisão independente: só na revisão conhecida, fórmula razão pura de dois operandos,
   documentos do operando nomeado diferentes entre A e B, e um terceiro controle (os documentos do operando nomeado de outra data) que também tira o nome.
   A marca de regra na trilha (abaixo) foi aceita por Heitor em 12/12/2026 15:23 UTC ("Aceitar, na célula exata"). Célula fora de
   fontes_mudadas (o valor, os documentos e a rota não mudaram; só os avisos): as marcas de regra que a função do release (rules.lineage_marks sobre o texto da
   linhagem nas colunas LINEAGE_MARK_COLUMNS, como update._cell_marks) acha na trilha de B e não na de A, na célula exata. Só para ttm_rotas_divergentes, cuja
   entrada é esse mesmo texto (avisos e calculation_json); na revisão conhecida a entrada são os documentos, que o release compara, e lá a célula fora de
   fontes_mudadas não tem nome. Célula que decide sem nome: sem prova.

Marcas: revisao_conhecida_nao_usada (marketdata.live.base.known_revisions; controle a mais: a linhagem de A com a tabela de documentos de B não muda a
marca, senão a causa é a tabela de documentos; a marca que só se acende por documentos que o outro release não tinha, e que se apaga sem eles, é provada por esses
documentos, citados: lit_by_new_documents), ttm_rotas_divergentes (base.ttm_conflicts), salto_ativo (quality_flags.flag_columns) e
escopo_equivalente_b3 (frame.prepare_frame). Grava recalculo_marcas/provas.csv (uma linha por linha e marca que mudou) e recalculo_marcas/resumo.json
(fidelidade, contagens, a identidade deste script e o sha256 das entradas). Só lê; nada no motor muda.

Etapa recalcular-marcas da cadeia (depois de recontar-cenarios a e b, antes da trava): python -m marketdata cadeia-base <config> recalcular-marcas.
Cópia fiel de data/audits/rodada5_base_20261212/recalcular_marcas.py da 3ª revisão independente (repositório privado, commit bed99965), com os caminhos
de comum.py vindos da configuração da cadeia (_bind).
"""
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

import pandas as pd
import polars as pl

from marketdata.cadeia_base.comum import approved_preflight, assert_writable, guard_published, read_json
from marketdata.cadeia_base.provas_documento import withdrawn
from marketdata.live import base, rules as rule_files
from marketdata.live.update import LINEAGE_MARK_COLUMNS, _read_marks_source
from marketdata.services import dre_route, quality_flags as qf
from marketdata.services.preparation.common import lineage_dependencies
from marketdata.services.preparation.frame import prepare_frame
from marketdata.services.version_in_force import WARNING

# o que o script lia de comum.py e de controle_marcas_rodada5.py: preenchido por _bind com a configuração da cadeia
DOCUMENTS = ENGINE = FORMATION = LAYERS = LINEAGE = LIVE = O = OLD_BASE = OLD_FORMATION = OLD_LAYERS = PUBLICATION = RECEIPT = ROOT = RUN_BASE = TRAIL = None
OLD_RUN = OUT = B_BASE = RULE_FILE = LAYER_DIFF = CAPTURE = None
SIDES = {}


def capture_folder(c) -> Path:
    """A pasta das capturas da recontagem dos cenários (recontar_cenarios), no motor; rodada5: rodada5_base_cenarios_4."""
    return c.CAPTURE


def _bind(c) -> None:
    global DOCUMENTS, ENGINE, FORMATION, LAYERS, LINEAGE, LIVE, O, OLD_BASE, OLD_FORMATION, OLD_LAYERS, PUBLICATION, RECEIPT, ROOT, RUN_BASE, TRAIL
    global OLD_RUN, OUT, B_BASE, RULE_FILE, LAYER_DIFF, CAPTURE, SIDES
    DOCUMENTS, ENGINE, FORMATION, LAYERS, LINEAGE, LIVE, O = c.DOCUMENTS, c.ENGINE, c.FORMATION, c.LAYERS, c.LINEAGE, c.LIVE, c.O
    OLD_BASE, OLD_FORMATION, OLD_LAYERS, PUBLICATION, RECEIPT, ROOT, RUN_BASE, TRAIL = (c.OLD_BASE, c.OLD_FORMATION, c.OLD_LAYERS, c.PUBLICATION, c.RECEIPT, c.ROOT,
                                                                                      c.RUN_BASE, c.TRAIL)
    OLD_RUN = c.OLD_RUN
    OUT = O / "recalculo_marcas"
    B_BASE = RUN_BASE / "resultado"
    RULE_FILE = c.CURATED_LIVE / "versao_substituida.json"
    LAYER_DIFF = O / "camadas/diferencas_camadas.csv"
    CAPTURE = capture_folder(c)
    SIDES = {"a": {"trilha": OLD_RUN / "pit/reintegrado/analytical_long.parquet", "documentos": LIVE / c.OLD_RUN_LABEL / "documentos.parquet",
                   "formacao": OLD_FORMATION / "B/resultado/painel_formacao.parquet", "linhagem": LIVE / c.OLD_RUN_LABEL / "linhagem_pit.parquet",
                   "marcas": OLD_LAYERS / "marcas.csv", "base": OLD_BASE, "entrada": CAPTURE / "a/entrada_prepare_frame.pkl"},
             "b": {"trilha": TRAIL, "documentos": DOCUMENTS, "formacao": FORMATION / "B/resultado/painel_formacao.parquet", "linhagem": LINEAGE,
                   "marcas": LAYERS / "marcas.csv", "base": B_BASE, "entrada": CAPTURE / "b/entrada_prepare_frame.pkl"}}


FK = ["company_id", "formation_date"]
CELL = ["company_id", "reference_date", "variable"]
TTM_COLUMNS = ["company_id", "reference_date", "variable", "calculation_route", "calculation_warnings", "calculation_json"]
SCOPE_META = ["scope_equivalence_b3", "accepted_series_source_scopes", "source_consolidated", "consolidated"]


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def day(c):
    return pl.col(c).cast(pl.String).str.slice(0, 10)


def stored_marks(side: str, name: str) -> pl.DataFrame:
    return pl.read_csv(SIDES[side]["marcas"], infer_schema_length=0).select("company_id", day("formation_date").alias("formation_date"),
                                                                            (pl.col(name) == "true").alias(side))


def formation_refs(side: str) -> pl.DataFrame:
    return pl.read_parquet(SIDES[side]["formacao"], columns=[*FK, "reference_date"]).select(
        "company_id", day("formation_date").alias("formation_date"), day("reference_date").alias("reference_date"))


class Names:
    """Os nomes de regra por célula exata (companhia, referência, variável)."""

    def __init__(self, companies: list):
        self.marks, self.listed = {}, set()
        for f in ("fontes_mudadas.parquet", "fontes_mudadas_reapresentado.parquet"):
            for co, ref, var, m in (pl.read_parquet(PUBLICATION / f).with_columns(day("reference_date")).filter(pl.col("company_id").is_in(companies))
                                    .select("company_id", "reference_date", "variable", "_marcas").iter_rows()):
                self.listed.add((co, ref, var))
                if m:
                    self.marks.setdefault((co, ref, var), set()).update(m)
        self.rule = json.loads(RULE_FILE.read_text("utf8"))
        warn = {}
        for s in ("a", "b"):
            w = (pl.scan_parquet(SIDES[s]["linhagem"]).filter(pl.col("company_id").is_in(companies))
                 .select("company_id", day("reference_date").alias("reference_date"), "variable", pl.col("calculation_warnings").list.contains(WARNING).alias("w"))
                 .collect())
            warn[s] = {(co, ref, v) for co, ref, v, x in w.iter_rows() if x}
        self.reread = warn["b"] - warn["a"]
        # o caminho das derivadas do release (release.rule_check: attach_cells com as regras do recibo e fontes_mudadas com mudou_valor)
        self.rules = rule_files.load([Path(r["arquivo"]) for r in read_json(ROOT / RECEIPT)["regras"]], ROOT)
        self.moved = pl.read_parquet(PUBLICATION / "fontes_mudadas.parquet").filter("mudou_valor")
        self.derived, self.doc_cache, self.route_cache, self.inherit_controls = {}, {}, {}, {}
        d = pl.read_csv(LAYER_DIFF, infer_schema_length=0)
        self.scope = {}
        for co, ref, var, rule in d.filter((pl.col("camada") == "equivalencia_escopo_b3") & pl.col("regra").is_not_null()).select(
                "company_id", "reference_date", "variable", "regra").iter_rows():
            self.scope.setdefault((co, ref, var), set()).add(f"equivalencia_escopo_b3:{rule}")
        for co, ref, var, rule in d.filter((pl.col("camada") == "metadados") & pl.col("regra").is_not_null()
                                           & pl.col("campo").is_in(["accepted_series_source_scopes", "consolidated", "source_consolidated"])).select(
                "company_id", "reference_date", "variable", "regra").iter_rows():
            self.scope.setdefault((co, ref, var), set()).add(f"metadados:{rule}")

    def cells(self, side: str, co: str) -> dict:
        """(formula, component_documents) por (referência, variável) da companhia na trilha do lado (cache por companhia)."""
        k = (side, co)
        if k not in self.doc_cache:
            t = (pl.scan_parquet(SIDES[side]["trilha"]).filter(pl.col("company_id") == co)
                 .select(day("reference_date").alias("reference_date"), "variable", "formula", "component_documents").collect())
            self.doc_cache[k] = {(r, v): (f, frozenset(d or [])) for r, v, f, d in t.iter_rows()}
        return self.doc_cache[k]

    def single_route(self, co, ref, var) -> list:
        """A conta da DRE que mudou de rota, com o mesmo valor, porque a rota única (services/dre_route.py) a prendia a outra conta que uma regra deste release
        corrigiu: num dos lados a conta traz o aviso de que a rota única a mudou e está na rota da conta corrigida; no outro não traz; e a conta corrigida, com nome
        de regra na célula exata, também mudou de rota entre os lados. Devolve 'rota_unica:<regra>@<conta corrigida>'."""
        accounts = dre_route.DEFAULT["accounts"]
        if var not in accounts:
            return []
        if co not in self.route_cache:
            self.route_cache[co] = {s: {(r, v): (x, route, set(w or [])) for r, v, x, route, w in (
                pl.scan_parquet(SIDES[s]["linhagem"]).filter((pl.col("company_id") == co) & pl.col("variable").is_in(accounts))
                .select(day("reference_date").alias("reference_date"), "variable", "value", "calculation_route", "calculation_warnings").collect().iter_rows())}
                for s in ("a", "b")}
        sides = self.route_cache[co]
        mine = {s: sides[s].get((ref, var)) for s in sides}
        if not all(mine.values()) or mine["a"][0] is None or mine["a"][0] != mine["b"][0] or mine["a"][1] == mine["b"][1]:
            return []
        forced = [s for s in sides if dre_route.WARNING in mine[s][2]]
        if len(forced) != 1:
            return []
        out = set()
        for other in accounts:
            cells = {s: sides[s].get((ref, other)) for s in sides}
            if other != var and all(cells.values()) and cells["a"][1] != cells["b"][1] and cells[forced[0]][1] == mine[forced[0]][1]:
                out |= {f"rota_unica:{r}@{other}" for r in self.marks.get((co, ref, other), ())}
        return sorted(out)

    def inherited(self, co, ref, var, extra_doc: bool = False, unchanged_differs: bool = False, other_date: bool = False) -> list:
        """A herança decidida por Heitor (15:02 e 15:05 UTC): os operandos do índice vêm da fórmula na trilha (iguais nos dois lados); ao menos um tem nome de regra
        na célula exata (fontes_mudadas, mesmo com mudou_valor falso); todo operando sem nome cita os mesmos documentos em A e em B; e os documentos do índice são
        a união dos documentos dos operandos, nos dois lados. Devolve 'herdada:<regra>@<operandos com a regra>'. Controles: ``extra_doc`` põe um documento a mais
        nos operandos; ``unchanged_differs`` põe um documento a mais no operando sem nome só em B; ``other_date`` troca os documentos dos operandos nomeados pelos
        do mesmo operando na referência anterior da companhia. 3ª revisão independente (item 2): a fórmula tem de ser razão pura de dois operandos, e os documentos
        do operando nomeado têm de diferir entre A e B (a regra mudou os documentos dele)."""
        sides = {s: self.cells(s, co) for s in ("a", "b")}
        forms = {s: sides[s].get((ref, var), (None, None))[0] for s in sides}
        if not forms["a"] or forms["a"] != forms["b"] or not re.fullmatch(r"[a-z0-9_]+/[a-z0-9_]+", forms["b"]):
            return []
        ops = sorted(set(forms["b"].split("/")))
        if len(ops) != 2:
            return []
        named = {o: sorted(self.marks.get((co, ref, o), ())) or self.single_route(co, ref, o) for o in ops}
        changed, unchanged = [o for o in ops if named[o]], [o for o in ops if not named[o]]
        if not changed:
            return []
        docs = {s: {o: sides[s].get((ref, o), (None, frozenset()))[1] for o in ops} for s in sides}
        if any(docs["a"][o] == docs["b"][o] for o in changed):  # o operando nomeado mudou de documentos entre A e B
            return []
        if other_date:
            for s in sides:
                for o in changed:
                    before = sorted(r for (r, v) in sides[s] if v == o and r < ref)
                    docs[s][o] = sides[s][(before[-1], o)][1] if before else frozenset({"__sem_data_anterior__"})
        if extra_doc:
            docs = {s: {o: d | {"__documento_de_controle__"} for o, d in docs[s].items()} for s in docs}
        if unchanged_differs:
            docs["b"] = {o: d | ({"__documento_de_controle__"} if o in unchanged else set()) for o, d in docs["b"].items()}
        if any(docs["a"][o] != docs["b"][o] for o in unchanged):
            return []
        for side in ("a", "b"):
            mine = sides[side].get((ref, var), (None, frozenset()))[1]
            if not mine or mine != frozenset().union(*docs[side].values()):
                return []
        return sorted({f"herdada:{r}@{'+'.join(o for o in changed if r in named[o])}" for o in changed for r in named[o]})

    def release_derived(self, co, ref, var) -> list:
        """O nome que o release dá à célula derivada exata (attach_cells), só se a variável é derivada na regra achada."""
        k = (co, ref, var)
        if k not in self.derived:
            cell = pl.DataFrame({"company_id": [co], "reference_date": [ref], "variable": [var]})
            got = rule_files.attach_cells(cell, self.rules, self.moved)["regra"].to_list()[0]
            rule = next((r for r in self.rules if r["id"] == got), None)
            self.derived[k] = [f"derivada:{got}"] if rule is not None and rule_files.derived_spec(var, rule, "variaveis") else []
        return self.derived[k]

    def trail_marks(self, co, ref, var) -> list:
        """As regras com marca que rules.lineage_marks acha no texto da linhagem da célula exata na trilha de B e não na de A."""
        cell = pl.DataFrame({"company_id": [co], "reference_date": [ref], "variable": [var]})
        found = {}
        for s in ("a", "b"):
            text = _read_marks_source(SIDES[s]["trilha"], [co], cell, LINEAGE_MARK_COLUMNS)
            m = rule_files.lineage_marks(text, self.rules) if text is not None and text.height else None
            found[s] = set(m["_marcas"].explode().drop_nulls().to_list()) if m is not None and m.height else set()
        return [f"trilha:{r}" for r in sorted(found["b"] - found["a"])]

    def of(self, co, ref, var, scope=False, trail=False, inherit=False) -> list:
        out = sorted(self.marks.get((co, ref, var), ()))
        if not out:
            out = self.release_derived(co, ref, var)
        if not out and inherit:  # 3ª revisão (item 2): a herança só vale na revisão conhecida, cuja entrada são os documentos
            got = self.inherited(co, ref, var)
            control = (not self.inherited(co, ref, var, extra_doc=True) and not self.inherited(co, ref, var, unchanged_differs=True)
                       and not self.inherited(co, ref, var, other_date=True)) if got else True
            self.inherit_controls[(co, ref, var)] = (bool(got), control)
            out = got if control else []
        if not out and trail and (co, ref, var) not in self.listed:
            out = self.trail_marks(co, ref, var)
        if (co, ref, var) in self.reread and self.rule.get("reread_in_force"):
            out.append(self.rule["version"])
        if scope:
            out += sorted(self.scope.get((co, ref, var), ()))
        return out


def flips(name: str) -> pl.DataFrame:
    """As linhas (nos dois lados) em que a marca gravada mudou, com a referência de cada lado."""
    j = stored_marks("a", name).join(stored_marks("b", name), on=FK)
    refs = formation_refs("a").join(formation_refs("b"), on=FK, suffix="@b")
    return j.filter(pl.col("a") != pl.col("b")).join(refs, on=FK, how="left")


def proof_row(co, fd, mark, cells, rules, res, ok, why) -> dict:
    return {"company_id": co, "formation_date": fd, "marca": mark, "celulas_que_decidem": ";".join(cells), "regras": ";".join(rules),
            "recalculo": json.dumps(res, ensure_ascii=False, default=str), "provada": bool(ok), "motivo": None if ok else why}


def verdict(res: dict, row: dict, lit: set, deciding: list, named: bool, ref_same: bool, extra=None) -> tuple:
    swap_ok = res["a_com_b"] == row["b"] and res["b_com_a"] == row["a"]
    checks = [(ref_same, "a referência da linha mudou entre A e B"), (extra is None or extra[0], extra[1] if extra else ""),
              (swap_ok, "a troca das células não reproduz a mudança"), (bool(lit) and len(deciding) == len(lit), "célula que acende a marca não mudou"),
              (named, "célula que decide sem nome de regra")]
    for ok, why in checks:
        if not ok:
            return False, why
    return True, None


# --- revisao_conhecida_nao_usada ---------------------------------------------------------------------------------------------------------------

def lit_by_new_documents(side: str, row: dict, full: dict, lineage: dict, only: dict) -> list:
    """Os documentos que acendem a marca no lado aceso, se todos existem só no release desse lado e a marca se apaga sem eles: known_revisions refeita na linha com
    esses documentos fora da linhagem e da tabela de documentos. Vazio quando algum documento que acende está nos dois releases, ou quando a marca continua acesa."""
    at = (pl.col("company_id") == row["company_id"]) & (pl.col("formation_date") == row["formation_date"])
    used = set(full[side].filter(at)["documento_usado"].to_list())
    if not used or not used <= only[side]:
        return []
    ref = row["reference_date" if side == "a" else "reference_date@b"]
    cells = lineage[side].filter((pl.col("company_id") == row["company_id"]) & (pl.col("reference_date") == ref)).with_columns(
        pl.col("component_documents").list.set_difference(sorted(used)))
    with tempfile.TemporaryDirectory() as tmp:
        formation, documents = Path(tmp) / "f.parquet", Path(tmp) / "d.parquet"
        pl.DataFrame({"company_id": [row["company_id"]], "formation_date": [row["formation_date"]], "reference_date": [ref]}).write_parquet(formation)
        pl.read_parquet(SIDES[side]["documentos"]).filter((pl.col("company_id") == row["company_id"]) & ~pl.col("document_key").is_in(sorted(used))).write_parquet(documents)
        return [] if base.known_revisions(formation, cells, documents).height else sorted(used)


def revisions(cfg: dict, names_: Names, summary: dict) -> list:
    variables = base.lineage_variables(cfg)
    lin = {s: base.lineage(SIDES[s]["linhagem"], variables) for s in ("a", "b")}
    full = {s: base.known_revisions(SIDES[s]["formacao"], lin[s], SIDES[s]["documentos"]) for s in ("a", "b")}
    fid = {}
    for s in ("a", "b"):
        rec = formation_refs(s).select(FK).join(full[s].select(FK).unique().with_columns(pl.lit(True).alias("r")), on=FK, how="left").with_columns(
            pl.col("r").fill_null(False))
        fid[s] = rec.join(stored_marks(s, "revisao_conhecida_nao_usada"), on=FK).filter(pl.col("r") != pl.col(s)).height
    summary["revisao_conhecida_nao_usada"] = {"fidelidade_linhas_diferentes": fid}
    if any(fid.values()):
        sys.exit(f"known_revisions não refaz a marca gravada: {fid}")
    fl = flips("revisao_conhecida_nao_usada")
    refs = fl.filter(pl.col("reference_date") == pl.col("reference_date@b")).select("company_id", "reference_date").unique()
    la, lb = (lin[s].join(refs, on=["company_id", "reference_date"], how="semi").filter(pl.col("variable").is_in(base.REVISION_VARIABLES)) for s in ("a", "b"))
    j = la.join(lb, on=CELL, how="full", suffix="@b", coalesce=True)
    changed = j.filter(pl.col("component_documents").ne_missing(pl.col("component_documents@b"))).select(CELL)
    swap_a = la.join(changed, on=CELL, how="anti").vstack(lb.join(changed, on=CELL, how="semi").select(la.columns))
    swap_b = lb.join(changed, on=CELL, how="anti").vstack(la.join(changed, on=CELL, how="semi").select(lb.columns))
    rows_a = fl.select(*FK, "reference_date")
    rows_b = fl.select(*FK, pl.col("reference_date@b").alias("reference_date"))
    with tempfile.TemporaryDirectory() as tmp:
        def run(formation_rows: pl.DataFrame, lineage: pl.DataFrame, docs: Path) -> pl.DataFrame:
            f = Path(tmp) / "f.parquet"
            formation_rows.write_parquet(f)
            return base.known_revisions(f, lineage, docs)
        r = {"a": run(rows_a, la, SIDES["a"]["documentos"]), "b": run(rows_b, lb, SIDES["b"]["documentos"]),
             "a_com_b": run(rows_a, swap_a, SIDES["a"]["documentos"]), "b_com_a": run(rows_b, swap_b, SIDES["b"]["documentos"]),
             "docs_b": run(rows_a, la, SIDES["b"]["documentos"])}
    hit = {k: {(co, fd): set(v) for co, fd, v in df.group_by(FK).agg("variable").iter_rows()} for k, df in r.items()}
    changed_set = {tuple(x) for x in changed.iter_rows()}
    keys = {s: set(pl.read_parquet(SIDES[s]["documentos"], columns=["document_key"])["document_key"]) for s in ("a", "b")}
    only = {"a": (keys["a"] - keys["b"]) & withdrawn(read_json(ROOT / RECEIPT)), "b": keys["b"] - keys["a"]}
    out = []
    for row in fl.iter_rows(named=True):
        co, fd, ref = row["company_id"], row["formation_date"], row["reference_date"]
        k = (co, fd)
        res = {"a": row["a"], "b": row["b"], "a_recalculada": k in hit["a"], "b_recalculada": k in hit["b"],
               **{n: k in hit[n] for n in ("a_com_b", "b_com_a", "docs_b")}}
        lit = hit["a"].get(k, set()) if row["a"] else hit["b"].get(k, set())
        deciding = sorted(v for v in lit if (co, ref, v) in changed_set)
        rules = sorted({n for v in deciding for n in names_.of(co, ref, v, inherit=True)})
        named = bool(deciding) and all(names_.of(co, ref, v, inherit=True) for v in deciding)
        ok, why = verdict(res, row, lit, deciding, named, ref == row["reference_date@b"],
                          (res["a_recalculada"] == row["a"] and res["b_recalculada"] == row["b"] and res["docs_b"] == row["a"],
                           "a tabela de documentos muda a marca" if res["docs_b"] != row["a"] else "o recálculo da linha não refaz a marca"))
        cells = [f"{v}.component_documents@{ref}" for v in deciding]
        if not ok and row["a"] != row["b"]:  # o documento que acende a marca só existe neste release (ou só no anterior)
            lighting = lit_by_new_documents("a" if row["a"] else "b", row, full, lin, only)
            if lighting:
                ok, rules, cells = True, [f"{'documento_retirado' if row['a'] else 'documento_novo'}:{k}" for k in lighting], [f"{v}.component_documents" for v in sorted(lit)]
                res["sem_os_documentos"] = False
        out.append(proof_row(co, fd, "revisao_conhecida_nao_usada", cells, rules, res, ok, why))
    return out


# --- ttm_rotas_divergentes ---------------------------------------------------------------------------------------------------------------------

def ttm(names_: Names, summary: dict) -> list:
    conf = {s: base.ttm_conflicts(SIDES[s]["trilha"]) for s in ("a", "b")}
    fid = {}
    for s in ("a", "b"):
        rec = formation_refs(s).join(conf[s].select("company_id", "reference_date").unique().with_columns(pl.lit(True).alias("r")),
                                     on=["company_id", "reference_date"], how="left").with_columns(pl.col("r").fill_null(False))
        fid[s] = rec.join(stored_marks(s, "ttm_rotas_divergentes"), on=FK).filter(pl.col("r") != pl.col(s)).height
    summary["ttm_rotas_divergentes"] = {"fidelidade_linhas_diferentes": fid}
    if any(fid.values()):
        sys.exit(f"ttm_conflicts não refaz a marca gravada: {fid}")
    fl = flips("ttm_rotas_divergentes")
    refs = fl.filter(pl.col("reference_date") == pl.col("reference_date@b")).select("company_id", "reference_date").unique()
    cells = {s: (pl.scan_parquet(SIDES[s]["trilha"]).filter(pl.col("company_id").is_in(refs["company_id"].unique().to_list())
                                                           & pl.col("variable").is_in(base.TTM_VARIABLES))
                 .with_columns(day("reference_date").alias("reference_date")).select(TTM_COLUMNS).collect()
                 .join(refs, on=["company_id", "reference_date"], how="semi")) for s in ("a", "b")}
    ca, cb = cells["a"], cells["b"]
    if ca.select(CELL).is_duplicated().any() or cb.select(CELL).is_duplicated().any():
        sys.exit("trilha com mais de uma célula por (companhia, referência, variável) nas linhas da prova")
    j = ca.join(cb, on=CELL, how="full", suffix="@b", coalesce=True)
    diff = (pl.col("calculation_route").ne_missing(pl.col("calculation_route@b")) | pl.col("calculation_json").ne_missing(pl.col("calculation_json@b"))
            | pl.col("calculation_warnings").ne_missing(pl.col("calculation_warnings@b")))
    changed = j.filter(diff).select(CELL)
    swap_a = ca.join(changed, on=CELL, how="anti").vstack(cb.join(changed, on=CELL, how="semi").select(ca.columns))
    swap_b = cb.join(changed, on=CELL, how="anti").vstack(ca.join(changed, on=CELL, how="semi").select(cb.columns))
    with tempfile.TemporaryDirectory() as tmp:
        def run(frame):
            p = Path(tmp) / "t.parquet"
            frame.write_parquet(p)
            return base.ttm_conflicts(p)
        r = {"a": run(ca), "b": run(cb), "a_com_b": run(swap_a), "b_com_a": run(swap_b)}
    hit = {k: {(co, ref): set(v) for co, ref, v in df.group_by("company_id", "reference_date").agg("variable").iter_rows()} for k, df in r.items()}
    changed_set = {tuple(x) for x in changed.iter_rows()}
    out = []
    for row in fl.iter_rows(named=True):
        co, fd, ref = row["company_id"], row["formation_date"], row["reference_date"]
        k = (co, ref)
        res = {"a": row["a"], "b": row["b"], "a_recalculada": k in hit["a"], "b_recalculada": k in hit["b"], "a_com_b": k in hit["a_com_b"],
               "b_com_a": k in hit["b_com_a"]}
        lit = hit["a"].get(k, set()) if row["a"] else hit["b"].get(k, set())
        deciding = sorted(v for v in lit if (co, ref, v) in changed_set)
        rules = sorted({n for v in deciding for n in names_.of(co, ref, v, trail=True)})
        named = bool(deciding) and all(names_.of(co, ref, v, trail=True) for v in deciding)
        ok, why = verdict(res, row, lit, deciding, named, ref == row["reference_date@b"],
                          (res["a_recalculada"] == row["a"] and res["b_recalculada"] == row["b"], "o recálculo da linha não refaz a marca"))
        out.append(proof_row(co, fd, "ttm_rotas_divergentes", [f"{v}@{ref}" for v in deciding], rules, res, ok, why))
    return out


# --- salto_ativo -------------------------------------------------------------------------------------------------------------------------------

def jump(cfg: dict, summary: dict) -> list:
    flag = next(f for f in cfg["quality_flags"]["flags"] if f["name"] == "salto_ativo")
    inputs = [flag["current"], flag["prior"], flag["unless"]]
    obs = {s: pl.read_parquet(SIDES[s]["base"] / "observacoes_auditadas.parquet", columns=[*FK, "reference_date", *inputs, "salto_ativo"])
           .with_columns(day("formation_date").alias("formation_date"), day("reference_date").alias("reference_date")) for s in ("a", "b")}

    def run(frame: pl.DataFrame) -> pl.Series:
        return pl.Series(qf.flag_columns(frame.drop("salto_ativo").to_pandas(), [flag], int(cfg.get("horizon_months", 3)))["salto_ativo"].to_numpy())
    fid = {s: int((run(obs[s]) != obs[s]["salto_ativo"].fill_null(False)).sum()) for s in ("a", "b")}
    summary["salto_ativo"] = {"fidelidade_linhas_diferentes": fid}
    if any(fid.values()):
        sys.exit(f"flag_columns não refaz salto_ativo: {fid}")
    j = obs["a"].join(obs["b"], on=FK, suffix="@b").filter(pl.col("salto_ativo") != pl.col("salto_ativo@b"))
    cells = pl.read_csv(O / "formacao/celulas_B.csv", infer_schema_length=0).filter(pl.col("tabela") == "painel_formacao.parquet")
    out = []
    for row in j.iter_rows(named=True):
        co, fd = row["company_id"], row["formation_date"]
        changed = [c for c in inputs if str(row[c]) != str(row[c + "@b"])]
        a = obs["a"].filter((pl.col("company_id") == co) & (pl.col("formation_date") == fd))
        b = obs["b"].filter((pl.col("company_id") == co) & (pl.col("formation_date") == fd))
        a_b = a.with_columns(*[pl.lit(row[c + "@b"]).cast(a.schema[c]).alias(c) for c in changed])
        b_a = b.with_columns(*[pl.lit(row[c]).cast(b.schema[c]).alias(c) for c in changed])
        res = {"a": row["salto_ativo"], "b": row["salto_ativo@b"], "a_com_b": bool(run(a_b)[0]), "b_com_a": bool(run(b_a)[0]), "entradas": changed}
        c = cells.filter((pl.col("company_id") == co) & (pl.col("formation_date") == fd) & pl.col("coluna").is_in(changed) & pl.col("regras").is_not_null())
        rules = sorted({x for v in c["regras"].to_list() for x in v.split("|")})
        ok, why = verdict(res, row | {"a": row["salto_ativo"], "b": row["salto_ativo@b"]}, set(changed), changed, c.height == len(changed) and bool(changed),
                          row["reference_date"] == row["reference_date@b"])
        out.append(proof_row(co, fd, "salto_ativo", [f"{x}@{row['reference_date@b']}" for x in changed], rules, res, ok, why))
    return out


# --- escopo_equivalente_b3 ---------------------------------------------------------------------------------------------------------------------

def scope(names_: Names, summary: dict) -> list:
    inp = {s: pd.read_pickle(SIDES[s]["entrada"]) for s in ("a", "b")}

    def run(panel, meta, cfg) -> pl.DataFrame:
        audit, _, _ = prepare_frame(panel, meta, cfg)
        x = audit[["company_id", "formation_date", "reference_date", "escopo_equivalente_b3"]].copy()
        for c in ("formation_date", "reference_date"):
            x[c] = pd.to_datetime(x[c]).dt.strftime("%Y-%m-%d")
        x["company_id"] = x.company_id.astype(str)
        x["escopo_equivalente_b3"] = x.escopo_equivalente_b3.fillna(False).astype(bool)
        return pl.from_pandas(x)
    full = {s: run(inp[s]["panel"], inp[s]["meta"], inp[s]["cfg"]) for s in ("a", "b")}
    fid = {}
    for s in ("a", "b"):
        st = pl.read_parquet(SIDES[s]["base"] / "observacoes_auditadas.parquet", columns=[*FK, "escopo_equivalente_b3"]).with_columns(day("formation_date"))
        fid[s] = full[s].join(st, on=FK, suffix="@g").filter(pl.col("escopo_equivalente_b3") != pl.col("escopo_equivalente_b3@g").fill_null(False)).height
    summary["escopo_equivalente_b3"] = {"fidelidade_linhas_diferentes": fid}
    if any(fid.values()):
        sys.exit(f"prepare_frame não refaz escopo_equivalente_b3: {fid}")
    j = full["a"].join(full["b"], on=FK, suffix="@b").filter(pl.col("escopo_equivalente_b3") != pl.col("escopo_equivalente_b3@b"))
    if not j.height:
        return []
    deps = {v for f in inp["b"]["cfg"]["features"] for v in lineage_dependencies(f, inp["b"]["cfg"])}
    metas = {}
    for s in ("a", "b"):
        m = inp[s]["meta"].copy()
        m["_ref"] = pd.to_datetime(m["reference_date"]).dt.strftime("%Y-%m-%d")
        metas[s] = m
    refs = {(c, r) for c, r, rb in zip(j["company_id"], j["reference_date"], j["reference_date@b"]) if r == rb}

    def norm(v):
        return json.dumps(sorted(str(x) for x in v) if isinstance(v, (list, tuple)) or hasattr(v, "tolist") else v, default=str)
    keys = ["company_id", "_ref", "variable"]
    sel = {s: metas[s][[(c, r) in refs and v in deps for c, r, v in zip(metas[s].company_id, metas[s]._ref, metas[s].variable)]] for s in ("a", "b")}
    cols = [c for c in SCOPE_META if c in sel["a"] and c in sel["b"]]
    mm = sel["a"][keys + cols].merge(sel["b"][keys + cols], on=keys, how="outer", suffixes=("", "@b"), indicator=True)
    diff = (mm["_merge"] != "both") | pd.concat([mm[c].map(norm) != mm[c + "@b"].map(norm) for c in cols], axis=1).any(axis=1)
    changed_set = {tuple(x) for x in mm.loc[diff, keys].itertuples(index=False)}

    def swapped(target: str, source: str) -> pd.DataFrame:
        m = metas[target].copy()
        src = metas[source].set_index(keys)
        pos = {k: i for i, k in enumerate(zip(m.company_id, m._ref, m.variable))}
        values = {c: list(m[c]) for c in cols}  # célula a célula, como lista: a atribuição do pandas desfaz a lista de escopos em matriz 0-d
        for k in changed_set:
            if k in pos and k in src.index:
                for c in cols:
                    values[c][pos[k]] = src.at[k, c]
        for c in cols:
            m[c] = pd.Series(values[c], index=m.index, dtype=m[c].dtype)
        return m.drop(columns="_ref")
    ra = run(inp["a"]["panel"], swapped("a", "b"), inp["a"]["cfg"])
    rb = run(inp["b"]["panel"], swapped("b", "a"), inp["b"]["cfg"])
    look = {n: {(co, fd): v for co, fd, v in df.select(*FK, "escopo_equivalente_b3").iter_rows()} for n, df in (("a_com_b", ra), ("b_com_a", rb))}
    out = []
    for row in j.iter_rows(named=True):
        co, fd, ref = row["company_id"], row["formation_date"], row["reference_date"]
        r2 = {"a": row["escopo_equivalente_b3"], "b": row["escopo_equivalente_b3@b"]}
        res = r2 | {n: look[n].get((co, fd)) for n in look}
        cells_ = sorted(v for c, r, v in changed_set if c == co and r == ref)
        rules = sorted({n for v in cells_ for n in names_.of(co, ref, v, scope=True)})
        named = bool(cells_) and all(names_.of(co, ref, v, scope=True) for v in cells_)
        ok, why = verdict(res, r2, set(cells_), cells_, named, ref == row["reference_date@b"])
        out.append(proof_row(co, fd, "escopo_equivalente_b3", [f"{v}@{ref}" for v in cells_], rules, res, ok, why))
    return out


def main(c):
    _bind(c)
    # guardas da cadeia, que o script não tinha (revisão do PR 75): a base registrada não é refeita, o preflight aprovado vale, escrita só nos recibos
    guard_published(c)
    approved_preflight(c)
    assert_writable(c, OUT)
    OUT.mkdir(exist_ok=True)
    cfg = json.loads((B_BASE / "config_used.json").read_text("utf8"))
    companies = sorted(set(pl.read_csv(SIDES["b"]["marcas"], infer_schema_length=0)["company_id"]) | set(pl.read_csv(SIDES["a"]["marcas"], infer_schema_length=0)["company_id"]))
    names_ = Names(companies)
    summary = {}
    rows = revisions(cfg, names_, summary) + ttm(names_, summary) + jump(cfg, summary) + scope(names_, summary)
    schema = {"company_id": pl.String, "formation_date": pl.String, "marca": pl.String, "celulas_que_decidem": pl.String, "regras": pl.String,
              "recalculo": pl.String, "provada": pl.Boolean, "motivo": pl.String}
    df = pl.DataFrame(rows, schema=schema)
    df.write_csv(OUT / "provas.csv")
    used = {k: v for k, v in names_.inherit_controls.items() if v[0]}
    summary["heranca"] = {"celulas_com_heranca": len(used), "controles_tiram_o_nome": sum(v[1] for v in used.values()),
                          "celulas": sorted(f"{c}|{r}|{v}" for (c, r, v) in used),
                          "ok": all(v[1] for v in used.values())}
    if not summary["heranca"]["ok"]:
        sys.exit("controle negativo da herança: um documento a mais nos operandos não tirou o nome")
    summary |= {"por_marca": {m: {"linhas": int(g.height), "provadas": int(g["provada"].sum()),
                                  "sem_prova_por_motivo": dict(g.filter(~pl.col("provada")).group_by("motivo").len().iter_rows())}
                              for (m,), g in df.group_by("marca")},
                "script": {"arquivo": Path(__file__).name, "sha256": sha(Path(__file__))},
                "entradas": {f"{s}:{k}": sha(Path(v)) for s in SIDES for k, v in SIDES[s].items() if k != "base" and Path(v).is_file()},
                "provas_csv_sha256": sha(OUT / "provas.csv")}
    (OUT / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), "utf8")
    print(json.dumps({k: summary[k] for k in summary if k != "entradas"}, ensure_ascii=False, default=str)[:5000])

