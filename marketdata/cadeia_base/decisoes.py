"""Etapas das decisões da base (B3 da fase F; decisão do pesquisador de 19/12/2026, cartão "Dois passos, cada um com controle").

A cadeia faz a base nova como fez a anterior: a configuração da base anterior com os insumos do painel novo, e a trava compara as duas, célula a célula,
só pelo que o painel mudou. Uma decisão de método tomada depois da base anterior muda colunas de todas as linhas, e a trava a reprovaria. Por isso a
decisão entra num passo próprio, depois da trava e antes da cópia:

1. ``configurar-decisoes``: parte da configuração que a trava aprovou (<staging>/base/base.json) e liga as decisões da configuração da cadeia
   (``decisoes_da_base``), gravando <staging>/base_decisoes/base.json. A configuração só pode mudar nas chaves das decisões e na saída.
2. ``prepare-estimation`` (o motor) sobre ela.
3. ``conferir-decisoes``: compara a base com as decisões com a que a trava aprovou (revisão independente do PR 116). Mudam só as colunas das decisões
   (a dívida, conferida pela fórmula e pelo painel da rodada; as colunas do FCA). A elegibilidade de uma linha só muda com virada própria da dívida nela
   (estado vazio/preenchido, conhecida no sinal, escopo misto, componentes, admissível) por passo de regressora e na direção certa, ou só pela
   maturidade numa formação posterior da mesma companhia. A winsorização é recalculada pelos limites gravados, e um limite só muda em data cuja
   população mudou. A exportação do Gretl é comparada pela chave, linha a linha; os cenários, os filtros de perdas e o manifest também. Fora disso, reprova.

A cópia (``copiar``) leva a base com as decisões quando a configuração as tem, e só com a conferência aprovada.

Decisões que esta etapa sabe ligar, iguais para todas as companhias:
- ``debt_without_leases`` (B2 de 08/12/2026, PENDENCIAS 0q): ``debt_assets_pct`` sobre a dívida bruta sem arrendamento (marketdata/live/base.py).
- ``fca_situation`` (E9 de 13/12/2026): situação do emissor, situação do registro e nome do FCA vigente na formação (``quality_flags.fca_situation``),
  que o controle ``cadastro_na_data`` do quality-gate lê. Só marca: nenhuma linha sai.

A dívida sem arrendamento é variável que a base da trava não lê, e a camada da linhagem (<staging>/camadas/metadados.parquet) só traz as variáveis dela. O preparo
recusa valor do painel sem o mesmo valor na linhagem, então este passo grava a camada própria, <staging>/base_decisoes/metadados.parquet: as linhas da outra mais as
da dívida nova, lidas da linhagem publicada da rodada (29/12/2026, ensaio da base). As marcas, as revisões conhecidas e a equivalência de escopo não a usam: a
equivalência e as revisões só tratam de contas de resultado e de fluxo.

Os textos do dicionário entram no mesmo passo (24/12/2026): a base herda os textos da anterior pela configuração, e uma regra nova os deixa velhos.
``textos_do_dicionario`` na configuração da cadeia é o JSON versionado dos textos (marketdata/live/dictionary_texts.py, bloco ``base``). Só o dicionário
muda, e a conferência o compara entrada por entrada: texto que muda fora do arquivo e das decisões reprova.
"""
import json

import polars as pl

from marketdata.cadeia_base.comum import approved, assert_writable, exact_differs, guard_published, identity, modules, read_json, real, sha, write_json

IDENTITY = ("comum", "config", "decisoes")
DECISOES = ("debt_without_leases", "fca_situation")
FCA_COLUMNS = ("situacao_emissor_fca_na_data", "situacao_registro_fca_na_data", "nome_fca_na_data")
DEBT, DEBT_OLD, DEBT_NEW = "debt_assets_pct", "financial_debt_identified", "gross_debt_without_leases"
# o estado da dívida numa linha: uma "virada própria" é mudança em qualquer um (revisão do PR 116, A2)
STATE = ("_known_at_signal", "_mixed_scope", "_components_consistent", "_admissible")
# colunas da elegibilidade e os passos de exclusão que a dívida pode mudar (marketdata/services/preparation/frame.py)
ELIGIBILITY = ("exclusion_reasons", "primary_exclusion", "included_main", "formation_eligible", "prior_eligible_formations")
REGRESSOR_STEPS = ("core_internal_gap_in_feature", "missing_or_invalid_feature", "feature_not_known_at_signal", "mixed_scope_feature", "invalid_denominator",
                   "inconsistent_feature_components")
MATURITY_STEPS = ("insufficient_prior_history",)
MODEL = ("model_available_from", "model_all_known_at_signal", "model_any_mixed_scope")
COMPANY_COUNTS = ("company_rows_main", "company_rows_common")
TEXTS = "textos_do_dicionario"
TEXT_FIELDS = ("definition", "formula", "unit", "limitation")
KEY = ["company_id", "formation_date"]
LINEAGE_FILE = "metadados.parquet"
TOLERANCE = 1e-9


def ligadas(c) -> list:
    """As decisões ligadas na configuração da cadeia (``decisoes_da_base``: {nome: true|false}). Nome desconhecido ou valor que não seja booleano para:
    "true" em texto ou 1 desligariam a decisão em silêncio (revisão do PR 116, A5)."""
    raw = c.raw.get("decisoes_da_base") or {}
    unknown = sorted(set(raw) - set(DECISOES))
    if unknown:
        raise SystemExit(f"decisoes_da_base com decisão que a cadeia não sabe ligar: {unknown} (conhecidas: {list(DECISOES)})")
    wrong = sorted(k for k, v in raw.items() if not isinstance(v, bool))
    if wrong:
        raise SystemExit(f"decisoes_da_base aceita só true ou false: {wrong}")
    on = [d for d in DECISOES if raw.get(d) is True]
    if c.raw.get(TEXTS) and not on:
        raise SystemExit(f"{TEXTS} entra no passo das decisões da base: sem decisoes_da_base ligada os textos não seriam usados")
    return on


def texts_file(c):
    """O JSON dos textos novos do dicionário (``textos_do_dicionario``), ou None."""
    return c.path(c.raw[TEXTS]) if c.raw.get(TEXTS) else None


def read_texts(path) -> dict:
    from marketdata.live import dictionary_texts

    try:
        return dictionary_texts.read(path, "base")
    except dictionary_texts.TextError as e:
        raise SystemExit(f"{TEXTS}: {e}")


