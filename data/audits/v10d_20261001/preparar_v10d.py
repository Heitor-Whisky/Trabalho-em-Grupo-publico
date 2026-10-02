"""v10d: dicionários, configurações e contas candidatas (somente insumos novos; nada anterior é editado).

Executar da raiz, depois de censo_rotulos.py: python data/audits/v10d_20261001/preparar_v10d.py [--sem-contas]

- Catálogo de rótulos v2 (Capex e arrendamentos) gerado por regras explícitas sobre o censo,
  gravado como listas de nomes no dicionário (catalogo_rotulos_v2.csv registra a decisão de cada rótulo).
- Políticas opt-in decididas pelo usuário em 01/10/2026: D&A confirmada pela DFC, intangível zero por
  ausência, Capex ampliado em coluna separada, arrendamento fora da dívida zero por ausência.
- Crescimentos: no corte para EBIT, lucro e FCO; no mesmo documento (trimestre e acumulado no ano).
"""
import copy
import json
import re
import sys
from pathlib import Path

import polars as pl

from marketdata.analytics.account_labels import ACCENT_MODE, normalized_label
from marketdata.services.derived_regeneration import ENGINES
from marketdata.utils.files import atomic_write_parquet, compute_file_sha256

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
V10B = ROOT / "data/audits/v10b_20260930"
FLEX = ROOT / "data/audits/flexibilidade_fundamentos_B_20260926"
DECIDED = "Decisão do usuário no ponto de verificação da v10d (01/10/2026)"

VERBS = {"aquisicao", "aquisicoes", "adicao", "adicoes", "aplicacao", "aplicacoes", "aumento", "acrescimo", "acrescimos", "compra",
         "compras", "pagamento", "pagamentos", "desembolso", "desembolsos", "construcao", "construcoes", "desenvolvimento", "formacao"}
CONNECTORS = {"de", "do", "da", "dos", "das", "no", "na", "nos", "nas", "ao", "aos", "a", "em", "para", "o", "os", "e", "pela", "pelo",
              "por", "bens", "itens", "ativo", "ativos", "outros", "outras", "novos", "relativos", "com", "concessao", "as", "ou"}
PPE = {"imobilizado", "imobilizados", "fixo"}
INTANGIBLE = {"intangivel", "intangiveis", "software", "softwares", "licenca", "licencas", "sistemas", "uso"}
EXTENDED = {"propriedade", "propriedades", "investimento", "investimentos", "biologico", "biologicos", "contrato", "contratos",
            "contratual", "contratuais", "financeiro", "financeiros", "infraestrutura", "nao", "corrente"}
EXCLUDE = re.compile(r"venda|alienac|recebiment|baixa|resgate|dividend|juros|emprestim|mutuo|titulos|controlad|coligad|participac|"
                     r"combinacao|incorporad|fornecedor|variacao|reducao|decrescimo|liquid|arrendament|direito|adiantament|diferido|"
                     r"indenizav|caixa|usado|^outros de")


def tokens(label):
    text = re.sub(r"\(?\bnotas?\b[^)]*\)?", " ", label)
    return [t for t in re.split(r"[\s/,\-().;:]+", text) if t and not t.isdigit()]


def classify_capex(label):
    """Main capex (PPE / intangible / combined), extended scope, or None. Every token must be known."""
    if EXCLUDE.search(label):
        return None
    words = tokens(label)
    if not words:
        return None
    # "investimento(s)" only as a verb ("investimentos em ...") or inside "propriedade(s) para investimento(s)".
    if "investiment" in re.sub(r"propriedades? (para|de) investimentos?|^investimentos? (em|no|na)|/ ?investimentos? em", "", label):
        return None
    # A bare "ativo" must name the kind of asset.
    for i, word in enumerate(words):
        if word in {"ativo", "ativos"}:
            following = [w for w in words[i + 1:] if w not in {"de", "do", "da", "dos", "das"}]
            if not following or following[0] not in PPE | INTANGIBLE | EXTENDED:
                return None
    has_ppe, has_int = bool(set(words) & PPE), bool(set(words) & INTANGIBLE)
    marker = (("propriedade" in label or "propriedades" in label) and "investiment" in label) or "biologic" in label \
        or "contrat" in label or bool(re.search(r"financeiros? (da|de|das) concess", label)) or "infraestrutura" in label
    if "fixo" in words and "ativo" not in words:
        return None
    if "uso" in words and not {"licenca", "licencas"} & set(words):
        return None
    if not marker:
        # "investimento(s)" only as the leading verb ("investimentos em ativo imobilizado").
        rest = words[1:] if words[0] in {"investimento", "investimentos"} else words
        if not set(rest) <= VERBS | CONNECTORS | PPE | INTANGIBLE or not (has_ppe or has_int):
            return None
        return "capex_combined" if has_ppe and has_int else "capex_ppe" if has_ppe else "capex_intangible"
    if not set(words) <= VERBS | CONNECTORS | PPE | INTANGIBLE | EXTENDED:
        return None
    return "capex_extended_combined" if has_ppe or has_int else "capex_extended_items"


