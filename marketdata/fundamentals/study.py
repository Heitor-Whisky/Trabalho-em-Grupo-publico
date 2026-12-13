"""A research study on a frozen release, in four commands. Nothing here changes the estimation package or the base: a study is a folder with its own copy of the base, its columns and its configuration.

    python -m marketdata estudo novo accruals          # data/estudos/accruals, with estudo.json and ESPECIFICACAO.md
    python -m marketdata estudo preparar data/estudos/accruals
    python -m marketdata estudo estimar data/estudos/accruals
    python -m marketdata estudo ler data/estudos/accruals
    python -m marketdata estudo comparar pasta_antiga pasta_intermediaria pasta_nova

estudo.json declares the indicators, the sets and the family of tests. An indicator enters as a column of the base, with the rule of the base: first-reported cells with the base's corrections, null when
a cell was not known at the signal or mixes scopes, winsorized 1/99 by date with the bounds of the formation-eligible rows (core.winsor_on_population). The grid is the base configuration
cut to one sample, so the study runs in minutes.

preparar stores the sha256 of the declaration in registro.json and ler refuses a declaration changed after that: a hypothesis written after seeing the result would pass for a test.
"""
import copy
import json
import shutil
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import polars as pl

from marketdata.estimation.core import complete_column, winsor_on_population
from marketdata.estimation.run import POPULATION_COLUMNS, execute
from marketdata.fundamentals.derived import Indicator, IndicatorError, validate
from marketdata.fundamentals.reader import Fundamentals
from marketdata.fundamentals.release import QueryError, project_root
from marketdata.utils.files import compute_file_sha256, compute_text_sha256
from marketdata.utils.insumos import insumo
from marketdata.utils.paths import localizar

KEY = ["company_id", "reference_date"]
ROW = ["company_id", "formation_date"]
STUDIES = Path("data/estudos")
DECLARATION, SPECIFICATION, REGISTER, CONFIG = "estudo.json", "ESPECIFICACAO.md", "registro.json", "estimate.json"
PENDING = "PREENCHER"
RAW = "bruto"
SIGNAL = "signal_date"
DEFAULT_ROBUSTNESS = ("limites_no_conjunto", "macrossetor_data")
MARKET = "mercado"  # the reading rule of ESPECIFICACAO_V17.md: in the market set the robustness is the previous specification, which no default can name, so it is declared
ROOT = "basico"  # the population of every set of the v17 configuration: complete_basico, plus a value in each regressor of the set outside basico
RESULT_FILTER = {"amostra": "desde_2012", "winsorizacao": "1_99", "variante": "base", "dependente": "retorno"}
TEMPLATE = """# Especificação do estudo {name}

Escreva antes de estimar. `preparar` guarda o sha256 deste arquivo, e `ler` recusa a leitura se ele mudar depois.

## Pergunta

PREENCHER

## Hipóteses e sinal esperado

PREENCHER

## Amostra e dependente

Amostra desde 2012, retorno futuro winsorizado, na base fixada em `estudo.json`.

## Regra de leitura

Um coeficiente só é resultado se tiver, ao mesmo tempo: p ajustado de Benjamini-Hochberg abaixo de 5% na família, sinal e significância a 10% com a dependente bruta, e o sinal mantido nas robustezes.
"""