def with_texts(cfg: dict, texts: dict, known: set, columns: set) -> dict:
    """``cfg`` com os textos novos: ``substitui`` em ``dictionary_overrides``, campo a campo; ``acrescenta`` como entrada de ``dictionary`` (ou também em ``dictionary_overrides``, se a
    base de origem já a documentou sozinha), e ``retira`` tira a entrada dela. ``known`` são as variáveis do dicionário da base de origem e ``columns`` as colunas que a base nova terá: só se troca o texto de quem está
    no dicionário, só se acrescenta coluna da base, e só se retira entrada sem coluna."""
    out = json.loads(json.dumps(cfg))
    known = known | {d["variable"] for d in out.get("dictionary") or []}
    problems = {"substitui_fora_do_dicionario": sorted(set(texts["substitui"]) - known),
                "acrescenta_sem_coluna": sorted(set(texts["acrescenta"]) - columns),
                "acrescenta_sem_definicao_ou_unidade": sorted(v for v, f in texts["acrescenta"].items() if not f.get("definition") or not f.get("unit")),
                "campo_desconhecido": sorted({k for t in ("acrescenta", "substitui") for f in texts[t].values() for k in f} - set(TEXT_FIELDS)),
                "retira_de_coluna_da_base": sorted(set(texts["retira"]) & columns)}
    if any(problems.values()):
        raise SystemExit(f"{TEXTS}: {json.dumps({k: v for k, v in problems.items() if v}, ensure_ascii=False)}")
    if texts["retira"]:
        out["dictionary"] = [d for d in out.get("dictionary") or [] if d["variable"] not in texts["retira"]]
        if out.get("dictionary_overrides"):
            out["dictionary_overrides"] = {k: v for k, v in out["dictionary_overrides"].items() if k not in texts["retira"]}
    for name, fields in [*texts["substitui"].items(), *((n, f) for n, f in texts["acrescenta"].items() if n in known)]:
        out.setdefault("dictionary_overrides", {}).setdefault(name, {}).update(fields)
    for name, fields in ((n, f) for n, f in texts["acrescenta"].items() if n not in known):
        out.setdefault("dictionary", []).append({"variable": name, **{k: fields.get(k, "") for k in TEXT_FIELDS}, "gretl_name": ""})
    return out


def folder(c):
    return c.BASE_STAGING / "base_decisoes"


def apply(cfg: dict, decisions: list) -> dict:
    """A configuração ``cfg`` com as decisões ligadas."""
    from marketdata.live.base import debt_without_leases

    out = json.loads(json.dumps(cfg))
    if "debt_without_leases" in decisions:
        try:
            out = debt_without_leases(out)
        except ValueError as e:  # revisão do PR 116, M1: variável ausente ou já trocada (base que herdou a decisão)
            raise SystemExit(f"debt_without_leases: {e}")
    if "fca_situation" in decisions:
        if not (out.get("inputs") or {}).get("fca_archives"):
            raise SystemExit("fca_situation pede inputs.fca_archives na configuração da base (os FCAs que fca_sector já lê)")
        if (out.get("quality_flags") or {}).get("fca_situation"):
            raise SystemExit("fca_situation já está ligada na configuração aprovada pela trava: a decisão não entra de novo")
        out.setdefault("quality_flags", {})["fca_situation"] = True
    return out


def own_lineage(c, cfg: dict, new: dict) -> pl.DataFrame:
    """A linhagem da base com as decisões: a que ``cfg`` lê, linha a linha, mais a das variáveis que só ``new`` lê, da linhagem publicada da rodada (``c.LINEAGE``).
    None quando ``new`` não lê variável nova; variável nova que não é a da decisão para."""
    from marketdata.live import base

    added = sorted(set(base.lineage_variables(new)) - set(base.lineage_variables(cfg)))
    if not added:
        return None
    if added != [DEBT_NEW]:
        raise SystemExit(f"as decisões leem variável que não é a delas: {added}")
    before = pl.read_parquet(real(cfg["inputs"]["lineage"]))
    if before.filter(pl.col("variable") == DEBT_NEW).height:
        raise SystemExit(f"a linhagem que a trava leu já traz {DEBT_NEW}: a decisão não entra de novo")
    return pl.concat([before, base.lineage(c.LINEAGE, added).select(before.columns).cast(before.schema)]).sort(base.LINEAGE_KEY)


def other_inputs_changed(before: dict, after: dict) -> list:
    """Os insumos, fora a linhagem, que diferem entre as duas configurações."""
    a, b = ({k: v for k, v in (cfg.get("inputs") or {}).items() if k != "lineage"} for cfg in (before, after))
    return changed_keys(a, b)


def changed_keys(before: dict, after: dict) -> list:
    return sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))


def other_features_changed(before: dict, after: dict) -> bool:
    """Revisão do PR 116, M3: fora da variável da dívida, nenhuma variável de ``features`` (nem dos cenários) pode mudar."""
    def rest(cfg):
        groups = [cfg.get("features", [])] + [patch.get("features", []) for _, patch in cfg.get("sensitivity_scenarios", [])]
        return [[f for f in g if f.get("name") != DEBT] for g in groups]
    strip = lambda cfg: [[n, {k: v for k, v in patch.items() if k != "features"}] for n, patch in cfg.get("sensitivity_scenarios", [])]
    return rest(before) != rest(after) or strip(before) != strip(after)


