"""O nome da prova quando a mudança vem de um documento, e não de uma marca de regra na linhagem.

A classe ``documento_novo`` das células é da companhia inteira (release: "documentos novos ou reapresentados da companhia"), por isso sozinha não prova uma linha, como
a frase única das regras também não prova (2ª e 3ª revisões independentes da trava). Aqui a prova é o documento, ou a regra de conta, que alcança a célula exata:

- ``documento_novo:<chave>``: a linhagem nova da variável, na mesma companhia e data de referência, cita um documento que o release anterior não tinha
  (documentos.parquet dos dois releases) e que a linhagem anterior não citava;
- reapresentação: um lado tem valor e o outro está vazio por ``accounting_basis_unproven_after_restatement``, e uma versão de um documento que a célula usa (ou que um
  dos quatro trimestres dela usa; mesma espécie e data de referência) entrou neste release (``versao1:<chave>``) ou teve a própria conta corrigida por regra deste
  release (``<regra>:<rule_id>``);
- lacuna do começo da série: a lacuna passou de ``internal`` a ``leading`` (ou voltou) porque os valores anteriores da variável saíram (ou entraram), cada um com nome;
- ``demonstracao``: a linha que só existe num lado, ou que trocou de demonstração (outra referência, ou outra versão da mesma), porque a demonstração em vigor na data é ela mesma um documento novo.

O que não tem nome aqui continua sem prova.
"""
import copy
import json
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.cadeia_base.comum import PK, read_json

RESTATED = "accounting_basis_unproven_after_restatement"
GAP_STATES = {"internal", "leading"}
# a conta de cada raiz de variável que uma regra de conta pode devolver ou esvaziar
ACCOUNTS = {"net_income_total": "3.11", "net_income_owners": "3.11.01", "ebit": "3.05", "revenue": "3.01", "cfo": "6.01"}
LINEAGE = [*PK, "variable", "value", "reasons", "consolidated", "component_documents"]


def parts(key: str) -> tuple:
    """(companhia, espécie, data de referência, versão, id) de uma chave de documento."""
    company, kind, ref, version, id_ = key.split("|")
    return company, kind, ref, int(version), id_


