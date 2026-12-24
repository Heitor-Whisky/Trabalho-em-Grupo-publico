"""Etapas do momento e dos betas pela série da B3 (fase F, F4; decisão do pesquisador de 24/12/2026, "B3 em todo mês completo"): um passo próprio, depois dos
retornos novos e antes das decisões.

O momento de 12 meses e os betas são feitos de meses. Até a base anterior, o mês saía do Yahoo e só passava à B3 com diferença acima de 5 pontos. Agora cada mês
usa a B3 quando os dois fechamentos dele estão no mesmo trecho completo da série; o Yahoo fica no resto, com as regras de antes
(``market_signals.event_corrections.b3_complete_months``). É outra causa que a dos retornos novos, e por isso outro passo: o controle daquele só aceita mudança de
sinal depois de uma janela corrigida, e aqui qualquer formação pode mudar.

1. ``configurar-sinais``: as configurações das formações A e B, em que só mudam ``inputs.signal_reference_series`` (as séries que os retornos novos leram, para a
   janela e o sinal saírem da mesma série), a chave da regra e a saída. Para se um papel da formação perde mês que a série anterior tinha.
2. ``formation`` (o motor), A e B.
3. ``conferir-formacao-sinais``: só mudam as colunas dos sinais, e todo outro arquivo da formação é idêntico. O momento é recalculado direto da série: na
   formação com os dois fechamentos (m-12 e m-1) no mesmo trecho, ele é a razão dos dois, com o rótulo ``b3_completo``; as que não são têm causa
   (``EXCEPTIONS``). Nenhuma formação perde momento ou beta que tinha. O antes e o depois de cada sinal que muda fica em sinais/mudancas_{A,B}.csv. Aprovada,
   grava as camadas (as mesmas) e a configuração da base.
4. ``prepare-estimation`` (o motor).
5. ``conferir-sinais``: contra a base de que o passo partiu, com os controles dos retornos novos (``retornos.compare``): nenhuma linha entra na amostra ou sai
   dela, e uma célula só muda se o sinal de que ela vem mudou.

Liga-se com ``"sinais_b3": true`` na configuração da cadeia, junto com ``retornos_novos``. A pasta <staging>/base_sinais tem o formato do staging de uma cadeia
(formacao/, camadas/, base/): a base seguinte a usa em ``staging_anterior``.
"""
import json
import shutil
from pathlib import Path

import polars as pl

from marketdata.cadeia_base import capitalizacao, retornos
from marketdata.cadeia_base.comum import (FORMATION_FILES, KEY, LAYER_OUTPUTS, PANEL_TABLE, absolute, approved, assert_writable, guard_published, identity, key,
                                          lookup, modules, read_json, rel, sha, write_json)
from marketdata.services.return_rules import RIGHTS_KINDS