def configurar(c):
    """Etapa ``configurar-decisoes``: <staging>/base_decisoes/base.json, da configuração que a trava aprovou, com as decisões ligadas."""
    from marketdata.cadeia_base.sinais import current

    guard_published(c)
    decisions = ligadas(c)
    if not decisions:
        raise SystemExit("a configuração da cadeia não liga decisão da base (decisoes_da_base): a cópia leva a base da trava")
    origin, recorded = current(c)  # a base da trava ou, com um passo próprio ligado, a que a conferência do último passo aprovou
    source = origin / "base.json"
    if sha(source) != recorded.get("base.json"):
        raise SystemExit("a configuração da base não é a que a trava aprovou: rode a trava de novo")
    out_dir = folder(c)
    assert_writable(c, out_dir)
    if out_dir.exists():
        raise SystemExit(f"{out_dir} já existe")
    cfg = read_json(source)
    new = apply(cfg, decisions)
    texts_path = texts_file(c)
    if texts_path:
        before = origin / "resultado"
        columns = {n for t in ("base_principal", "observacoes_auditadas") for n in pl.read_parquet_schema(before / f"{t}.parquet")}
        columns |= ({DEBT_NEW} if "debt_without_leases" in decisions else set()) | (set(FCA_COLUMNS) if "fca_situation" in decisions else set())
        new = with_texts(new, read_texts(texts_path), set(pl.read_parquet(before / "dicionario.parquet", columns=["variable"])["variable"]), columns)
    new["output"] = str((out_dir / "resultado").resolve())
    rows = own_lineage(c, cfg, new)
    layer = out_dir / LINEAGE_FILE
    if rows is not None:
        new["inputs"]["lineage"] = str(layer.resolve())
    changed = changed_keys(cfg, new)
    allowed = {"features", "sensitivity_scenarios", "quality_flags", "output", "dictionary", "dictionary_overrides"} | ({"inputs"} if rows is not None else set())
    if set(changed) - allowed or other_features_changed(cfg, new) or other_inputs_changed(cfg, new):
        raise SystemExit(f"as decisões mudaram a configuração além das chaves e da variável delas: {changed}")
    out_dir.mkdir(parents=True)
    lineage = None
    if rows is not None:
        rows.write_parquet(layer, compression="zstd")
        before = cfg["inputs"]["lineage"]
        lineage = {"antes": {"arquivo": str(before), "sha256": sha(real(before))}, "depois": {"arquivo": str(layer.resolve()), "sha256": sha(layer)},
                   "acrescentada": DEBT_NEW, "linhas": rows.filter(pl.col("variable") == DEBT_NEW).height}
    target = out_dir / "base.json"
    target.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    summary = {"tudo_ok": True, "decisoes": decisions, "textos": str(texts_path) if texts_path else None,
               "textos_sha256": sha(texts_path) if texts_path else None, "origem": str(source), "origem_sha256": sha(source), "configuracao": str(target),
               "configuracao_sha256": sha(target), "chaves_mudadas": changed, "linhagem": lineage,
               "base_da_trava_sha256": sha(origin / "resultado" / "base_principal.parquet"), "identidade": identity(c, *modules(*IDENTITY))}
    write_json(c.O / "decisoes/configuracao.json", summary)
    print(json.dumps({"configuracao": str(target), "decisoes": decisions, "chaves_mudadas": changed}, ensure_ascii=False))
    return summary


def _keyed(frame: pl.DataFrame) -> pl.DataFrame:
    return frame.with_columns(pl.col("company_id").cast(pl.String), pl.col("formation_date").cast(pl.String).str.slice(0, 10))


def _set(value) -> set:
    return set(value or [])


def is_debt(name: str) -> bool:
    return name == DEBT or name.startswith(DEBT + "_")


def _admissible(frame: pl.DataFrame, exclude_mixed: bool, name: str = DEBT) -> pl.Expr:
    """A dívida usável na estimação (preparation/winsor.admissible): a coluna _admissible quando existe, senão finita, conhecida, consistente e, com
    exclude_mixed_scope_features, sem escopo misto."""
    if name + "_admissible" in frame.columns:
        return pl.col(name + "_admissible").fill_null(False)
    ok = pl.col(name).cast(pl.Float64).is_finite().fill_null(False)
    for suffix in ("_known_at_signal", "_components_consistent"):
        if name + suffix in frame.columns:
            ok &= pl.col(name + suffix).eq(True).fill_null(False)
    if exclude_mixed and name + "_mixed_scope" in frame.columns:
        ok &= ~pl.col(name + "_mixed_scope").eq(True).fill_null(False)
    return ok


def turnings(audited_a: pl.DataFrame, audited_b: pl.DataFrame, exclude_mixed: bool) -> pl.DataFrame:
    """Por linha da formação: ``propria`` (o estado da dívida mudou: vazia ou preenchida, ou uma das colunas de STATE), ``adm_a``/``adm_b`` (a dívida
    admissível de cada lado) e ``disponibilidade`` (debt_assets_pct_available_from mudou)."""
    for name, frame in (("da trava", audited_a), ("com as decisões", audited_b)):
        if DEBT not in frame.columns:
            raise SystemExit(f"observacoes_auditadas {name} sem {DEBT}: a conferência das decisões não tem o que comparar")

    def state(frame):
        cols = [pl.col(DEBT).is_null().alias("_nulo"), _admissible(frame, exclude_mixed).alias("_adm")]
        cols += [pl.col(DEBT + s).cast(pl.String).alias("_" + s) for s in STATE if DEBT + s in frame.columns]
        cols += [pl.col(DEBT + "_available_from").cast(pl.String).alias("_disp")] if DEBT + "_available_from" in frame.columns else []
        return _keyed(frame).select(*KEY, *cols)
    a, b = state(audited_a), state(audited_b)
    j = a.join(b, on=KEY, how="inner", suffix="_b")
    shared = [c for c in a.columns if c not in KEY and c in b.columns and c != "_disp"]
    own = pl.any_horizontal(*[pl.col(c).ne_missing(pl.col(c + "_b")) for c in shared])
    disp = pl.col("_disp").ne_missing(pl.col("_disp_b")) if "_disp" in a.columns and "_disp" in b.columns else pl.lit(False)
    return j.select(*KEY, own.alias("propria"), pl.col("_adm").alias("adm_a"), pl.col("_adm_b").alias("adm_b"), disp.alias("disponibilidade"))


def eligibility(audited_a: pl.DataFrame, audited_b: pl.DataFrame, turned: pl.DataFrame) -> pl.DataFrame:
    """Por linha cuja elegibilidade mudou: a prova (A2). Na linha com virada própria, o motivo que entra ou sai é passo de regressora (ou a maturidade);
    a linha que sai da amostra perdeu a dívida admissível, a que entra a ganhou (A3). Em linha posterior da mesma companhia com virada própria provada
    antes, só a maturidade, como a trava faz com as viradas dela."""
    cols = [c for c in ELIGIBILITY if c in audited_a.columns and c in audited_b.columns]
    a, b = _keyed(audited_a.select(*KEY, *cols)), _keyed(audited_b.select(*KEY, *cols))
    j = a.join(b, on=KEY, how="inner", suffix="_b")
    changed = pl.any_horizontal(*[exact_differs(c, c + "_b", a.schema[c], b.schema[c]) for c in cols]) if cols else pl.lit(False)
    j = j.filter(changed).join(turned, on=KEY, how="left")
    rows = []
    proven_dates = {}
    for r in turned.filter(pl.col("propria")).iter_rows(named=True):
        proven_dates.setdefault(r["company_id"], []).append(r["formation_date"])
    for r in j.iter_rows(named=True):
        delta = _set(r.get("exclusion_reasons")) ^ _set(r.get("exclusion_reasons_b"))
        inc_a, inc_b = r.get("included_main"), r.get("included_main_b")
        cause = None
        if r.get("propria") and delta <= set(REGRESSOR_STEPS) | set(MATURITY_STEPS):
            if inc_a is True and inc_b is not True:
                cause = "virada_propria" if (r["adm_a"] and not r["adm_b"]) or delta <= set(MATURITY_STEPS) else None
            elif inc_a is not True and inc_b is True:
                cause = "virada_propria" if (not r["adm_a"] and r["adm_b"]) or delta <= set(MATURITY_STEPS) else None
            else:
                cause = "virada_propria"
        elif delta <= set(MATURITY_STEPS) and any(d < r["formation_date"] for d in proven_dates.get(r["company_id"], [])):
            cause = "maturidade"
        rows.append({"company_id": r["company_id"], "formation_date": r["formation_date"], "causa": cause, "sai": inc_a is True and inc_b is not True,
                     "entra": inc_a is not True and inc_b is True, "motivos": sorted(delta)})
    schema = {"company_id": pl.String, "formation_date": pl.String, "causa": pl.String, "sai": pl.Boolean, "entra": pl.Boolean, "motivos": pl.List(pl.String)}
    return pl.DataFrame(rows, schema=schema)


