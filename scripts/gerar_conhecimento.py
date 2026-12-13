"""Gera a parte da base de conhecimento que sai dos dados: o registro único de curadoria, o manual de indicadores e um dossiê por companhia.

Executar da raiz: python scripts/gerar_conhecimento.py
Saídas:
- versionado/conhecimento/registro_curadoria.parquet: toda intervenção feita à mão ou por regra, por companhia, período, tema e evidência;
- docs/conhecimento/INDICADORES.md: catálogo e variáveis principais, com cobertura;
- docs/conhecimento/empresas/<company_id>.md e LEIA_ME.md: identidade no tempo, cobertura, indicadores, marcas e curadoria.
Falha se uma fonte faltar: um dossiê não pode omitir um tema em silêncio. Não grava data: a mesma entrada dá a mesma saída, então os textos só mudam quando os dados mudam.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.fundamentals import Fundamentals
from marketdata.fundamentals.catalog import PANEL_NOTES
from marketdata.fundamentals.reader import SHEET

RULES = Path("data/audits/v17_20261030/documentary_control_rules_v8.json")
SCOPE = Path("versionado/audits/v17_20261030/scope_policy_v17.json")
VALUES = Path("versionado/audits/didatico_v17_20261030/correcoes_valor_v17.csv")
EQUIVALENCE = Path("versionado/audits/didatico_v17_20261030/equivalencia_escopo_b3.csv")
ALERTS = Path("versionado/audits/didatico_v17_20261030/alertas_comparabilidade_v17.csv")
SUCCESSIONS = Path("versionado/audits/formacao_v17_20261030/sucessoes_liquidez_v17.csv")
RETURNS = Path("versionado/audits/formacao_v17_20261030/correcoes_retorno_v17.parquet")
CAPITALIZATION = Path("versionado/research/ff3_capitalizacao_v17_20261030/correcoes_capitalizacao_v17.csv")
COVERAGE = Path("data/exports/mestrado_didatico_v17_20261030/cobertura_empresas.parquet")
BASE = Path("versionado/exports/mestrado_didatico_v17_20261030/base_principal.parquet")
SOURCES = [RULES, SCOPE, VALUES, EQUIVALENCE, ALERTS, SUCCESSIONS, RETURNS, CAPITALIZATION, COVERAGE, BASE]
REGISTER = Path("versionado/conhecimento/registro_curadoria.parquet")
DOCS = Path("docs/conhecimento")
COLUMNS = ["tema", "tipo", "company_id", "referencia", "formacao", "variavel", "documento", "acao", "motivo", "evidencia", "disponivel_em", "fonte"]
SCHEMA = dict.fromkeys(COLUMNS, pl.String)
MARKS = {"quebra_comparabilidade": "Quebra de comparabilidade", "primeira_versao_ausente": "Primeira versão ausente", "transicao_ifrs16": "Transição do IFRS 16", "ttm_rotas_divergentes": "TTM com rotas divergentes",
         "cfo_ponte_substituida": "FCO pela ponte do documento", "capitalizacao_v17_corrigida": "Valor de mercado corrigido", "sucessao_v17": "Sucessão entre emissores", "return_extreme_review": "Retorno extremo revisado"}
THEMES = {"escala": "Escala", "escopo": "Escopo", "valor_documental": "Valor conferido em documento", "correcao_valor": "Correção de valor na base", "equivalencia_escopo": "Equivalência de escopo",
          "sucessao": "Sucessão", "retorno": "Retorno", "capitalizacao": "Valor de mercado", "alerta_comparabilidade": "Alerta de comparabilidade"}
LISTED = ("correcao_valor", "sucessao", "retorno", "capitalizacao", "alerta_comparabilidade")
MAX_LISTED = 12
RATIOS = {"ebit_margin_ttm", "ebitda_margin", "net_margin_ttm", "roe_total_ttm", "roa_ttm", "asset_turnover_ttm", "net_debt_ebitda"}
CATALOG_LIMITS = """## O que não existe aqui