LEASE_OUTSIDE_EXCLUDE = re.compile(r"concess|servicos|condominio|provisao|multa|fornecedor|cessao|receita diferida|adiantament|"
                                   r"encargos|outorga|emprestim|debentur|variavel e outros")


def classify_lease(label):
    if not re.search(r"arrendament|arrendamentois|leasing|direito de uso|arrendamento mer", label):
        return None
    return None if LEASE_OUTSIDE_EXCLUDE.search(label) else "lease_outside"


def catalog():
    capex = pl.read_csv(OUT / "censo_capex.csv")
    lease = pl.read_csv(OUT / "censo_arrendamentos.csv")
    rows = [dict(rotulo=r["label"], exemplo=r["exemplo"], empresas=r["empresas"], documentos=r["documentos"], lista_v1=r["lista_atual"] or "",
                 lista_v2=classify_capex(r["label"]) or "") for r in capex.iter_rows(named=True)]
    rows += [dict(rotulo=r["label"], exemplo=r["exemplo"], empresas=r["empresas"], documentos=r["documentos"], lista_v1=r["lista_atual"] or "",
                  lista_v2=classify_lease(r["label"]) or "") for r in lease.iter_rows(named=True)]
    frame = pl.DataFrame(rows)
    frame.write_csv(OUT / "catalogo_rotulos_v2.csv")
    return frame


def current_dictionary(frame):
    d = json.loads((FLEX / "current_dictionary.json").read_text(encoding="utf8"))
    d["version"] += "-v10d-catalog-v2"
    c = d["components"]
    source = "capex_label_catalog_v2: censo v10d (data/audits/v10d_20261001/catalogo_rotulos_v2.csv), regras explícitas em preparar_v10d.py"
    added = {}
    for concept in ["capex_ppe", "capex_intangible", "capex_combined", "capex_extended_items", "capex_extended_combined"]:
        labels = sorted(frame.filter((pl.col("lista_v2") == concept) & (pl.col("lista_v1") != concept))["exemplo"].to_list())
        if concept not in c:
            c[concept] = copy.deepcopy(c["capex_ppe"]) | {"names": [], "source": source}
            c[concept]["sum_disjoint"] = concept == "capex_extended_items"
        known = {normalized_label(n, ACCENT_MODE) for n in c[concept]["names"]}
        new = [n for n in labels if normalized_label(n, ACCENT_MODE) not in known]
        c[concept]["names"] = c[concept]["names"] + new
        c[concept]["source"] = c[concept]["source"] + " | " + source
        added[concept] = len(new)
    for side in ["lease_inside_short", "lease_inside_long"]:
        c[side]["names"] = c[side]["names"] + ["Financiamento por Arrendamento Financeiro"]
    outside = sorted(frame.filter(pl.col("lista_v2") == "lease_outside")["exemplo"].to_list())
    known = {normalized_label(n, ACCENT_MODE) for n in c["lease_outside"]["names"]}
    new = [n for n in outside if normalized_label(n, ACCENT_MODE) not in known]
    c["lease_outside"]["names"] = c["lease_outside"]["names"] + new
    added["lease_outside"] = len(new)
    d["dda_dfc_confirmation"] = {"enabled": True, "version": "v10d-dda-dfc-confirmation-1",
        "source": DECIDED + "; DFC (método indireto) soma de volta a D&A reconhecida no resultado; na v10b, DVA = DFC em 98,6% das células já aprovadas"}
    d["capex_intangible_absence"] = {"enabled": True, "version": "v10d-capex-intangible-absence-1",
        "hypothesis": "no_intangible_capex_line_in_document_window_assumed_zero", "statements": ["DFC_MI", "DFC_MD"], "prefix": "6.02.",
        "pattern": "intang|software|licenc", "source": DECIDED}
    d["capex_extended"] = {"enabled": True, "version": "v10d-capex-extended-1", "source": DECIDED,
        "scope": "imobilizado + intangível + propriedade para investimento + ativos biológicos + ativos de contrato/financeiros da concessão",
        "absence": {"enabled": True, "version": "v10d-capex-extended-absence-1", "hypothesis": "no_extended_capex_line_in_document_window_assumed_zero",
                    "statements": ["DFC_MI", "DFC_MD"], "prefix": "6.02.",
                    "pattern": "propriedade|biologic|contrat|financeiros? (da|de|das) concess|infraestrutura|florest", "source": DECIDED}}
    d["lease_outside_absence"] = {"enabled": True, "version": "v10d-lease-outside-absence-1",
        "hypothesis": "no_lease_line_outside_debt_in_document_assumed_zero", "statements": ["BPP"], "prefix": "2.",
        "exclude_prefixes": ["2.01.04", "2.02.01"], "pattern": "arrendament|leasing|direito de uso", "source": DECIDED}
    path = OUT / "current_dictionary_v10d.json"
    path.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf8")
    return path, added