def quarters(ref: str) -> list:
    """As quatro datas de trimestre dos doze meses que terminam em ``ref``."""
    y, m = int(ref[:4]), int(ref[5:7])
    out = []
    for back in range(0, 12, 3):
        k = y * 12 + m - 1 - back
        first = date((k + 1) // 12, (k + 1) % 12 + 1, 1)
        out.append(str(date.fromordinal(first.toordinal() - 1)))
    return out


def withdrawn(receipt: dict) -> set:
    """As versões de documento que o release tirou das entradas, com causa (versionado/live/versoes_fora.json)."""
    return set((receipt.get("versoes_fora") or {}).get("versoes") or [])


def account_rules(receipt: dict, folder: Path) -> list:
    """As regras de conta que entraram neste release: as de regras_curadas.json cujo rule_id começa por uma marca de uma regra do recibo. [(regra do release, regra)]"""
    marks = {}
    for r in receipt.get("regras") or []:
        path = folder / "regras_release" / Path(r["arquivo"]).name
        for mark in (read_json(path).get("marcas") or []) if path.exists() else []:
            marks[mark] = r["id"]
    catalog = folder / "regras_curadas.json"
    if not marks or not catalog.exists():
        return []
    prefixes = tuple(sorted(marks, key=len, reverse=True))
    out = []
    for r in json.loads(catalog.read_text("utf8"))["rules"]:
        if r.get("review_status") == "approved" and r["rule_id"].startswith(prefixes):
            out.append((next(marks[p] for p in prefixes if r["rule_id"].startswith(p)), r))
    return out


class Provas:
    """Os documentos e a linhagem dos dois releases, para as variáveis pedidas."""

    def __init__(self, sides: dict, receipt: dict, rules: list, variables, gap_variables=(), marks: dict = None):
        """``sides``: {"a"/"b": {"documentos", "linhagem", "painel"}} (caminhos); ``marks``: {(companhia, referência, variável): marcas} das fontes."""
        docs = {s: pl.read_parquet(p["documentos"], columns=["document_key"])["document_key"].to_list() for s, p in sides.items()}
        known = {s: set(v) for s, v in docs.items()}
        # um documento que só falta não prova a própria falta: o retirado vale quando está na lista com causa do recibo (versoes_fora)
        self.novos, self.saidos = known["b"] - known["a"], (known["a"] - known["b"]) & withdrawn(receipt)
        self.versao1 = {}
        for k in {*((receipt.get("versao1") or {}).get("versoes") or []), *self.novos}:
            company, kind, ref, version, _ = parts(k)
            self.versao1.setdefault((company, kind, ref), []).append((version, k))
        by_id = {(parts(k)[0], parts(k)[4]): k for v in known.values() for k in v}
        self.regras = {}
        for name, r in rules:
            m = r["match"]
            k = by_id.get((m["company_id"], str(m["document_id"])))
            if k and m["end_date"] == parts(k)[2]:  # a janela que termina na data do documento; o comparativo do ano anterior é outra célula
                self.regras.setdefault(parts(k)[:3], []).append((name, r["rule_id"], m["account_code"], m["consolidated"]))
        names = sorted(set(variables) | {v[: -len("_ttm")] + "_quarter" for v in variables if v.endswith("_ttm")})
        day = pl.col("reference_date").cast(pl.String).str.slice(0, 10)
        self._lineage = {s: pl.scan_parquet(p["linhagem"]).filter(pl.col("variable").is_in(names)).select(LINEAGE).with_columns(day).collect().partition_by(
            "company_id", as_dict=True) for s, p in sides.items()}
        self._cells, self.demonstracoes, self.lacunas = {}, {}, {}
        for s, p in sides.items():
            columns = pl.read_parquet_schema(p["painel"])
            gaps = [f"{v}__gap" for v in gap_variables if f"{v}__gap" in columns]
            for row in pl.read_parquet(p["painel"], columns=[*PK, "observation_document", *gaps]).with_columns(day).iter_rows(named=True):
                key = (s, row["company_id"], row["reference_date"])
                self.demonstracoes[key] = row["observation_document"]
                for g in gaps:
                    self.lacunas[(*key, g)] = row[g]
        self.marcas = marks or {}

    def alheias(self) -> "Provas":
        """O controle negativo: os mesmos documentos e regras, cada um atribuído à companhia seguinte."""
        companies = sorted({parts(k)[0] for k in self.novos | self.saidos} | {k[0] for k in self.versao1} | {k[0] for k in self.regras})
        move = dict(zip(companies, [*companies[1:], *companies[:1]])) if len(companies) > 1 else {c: "@alheia" for c in companies}
        swap = lambda k: "|".join([move[parts(k)[0]], *k.split("|")[1:]])
        out = copy.copy(self)
        out.novos, out.saidos = {swap(k) for k in self.novos}, {swap(k) for k in self.saidos}
        out.versao1 = {(move[k[0]], *k[1:]): [(n, swap(x)) for n, x in v] for k, v in self.versao1.items()}
        out.regras = {(move[k[0]], *k[1:]): v for k, v in self.regras.items()}
        out.marcas = {}
        return out

    def _company(self, side: str, company: str) -> dict:
        if (side, company) not in self._cells:
            f = self._lineage[side].get((company,))
            self._cells[(side, company)] = {} if f is None else {(r["reference_date"], r["variable"]): r for r in f.iter_rows(named=True)}
        return self._cells[(side, company)]

    def celula(self, side: str, company: str, ref: str, variable: str) -> dict:
        return self._company(side, company).get((ref, variable)) or {}

    def citados(self, side: str, company: str, ref: str, variable: str) -> set:
        return set(self.celula(side, company, ref, variable).get("component_documents") or [])

    def direta(self, company: str, ref: str, variable: str) -> list:
        """Os documentos que só um dos lados cita na célula e que só o release desse lado tem."""
        a, b = (self.citados(s, company, ref, variable) for s in ("a", "b"))
        return sorted([f"documento_novo:{k}" for k in (b - a) & self.novos] + [f"documento_retirado:{k}" for k in (a - b) & self.saidos])

    def reapresentacao(self, company: str, ref: str, variable: str) -> list:
        cells = [self.celula(s, company, ref, variable) for s in ("a", "b")]
        empty = [c for c in cells if c and c["value"] is None]
        if not all(cells) or len(empty) != 1 or RESTATED not in (empty[0]["reasons"] or []):
            return []
        root = variable
        used = set().union(*(self.citados(s, company, ref, variable) for s in ("a", "b")))
        for suffix in ("_ttm", "_quarter"):
            if variable.endswith(suffix):
                root = variable[: -len(suffix)]
        if variable.endswith("_ttm"):
            for q in quarters(ref):
                used |= set().union(*(self.citados(s, company, q, f"{root}_quarter") for s in ("a", "b")))
        out, scopes = set(), {c["consolidated"] for c in cells}
        for company_, kind, day, version, _ in map(parts, used):
            slot = (company_, kind, day)
            out |= {f"versao1:{k}" for n, k in self.versao1.get(slot, []) if n < version}
            out |= {f"{name}:{rule}" for name, rule, account, scope in self.regras.get(slot, []) if account == ACCOUNTS.get(root) and scope in scopes}
        return sorted(out)

    def lacuna_do_comeco(self, company: str, ref: str, variable: str) -> list:
        """A lacuna que passou de internal a leading (ou voltou): o nome de cada valor anterior que saiu (ou entrou). Um sem nome, nenhum."""
        if {self.lacunas.get((s, company, ref, f"{variable}__gap")) for s in ("a", "b")} != GAP_STATES:
            return []
        out = set()
        for day in sorted({r for s in ("a", "b") for r, v in self._company(s, company) if v == variable and r < ref}):
            filled = [self.celula(s, company, day, variable).get("value") is not None for s in ("a", "b")]
            if filled[0] == filled[1]:
                if filled[0]:  # um valor anterior nos dois lados: a lacuna não seria do começo em nenhum
                    return []
                continue
            found = set(self.marcas.get((company, day, variable)) or ()) or set(self.direta(company, day, variable)) or set(self.reapresentacao(company, day, variable))
            if not found:
                return []
            out |= found
        return sorted(out)

    def nome(self, company: str, ref: str, column: str, own, companions, known_later: str) -> tuple:
        """(nomes, origem) de uma célula de classe documento_novo que decide o teste de uma regressora; ``own``: as origens dela (para variables_known_later, só os
        documentos citados por elas valem)."""
        if column == known_later:
            found = sorted({n for v in own for n in self.direta(company, ref, v)})
            return found, "documento_da_regressora" if found else None
        variable = next((column[: -len(s)] for s in sorted(companions, key=len, reverse=True) if column.endswith(s)), column)
        for origin, find in (("documento_da_celula", self.direta), ("reapresentacao", self.reapresentacao)):
            found = find(company, ref, variable)
            if found:
                return found, origin
        if column.endswith(("__gap", "__gap_cause")):
            found = self.lacuna_do_comeco(company, ref, variable)
            if found:
                return found, "valores_anteriores"
        return [], None

    def demonstracao(self, company: str, ref_a, ref_b) -> list:
        """A demonstração em vigor mudou (ou só existe num lado) porque a do lado novo é um documento novo (ou a do antigo saiu do release)."""
        a = self.demonstracoes.get(("a", company, ref_a)) if ref_a else None
        b = self.demonstracoes.get(("b", company, ref_b)) if ref_b else None
        if a == b:
            return []
        if b in self.novos:
            return [f"documento_novo:{b}"]
        return [f"documento_retirado:{a}"] if a in self.saidos else []


def carregar(c, variables, gap_variables, marks: dict) -> Provas:
    old = c.LIVE / c.OLD_RUN_LABEL
    receipt = read_json(c.RECEIPT)
    sides = {"a": {"documentos": old / "documentos.parquet", "linhagem": old / "linhagem_pit.parquet", "painel": c.OLD_PANEL},
             "b": {"documentos": c.DOCUMENTS, "linhagem": c.LINEAGE, "painel": c.PANEL}}
    return Provas(sides, receipt, account_rules(receipt, c.CURATED_LIVE), variables, gap_variables, marks)