O painel não tem lucro bruto, ativo e passivo circulantes, estoques, recebíveis, despesa financeira nem dividendos. Por isso não há margem bruta, liquidez corrente, capital de giro, prazos médios, cobertura de juros nem dividend yield.
"""


def flat(value):
    return value if value is None or isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def frame(rows: list) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=SCHEMA)


def from_rules() -> pl.DataFrame:
    data = json.loads(RULES.read_text("utf8"))
    rows = []
    for r in data["rules"]:
        m, category = r["match"], r.get("category") or ""
        theme = "escala" if "scale" in category else "escopo" if "scope" in category else "valor_documental"
        rows.append((theme, category, m.get("company_id"), m.get("end_date"), None, m.get("account_code"), str(m.get("document_id")), r.get("action"), r.get("reason"), r.get("source_location") or r.get("source_url"), r.get("evidence_available_date"), RULES.name))
    return pl.DataFrame(rows, schema=SCHEMA, orient="row")


def from_scope() -> pl.DataFrame:
    data = json.loads(SCOPE.read_text("utf8"))
    rows = []
    for kind in ("documented_consolidated_absence", "operand_level_individual_equivalent", "individual_for_series_consistency"):
        for e in data[kind]:
            key = e["document_key"].split("|")
            rows.append({"tema": "escopo", "tipo": kind, "company_id": key[0], "referencia": key[2], "documento": e["document_key"], "acao": "politica_de_escopo", "motivo": flat(e.get("basis") or e.get("evidence")),
                         "evidencia": flat(e.get("evidence")), "disponivel_em": e.get("evidence_available_date"), "fonte": SCOPE.name})
    return frame(rows)


def from_tables() -> list:
    values = pl.read_csv(VALUES, infer_schema_length=0)
    equivalence = pl.read_csv(EQUIVALENCE, infer_schema_length=0)
    alerts = pl.read_csv(ALERTS, infer_schema_length=0)
    successions = pl.read_csv(SUCCESSIONS, infer_schema_length=0)
    returns = pl.read_parquet(RETURNS).with_columns(pl.col("formation_date").cast(pl.String))
    capitalization = pl.read_csv(CAPITALIZATION, infer_schema_length=0)
    text = lambda v: pl.lit(v, pl.String)
    none = pl.lit(None, pl.String)
    return [
        values.select(tema=text("correcao_valor"), tipo=pl.col("action"), company_id="company_id", referencia="reference_date", formacao="formation_date", variavel="variable", documento=none, acao="action", motivo="reason", evidencia="evidence", disponivel_em="evidence_available_date", fonte=text(VALUES.name)),
        equivalence.select(tema=text("equivalencia_escopo"), tipo="regra", company_id="company_id", referencia="reference_date", formacao=none, variavel="variable", documento="documento_observacao", acao=text("equivalente"), motivo=none, evidencia="evidencia", disponivel_em="corte", fonte=text(EQUIVALENCE.name)),
        alerts.select(tema=text("alerta_comparabilidade"), tipo="origem", company_id="company_id", referencia=none, formacao="formation_date", variavel=none, documento=none, acao=text("alerta"), motivo="evento_societario", evidencia="evento_ids", disponivel_em="data_conhecimento_evento", fonte=text(ALERTS.name)),
        successions.select(tema=text("sucessao"), tipo=text("sucessao_de_liquidez"), company_id="company_id", referencia="succession_date", formacao=none, variavel=none, documento=none, acao=text("emenda"),
                           motivo=pl.concat_str(pl.col("predecessor_symbol"), text(" → "), pl.col("provider_symbol")), evidencia=pl.col("predecessor_company_id"), disponivel_em="succession_date", fonte=text(SUCCESSIONS.name)),
        returns.select(tema=text("retorno"), tipo="correction_type", company_id="company_id", referencia=none, formacao="formation_date", variavel=text("return"), documento=none, acao="correction_type", motivo="evidence", evidencia="provider_symbol", disponivel_em=none, fonte=text(RETURNS.name)),
        capitalization.select(tema=text("capitalizacao"), tipo="tipo", company_id="company_id", referencia=none, formacao="formation_date", variavel=text("market_value"), documento=none, acao="tipo", motivo="evidencia", evidencia="sha256", disponivel_em="disponibilidade", fonte=text(CAPITALIZATION.name)),
    ]


def build_register() -> pl.DataFrame:
    register = pl.concat([from_rules(), from_scope(), *[t.select(COLUMNS) for t in from_tables()]]).sort("company_id", "tema", "referencia", "formacao", "variavel", "documento", "motivo", nulls_last=True)
    REGISTER.parent.mkdir(parents=True, exist_ok=True)
    register.write_parquet(REGISTER)
    return register


def show(variable: str, value) -> str:
    """Reais em milhões, com unidade: um ativo de R$ 773 mil não pode parecer uma razão."""
    if value is None:
        return "—"
    if variable in RATIOS:
        text = f"{value:,.4f}"
    else:
        text = f"R$ {value / 1e6:,.1f} mi" if abs(value) >= 1e6 else f"R$ {value:,.0f}"
    return text.replace(",", " ").replace(".", ",")


def day(value) -> str:
    return str(value)[:10] if value else '—'


def clean(text, size=170) -> str:
    return "—" if text is None else " ".join(str(text).split()).replace("|", "/")[:size]


def indicators_page(f: Fundamentals) -> str:
    day = "2024-12-31"
    named = sorted(f.indicators.values(), key=lambda i: (i.group, i.name))
    counts = f.cross_section([i.name for i in named] + [v for v in SHEET if v in f.schema], reference=day).data
    lines = ["# Indicadores", "", f"Gerado por `scripts/gerar_conhecimento.py`. A cobertura é o número de companhias com valor em {day}. Uso: [CONSULTA.md](../operacao/CONSULTA.md). Fórmulas no código: `marketdata/fundamentals/catalog.py`.", ""]
    group = None
    for i in named:
        if i.group != group:
            group = i.group
            lines += ["", f"## {group}", "", "| Indicador | Fórmula | Definição | Unidade | Cobertura |", "|---|---|---|---|---|"]
        lines.append(f"| `{i.name}` | `{i.expression}` | {clean(i.definition, 200)} | {i.unit} | {counts[i.name].is_not_null().sum()} |")
    lines += ["", "## Variáveis principais do painel", "", "| Variável | Definição | Unidade | Cobertura |", "|---|---|---|---|"]
    notes = f.dictionary.select("variable", "formula", "unit").unique("variable")
    for v in SHEET:
        row = notes.filter(pl.col("variable") == v)
        formula, unit = (row["formula"][0], row["unit"][0]) if row.height else (None, None)
        lines.append(f"| `{v}` | {clean(formula, 170)} | {clean(unit, 40)} | {counts[v].is_not_null().sum()} |")
    notes = [f"- `{v}`: {PANEL_NOTES[v]}." for v in SHEET if v in PANEL_NOTES]
    if notes:
        lines += ["", "Notas (`PANEL_NOTES` em `catalog.py`; números, faixas e limites em [ACHADOS.md](ACHADOS.md)):", "", *notes]
    lines += ["", "## Múltiplos", "", "`multiples(data)` traz, em um fim de trimestre desde 2011-06-30: P/L (`market_value / pos(net_income_owners_ttm)`), P/VP (`market_value / pos(equity_controlling)`) e EV/EBITDA (`(market_value + net_debt_identified) / pos(ebitda_approx_ttm)`).", "", CATALOG_LIMITS]
    return "\n".join(lines)


def dossier(row: dict, f: Fundamentals, latest: dict, coverage: dict, marks: dict, curation: pl.DataFrame) -> str:
    cid = row["company_id"]
    I = f.instruments
    spans = I.intervals.filter(pl.col("company_id") == cid).group_by("ticker").agg(pl.col("valid_from").min(), pl.col("valid_to").is_null().any().alias("aberto"), pl.col("valid_to").max()).sort("valid_from", "ticker", nulls_last=True)
    lines = [f"# {clean(row['name'], 120)}", "", f"`{cid}`. Gerado por `scripts/gerar_conhecimento.py` a partir do release v17. Nome, setor e situação são os de hoje.", "",
             "| Campo | Valor |", "|---|---|", f"| CVM | {row['codigo_cvm']} |", f"| CNPJ | {row['cnpj']} |", f"| Setor | {clean(row['sector'], 90)} |", f"| Situação | {clean(row['situacao'], 90)} |"]
    if spans.height:
        lines += ["", "## Símbolos", "", "| Símbolo | Primeiro pregão | Fim |", "|---|---|---|"]
        lines += [f"| {r['ticker']} | {r['valid_from'] or '—'} | {'em aberto' if r['aberto'] else r['valid_to']} |" for r in spans.iter_rows(named=True)]
    c = coverage.get(cid) or {}
    lines += ["", "## Cobertura", "", f"- **Demonstrativos no painel:** {c.get('statement_dates') or 0}, de {day(c.get('first_statement_date'))} a {day(c.get('last_statement_date'))}.", f"- **Linhas na base didática:** {c.get('final_rows') or 0}."]
    losses = sorted(((k.removeprefix("losses_"), v) for k, v in c.items() if k.startswith("losses_") and v), key=lambda x: (-x[1], x[0]))
    if losses:
        lines.append("- **Datas perdidas, por motivo:** " + "; ".join(f"{k}: {v}" for k, v in losses[:6]) + ".")
    if c.get("review_reason"):
        lines.append(f"- **Revisão do universo:** {clean(c['review_reason'], 200)}")
    values = latest.get(cid)
    if values:
        lines += ["", f"## Último demonstrativo ({values['reference_date']})", "", "| Variável | Valor |", "|---|---|"]
        lines += [f"| `{v}` | {show(v, values.get(v))} |" for v in SHEET if v in values]
    found = marks.get(cid)
    if found:
        lines += ["", "## Marcas na base", "", "| Marca | Linhas |", "|---|---|"]
        lines += [f"| {label} | {found[k]} |" for k, label in MARKS.items() if found.get(k)]
    if curation.height:
        lines += ["", "## Curadoria", "", "| Tema | Intervenções |", "|---|---|"]
        counts = dict(curation.group_by("tema").len().iter_rows())
        lines += [f"| {label} | {counts[k]} |" for k, label in THEMES.items() if k in counts]
        for theme in LISTED:
            rows = curation.filter(pl.col("tema") == theme)
            if rows.height:
                lines += ["", f"### {THEMES[theme]}", "", "| Data | Variável | Motivo |", "|---|---|---|"]
                lines += [f"| {r['formacao'] or r['referencia'] or '—'} | {r['variavel'] or '—'} | {clean(r['motivo'])} |" for r in rows.head(MAX_LISTED).iter_rows(named=True)]
                if rows.height > MAX_LISTED:
                    lines += ["", f"Mais {rows.height - MAX_LISTED} em `registro_curadoria.parquet`."]
    return "\n".join(lines) + "\n"


def main():
    missing = [str(p) for p in SOURCES if not p.exists()]
    if missing:
        raise SystemExit(f"fontes ausentes: {missing}")
    f = Fundamentals()
    register = build_register()
    (DOCS / "INDICADORES.md").write_text(indicators_page(f), encoding="utf8")
    folder = DOCS / "empresas"
    folder.mkdir(exist_ok=True)
    companies = f.instruments.companies.sort("company_id")
    coverage = {r["company_id"]: r for r in pl.read_parquet(COVERAGE).iter_rows(named=True)}
    names = [v for v in SHEET if v in f.schema]
    latest = {r["company_id"]: r for r in f.cross_section(names).data.iter_rows(named=True)}
    base = pl.read_parquet(BASE, columns=["company_id", *MARKS])
    marks = {r["company_id"]: r for r in base.group_by("company_id").agg(pl.col(k).cast(pl.Boolean, strict=False).sum() for k in MARKS).iter_rows(named=True)}
    groups = {k[0]: v for k, v in register.group_by("company_id")}
    empty = register.head(0)
    index = ["# Dossiês por companhia", "", "Gerados por `scripts/gerar_conhecimento.py`, um por companhia do release v17.", "", "| Companhia | CVM | Setor | Linhas na base |", "|---|---|---|---|"]
    for row in companies.iter_rows(named=True):
        cid = row["company_id"]
        (folder / f"{cid}.md").write_text(dossier(row, f, latest, coverage, marks, groups.get(cid, empty)), encoding="utf8")
        index.append(f"| [{clean(row['name'], 70)}]({cid}.md) | {row['codigo_cvm']} | {clean(row['sector'], 50)} | {(coverage.get(cid) or {}).get('final_rows') or 0} |")
    (folder / "LEIA_ME.md").write_text("\n".join(index) + "\n", encoding="utf8")
    summary = {"registro": register.height, "por_tema": dict(sorted(register.group_by("tema").len().iter_rows())), "companhias_no_registro": register["company_id"].n_unique(), "companhias_fora_do_universo": sorted(set(register["company_id"].drop_nulls().to_list()) - set(companies["company_id"].to_list()))[:10], "dossies": companies.height}
    (REGISTER.parent / "resumo_registro.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