def winsor_check(frame: pl.DataFrame, limits: dict, by: str, na_inadmissible: bool) -> dict:
    """Revisão do PR 116, A3: cada coluna _winsor da base com as decisões é o original cortado nos limites que ela mesma gravou (limites_winsorizacao*),
    na data da linha; NA onde o original não é admissível, com na_inadmissible. ``limits``: {sufixo: frame com variable, <by>, lower, upper}."""
    out = {}
    f = frame.with_columns(pl.col(by).cast(pl.String).str.slice(0, 10).alias("_by")) if by else frame
    for suffix, table in limits.items():
        t = table.with_columns(pl.col(by).cast(pl.String).str.slice(0, 10).alias("_by")) if by else table
        for v in t["variable"].unique().to_list():
            col = v + suffix
            if col not in f.columns or v not in f.columns:
                continue
            lim = t.filter(pl.col("variable") == v).select(*(["_by"] if by else []), pl.col("lower").cast(pl.Float64).alias("_lo"), pl.col("upper").cast(pl.Float64).alias("_hi"))
            g = f.join(lim, on="_by", how="left") if by else f.join(lim, how="cross")
            x = pl.col(v).cast(pl.Float64)
            expected = pl.when(x.is_null()).then(None).otherwise(pl.min_horizontal(pl.max_horizontal(x, pl.col("_lo")), pl.col("_hi")))
            if na_inadmissible and v + "_admissible" in g.columns:
                expected = pl.when(pl.col(v + "_admissible").eq(True)).then(expected).otherwise(None)
            got = pl.col(col).cast(pl.Float64)
            bad = g.filter(~((got.is_null() & expected.is_null()) | ((got - expected).abs() <= TOLERANCE * (1 + expected.abs())).fill_null(False))).height
            if bad:
                out[col] = bad
    return out


def limits_changed(limits_a: dict, limits_b: dict, by: str, allowed_dates: set) -> dict:
    """Limites de winsorização que mudaram em data em que a população não mudou: só a dívida (cujo valor mudou) muda em qualquer data."""
    out = {}
    for suffix, b in limits_b.items():
        a = limits_a.get(suffix)
        if a is None:
            out[suffix] = "arquivo novo"
            continue
        key = ["variable"] + ([by] if by else [])
        norm = lambda t: t.select(pl.col("variable"), *([pl.col(by).cast(pl.String).str.slice(0, 10)] if by else []),
                                  pl.col("lower").cast(pl.Float64), pl.col("upper").cast(pl.Float64))
        j = norm(a).join(norm(b), on=key, how="full", coalesce=True, suffix="_b")
        moved = j.filter((pl.col("lower").ne_missing(pl.col("lower_b")) | pl.col("upper").ne_missing(pl.col("upper_b"))) & ~pl.col("variable").map_elements(is_debt, return_dtype=pl.Boolean))
        if by:
            moved = moved.filter(~pl.col(by).is_in(sorted(allowed_dates)))
        if moved.height:
            out[suffix] = moved.select(key).head(10).rows()
    return out