def new_study(name: str, root: Path = None) -> Path:
    folder = (root or project_root()) / STUDIES / name
    if folder.exists():
        raise QueryError(f"o estudo já existe: {folder}")
    folder.mkdir(parents=True)
    declaration = {"nome": name, "release": "v17", "base": insumo("v17_base_didatica"), "configuracao": "examples/estimate_v17.json", "amostra": "desde_2012", "replicas": 199,
                   "indicadores": {"exemplo_pct": {"expressao": "100 * (net_income_total_ttm - cfo_ttm) / assets_average", "definicao": "PREENCHER", "unidade": "%"}},
                   "conjuntos": {"ampliado_exemplo": {"base": "ampliado", "menos": ["cfo_assets_pct_winsor"], "mais": ["exemplo_pct_winsor"]}},
                   "familia": [{"hipotese": "H1", "conjunto": "ampliado_exemplo", "modelo": "mqo_efeito_data", "variavel": "exemplo_pct_winsor"}]}
    (folder / DECLARATION).write_text(json.dumps(declaration, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    (folder / SPECIFICATION).write_text(TEMPLATE.format(name=name), encoding="utf8")
    return folder


def read_declaration(folder: Path) -> dict:
    return json.loads((Path(folder) / DECLARATION).read_text("utf8"))


def base_treatment(root: Path, source: Path) -> tuple:
    """What the base did to its accounting cells, from its config_used.json: for each operand, the availability columns of the regressors built only from statements, the catalog of mixed-scope
    variables proven equal across scopes, and the row flags that make a regressor inconsistent (features[].inconsistent_flags), by operand. A study indicator over an operand of such a regressor
    gets the same flags: revenue_growth_period_irregular voids a growth over irregular periods in the base, and must void it in the study too."""
    used = json.loads(localizar(source / "config_used.json", root).read_text("utf8"))
    market = set(used.get("market_columns") or {})
    available, flags = {}, {}
    for feature in used["features"]:
        operands = {feature["source"], feature.get("denominator"), *feature.get("dependencies", [])} - {None}
        if not operands & market:
            for operand in operands:
                available.setdefault(operand, []).append(feature["name"] + "_available_from")
        for flag in feature.get("inconsistent_flags", []):
            for operand in operands:
                flags.setdefault(operand, set()).add(flag)
    equivalent = pl.read_csv(localizar(root / used["inputs"]["scope_equivalence"].removeprefix("../"), root), infer_schema_length=0).select(pl.col("company_id"), pl.col("reference_date").str.slice(0, 10), "variable").unique()
    return available, equivalent, {k: sorted(v) for k, v in flags.items()}


def indicator_rows(f: Fundamentals, indicator: Indicator, audited: Path, available: dict, equivalent: pl.DataFrame, flags: Optional[dict] = None) -> pl.DataFrame:
    """The indicator on each row of the base. Operands come from observacoes_auditadas, which holds the base's corrections (the panel keeps cfo_ttm before the three-level rule of v17), and from the panel
    otherwise. Known from the latest of the statement, its cells and the base's availability of the operands. Only first-reported cells: the base has no restated regressor. ``flags`` (operand -> flag
    columns of observacoes_auditadas, from base_treatment): a row with one of them true is inconsistent, as in the base."""
    validate(indicator, f.schema, f.classes)
    operands = list(indicator.operands)
    other = [o for o in operands if f.classes.get(o) != "contabil"]
    if other:
        raise IndicatorError(f"{indicator.name}: só células do primeiro divulgado entram na base: {other}")
    schema = pl.read_parquet_schema(audited)
    treated = [o for o in operands if o in schema]
    dates = sorted({c for o in operands for c in available.get(o, []) if c in schema})
    rows = pl.read_parquet(audited, columns=[*ROW, "reference_date", *treated, *dates]).with_columns(pl.col(c).cast(pl.String).str.slice(0, 10) for c in ("reference_date", *dates))
    marks = sorted({flag for o in operands for flag in (flags or {}).get(o, [])})
    missing = [m for m in marks if m not in schema]
    if missing:
        raise IndicatorError(f"{indicator.name}: marcas da base ausentes em observacoes_auditadas: {missing}")
    if marks:
        rows = rows.join(pl.read_parquet(audited, columns=[*ROW, *marks]), on=ROW, how="left", validate="1:1")
    panel = f._panel().select(*KEY, "knowledge_date", "variables_mixed_scope", *[o for o in operands if o not in treated]).collect()
    late = f.knowledge.filter(pl.col("variable").is_in(operands)).group_by(KEY).agg(pl.col("known_from").max().alias("@late"))
    mixed = (panel.select(*KEY, pl.col("variables_mixed_scope").alias("variable")).explode("variable").filter(pl.col("variable").is_in(operands)).join(equivalent, on=[*KEY, "variable"], how="anti")
             .select(KEY).unique().with_columns(pl.lit(True).alias("@misto")))
    joined = rows.join(panel, on=KEY, how="left").join(late, on=KEY, how="left").join(mixed, on=KEY, how="left")
    inconsistent = pl.any_horizontal(pl.col(m).eq(True) for m in marks).fill_null(False) if marks else pl.lit(False)
    return joined.select(*ROW, indicator.expr().alias("value"), pl.max_horizontal("knowledge_date", "@late", *dates).alias("known_from"), pl.col("@misto").fill_null(False).alias("mixed_scope"),
                         inconsistent.alias("inconsistent"))


def add_indicator(frame: pd.DataFrame, name: str, rows: pd.DataFrame) -> pd.DataFrame:
    """The indicator on the rows of ``frame``, with the flags core.winsor_on_population reads. A value is consistent unless a flag of the base marks the row (indicator_rows)."""
    rows = rows if "inconsistent" in rows else rows.assign(inconsistent=False)
    joined = frame.merge(rows.rename(columns={"value": name}), on=ROW, how="left", validate="1:1")
    known = pd.to_datetime(joined["known_from"]) <= pd.to_datetime(joined[SIGNAL])
    consistent = joined[name].notna() & ~joined["inconsistent"].eq(True)
    return joined.assign(**{f"{name}_known_at_signal": known.fillna(False), f"{name}_mixed_scope": joined["mixed_scope"].eq(True), f"{name}_components_consistent": consistent}).drop(columns=["known_from", "mixed_scope", "inconsistent"])


def _market_based(name: str, declaration: dict) -> bool:
    """Whether a set is the market set or a new set built on it."""
    seen = set()
    while name in declaration["conjuntos"] and name not in seen:
        seen.add(name)
        name = declaration["conjuntos"][name]["base"]
    return name == MARKET


def _sets(declaration: dict, cfg: dict) -> tuple:
    """The study's sets, and the sets of the configuration the family or the robustness uses. A ``base`` the configuration lacks, or a ``menos`` outside its base, is refused: a name with a
    typo would leave the regressor in and say nothing."""
    grid_sets = cfg["grid"]["sets"]
    for name, s in declaration["conjuntos"].items():
        if s["base"] not in grid_sets:
            raise QueryError(f"{name}: base {s['base']} não é conjunto da configuração ({sorted(grid_sets)})")
        missing = [c for c in s.get("menos", []) if c not in grid_sets[s["base"]]]
        if missing:
            raise QueryError(f"{name}: menos fora do conjunto {s['base']}: {missing}")
    for h in declaration["familia"]:
        if not h.get("robustez") and _market_based(h["conjunto"], declaration):
            raise QueryError(f"{h.get('hipotese', h['conjunto'])}: no mercado, a regra de leitura pede a especificação anterior como robustez; declare robustez, por exemplo "
                             '[{"variante": "base", "conjunto": "mercado_anterior", "variavel": "..."}]')
    new = {name: [c for c in grid_sets[s["base"]] if c not in s.get("menos", [])] + s["mais"] for name, s in declaration["conjuntos"].items()}
    used = {h["conjunto"] for h in declaration["familia"]} | {r["conjunto"] for h in declaration["familia"] for r in h.get("robustez", [])}
    unknown = sorted(used - set(new) - set(cfg["grid"]["sets"]))
    if unknown:
        raise QueryError(f"conjuntos desconhecidos na família: {unknown}")
    return new, sorted((used | {s["base"] for s in declaration["conjuntos"].values()}) - set(new))


def study_configuration(declaration: dict, cfg: dict) -> dict:
    """The base configuration cut to the study: one sample, retorno and bruto, the sets in use and the two robustness variants of the reading rule."""
    new, kept = _sets(declaration, cfg)
    grid, sample = cfg["grid"], declaration["amostra"]
    sets = {**{k: grid["sets"][k] for k in kept}, **new}
    only = {"sets": list(sets), "samples": [sample]}
    out = copy.deepcopy(cfg)
    out["grid"] = {**grid, "samples": {sample: grid["samples"][sample]}, "dependent": {k: grid["dependent"][k] for k in ("retorno", RAW)}, "sets": sets, "w25": False,
                   "variants": {"limites_no_conjunto": only, "macrossetor_data": {**grid["variants"]["macrossetor_data"], **only}}}
    out["grid"]["complete_columns"] = {k: v for k, v in (grid.get("complete_columns") or {}).items() if k in sets}
    for key in ("variants_set", "variants_bm"):
        out["grid"].pop(key, None)
    out["grid"]["market_set"] = "mercado" if "mercado" in sets else next(iter(sets))  # the grid reads this set even with no market variant
    family = [{k: h[k] for k in ("conjunto", "modelo", "variavel")} for h in declaration["familia"]]
    out["analyses"] = {**cfg["analyses"], "sets": list(sets), "replicas": declaration.get("replicas", 199), "fe_bootstrap": False, "company_bootstrap": False,
                       "multiple_testing": {"family": family}, "vif_periods": {sample: grid["samples"][sample]}, "main": {**cfg["analyses"]["main"], "amostra": sample}}
    out |= {"base": "base", "output": "resultado", "stages": ["grade", "analises"]}
    out.pop("same_sample", None)
    return out


def prepare(folder) -> dict:
    folder = Path(folder).resolve()
    declaration = read_declaration(folder)
    if PENDING in (folder / SPECIFICATION).read_text("utf8") or PENDING in json.dumps(declaration):
        raise QueryError(f"preencha a declaração antes de preparar: há {PENDING} em {SPECIFICATION} ou {DECLARATION}")
    f = Fundamentals(declaration["release"])
    root = f.release.root
    source = root / declaration["base"]
    cfg = json.loads((root / declaration["configuracao"]).read_text("utf8"))
    config = study_configuration(declaration, cfg)
    base = pd.read_parquet(localizar(source / "base_principal.parquet", root))
    wanted = list(dict.fromkeys(POPULATION_COLUMNS + [config["grid"].get("equity_column", "equity_total"), "reference_date", SIGNAL]))
    audited = pd.read_parquet(localizar(source / "observacoes_auditadas.parquet", root), columns=wanted)
    population = audited[audited["formation_eligible"].fillna(False).astype(bool)].copy()
    available, equivalent, flags = base_treatment(root, source)
    summary = {}
    for name, item in declaration["indicadores"].items():
        if name in base.columns:
            raise IndicatorError(f"{name} já é coluna da base")
        rows = indicator_rows(f, Indicator(name, item["expressao"], item.get("definicao", ""), item.get("unidade", "")), localizar(source / "observacoes_auditadas.parquet", root), available, equivalent, flags).to_pandas()
        base, audited, population = (add_indicator(x, name, rows) for x in (base, audited, population))
        base[f"{name}_winsor"] = winsor_on_population(base, name, population, flags=name)
        summary[name] = {"linhas_com_valor": int(base[name].notna().sum()), "linhas_admissiveis": int(base[f"{name}_winsor"].notna().sum()), "desconhecidas_no_sinal": int((base[name].notna() & ~base[f"{name}_known_at_signal"]).sum()),
                         "inconsistentes": int((base[name].notna() & ~base[f"{name}_components_consistent"]).sum())}
    new_sets, _ = _sets(declaration, cfg)
    root_set = cfg["grid"]["sets"].get(ROOT)
    for name, s in declaration["conjuntos"].items():
        if root_set is not None and complete_column(ROOT) in base.columns:  # the rule every set of the configuration follows, so a regressor taken out with menos gives its rows back
            outside = [c for c in new_sets[name] if c not in root_set]
            base[complete_column(name)] = base[complete_column(ROOT)].astype(bool) & np.isfinite(base[outside]).all(axis=1)
        else:
            parent = complete_column(s["base"], cfg["grid"].get("complete_columns"))
            base[complete_column(name)] = base[parent].astype(bool) & np.isfinite(base[s["mais"]]).all(axis=1)
    target = folder / "base"
    target.mkdir(exist_ok=True)
    base.to_parquet(target / "base_principal.parquet", index=False)
    audited.to_parquet(target / "observacoes_auditadas.parquet", index=False)
    shutil.copy2(localizar(source / "config_used.json", root), target / "config_used.json")
    (folder / CONFIG).write_text(json.dumps(config, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    register = {"release": f.release.name, "base": declaration["base"], "base_sha256": compute_file_sha256(localizar(source / "base_principal.parquet", root)), "declaracao_sha256": compute_file_sha256(folder / DECLARATION),
                "especificacao_sha256": compute_file_sha256(folder / SPECIFICATION), "indicadores": summary, "linhas": {s: int(base[complete_column(s, config["grid"].get("complete_columns"))].sum()) for s in config["grid"]["sets"]}}
    (folder / REGISTER).write_text(json.dumps(register, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    return register


def estimate(folder) -> dict:
    return execute(Path(folder).resolve() / CONFIG)


def _check_register(folder: Path) -> None:
    register = json.loads((folder / REGISTER).read_text("utf8"))
    for name, key in ((DECLARATION, "declaracao_sha256"), (SPECIFICATION, "especificacao_sha256")):
        if compute_file_sha256(folder / name) != register[key]:
            raise QueryError(f"{name} mudou depois de preparar: prepare de novo e diga isso no estudo")
    manifest_path = folder / "resultado/manifest.json"
    if not manifest_path.exists():
        raise QueryError("resultado/ não tem manifesto: estime antes de ler")
    manifest = json.loads(manifest_path.read_text("utf8"))
    same = (compute_text_sha256(folder / CONFIG) == manifest["configuration_sha256"] and compute_file_sha256(folder / "base/base_principal.parquet") in manifest["base"].values()
            and ("population_sha256" not in manifest or compute_file_sha256(folder / "base/observacoes_auditadas.parquet") == manifest["population_sha256"]))
    if not same:
        raise QueryError("estime de novo: resultado/ é de outra preparação")


def _pick(grid: pd.DataFrame, sample: str, variant: str, dependent: str, conjunto: str, model: str, variable: str) -> pd.Series:
    found = grid[(grid.amostra == sample) & (grid.winsorizacao == "1_99") & (grid.variante == variant) & (grid.dependente == dependent) & (grid.conjunto == conjunto) & (grid.modelo == model) & (grid.variavel == variable)]
    if len(found) != 1:
        raise QueryError(f"{len(found)} linhas para {sample}, {variant}, {dependent}, {conjunto}, {model}, {variable}")
    return found.iloc[0]


def _p_main(row: pd.Series) -> float:
    return row["p_t"] if row["modelo"] == "fama_macbeth" else row["p_duplo_t"]


def read_family(folder, declaration: dict = None) -> pd.DataFrame:
    """The reading rule of docs/pesquisa/ESPECIFICACAO_V17.md on the study's family: a result needs BH below 5%, the sign and 10% with the raw return, and the sign kept in every robustness."""
    folder = Path(folder).resolve()
    _check_register(folder)
    declaration = declaration or read_declaration(folder)
    sample = declaration["amostra"]
    grid = pd.read_csv(folder / "resultado/grade/dentro_da_amostra.csv")
    table = pd.read_csv(folder / "resultado/analises/tabela_principal.csv")
    rows = []
    for h in declaration["familia"]:
        conjunto, model, variable = h["conjunto"], h["modelo"], h["variavel"]
        main = table[(table.conjunto == conjunto) & (table.modelo == model) & (table.variavel == variable)].iloc[0]
        sign = np.sign(main.coef)
        raw = _pick(grid, sample, "base", RAW, conjunto, model, variable)
        checks = h.get("robustez") or [{"variante": v, "conjunto": conjunto, "variavel": variable} for v in DEFAULT_ROBUSTNESS]
        kept = {f"coef_{c['variante']}_{c['conjunto']}": _pick(grid, sample, c["variante"], "retorno", c["conjunto"], model, c["variavel"]).coef for c in checks}
        passed = {"bh": main.p_bh < 0.05, "bruta": np.sign(raw.coef) == sign and _p_main(raw) < 0.10, "robustez": all(np.sign(v) == sign for v in kept.values())}
        failed = [k for k, ok in passed.items() if not ok]
        rows.append({"hipotese": h["hipotese"], "conjunto": conjunto, "modelo": model, "variavel": variable, "coef": main.coef, "t": main.t_principal, "p": main.p_principal_student, "p_bh": main.p_bh, "p_holm": main.p_holm,
                     "coef_bruta": raw.coef, "p_bruta": _p_main(raw), **kept, "n": main.n, "leitura": "resultado" if not failed else "sensivel: " + ", ".join(failed)})
    out = pd.DataFrame(rows)
    out.to_csv(folder / "leitura_familia.csv", index=False)
    return out


def _grid(folder) -> pd.DataFrame:
    folder = Path(folder)
    found = folder / "grade/dentro_da_amostra.csv"
    return pd.read_csv(found if found.exists() else folder / "resultado/grade/dentro_da_amostra.csv")


def compare_results(*folders, keep: Optional[dict] = None, sample: Optional[str] = None) -> pd.DataFrame:
    """Coefficients of the same model in two or three result folders, oldest first, and the step between each. Old specification on the old base, old specification on the new base and new specification
    on the new base separate the effect of the data from the effect of the specification, the reading of decompor_v17.py. A result missing from one folder stays out: the comparison only reads the same
    model on both sides. ``sample`` replaces the sample of the filter (desde_2012). A folder with no row left by the filter, or no model in common, is refused: an empty table would read as an answer."""
    if not 2 <= len(folders) <= 3:
        raise QueryError("comparar pede duas ou três pastas")
    keep = dict(RESULT_FILTER if keep is None else keep)
    if sample:
        keep["amostra"] = sample
    frames = []
    for position, folder in enumerate(folders):
        full = grid = _grid(folder)
        for key, value in keep.items():
            grid = grid[grid[key] == value]
        if grid.empty:
            found = {k: sorted(map(str, full[k].unique())) for k in keep if k in full}
            raise QueryError(f"{folder}: nenhuma linha com {keep}; a pasta tem {found}. Escolha a amostra com --amostra")
        frames.append(grid[["conjunto", "modelo", "variavel", "coef", "n"]].rename(columns={"coef": f"coef_{position}", "n": f"n_{position}"}))
    out = frames[0]
    for frame in frames[1:]:
        out = out.merge(frame, on=["conjunto", "modelo", "variavel"], how="inner", validate="1:1")
    if out.empty:
        raise QueryError("nenhum modelo em comum entre as pastas (conjunto, modelo e variável)")
    for position in range(1, len(folders)):
        out[f"passo_{position}"] = out[f"coef_{position}"] - out[f"coef_{position - 1}"]
    return out.sort_values(["conjunto", "modelo", "variavel"]).reset_index(drop=True)


def run(args) -> None:
    first = args.alvo[0]
    if args.acao != "comparar" and len(args.alvo) > 1:
        raise QueryError(f"estudo {args.acao} pede um alvo só")
    if args.acao == "novo":
        print(new_study(first))
    elif args.acao == "preparar":
        print(json.dumps(prepare(first), ensure_ascii=False, indent=1))
    elif args.acao == "estimar":
        print(f"{len(estimate(first)['outputs'])} arquivos em {Path(first) / 'resultado'}")
    else:
        table = read_family(first) if args.acao == "ler" else compare_results(*args.alvo, sample=getattr(args, "amostra", None))
        with pd.option_context("display.width", 200, "display.max_columns", 30, "display.max_rows", None):
            print(table.round(4).to_string())