def basic_dictionary():
    d = json.loads((FLEX / "basic_dictionary.json").read_text(encoding="utf8"))
    d["version"] += "-v10d-growth"
    template = next(r for r in d["ratios"] if r["variable"] == "revenue_ttm_yoy")
    for v in ["ebit", "net_income_total", "cfo"]:
        d["ratios"].append(template | {"variable": f"{v}_ttm_yoy", "numerator": f"{v}_ttm", "denominator": f"{v}_ttm_prior_year_at_current_cutoff",
                                       "formula": f"{v}_ttm/{v}_ttm_prior_year_at_current_cutoff-1"})
    variables = ["revenue", "ebit", "net_income_total", "cfo"]
    d["same_document_growth"] = {"version": "v10d-same-document-growth-1", "variables": variables, "source": DECIDED}
    for v in variables:
        for window in ["quarter", "ytd"]:
            d["ratios"].append(template | {"variable": f"{v}_{window}_yoy_same_doc", "numerator": f"{v}_{window}_same_doc",
                "denominator": f"{v}_{window}_same_doc_prior_year", "formula": f"{v}_{window}_same_doc/{v}_{window}_same_doc_prior_year-1",
                "period": "same document: current column vs its prior-year comparative column",
                "definition_source": "v10d: same-document growth; one statement, one presentation"})
    path = OUT / "basic_dictionary_v10d.json"
    path.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf8")
    return path


def contract():
    c = json.loads((ROOT / "data/audits/v10a_20260929/dependency_contract_v10a.json").read_text(encoding="utf8"))
    c["version"] += "-v10d"
    c["cross_row_ratios"]["version"] = "cross-row-ttm-growth-20261001-v2"
    for rule in c["cross_row_ratios"]["rules"]:
        rule.setdefault("at_cutoff_variable", rule["numerator"] + "_yoy")
    path = OUT / "dependency_contract_v10d.json"
    path.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf8")
    return path


def stage_configs(dictionaries):
    out = {}
    for stage in ["basic", "legacy", "current"]:
        cfg = json.loads((V10B / f"{stage}_config_v10b.json").read_text(encoding="utf8"))
        if stage in dictionaries:
            cfg["dictionary"] = str(dictionaries[stage])
        path = OUT / f"{stage}_config_v10d.json"
        path.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf8")
        out[stage] = path
    return out


def candidate_accounts(config_path):
    """Current stage projection with the v10d dictionary over round5 (2011+) and round12 (DFP 2010)."""
    cfg = json.loads(config_path.read_text(encoding="utf8"))
    cfg.pop("preserve_from", None)  # preservation comes from the legacy stage at regeneration time
    pieces, receipt = [], {}
    for name, source in [("round5", ROOT / "data/research/round5"), ("round12", ROOT / "data/research/round12")]:
        tmp = OUT / "projecao" / f"current_{name}_config.json"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(cfg | {"input": str(source), "output": str(OUT / "projecao" / f"current_{name}")}, ensure_ascii=False), encoding="utf8")
        cache, _ = ENGINES["conventions"](tmp).prepare()
        pieces.append(cache)
        receipt[name] = cache.height
    old = pl.read_parquet(V10B / "current_candidate_accounts_v10b.parquet")
    merged = pl.concat([p.select(old.columns) for p in pieces], how="vertical_relaxed").unique("canonical_id")
    missing = old.join(merged, on="canonical_id", how="anti")
    if missing.height:
        raise ValueError(f"Projeção v10d perdeu {missing.height} linhas da v10b")
    target = OUT / "current_candidate_accounts_v10d.parquet"
    atomic_write_parquet(target, merged)
    receipt.update(v10b_rows=old.height, v10d_rows=merged.height, sha256=compute_file_sha256(target))
    return target, receipt


def main():
    frame = catalog()
    current, added = current_dictionary(frame)
    basic = basic_dictionary()
    configs = stage_configs({"basic": basic, "current": current})
    receipt = {"catalog_added": added, "dictionaries": {k: str(v) for k, v in [("basic", basic), ("current", current)]},
               "contract": str(contract()), "configs": {k: str(v) for k, v in configs.items()}}
    if "--sem-contas" not in sys.argv:
        accounts, accounts_receipt = candidate_accounts(configs["current"])
        receipt["current_accounts"] = accounts_receipt
    (OUT / "preparacao_v10d.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