def corrected_panel(panel: pl.DataFrame, corrections: pl.DataFrame) -> pl.DataFrame:
    """O painel da rodada com as correções documentadas de valor que a base lê (``inputs.value_corrections``), como ``apply_value_corrections`` as aplica: toda linha
    daquele balanço recebe ``new_value``, ou fica vazia com ``na``. A base não segue o painel nessas células, e a conferência não pode cobrá-la por isso. Só as colunas do painel."""
    names = [n for n in panel.columns if n not in ("company_id", "reference_date")]
    c = corrections.filter(pl.col("variable").is_in(names))
    if not c.height:
        return panel
    if c.select(pl.struct("company_id", "reference_date", "variable").is_duplicated().any()).item():
        raise SystemExit("correção de valor repetida para a mesma companhia, data e variável")
    out = panel.with_columns(pl.col("company_id").cast(pl.String), pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    value = pl.when(pl.col("action") == "documented_value").then(pl.col("new_value").cast(pl.Float64)).alias("_novo")
    for name in names:
        mine = c.filter(pl.col("variable") == name).select(pl.col("company_id").cast(pl.String), pl.col("reference_date").cast(pl.String).str.slice(0, 10), value, pl.lit(True).alias("_tem"))
        out = out.join(mine, on=["company_id", "reference_date"], how="left", maintain_order="left").with_columns(
            pl.when(pl.col("_tem").fill_null(False)).then(pl.col("_novo")).otherwise(pl.col(name).cast(pl.Float64)).alias(name)).drop("_novo", "_tem")
    return out


def debt_value_check(frame: pl.DataFrame, panel: pl.DataFrame = None) -> dict:
    """Revisão do PR 116, A3: a dívida da base com a decisão é 100 × gross_debt_without_leases / assets, linha a linha, e as duas parcelas são as do painel
    da rodada na data de referência da linha (quando o painel é dado)."""
    need = [DEBT, DEBT_NEW, "assets"]
    missing = [c for c in need if c not in frame.columns]
    if missing:
        return {"ok": False, "colunas_ausentes": missing}
    x = frame.filter(pl.col(DEBT).is_not_null())
    expected = 100.0 * pl.col(DEBT_NEW).cast(pl.Float64) / pl.col("assets").cast(pl.Float64)
    bad = x.filter(~((pl.col(DEBT).cast(pl.Float64) - expected).abs() <= TOLERANCE * (1 + expected.abs())).fill_null(False)).height
    out = {"linhas": x.height, "fora_da_formula": bad}
    if panel is not None and "reference_date" not in frame.columns:
        return out | {"ok": False, "nota": "base sem reference_date: a dívida não pode ser casada com o painel"}
    if panel is not None:
        p = panel.select(pl.col("company_id").cast(pl.String), pl.col("reference_date").cast(pl.String).str.slice(0, 10),
                         pl.col(DEBT_NEW).cast(pl.Float64).alias("_dp"), pl.col("assets").cast(pl.Float64).alias("_ap"))
        j = x.with_columns(pl.col("company_id").cast(pl.String), pl.col("reference_date").cast(pl.String).str.slice(0, 10)).join(
            p, on=["company_id", "reference_date"], how="left")
        close = lambda a, b: ((pl.col(a).cast(pl.Float64) - pl.col(b)).abs() <= TOLERANCE * (1 + pl.col(b).abs())).fill_null(False)
        out["fora_do_painel"] = j.filter(~(close(DEBT_NEW, "_dp") & close("assets", "_ap"))).height
    out["ok"] = not bad and not out.get("fora_do_painel")
    return out


def completed(A: dict, B: dict, turned: pl.DataFrame, cfg: dict) -> dict:
    """Por conjunto de regressoras (``feature_sets``), as linhas da amostra principal que passam a ser completas ou deixam de ser, sem entrar nem sair: a prova é a
    virada própria da dívida na mesma direção (deixou de ser admissível, ou passou a ser). ``companhias`` só tem as do conjunto comum (``minimum_observation_scenarios``)
    com toda mudança provada: a contagem de linhas completas delas pode mudar. ``contagem_errada``: linhas de B em que a contagem gravada não é a recontada (as completas
    do conjunto comum e as da principal). ``marca_errada``: linhas de B em que complete_<conjunto> não é a regra do motor."""
    a, b = _keyed(A["base_principal"]), _keyed(B["base_principal"])
    common = (cfg.get("minimum_observation_scenarios") or {}).get("common_set")
    out = {"companhias": [], "conjuntos": {}, "contagem_errada": 0, "marca_errada": {}}
    for name in cfg.get("feature_sets") or {}:
        col = "complete_" + name
        if col not in a.columns or col not in b.columns:
            continue
        # a marca de B é a regra do motor (preparation/frame.prepare_frame): toda regressora do conjunto admissível
        names = cfg["feature_sets"][name]
        if set(names) <= set(b.columns):
            rule = pl.all_horizontal(*[_admissible(b, bool(cfg.get("exclude_mixed_scope_features")), n) for n in names])
            wrong = b.filter(pl.col(col).cast(pl.Boolean).fill_null(False) != rule).height
        else:
            wrong = b.height
        if wrong:
            out["marca_errada"][name] = wrong
        flag = lambda f: f.select(*KEY, pl.col(col).cast(pl.Boolean).fill_null(False).alias("_c"))
        j = flag(a).join(flag(b), on=KEY, suffix="_b").filter(pl.col("_c") != pl.col("_c_b")).join(turned, on=KEY, how="left")
        ok = pl.col("propria") & (pl.col("adm_a") == pl.col("_c")) & (pl.col("adm_b") == pl.col("_c_b"))
        proven, unproven = j.filter(ok.fill_null(False)), j.filter(~ok.fill_null(False))
        if j.height:
            out["conjuntos"][name] = {"deixam": proven.filter("_c").height, "passam": proven.filter("_c_b").height, "sem_prova": unproven.select(KEY).head(20).rows()}
        if name == common:
            out["companhias"] = sorted(set(proven["company_id"]) - set(unproven["company_id"]))
    counts = {COMPANY_COUNTS[0]: pl.len()} | ({COMPANY_COUNTS[1]: pl.col("complete_" + common).cast(pl.Boolean).fill_null(False).sum()} if common and "complete_" + common in b.columns else {})
    wrong = [rows.over("company_id").cast(pl.Int64).ne_missing(pl.col(n).cast(pl.Int64)) for n, rows in counts.items() if n in b.columns]
    out["contagem_errada"] = b.filter(pl.any_horizontal(*wrong)).height if wrong else 0
    return out


def recounted(A: dict, B: dict, cfg: dict, proof: dict) -> dict:
    """{cenário: [contagem de A, contagem de B]} pelas linhas completas das duas amostras principais, para os cenários que as contam sem que a linha saia da principal:
    ``minimo_k_obs``, ``minimo_k_obs_comum`` e o que exige um conjunto de regressoras inteiro (as ``features`` obrigatórias do remendo iguais a um dos ``feature_sets``; nele vale a diferença, porque
    a chamada do cenário pode ter outras exclusões). Conjunto com linha sem prova não entra."""
    a, b = A["base_principal"], B["base_principal"]
    minimum, out = cfg.get("minimum_observation_scenarios") or {}, {}
    sound = lambda name: "complete_" + name in a.columns and "complete_" + name in b.columns and not (proof["conjuntos"].get(name) or {}).get("sem_prova")
    full = lambda f, name: pl.col("complete_" + name).cast(pl.Boolean).fill_null(False)
    if all(COMPANY_COUNTS[0] in f.columns for f in (a, b)) and not proof["contagem_errada"]:
        for k in minimum.get("thresholds") or []:
            out[f"minimo_{k}_obs"] = [f.filter(pl.col(COMPANY_COUNTS[0]) >= k).height for f in (a, b)]
    common = minimum.get("common_set")
    if common and sound(common) and all(COMPANY_COUNTS[1] in f.columns for f in (a, b)) and not proof["contagem_errada"]:
        for k in minimum.get("thresholds") or []:
            out[f"minimo_{k}_obs_comum"] = [f.filter(full(f, common) & (pl.col(COMPANY_COUNTS[1]) >= k)).height for f in (a, b)]
    for label, patch in cfg.get("sensitivity_scenarios") or []:
        if set(patch) != {"features"}:
            continue
        names = {f["name"] for f in patch["features"] if f.get("required", True)}  # o preparo só exige essas (preparation/frame.py)
        for name, wanted in (cfg.get("feature_sets") or {}).items():
            if set(wanted) == names and sound(name):
                out[label] = [f.filter(full(f, name)).height for f in (a, b)]
    return out


def columns_check(a: pl.DataFrame, b: pl.DataFrame, decisions: list, proof: dict) -> dict:
    """Colunas e linhas de uma tabela da base (base_principal ou observacoes_auditadas) contra a da trava. ``proof``: as linhas com elegibilidade provada,
    as com virada própria, as com a disponibilidade da dívida mudada e as companhias com virada que mudou a amostra."""
    debt, fca = "debt_without_leases" in decisions, "fca_situation" in decisions
    a, b = _keyed(a), _keyed(b)
    allowed_new = ({DEBT_NEW} if debt else set()) | (set(FCA_COLUMNS) if fca else set())
    allowed_gone = {DEBT_OLD} if debt else set()
    gone = sorted(set(a.columns) - set(b.columns))
    new = sorted(set(b.columns) - set(a.columns))
    left = a.join(b.select(KEY), on=KEY, how="anti").select(KEY)
    entered = b.join(a.select(KEY), on=KEY, how="anti").select(KEY)
    moved_ok = proof["elegibilidade"].filter(pl.col("causa").is_not_null())
    unproven = pl.concat([left, entered]).join(moved_ok.select(KEY), on=KEY, how="anti")
    joined = a.join(b, on=KEY, suffix="__b")
    by_rows = {"elegibilidade": moved_ok.select(KEY), "propria": proof["viradas"].filter(pl.col("propria")).select(KEY),
               "modelo": proof["viradas"].filter(pl.col("disponibilidade")).select(KEY)}
    diffs, bad = {}, {}
    for n in (c for c in a.columns if c in b.columns and c not in KEY):
        rows = joined.filter(exact_differs(n, n + "__b", a.schema[n], b.schema[n])).select(KEY)
        if not rows.height:
            continue
        diffs[n] = rows.height
        if (debt and is_debt(n)) or n in allowed_new or n in proof.get("winsor_recalculadas", ()):
            continue  # a dívida pela fórmula e pelo painel; a winsorização recalculada pelos limites gravados (winsor_check e limits_changed)
        if n in ELIGIBILITY or n.startswith("complete_"):
            scope = by_rows["propria"] if n.startswith("complete_") else by_rows["elegibilidade"]
        elif n in MODEL:
            scope = by_rows["modelo"]
        elif n in COMPANY_COUNTS:
            also = proof.get("companhias_completas", []) if n == COMPANY_COUNTS[1] else []
            scope = rows.filter(pl.col("company_id").is_in([*proof["companhias"], *also]))
        else:
            bad[n] = rows.height
            continue
        outside = rows.join(scope, on=KEY, how="anti").height
        if outside:
            bad[n] = outside
    ok = not ((set(gone) - allowed_gone) or (set(new) - allowed_new) or bad or unproven.height)
    return {"tudo_ok": ok, "colunas_retiradas": gone, "colunas_novas": new, "colunas_novas_fora_das_decisoes": sorted(set(new) - allowed_new),
            "colunas_retiradas_fora_das_decisoes": sorted(set(gone) - allowed_gone),
            "linhas": {"antes": a.height, "depois": b.height, "sairam": left.height, "entraram": entered.height,
                       "sem_prova": [list(r) for r in unproven.head(20).rows()], "sem_prova_total": unproven.height},
            "colunas_mudadas": diffs, "colunas_mudadas_fora_das_decisoes": bad}


def compare(sides: dict, decisions: list, cfg: dict, panel: pl.DataFrame = None, lineage: dict = None) -> dict:
    """A base com as decisões contra a da trava. ``sides``: {"a"|"b": {"base_principal", "observacoes_auditadas", "limites" ({sufixo: frame}),
    opcionais "base_gretl", "sensibilidade", "filtros_perdas", "manifest"}}; ``cfg`` a configuração com as decisões; ``lineage``, a troca da linhagem que
    configurar-decisoes registrou."""
    A, B = sides["a"], sides["b"]
    w = cfg.get("winsorization") or {}
    by = w.get("by")
    turned = turnings(A["observacoes_auditadas"], B["observacoes_auditadas"], bool(cfg.get("exclude_mixed_scope_features")))
    elig = eligibility(A["observacoes_auditadas"], B["observacoes_auditadas"], turned)
    proven = elig.filter(pl.col("causa").is_not_null())
    companies = sorted(set(proven.filter(pl.col("sai") | pl.col("entra"))["company_id"].to_list()))
    recalculated = {v + suffix for suffix, t in B["limites"].items() for v in t["variable"].unique().to_list()}
    full = completed(A, B, turned, cfg)
    proof = {"viradas": turned, "elegibilidade": elig, "companhias": companies, "winsor_recalculadas": recalculated, "companhias_completas": full["companhias"]}
    out = {"viradas_proprias": turned.filter(pl.col("propria")).height,
           "elegibilidade": {"mudou": elig.height, "provada": proven.height, "por_causa": dict(proven.group_by("causa").len().iter_rows()),
                             "sem_prova": [list(r) for r in elig.filter(pl.col("causa").is_null()).select(*KEY, "motivos").head(20).rows()]},
           "tabelas": {name: columns_check(A[name], B[name], decisions, proof) for name in ("base_principal", "observacoes_auditadas")},
           "completas": full}
    keyed = lambda f: _keyed(f) if by else f
    dates = set()
    if by:
        for r in proven.iter_rows(named=True):
            match = _keyed(B["observacoes_auditadas"]).filter((pl.col("company_id") == r["company_id"]) & (pl.col("formation_date") == r["formation_date"]))
            if by in match.columns and match.height:
                dates.add(str(match[by][0])[:10])
    out["winsorizacao"] = {"fora_dos_limites": winsor_check(keyed(B["base_principal"]), B["limites"], by, bool(w.get("na_inadmissible"))),
                           "limites_mudados_sem_populacao": limits_changed(A["limites"], B["limites"], by, dates)}
    out["divida"] = debt_value_check(B["base_principal"], panel) if "debt_without_leases" in decisions else {"ok": True}
    out["gretl"] = gretl_check(A, B, out["tabelas"]["base_principal"], cfg)
    out["sensibilidade"] = scenarios_check(A, B, out["tabelas"]["base_principal"], recounted(A, B, cfg, full))
    out["manifest"] = manifest_check(A, B, lineage)
    out["tudo_ok"] = (all(t["tudo_ok"] for t in out["tabelas"].values()) and not out["elegibilidade"]["sem_prova"] and not full["contagem_errada"] and not full["marca_errada"]
                      and not out["winsorizacao"]["fora_dos_limites"] and not out["winsorizacao"]["limites_mudados_sem_populacao"]
                      and out["divida"]["ok"] and out["gretl"]["ok"] and out["sensibilidade"]["ok"] and out["manifest"]["ok"])
    return out


def gretl_check(A: dict, B: dict, main: dict, cfg: dict) -> dict:
    """Revisão do PR 116, A4 e B1 da segunda conferência: a exportação do Gretl com a altura da base principal de cada lado e, nas linhas comuns (pela
    chave company_id e formation_date com os nomes que a exportação lhes dá), só com mudança nas colunas que a base principal pôde mudar (nome da base
    pelos nomes de gretl_export.columns e GRETL_NAMES; ``<nome>_ok`` é o ``_admissible``). Exportação sem a chave só passa com as mesmas linhas."""
    if "base_gretl" not in A and "base_gretl" not in B:
        return {"ok": True, "nota": "sem base_gretl"}
    if "base_gretl" not in A or "base_gretl" not in B:
        return {"ok": False, "nota": "base_gretl só de um lado"}
    from marketdata.services.preparation.dictionary import GRETL_NAMES

    names = {**GRETL_NAMES, **((cfg.get("gretl_export") or {}).get("columns") or {})}
    back = {v: k for k, v in names.items()}
    ga, gb = A["base_gretl"], B["base_gretl"]
    heights = {"a": [ga.height, A["base_principal"].height], "b": [gb.height, B["base_principal"].height]}
    changed_ok = set(main["colunas_mudadas"]) - set(main["colunas_mudadas_fora_das_decisoes"])
    source = lambda n: back.get(n, n[:-3] + "_admissible" if n.endswith("_ok") else n)
    allowed = lambda s: s in changed_ok or is_debt(s) or s in FCA_COLUMNS or s in set(main["colunas_novas"])
    bad_new = sorted(n for n in set(gb.columns) - set(ga.columns) if not allowed(source(n)))
    gone = sorted(n for n in set(ga.columns) - set(gb.columns) if source(n) not in set(main["colunas_retiradas"]) - set(main["colunas_retiradas_fora_das_decisoes"]))
    key = [names.get(k, k) for k in KEY]
    shared = [c for c in ga.columns if c in gb.columns]
    if all(k in shared for k in key):
        norm = lambda g: g.with_columns(pl.col(key[0]).cast(pl.String), pl.col(key[1]).cast(pl.String).str.slice(0, 10))
        j = norm(ga).join(norm(gb), on=key, how="inner", suffix="__b")
        compared = j.height
    elif ga.height == gb.height:
        j = pl.concat([ga.select(shared), gb.select(shared).rename({c: c + "__b" for c in shared})], how="horizontal")
        compared = j.height
    else:
        return {"ok": False, "nota": "base_gretl sem company_id e formation_date e com outra altura: as linhas não podem ser casadas", "alturas": heights}
    bad = sorted(n for n in shared if n not in key and j.select(exact_differs(n, n + "__b", ga.schema[n], gb.schema[n]).any()).item()
                 and not allowed(source(n)))
    ok = heights["a"][0] == heights["a"][1] and heights["b"][0] == heights["b"][1] and not bad and not bad_new and not gone
    return {"ok": ok, "alturas": heights, "linhas_comparadas": compared, "colunas_fora": bad[:20], "colunas_novas_fora": bad_new, "colunas_retiradas": gone}


def dictionary_check(a: pl.DataFrame, b: pl.DataFrame, texts, decisions: list) -> dict:
    """O dicionário da base com as decisões contra o da trava: os textos do arquivo (``texts``, None sem ele) como ele diz e, fora deles e das variáveis das
    decisões, entrada por entrada, nada muda, entra ou sai. Na entrada nova, o campo que o arquivo não declara fica vazio. O texto das variáveis das decisões
    muda por elas, e ``das_decisoes`` lista o antes e o depois de cada campo (revisão do PR 203, M1 e M2)."""
    A, B = ({r["variable"]: r for r in t.iter_rows(named=True)} for t in (a, b))
    texts = texts or {"acrescenta": {}, "substitui": {}, "retira": []}
    written = {**texts["acrescenta"], **texts["substitui"]}
    own = lambda v: ("debt_without_leases" in decisions and (is_debt(v) or v == DEBT_NEW)) or ("fca_situation" in decisions and v in FCA_COLUMNS)
    text = lambda row, k: (row or {}).get(k) or ""
    by_decision = {v: {k: [text(A.get(v), k), text(B.get(v), k)] for k in (*TEXT_FIELDS, "gretl_name") if text(A.get(v), k) != text(B.get(v), k)}
                   for v in sorted(set(A) | set(B)) if own(v)}
    out = {"repetidas": sorted(set(b["variable"].filter(b["variable"].is_duplicated()).to_list())),
           "texto_fora_do_arquivo": sorted(v for v, f in written.items() if v not in B or any((B[v].get(k) or "") != t for k, t in f.items())),
           "campo_nao_declarado": sorted(v for v, f in texts["acrescenta"].items() if v in B and v not in A and any(text(B[v], k) for k in TEXT_FIELDS if k not in f)),
           "retirada_que_ficou": sorted(set(texts["retira"]) & set(B)),
           "mudou_sem_explicacao": sorted(v for v in set(A) & set(B) if not own(v)
                                          and any((A[v].get(k) or "") != (B[v].get(k) or "") for k in (*TEXT_FIELDS, "gretl_name") if k not in written.get(v, {}))),
           "entrou_sem_explicacao": sorted(v for v in set(B) - set(A) if not own(v) and v not in texts["acrescenta"]),
           "saiu_sem_explicacao": sorted(v for v in set(A) - set(B) if v not in texts["retira"])}
    return {"ok": not any(out.values()), "textos": len(written) + len(texts["retira"]), "entradas": {"antes": a.height, "depois": b.height}, **out,
            "das_decisoes": {v: f for v, f in by_decision.items() if f}}


def scenarios_check(A: dict, B: dict, main: dict, recount: dict = None) -> dict:
    """Revisão do PR 116, A4: o cenário principal com a altura da base principal; cada cenário muda de contagem no máximo pelas linhas que entraram ou
    saíram com prova, ou, no cenário que conta linhas completas (``recount``, 29/12/2026), exatamente pela recontagem das linhas; nos filtros de perdas, os passos anteriores aos de regressora iguais."""
    out = {"ok": True}
    if "sensibilidade" in A and "sensibilidade" in B:
        sa, sb = (dict(zip(t["scenario"].cast(pl.String).to_list(), t["observations"].cast(pl.Int64).to_list())) for t in (A["sensibilidade"], B["sensibilidade"]))
        moved = main["linhas"]["sairam"] + main["linhas"]["entraram"]
        over = {k: [sa.get(k), sb.get(k)] for k in set(sa) | set(sb) if sa.get(k) is None or sb.get(k) is None or abs(sa[k] - sb[k]) > moved
                or (k.startswith("minimo_") and k in (recount or {}) and [sa[k], sb[k]] != recount[k])}
        # o mínimo se reconta inteiro; no conjunto exigido vale a diferença
        exact = lambda k: k in (recount or {}) and None not in over[k] and (
            over[k] == recount[k] if k.startswith("minimo_") else over[k][1] - over[k][0] == recount[k][1] - recount[k][0])
        proven = {k: over[k] for k in sorted(over) if exact(k)}
        over = {k: v for k, v in over.items() if k not in proven}
        out |= {"principal": [sb.get("main"), B["base_principal"].height], "fora": over, "pela_recontagem": proven}
        out["ok"] = sb.get("main") == B["base_principal"].height and not over
    if "filtros_perdas" in A and "filtros_perdas" in B:
        def before(t):
            rows = t.select(pl.col("step").cast(pl.String), "removed", "remaining").rows()
            cut = next((i for i, r in enumerate(rows) if r[0] in REGRESSOR_STEPS), len(rows))
            return rows[:cut]
        same = before(A["filtros_perdas"]) == before(B["filtros_perdas"])
        out["filtros_antes_das_regressoras_iguais"] = same
        out["ok"] = out["ok"] and same
    return out


def manifest_check(A: dict, B: dict, lineage: dict = None) -> dict:
    """Revisão do PR 116, A4: o preparo das decisões roda fora da vigia; os insumos e o código que ele gravou no manifest são os da base da trava. Com a camada
    própria da linhagem (``lineage``), só ela troca: um arquivo por outro, cada um com o sha256 registrado em configurar-decisoes."""
    if "manifest" not in A or "manifest" not in B:
        return {"ok": False, "nota": "manifest ausente"}
    a, b = A["manifest"].get("inputs"), B["manifest"].get("inputs")
    if lineage is None:
        ins = a == b
    else:
        gone, new = (sorted({k: v for k, v in x.items() if y.get(k) != v}.values()) for x, y in ((a, b), (b, a)))
        ins = gone == [lineage["antes"]["sha256"]] and new == [lineage["depois"]["sha256"]]
    code = A["manifest"].get("code_sha256") == B["manifest"].get("code_sha256")
    return {"ok": ins and code, "insumos_iguais": ins, "codigo_igual": code}


def read_side(result) -> dict:
    """Os arquivos de uma base preparada que a conferência lê."""
    side = {"base_principal": pl.read_parquet(result / "base_principal.parquet"), "observacoes_auditadas": pl.read_parquet(result / "observacoes_auditadas.parquet"),
            "limites": {"_winsor" + p.stem.removeprefix("limites_winsorizacao"): pl.read_parquet(p) for p in sorted(result.glob("limites_winsorizacao*.parquet"))},
            "manifest": read_json(result / "manifest.json")}
    for name in ("base_gretl", "sensibilidade", "filtros_perdas"):
        if (result / f"{name}.parquet").exists():
            side[name] = pl.read_parquet(result / f"{name}.parquet")
    return side


def conferir(c):
    """Etapa ``conferir-decisoes``: a base com as decisões contra a da trava, arquivo por arquivo (base_principal e observacoes_auditadas)."""
    guard_published(c)
    decisions = ligadas(c)
    config = approved(c, "decisoes/configuracao.json", modules(*IDENTITY))
    target = folder(c) / "base.json"
    if sha(target) != config["configuracao_sha256"]:
        raise SystemExit("a configuração das decisões mudou depois de configurar-decisoes: rode de novo")
    from marketdata.cadeia_base.sinais import current

    result_a, result_b = current(c)[0] / "resultado", folder(c) / "resultado"
    manifest = read_json(result_b / "manifest.json")
    from marketdata.utils.files import compute_text_sha256
    if manifest.get("configuration_sha256") != compute_text_sha256(target):
        raise SystemExit("a base com as decisões foi preparada com outra configuração (configuration_sha256 do manifest)")
    trava_sha = config.get("base_da_trava_sha256")
    if trava_sha and sha(result_a / "base_principal.parquet") != trava_sha:  # revisão do PR 116, M2
        raise SystemExit("a base da trava mudou depois de configurar-decisoes: rode a trava e as decisões de novo")
    lineage = config.get("linhagem")
    cfg_a, cfg_b = read_json(current(c)[0] / "base.json"), read_json(target)
    rows = own_lineage(c, cfg_a, cfg_b)
    if (rows is None) != (lineage is None) or (rows is not None and not rows.equals(pl.read_parquet(folder(c) / LINEAGE_FILE))):
        raise SystemExit("a linhagem da base com as decisões não é a da trava mais a da dívida nova: rode configurar-decisoes de novo")
    panel = None
    if "debt_without_leases" in decisions:  # revisão do PR 116, B3 da segunda conferência: sem o painel a dívida não é conferida, e a etapa para
        need = ["company_id", "reference_date", DEBT_NEW, "assets"]
        if not c.PANEL.exists():
            raise SystemExit(f"debt_without_leases: o painel da rodada ({c.PANEL}) não existe; a dívida da base não pode ser conferida")
        missing = sorted(set(need) - set(pl.read_parquet_schema(c.PANEL)))
        if missing:
            raise SystemExit(f"debt_without_leases: o painel da rodada não tem {missing}")
        panel = pl.read_parquet(c.PANEL, columns=need)
        corrections = (read_json(target)["inputs"] or {}).get("value_corrections")
        if corrections:
            panel = corrected_panel(panel, pl.read_csv(real(corrections), infer_schema_length=0))
    texts_path = texts_file(c)
    if (sha(texts_path) if texts_path else None) != config.get("textos_sha256"):
        raise SystemExit("os textos do dicionário mudaram depois de configurar-decisoes: rode de novo")
    result = compare({"a": read_side(result_a), "b": read_side(result_b)}, decisions, cfg_b, panel, lineage)
    result["dicionario"] = dictionary_check(*(pl.read_parquet(r / "dicionario.parquet") for r in (result_a, result_b)), read_texts(texts_path) if texts_path else None, decisions)
    result["tudo_ok"] = result["tudo_ok"] and result["dicionario"]["ok"]
    shas = {n: sha(p) for n, p in ((p.relative_to(result_b).as_posix(), p) for p in sorted(result_b.rglob("*")) if p.is_file())}
    summary = {"tudo_ok": result["tudo_ok"], "decisoes": decisions, "conferencia": result, "sha256": shas | {"base.json": sha(target)},
               "painel": str(c.PANEL) if panel is not None else None, "identidade": identity(c, *modules(*IDENTITY))}
    write_json(c.O / "decisoes/conferencia.json", summary)
    print(json.dumps({"tudo_ok": summary["tudo_ok"], "viradas_proprias": result["viradas_proprias"], "elegibilidade": result["elegibilidade"],
                      "dicionario": result["dicionario"],
                      **{n: {k: f[k] for k in ("linhas", "colunas_mudadas_fora_das_decisoes", "colunas_novas")} for n, f in result["tabelas"].items()}},
                     ensure_ascii=False, default=str))
    if not summary["tudo_ok"]:
        raise SystemExit("a base com as decisões mudou além do que as decisões explicam: ver decisoes/conferencia.json")
    return summary


def approved_decisions(c) -> dict:
    """A conferência das decisões aprovada, com a identidade atual e o sha256 de cada arquivo da base com as decisões igual ao registrado."""
    summary = approved(c, "decisoes/conferencia.json", modules(*IDENTITY))
    result = folder(c) / "resultado"
    bad = [n for n, h in summary["sha256"].items() if n != "base.json" and sha(result / n) != h]
    if bad or sha(folder(c) / "base.json") != summary["sha256"].get("base.json"):
        raise SystemExit(f"a base com as decisões não é a que a conferência aprovou: {bad[:5]}")
    return summary