IDENTITY = ("comum", "config", "capitalizacao", "mercado", "retornos", "sinais")
BASE_IDENTITY = (*IDENTITY, "decisoes", "mapa_colunas")
FLAG = "sinais_b3"
SERIES, OPTION, LABEL = "signal_reference_series", "b3_complete_months", "b3_completo"
SIGNAL_COLUMNS = retornos.SIGNAL_COLUMNS | {"beta_months_predecessor", "beta_months_previous_selection"}
MEASURES = ("mom_12_1", "beta_capm", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml")
MANIFEST_FIELDS = (f"config.inputs.{SERIES}", f"config.market_signals.event_corrections.{OPTION}", f"market_signals.options.event_corrections.{OPTION}",
                   "config.output", "market_signals.filled", "market_signals.factor_status_3m")
# por que um momento com os dois fechamentos no mesmo trecho não sai da série: o papel ainda não era o da companhia, ou um documento contradiz a série na janela
BEFORE_START, DOCUMENT = "antes_do_inicio_do_papel", "janela_com_documento"
EXCEPTIONS = (BEFORE_START, DOCUMENT)
TOLERANCE = 1e-9
CONTRADICTION = 0.01  # em log
SMALL = 0.01  # até aqui a mudança do sinal é contada à parte: 1 ponto do momento, 0,01 do beta


def ligada(c) -> bool:
    """Se a configuração da cadeia liga o passo (``sinais_b3``: true)."""
    raw = c.raw.get(FLAG)
    if raw is None:
        return False
    if raw is not True:
        raise SystemExit(f"{FLAG} só aceita true; sem o passo, tire a chave da configuração da cadeia")
    if not retornos.ligada(c):
        raise SystemExit(f"{FLAG} pede retornos_novos: a janela e o sinal têm de sair da mesma série da B3")
    return True


def folder(c) -> Path:
    return c.BASE_STAGING / "base_sinais"


def base_folder(c) -> Path:
    return folder(c) / "base"


def origin(c) -> dict:
    """De onde o passo parte: a base dos retornos novos."""
    root = retornos.folder(c)
    return {"formacao": root / "formacao", "camadas": root / "camadas", "base": retornos.base_folder(c)}


def result(c) -> dict:
    """De onde a cópia tira a formação e as camadas: as do último passo próprio ligado."""
    if ligada(c):
        root = folder(c)
        return {"formacao": root / "formacao", "camadas": root / "camadas", "base": base_folder(c)}
    return origin(c) if retornos.ligada(c) else retornos.origin(c)


# --- etapa 1 ----------------------------------------------------------------------------------------------------------------------------------------

def series_files(c) -> list:
    return retornos.ligada(c)["series_b3"]


def lost_months(old: pl.DataFrame, new: pl.DataFrame, symbols: list) -> pl.DataFrame:
    """(série, mês) com negócio na série de referência anterior e sem ele na nova, nos papéis da formação."""
    from marketdata.services.market_signals import b3_symbol, monthly_prices

    names = {b3_symbol(s) or s for s in symbols if s}
    a, b = (monthly_prices(f, names).select("provider_symbol", "month") for f in (old, new))
    return a.join(b, on=["provider_symbol", "month"], how="anti").sort("provider_symbol", "month")


def _digests(c) -> dict:
    return {rel(c, p): sha(p) for p in series_files(c)}


def configurar(c) -> dict:
    """Etapa 1: <staging>/base_sinais/formacao/{A,B}/formacao.json, das de origem, com a regra e as séries da B3."""
    from marketdata.services.formation_panel import load_signal_reference_series

    guard_published(c)
    if not ligada(c):
        raise SystemExit(f"a configuração da cadeia não tem {FLAG}: o momento e os betas ficam os da base anterior")
    retornos.current(c)  # a base de que o passo parte está aprovada
    source, out = origin(c), folder(c)
    assert_writable(c, out)
    if out.exists():
        raise SystemExit(f"{out} já existe")
    base_inputs = read_json(source["base"] / "resultado/manifest.json")["inputs"]
    if lookup(c, base_inputs, source["formacao"] / "B/resultado" / PANEL_TABLE) != sha(source["formacao"] / "B/resultado" / PANEL_TABLE):
        raise SystemExit("a formação B não é a que a base aprovada leu")
    series, configs, summary = load_signal_reference_series(series_files(c)), {}, {}
    for run in ("A", "B"):
        path, panel = source["formacao"] / run / "formacao.json", source["formacao"] / run / "resultado" / PANEL_TABLE
        cfg = read_json(path)
        if (cfg.get("market_signals") or {}).get("event_corrections") is None or not cfg["inputs"].get(SERIES):
            raise SystemExit(f"a formação {run} não corrige os sinais pela B3 (market_signals.event_corrections e inputs.{SERIES}): a regra não tem onde entrar")
        lost = lost_months(load_signal_reference_series([c.path(p) for p in cfg["inputs"][SERIES]]), series, pl.read_parquet(panel, columns=["provider_symbol"]).to_series().to_list())
        if lost.height:
            raise SystemExit(f"as séries da B3 perdem {lost.height} meses que a formação {run} tinha: {[list(map(str, r)) for r in lost.head(5).rows()]}")
        new = json.loads(json.dumps(cfg))
        new["inputs"][SERIES] = [absolute(c, p) for p in series_files(c)]
        new["market_signals"]["event_corrections"][OPTION] = True
        new["output"] = absolute(c, out / "formacao" / run / "resultado")
        configs[run] = new
        summary[run] = {"origem": rel(c, path), "origem_sha256": sha(path), "painel_sha256": sha(panel)}
    for run, new in configs.items():
        write_json(out / "formacao" / run / "formacao.json", new)
        summary[run]["configuracao_sha256"] = sha(out / "formacao" / run / "formacao.json")
    receipt = {"tudo_ok": True, **summary, "series": _digests(c), "base_de_origem_sha256": sha(source["base"] / "resultado/base_principal.parquet"),
               "identidade": identity(c, *modules(*IDENTITY))}
    write_json(c.O / "sinais/configuracao.json", receipt)
    print(json.dumps({"series": list(receipt["series"]), "configuracoes": [str(out / "formacao" / r / "formacao.json") for r in configs]}, ensure_ascii=False))
    return receipt


def _approved_config(c) -> dict:
    config = approved(c, "sinais/configuracao.json", modules(*IDENTITY))
    if _digests(c) != config["series"]:
        raise SystemExit("as séries da B3 mudaram depois de configurar-sinais: recomece o passo")
    source = origin(c)
    if sha(source["base"] / "resultado/base_principal.parquet") != config["base_de_origem_sha256"]:
        raise SystemExit("a base de que o passo partiu mudou depois de configurar-sinais: recomece o passo")
    for run in ("A", "B"):
        if (sha(source["formacao"] / run / "resultado" / PANEL_TABLE) != config[run]["painel_sha256"]
                or sha(folder(c) / "formacao" / run / "formacao.json") != config[run]["configuracao_sha256"]):
            raise SystemExit(f"a formação {run} de origem, ou a configuração que configurar-sinais gravou, mudou: recomece o passo")
    return config


# --- etapa 3 ----------------------------------------------------------------------------------------------------------------------------------------

def month_ends(series: pl.DataFrame) -> pl.DataFrame:
    """O último pregão com negócio de cada mês de cada série: _b3, _i (o mês contado), _d, _p, _s. Escrito aqui, e não lido do motor, porque é a conferência dele."""
    d = pl.col("date").cast(pl.Date)
    return (series.filter((pl.col("volume") > 0) & (pl.col("adjusted_close") > 0)).with_columns((d.dt.year() * 12 + d.dt.month()).alias("_i")).sort("provider_symbol", "date")
            .group_by("provider_symbol", "_i", maintain_order=True).agg(d.last().alias("_d"), pl.col("adjusted_close").last().alias("_p"), pl.col("adjustment_segment").last().alias("_s"))
            .rename({"provider_symbol": "_b3"}))


def whole_momentum(panel: pl.DataFrame, series: pl.DataFrame) -> pl.DataFrame:
    """As linhas da formação cujos fechamentos de m-12 e m-1 estão no mesmo trecho da série da B3: KEY, provider_symbol, _d0, _d1 e _mom, a razão dos dois."""
    ends, day = month_ends(series), pl.col("formation_date").cast(pl.String).str.slice(0, 10).str.to_date()
    rows = panel.filter(pl.col("provider_symbol").is_not_null()).select(*KEY, "provider_symbol", (day.dt.year() * 12 + day.dt.month()).alias("_m"),
                                                                         pl.col("provider_symbol").str.replace(r"\.SA$", ".B3").alias("_b3"))
    for i, back in enumerate((12, 1)):
        rows = rows.join(ends.select("_b3", (pl.col("_i") + back).alias("_m"), *[pl.col(n).alias(f"{n}{i}") for n in ("_d", "_p", "_s")]), on=["_b3", "_m"], how="inner")
    return rows.filter(pl.col("_s0") == pl.col("_s1")).select(*KEY, "provider_symbol", "_d0", "_d1", (pl.col("_p1") / pl.col("_p0") - 1).alias("_mom")).sort(KEY)


def _series_over_windows(panel: pl.DataFrame, series: pl.DataFrame) -> pl.DataFrame:
    """As janelas corrigidas por documento, ou suspensas, em que a série da B3 é completa entre a entrada e a saída: provider_symbol, _a, _b, _r (o retorno da
    janela, vazio na suspensa), _s (o da série) e _lida (o documento foi lido: a janela está na tabela dos direitos de subscrição)."""
    w = panel.filter(pl.col("return_correction_type_3m").is_not_null() & (pl.col("return_correction_type_3m") != "b3_series")).select(
        "provider_symbol", pl.col("return_correction_evidence_3m").fill_null("").str.starts_with(RIGHTS_KINDS["direito"]).alias("_lida"), pl.col("provider_symbol").str.replace(r"\.SA$", ".B3").alias("_b3"), pl.col("entry_3m").cast(pl.Date).alias("_a"), pl.col("exit_3m").cast(pl.Date).alias("_b"),
        pl.col("return_yahoo_adj_3m").alias("_r"))
    for end in ("_a", "_b"):
        w = w.join(series.select(pl.col("provider_symbol").alias("_b3"), pl.col("date").cast(pl.Date).alias(end), pl.col("adjusted_close").alias("_p" + end),
                                 pl.col("adjustment_segment").alias("_s" + end)), on=["_b3", end], how="inner")
    return w.filter(pl.col("_s_a") == pl.col("_s_b")).select("provider_symbol", "_a", "_b", "_r", (pl.col("_p_b") / pl.col("_p_a") - 1).alias("_s"), "_lida")


def contradicted(panel: pl.DataFrame, series: pl.DataFrame) -> pl.DataFrame:
    """As janelas corrigidas por documento em que a série completa dá outro retorno (mais de 1%), e as suspensas, em que o documento diz que falta um evento
    sem valor medido: provider_symbol, _a, _b, _r, _s e _lida."""
    return _series_over_windows(panel, series).filter(pl.col("_r").is_null() | (((1 + pl.col("_s")) / (1 + pl.col("_r"))).log().abs() > CONTRADICTION))


def suspended(panel: pl.DataFrame, series: pl.DataFrame) -> pl.DataFrame:
    """As janelas suspensas em que a série é completa: a suspensão diz que falta um evento, e a série completa diz que não. O caso tem de ser lido.
    Fica de fora a janela da tabela dos direitos (``return_rules.rights_corrections``), que entra nela com o documento: a B3 não marcou o dia ex."""
    return _series_over_windows(panel, series).filter(pl.col("_r").is_null() & ~pl.col("_lida"))


def momentum_check(panel: pl.DataFrame, series: pl.DataFrame) -> dict:
    """O momento do painel contra a razão da série, linha por linha."""
    whole = whole_momentum(panel, series)
    j = whole.join(panel.select(*KEY, "mom_12_1", "mom_adjustment", pl.col("mom_start_date").cast(pl.Date), pl.col("mom_end_date").cast(pl.Date),
                                pl.col("occurrence_start").cast(pl.String).str.slice(0, 10).str.to_date(strict=False).alias("_inicio")), on=KEY, how="left")
    taken = pl.col("mom_adjustment").eq_missing(pl.lit(LABEL))
    right = ((pl.col("mom_12_1") - pl.col("_mom")).abs() <= TOLERANCE * (1 + pl.col("_mom").abs())) & (pl.col("mom_start_date") == pl.col("_d0")) & (pl.col("mom_end_date") == pl.col("_d1"))
    out = j.filter(~taken)
    windows = (out.select(*KEY, "provider_symbol", "_d0", "_d1").join(contradicted(panel, series), on="provider_symbol", how="inner")
               .filter((pl.col("_a") < pl.col("_d1")) & (pl.col("_d0") < pl.col("_b"))).sort(*KEY, "_a"))
    inside = windows.select(KEY).unique().with_columns(pl.lit(True).alias("_doc"))
    out = out.join(inside, on=KEY, how="left").with_columns(
        pl.when((pl.col("_d0") < pl.col("_inicio")).fill_null(False)).then(pl.lit(BEFORE_START)).when(pl.col("_doc").fill_null(False)).then(pl.lit(DOCUMENT)).alias("_causa"))
    labelled = panel.filter(taken).join(whole, on=KEY, how="anti")
    listed = (windows.join(out.filter(pl.col("_causa") == DOCUMENT), on=KEY, how="semi").join(out.select(*KEY, "mom_12_1", "_mom"), on=KEY, how="left"))
    paused = suspended(panel, series)
    result = {"completos": whole.height, "da_serie": j.filter(taken).height, "diferentes_da_serie": [list(r) for r in j.filter(taken & ~right.fill_null(False)).select(KEY).head(20).rows()],
              "fora_com_causa": dict(sorted(out.filter(pl.col("_causa").is_not_null()).group_by("_causa").len().iter_rows())),
              "fora_sem_causa": [list(r) for r in out.filter(pl.col("_causa").is_null()).select(KEY).head(20).rows()],
              DOCUMENT: [dict(zip((*KEY, "papel", "entrada", "saida", "retorno_do_documento", "retorno_da_serie", "momento", "momento_da_serie"), r)) for r in listed.select(
                  *[pl.col(k).cast(pl.String) for k in KEY], "provider_symbol", pl.col("_a").cast(pl.String), pl.col("_b").cast(pl.String), "_r", "_s", "mom_12_1", "_mom").rows()],
              "suspensa_com_serie_completa": [[r[0], str(r[1]), str(r[2])] for r in paused.select("provider_symbol", "_a", "_b").unique().sort("provider_symbol", "_a").rows()],
              "rotulo_sem_serie_completa": [list(r) for r in labelled.select(KEY).head(20).rows()]}
    return result | {"ok": not (result["diferentes_da_serie"] or result["fora_sem_causa"] or result["rotulo_sem_serie_completa"] or result["suspensa_com_serie_completa"])}


def changes(old: pl.DataFrame, new: pl.DataFrame) -> pl.DataFrame:
    """KEY, medida, antes, depois, rotulo_antes, rotulo_depois: cada sinal que muda."""
    label = [pl.col("mom_adjustment").cast(pl.String).alias("_l")]
    j = old.select(*KEY, *MEASURES, *label).join(new.select(*KEY, *MEASURES, *label), on=KEY, how="inner", suffix="_b")
    return pl.concat([j.filter(pl.col(n).ne_missing(pl.col(n + "_b"))).select(*KEY, pl.lit(n).alias("medida"), pl.col(n).cast(pl.Float64).alias("antes"),
                                                                              pl.col(n + "_b").cast(pl.Float64).alias("depois"), pl.col("_l").alias("rotulo_antes"), pl.col("_l_b").alias("rotulo_depois"))
                      for n in MEASURES]).sort(*KEY, "medida")


def compare_formation(old: pl.DataFrame, new: pl.DataFrame, series: pl.DataFrame) -> tuple:
    """(resumo, células mudadas, sinais que mudam) do painel da formação: só os sinais mudam, nenhum se perde e o momento completo é o da série."""
    old, new = retornos._keyed(old), retornos._keyed(new)
    out = {"colunas_iguais": old.columns == new.columns, "linhas_iguais": old.select(KEY).equals(new.select(KEY)), "fora": {}}
    if not out["colunas_iguais"] or not out["linhas_iguais"] or old.select(KEY).is_duplicated().any():
        return out | {"ok": False}, pl.DataFrame(schema={k: pl.String for k in (*KEY, "coluna")}), None
    cells = retornos.changed_cells(old, new)
    out["fora"] = dict(sorted(cells.filter(~pl.col("coluna").is_in(sorted(SIGNAL_COLUMNS))).group_by("coluna").len().iter_rows()))
    moved = changes(old, new)
    out["sinais"] = {n: {"mudam": g.height, "mudam_mais_de_0,01": ((g["depois"] - g["antes"]).abs() > SMALL).sum(), "ganham": g["antes"].is_null().sum(), "perdem": g["depois"].is_null().sum()} for (n,), g in sorted(moved.partition_by("medida", as_dict=True).items())}
    out["sinais_perdidos"] = [list(r) for r in moved.filter(pl.col("depois").is_null()).select(*KEY, "medida").head(20).rows()]
    out["momento"] = momentum_check(new, series)
    out["ok"] = not out["fora"] and not out["sinais_perdidos"] and out["momento"]["ok"]
    return out, cells, moved


def _formation_manifest(c, old: dict, new: dict, before: dict, after: dict) -> dict:
    from marketdata.cadeia_base.formacao import flat

    a, b = (flat({k: v for k, v in m.items() if k != "inputs"}) for m in (old, new))
    changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    loose = [k for k in changed if not any(k == f or k.startswith((f + ".", f + "[")) for f in MANIFEST_FIELDS)]
    ia, ib = ({key(c, k): v for k, v in m["inputs"].items()} for m in (old, new))
    ok = True
    for table, files in ((ia, before["inputs"][SERIES]), (ib, after["inputs"][SERIES])):
        for p in files:
            ok &= table.pop(key(c, p), None) == sha(p)
    return {"campos_mudados": changed, "fora_do_esperado": loose, "insumos_ok": ok and ia == ib, "ok": not loose and ok and ia == ib}


def _compare_run(c, run: str, series: pl.DataFrame) -> tuple:
    source, target = origin(c)["formacao"] / run, folder(c) / "formacao" / run
    old, new = source / "resultado", target / "resultado"
    names = [{p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file()} for d in (old, new)]
    out = {"arquivos_so_num_lado": sorted(names[0] ^ names[1]),
           "arquivos_diferentes": sorted(n for n in names[0] & names[1] if n not in (PANEL_TABLE, "manifest.json") and sha(old / n) != sha(new / n))}
    out["painel"], cells, moved = compare_formation(*(pl.read_parquet(d / PANEL_TABLE) for d in (old, new)), series)
    out["manifest"] = _formation_manifest(c, *(read_json(d / "manifest.json") for d in (old, new)), *(read_json(d / "formacao.json") for d in (source, target)))
    out["ok"] = not (out["arquivos_so_num_lado"] or out["arquivos_diferentes"]) and out["painel"]["ok"] and out["manifest"]["ok"]
    return out, cells, moved


def conferir_formacao(c) -> dict:
    """Etapa 3: as formações com os sinais novos contra as de origem; aprovadas, as camadas (as mesmas) e a configuração da base."""
    from marketdata.services.formation_panel import load_signal_reference_series

    guard_published(c)
    config = _approved_config(c)
    out, target, source = folder(c), base_folder(c), origin(c)
    assert_writable(c, out)
    for p in (out / "camadas", target):
        if p.exists():
            raise SystemExit(f"{p} já existe")
    series = load_signal_reference_series(series_files(c))
    runs = {run: _compare_run(c, run, series) for run in ("A", "B")}
    receipt = {"tudo_ok": all(r[0]["ok"] for r in runs.values()), **{k: r[0] for k, r in runs.items()}, "series": config["series"], "identidade": identity(c, *modules(*IDENTITY))}
    (c.O / "sinais").mkdir(parents=True, exist_ok=True)
    for run, (_, _, moved) in runs.items():
        if moved is not None:
            moved.write_csv(c.O / f"sinais/mudancas_{run}.csv")
    if not receipt["tudo_ok"]:
        write_json(c.O / "sinais/formacao.json", receipt)
        raise SystemExit("a formação com os sinais da B3 mudou além dos sinais, ou um sinal não é o da série: ver sinais/formacao.json")
    formation, cells = out / "formacao/B/resultado", c.O / "sinais/celulas_mudadas.csv"
    runs["B"][1].sort(*KEY, "coluna").write_csv(cells)
    (out / "camadas").mkdir(parents=True)
    for name in LAYER_OUTPUTS:
        shutil.copy2(source["camadas"] / name, out / "camadas" / name)
    cfg = read_json(source["base"] / "base.json")
    new = json.loads(json.dumps(cfg))
    swapped = {**{k: formation / f for k, f in FORMATION_FILES.items() if k in cfg["inputs"]}, "row_flags": out / "camadas/marcas.csv"}
    for k, p in swapped.items():
        new["inputs"][k] = absolute(c, p)
    new["output"] = absolute(c, target / "resultado")
    write_json(target / "base.json", new)
    receipt |= {"origem": rel(c, source["base"] / "base.json"), "origem_sha256": sha(source["base"] / "base.json"), "configuracao_sha256": sha(target / "base.json"),
                "celulas_mudadas_sha256": sha(cells),
                "trocados": {k: {"antes": cfg["inputs"][k], "depois": new["inputs"][k], "depois_sha256": sha(new["inputs"][k])} for k in swapped}}
    write_json(c.O / "sinais/formacao.json", receipt)
    print(json.dumps({"tudo_ok": True, "sinais": runs["B"][0]["painel"]["sinais"], "momento": runs["B"][0]["painel"]["momento"], "configuracao": str(target / "base.json")}, ensure_ascii=False))
    return receipt


# --- etapa 5 ----------------------------------------------------------------------------------------------------------------------------------------

def no_windows() -> pl.DataFrame:
    """A lista de janelas corrigidas deste passo: vazia, porque nenhum retorno muda."""
    return pl.DataFrame(schema={**{k: pl.String for k in (*KEY, "correction_type")}, "entry_adjusted": pl.Float64, "exit_adjusted": pl.Float64})


def conferir(c) -> dict:
    """Etapa 5: a base com os sinais novos contra a de origem."""
    from marketdata.cadeia_base.decisoes import read_side
    from marketdata.utils.files import compute_text_sha256

    guard_published(c)
    _approved_config(c)
    formation = approved(c, "sinais/formacao.json", modules(*IDENTITY))
    target, result_folder, cells = base_folder(c) / "base.json", base_folder(c) / "resultado", c.O / "sinais/celulas_mudadas.csv"
    if sha(target) != formation["configuracao_sha256"] or sha(cells) != formation["celulas_mudadas_sha256"]:
        raise SystemExit("a configuração da base ou as células mudadas não são as de conferir-formacao-sinais: rode-a de novo")
    sides = {"a": read_side(origin(c)["base"] / "resultado"), "b": read_side(result_folder)}
    if sides["b"]["manifest"].get("configuration_sha256") != compute_text_sha256(target):
        raise SystemExit("a base com os sinais da B3 foi preparada com outra configuração (configuration_sha256 do manifest)")
    out = retornos.compare(sides, read_json(target), pl.read_csv(cells, schema={k: pl.String for k in (*KEY, "coluna")}), no_windows(), marks=frozenset())
    out["manifest"] = capitalizacao.base_manifest(c, sides["a"]["manifest"], sides["b"]["manifest"], formation["trocados"])
    ok = out["tudo_ok"] and out["manifest"]["ok"]
    files = {p.relative_to(result_folder).as_posix(): sha(p) for p in sorted(result_folder.rglob("*")) if p.is_file()}
    summary = {"tudo_ok": ok, "conferencia": out, "sha256": files | {"base.json": sha(target)}, "identidade": identity(c, *modules(*BASE_IDENTITY))}
    write_json(c.O / "sinais/conferencia.json", summary)
    print(json.dumps({"tudo_ok": ok, "elegibilidade": out["elegibilidade"], "fora": {n: t["fora"] for n, t in out["tabelas"].items()}}, ensure_ascii=False, default=str))
    if not ok:
        raise SystemExit("a base com os sinais da B3 mudou além do que os sinais explicam: ver sinais/conferencia.json")
    return summary


def approved_signals(c) -> dict:
    """A conferência aprovada, com a identidade atual e cada arquivo da base igual ao registrado."""
    _approved_config(c)
    summary = approved(c, "sinais/conferencia.json", modules(*BASE_IDENTITY))
    bad = [n for n, h in summary["sha256"].items() if sha(base_folder(c) / n if n == "base.json" else base_folder(c) / "resultado" / n) != h]
    if bad:
        raise SystemExit(f"a base com os sinais da B3 não é a que a conferência aprovou: {bad[:5]}")
    return summary


def current(c) -> tuple:
    """(pasta, sha256 dos arquivos) da base de que as decisões e a cópia partem: a do último passo próprio ligado, ou a da trava."""
    before = retornos.current(c)
    return (base_folder(c), approved_signals(c)["sha256"]) if ligada(c) else before
