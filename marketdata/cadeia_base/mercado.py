"""Etapas do mercado estendido da base (fase F, F4, bloqueio B7): os preços, os volumes e as séries da B3 até o último pregão da safra nova entram num
passo próprio, depois da trava e da capitalização nova e antes dos retornos novos.

A cadeia da base só troca o painel, e a formação anterior lê o mercado até o corte da safra dela: a janela que ainda não tinha terminado no corte fica
sem retorno. ``scripts/montar_mercado_estendido.py`` (``live/mercado_estendido``) emenda a safra nova depois do corte, sem mudar uma barra antiga. Aqui
ela entra na formação, e o controle confere a consequência: só muda a janela que estava aberta no corte.

1. ``configurar-mercado``: confere que a montagem estendeu exatamente os arquivos que as formações A e B leram, que cada arquivo começa pelo anterior
   sem mudança e que toda a fila de curadoria foi lida; grava as configurações, em que só mudam os insumos do mercado e a saída.
2. ``formation`` (o motor), A e B.
3. ``conferir-formacao-mercado``: as linhas são as mesmas, e uma célula só muda na janela aberta no corte e numa coluna da janela (``*_3m``); o retorno é o
   dos preços gravados na linha, e os preços são os do arquivo novo. Universo, seleção, liquidez, momento e betas são iguais. A procedência (caminho e
   sha256 do arquivo) dos símbolos da B3 muda em toda linha deles, e o último pregão do papel no arquivo avança em toda linha de papel vivo. Aprovada, grava a configuração da base, em que ``market_coverage_end`` passa ao último
   pregão novo.
4. ``prepare-estimation`` (o motor).
5. ``conferir-mercado``: contra a base de que o passo partiu, com os controles dos retornos novos (``retornos.compare``): uma linha só entra ou sai pela
   janela que estava aberta.

A janela sai no primeiro pregão a partir da data seguinte de formação: a de 30/09/2026 só fecha em 04/01/2027. Se uma data aberta no corte continua sem saída, o
passo para, porque a base diria uma cobertura maior sem retorno novo. Quem quer estender sem fechar escreve em ``sem_fechar`` (opcional) a lista exata dessas datas.

As datas de formação não mudam: uma data nova pede painel, capitalização e candidatos dela, e é outra base.
Liga-se com ``mercado_estendido`` na configuração da cadeia: {"pasta": <a saída da montagem>, "fila_lida": <csv>, "outros": {"risk_free": <parquet>,
"market_factors": <csv>}}. ``fila_lida`` é a fila_mercado.csv com a coluna ``leitura`` preenchida em toda linha (a leitura vale para aquele achado: se a montagem refeita
muda o achado do ponto, ele volta à fila); ``outros`` traz o CDI e os fatores até o
último pregão novo, que não vêm da montagem: sem eles o retorno em excesso da janela nova ficaria vazio. O NEFIN publica os fatores com meses de atraso: se o
arquivo dele termina antes do último pregão novo, a configuração diz em que dia ele termina em ``fatores_ate`` (opcional), e só o retorno ajustado a risco
(``ret_capm_3m``, ``ret_ff3_3m``) das janelas além desse dia fica vazio, com a causa ``nefin_sem_cobertura``. Um arquivo de fatores mais novo preenche também o das
janelas que já tinham fechado sem ele. A pasta <staging>/base_mercado tem o formato do
staging de uma cadeia (formacao/, camadas/, base/).
"""
import json
import shutil
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.cadeia_base import capitalizacao
from marketdata.cadeia_base.comum import (FORMATION_FILES, KEY, LAYER_OUTPUTS, PANEL_TABLE, absolute, approved, assert_writable, guard_published, identity, key,
                                          lookup, modules, read_json, real, rel, sha, write_json)

IDENTITY = ("comum", "config", "capitalizacao", "mercado", "retornos")
BASE_IDENTITY = (*IDENTITY, "decisoes", "mapa_colunas")
FIELDS = ("pasta", "fila_lida", "outros")
OPTIONAL = "sem_fechar"  # as datas de formação que continuam abertas depois da extensão
OTHERS = ("risk_free", "market_factors")
FACTORS_END = "fatores_ate"  # o último dia do arquivo de fatores, declarado quando ele termina antes do último pregão novo
UNCOVERED = "nefin_sem_cobertura"  # market_signals: a janela termina depois do último dia dos fatores
FACTOR_COLUMNS = frozenset(["ret_capm_3m", "ret_ff3_3m", "factor_rf_3m", "factor_mkt_3m", "factor_smb_3m", "factor_hml_3m", "factor_status_3m"])
TABLES = ("prices", "liquidity_volumes", "supplementary_prices")
SERIES = "signal_reference_series"
QUEUE_KEY = ["tipo", "item", "data", "achado"]
WINDOW = "_3m"
# a procedência dos símbolos da B3 é o arquivo da série (formation_panel.execute): muda com ele em toda linha
PROVENANCE = frozenset(["entry_snapshot", "exit_snapshot", "entry_chart_sha256", "exit_chart_sha256"])
# o último pregão do papel no arquivo: avança com ele em toda linha de papel vivo, e nunca recua
LAST_BAR = frozenset(["yahoo_last_bar", "occurrence_end"])
CANDIDATES = "candidatos_liquidez.parquet"
MANIFEST_FIELDS = (*(f"config.inputs.{n}" for n in (*TABLES, SERIES, *OTHERS)), "config.output", "return_status", "observed_returns_by_price_source", "calendar_days",
                   "calendar_last", "benchmark_missing_windows", "market_signals.filled", "market_signals.factor_status_3m")
TOLERANCE = 1e-9


def ligada(c) -> dict:
    """{"pasta", "fila_lida", "outros"} como caminhos e a lista ``sem_fechar``, ou {} sem ``mercado_estendido`` na configuração da cadeia."""
    raw = c.raw.get("mercado_estendido")
    if raw is None:
        return {}
    text = lambda v: isinstance(v, str) and bool(v)
    if not (isinstance(raw, dict) and set(raw) - {OPTIONAL, FACTORS_END} == set(FIELDS) and text(raw["pasta"]) and text(raw["fila_lida"]) and isinstance(raw["outros"], dict)
            and set(raw["outros"]) <= set(OTHERS) and all(text(v) for v in raw["outros"].values())
            and isinstance(raw.get(OPTIONAL, []), list) and all(text(v) for v in raw.get(OPTIONAL, [])) and text(raw.get(FACTORS_END, "-"))):
        raise SystemExit(f"mercado_estendido pede exatamente {list(FIELDS)}, com o caminho de cada um; em outros, só {list(OTHERS)}; {OPTIONAL} (uma lista de datas) e "
                         f"{FACTORS_END} (uma data) são opcionais")
    return {"pasta": c.path(raw["pasta"]), "fila_lida": c.path(raw["fila_lida"]), "outros": {k: c.path(v) for k, v in raw["outros"].items()},
            OPTIONAL: sorted(raw.get(OPTIONAL, [])), FACTORS_END: raw.get(FACTORS_END)}


def folder(c) -> Path:
    return c.BASE_STAGING / "base_mercado"


def base_folder(c) -> Path:
    return folder(c) / "base"


def origin(c) -> dict:
    """De onde o passo parte: a capitalização nova conferida ou, sem ela, a cadeia que a trava aprovou."""
    if capitalizacao.ligada(c):
        root = capitalizacao.folder(c)
        return {"formacao": root / "formacao", "camadas": root / "camadas", "base": capitalizacao.base_folder(c)}
    return {"formacao": c.FORMATION, "camadas": c.LAYERS, "base": c.RUN_BASE}


def result(c) -> dict:
    """De onde o passo seguinte parte: a base deste passo ou, sem ele, a origem."""
    root = folder(c)
    return {"formacao": root / "formacao", "camadas": root / "camadas", "base": base_folder(c)} if ligada(c) else origin(c)


# --- etapa 1 ----------------------------------------------------------------------------------------------------------------------------------------

def assembly(c) -> dict:
    """O manifest da montagem, com cada saída ainda a que ele registrou."""
    root = ligada(c)["pasta"]
    manifest = read_json(root / "manifest.json")
    bad = [n for n, s in manifest["saidas"].items() if not (root / n).is_file() or sha(root / n) != s["sha256"]]
    if bad:
        raise SystemExit(f"a montagem em {root} não é a que o manifest registrou: {bad}")
    return manifest


def declared_files(c) -> list:
    """Os arquivos que as etapas deste passo leem de fora do staging."""
    files = ligada(c)
    if not files:
        return []
    root = files["pasta"]
    names = list(read_json(root / "manifest.json")["saidas"]) if (root / "manifest.json").exists() else []
    return [root / "manifest.json", root / "insumos.json", *(root / n for n in names), files["fila_lida"], *files["outros"].values()]


def unread(queue: pl.DataFrame, read: pl.DataFrame) -> list:
    """Os pontos da fila sem leitura escrita."""
    missing = sorted({*QUEUE_KEY, "leitura"} - set(read.columns))
    if missing:
        raise SystemExit(f"a fila lida não tem {missing}")
    done = read.filter(pl.col("leitura").fill_null("").str.strip_chars() != "")
    return queue.select(QUEUE_KEY).join(done, on=QUEUE_KEY, how="anti").unique().sort(QUEUE_KEY).rows()


def _read(path: Path) -> pl.DataFrame:
    return pl.read_parquet(path) if path.suffix == ".parquet" else pl.read_csv(path, infer_schema_length=0)


def begins_with(new: Path, old: Path) -> bool:
    """O arquivo novo começa pelo antigo inteiro, sem uma célula mudada."""
    a, b = _read(real(old)), _read(real(new))
    return a.columns == b.columns and b.height >= a.height and b.head(a.height).equals(a)


def swapped_inputs(c, cfg: dict, recorded: dict, manifest: dict, swaps: dict) -> dict:
    """{insumo: valor novo} de uma formação; para se a montagem não partiu do arquivo que ela leu, ou se mudou uma barra antiga."""
    files, inputs, out = ligada(c), cfg["inputs"], {}
    root, sources = files["pasta"], {s["sha256"] for s in manifest["fontes"].values()}

    def extended(name, old, new):
        if lookup(c, recorded, old) != sha(old):
            raise SystemExit(f"{name} não é mais o que a formação leu: {old}")
        if sha(old) not in sources:
            raise SystemExit(f"a montagem não partiu do {name} que a formação leu: {old}")
        if not begins_with(new, old):
            raise SystemExit(f"{new} não começa por {old} sem mudança: a emenda só acrescenta barras depois do corte")
        return absolute(c, new)
    for name in TABLES:
        if (name in inputs) != (name in swaps):
            raise SystemExit(f"{name} está só na formação ou só na montagem")
        if name in inputs:
            out[name] = extended(name, inputs[name], root / swaps[name])
    old, new = inputs.get(SERIES) or [], swaps.get(SERIES) or []
    if len(old) != len(new):
        raise SystemExit(f"a montagem tem {len(new)} séries de sinal, e a formação lê {len(old)}")
    if old:
        out[SERIES] = [a if isinstance(b, dict) else extended(SERIES, a, root / b) for a, b in zip(old, new)]
    end = date.fromisoformat(manifest["fim"])
    for name in OTHERS:
        if name not in inputs:
            continue
        if name not in files["outros"]:
            raise SystemExit(f"a formação lê {name}, e mercado_estendido.outros não o traz: a janela nova ficaria sem retorno em excesso")
        path = files["outros"][name]
        if lookup(c, recorded, inputs[name]) != sha(inputs[name]) or not begins_with(path, inputs[name]):
            raise SystemExit(f"{path} não começa pelo {name} que a formação leu ({inputs[name]})")
        last = str(_read(path).select(pl.col("date" if name == "risk_free" else "Date").cast(pl.String).str.slice(0, 10).max()).item())
        declared = files[FACTORS_END] if name == "market_factors" else None
        if last < end.isoformat() and declared is None:
            raise SystemExit(f"{name} termina em {last}, antes do último pregão da montagem ({end})" + (
                f"; se o NEFIN ainda não publicou o resto, declare mercado_estendido.{FACTORS_END}" if name == "market_factors" else ""))
        if declared is not None and (declared != last or last >= end.isoformat()):
            raise SystemExit(f"mercado_estendido.{FACTORS_END} declara {declared}, e {name} termina em {last} (último pregão da montagem: {end})")
        out[name] = absolute(c, path)
    return out


def other_market(cfg: dict, manifest: dict) -> bool:
    """A formação lê outro mercado que o da montagem, em todas as tabelas. É a A da cadeia que vem do Bloco 8 (26/11/2026): ela lê o mercado da v17, até
    01/10/2026, para isolar as causas, e a B lê o emendado, de que a montagem parte. A A fica com o mercado dela; a base só lê a B."""
    sources = {s["sha256"] for s in manifest["fontes"].values()}
    return not any(sha(cfg["inputs"][n]) in sources for n in TABLES if n in cfg["inputs"])


def _digests(c) -> dict:
    return {rel(c, p): sha(p) for p in declared_files(c)}


def configurar(c) -> dict:
    """Etapa 1: <staging>/base_mercado/formacao/{A,B}/formacao.json, das de origem, com o mercado estendido."""
    guard_published(c)
    if not ligada(c):
        raise SystemExit("a configuração da cadeia não tem mercado_estendido: o mercado fica o da base anterior")
    manifest = assembly(c)
    capitalizacao.current(c)  # a base de que o passo parte está aprovada
    source, out, files = origin(c), folder(c), ligada(c)
    assert_writable(c, out)
    if out.exists():
        raise SystemExit(f"{out} já existe")
    waiting = unread(pl.read_csv(files["pasta"] / "fila_mercado.csv", infer_schema_length=0), pl.read_csv(files["fila_lida"], infer_schema_length=0))
    if waiting:
        raise SystemExit(f"{len(waiting)} pontos da fila do mercado sem leitura em {files['fila_lida']}: {waiting[:5]}")
    swaps, configs, summary = read_json(files["pasta"] / "insumos.json"), {}, {}
    base_inputs = read_json(source["base"] / "resultado/manifest.json")["inputs"]
    if lookup(c, base_inputs, source["formacao"] / "B/resultado" / PANEL_TABLE) != sha(source["formacao"] / "B/resultado" / PANEL_TABLE):
        raise SystemExit("a formação B não é a que a base aprovada leu")
    for run in ("A", "B"):
        path = source["formacao"] / run / "formacao.json"
        cfg = read_json(path)
        new = json.loads(json.dumps(cfg))
        kept = run == "A" and other_market(cfg, manifest)
        if not kept:
            new["inputs"] |= swapped_inputs(c, cfg, read_json(source["formacao"] / run / "resultado/manifest.json")["inputs"], manifest, swaps)
        new["output"] = absolute(c, out / "formacao" / run / "resultado")
        configs[run] = new
        summary[run] = {"origem": rel(c, path), "origem_sha256": sha(path), "painel_sha256": sha(source["formacao"] / run / "resultado" / PANEL_TABLE),
                        "trocados": sorted(k for k in new["inputs"] if new["inputs"][k] != cfg["inputs"][k]), "mercado_mantido": kept}
    for run, new in configs.items():
        write_json(out / "formacao" / run / "formacao.json", new)
        summary[run]["configuracao_sha256"] = sha(out / "formacao" / run / "formacao.json")
    receipt = {"tudo_ok": True, **summary, "corte": manifest["corte"], "fim": manifest["fim"], "mercado": _digests(c),
               "base_de_origem_sha256": sha(source["base"] / "resultado/base_principal.parquet"), "identidade": identity(c, *modules(*IDENTITY))}
    write_json(c.O / "mercado/configuracao.json", receipt)
    print(json.dumps({"corte": manifest["corte"], "fim": manifest["fim"], "trocados": summary["B"]["trocados"]}, ensure_ascii=False))
    return receipt


def _approved_config(c) -> dict:
    config = approved(c, "mercado/configuracao.json", modules(*IDENTITY))
    if _digests(c) != config["mercado"]:
        raise SystemExit("a montagem, a fila lida ou os outros insumos do mercado mudaram depois de configurar-mercado: recomece o passo")
    source = origin(c)
    if sha(source["base"] / "resultado/base_principal.parquet") != config["base_de_origem_sha256"]:
        raise SystemExit("a base de que o passo partiu mudou depois de configurar-mercado: recomece o passo")
    for run in ("A", "B"):
        if (sha(source["formacao"] / run / "resultado" / PANEL_TABLE) != config[run]["painel_sha256"]
                or sha(folder(c) / "formacao" / run / "formacao.json") != config[run]["configuracao_sha256"]):
            raise SystemExit(f"a formação {run} de origem, ou a configuração que configurar-mercado gravou, mudou: recomece o passo")
    return config


# --- etapa 3 ----------------------------------------------------------------------------------------------------------------------------------------

def open_windows(panel: pl.DataFrame) -> pl.DataFrame:
    """As linhas do painel cuja janela não terminou no calendário dele: sem pregão de saída (``exit_3m`` nulo). Dado o painel de origem, são as que estavam
    abertas no corte; uma janela que já tinha saída está fechada, porque a ponta só rola para trás."""
    return panel.filter(pl.col("exit" + WINDOW).is_null()).select(KEY)


def bars_of(cfg: dict, calendar: pl.DataFrame) -> pl.DataFrame:
    """(provider_symbol, date, adjusted_close) dos preços que a formação lê. As séries da B3 são preenchidas no calendário da formação, como o motor faz
    (``formation_panel.with_supplementary``): num dia sem negócio vale o último fechamento."""
    from marketdata.services.b3_total_return import fill_calendar
    from marketdata.services.formation_panel import SUPPLEMENTARY

    columns = ["provider_symbol", "date", "adjusted_close"]
    frames = [pl.read_parquet(real(cfg["inputs"]["prices"]), columns=columns)]
    if "supplementary_prices" in cfg["inputs"]:
        frames.append(fill_calendar(pl.read_parquet(real(cfg["inputs"]["supplementary_prices"]), columns=SUPPLEMENTARY), calendar, outside="drop").select(columns))
    return pl.concat(frames, how="vertical_relaxed").with_columns(pl.col("date").cast(pl.String).str.slice(0, 10))


def compare_formation(old: pl.DataFrame, new: pl.DataFrame, bars: pl.DataFrame, declared: list = ()) -> tuple:
    """(resumo, células mudadas) do painel da formação: só a janela aberta no corte muda, e o retorno novo é o dos preços do arquivo novo.
    ``declared``: as datas que a configuração diz que continuam abertas; têm de ser exatamente as que continuam. A janela já fechada que esperava os fatores do
    NEFIN (``nefin_sem_cobertura``) e passa a tê-los muda só no retorno ajustado a risco."""
    from marketdata.cadeia_base.retornos import _keyed, changed_cells

    old, new = _keyed(old), _keyed(new)
    out = {"colunas_iguais": old.columns == new.columns, "linhas_iguais": old.select(KEY).equals(new.select(KEY)), "fora": {}}
    if not out["colunas_iguais"] or not out["linhas_iguais"] or old.select(KEY).is_duplicated().any():
        return out | {"ok": False}, pl.DataFrame(schema={k: pl.String for k in (*KEY, "coluna")})
    cells, still_open = changed_cells(old, new), open_windows(old)
    inside = cells.filter(pl.col("coluna").str.ends_with(WINDOW)).join(still_open, on=KEY, how="semi")
    if "factor_status_3m" in old.columns:
        covered = old.filter(pl.col("factor_status_3m") == UNCOVERED).select(KEY).join(new.filter(pl.col("factor_status_3m") == "ok").select(KEY), on=KEY, how="semi").join(
            still_open, on=KEY, how="anti")
        out["janelas_que_ganham_fatores"] = covered.height
        inside = pl.concat([inside, cells.filter(pl.col("coluna").is_in(sorted(FACTOR_COLUMNS))).join(covered, on=KEY, how="semi")])
    loose = cells.join(inside, on=[*KEY, "coluna"], how="anti")
    out["fora"] = dict(sorted(loose.filter(~pl.col("coluna").is_in(sorted(LAST_BAR))).group_by("coluna").len().iter_rows())) | backwards(old, new)
    rows = new.join(still_open, on=KEY, how="semi").filter(pl.col("return_yahoo_adj_3m").is_not_null())
    if "return_correction_type_3m" in rows.columns:  # a janela com correção traz os valores dela, conferidos quando ela entrou
        rows = rows.filter(pl.col("return_correction_type_3m").is_null())
    for end in ("entry", "exit"):
        rows = rows.with_columns(pl.col(end + WINDOW).cast(pl.String).str.slice(0, 10).alias("_" + end)).join(
            bars.rename({"date": "_" + end, "adjusted_close": "_bar_" + end}), on=["provider_symbol", "_" + end], how="left")
    close = lambda a, b: ((a - b).abs() <= TOLERANCE * (1 + b.abs())).fill_null(False)
    right = (close(pl.col("entry_adjusted_3m"), pl.col("_bar_entry")) & close(pl.col("exit_adjusted_3m"), pl.col("_bar_exit"))
             & close(pl.col("return_yahoo_adj_3m"), pl.col("_bar_exit") / pl.col("_bar_entry") - 1))
    out["retornos_fora_dos_precos"] = [list(r) for r in rows.filter(~right).select(KEY).head(20).rows()]
    lost = old.join(still_open, on=KEY, how="semi").filter(pl.col("return_yahoo_adj_3m").is_not_null()).join(
        new.filter(pl.col("return_yahoo_adj_3m").is_not_null()), on=KEY, how="anti")
    out["retornos_perdidos"] = [list(r) for r in lost.select(KEY).head(20).rows()]
    now = new.join(still_open, on=KEY, how="semi")
    out["janelas_abertas"] = {"linhas": still_open.height, "com_retorno_agora": now["return_yahoo_adj_3m"].is_not_null().sum(),
                              "datas": still_open["formation_date"].unique().sort().to_list()}
    if "return_status_3m" in now.columns:  # a janela que continua sem retorno aparece com a causa dela
        out["janelas_abertas"]["por_estado"] = {str(k): n for k, n in now.group_by("return_status_3m").len().sort("return_status_3m").iter_rows()}
    unclosed = open_windows(new)["formation_date"].unique().sort().to_list()
    out["datas_ainda_abertas"] = {"no_painel": unclosed, "declaradas": sorted(declared), "ok": unclosed == sorted(declared)}
    out["ok"] = out["datas_ainda_abertas"]["ok"] and not out["fora"] and not out["retornos_fora_dos_precos"] and not out["retornos_perdidos"]
    return out, cells


def backwards(old: pl.DataFrame, new: pl.DataFrame) -> dict:
    """{coluna: linhas} em que o último pregão do papel mudou sem avançar (as duas tabelas têm as mesmas linhas, na mesma ordem)."""
    out = {}
    for n in sorted(LAST_BAR & set(old.columns)):
        a, b = (f[n].cast(pl.String).str.slice(0, 10).alias(s) for f, s in ((old, "a"), (new, "b")))
        moved = pl.DataFrame([a, b]).filter(pl.col("a").ne_missing(pl.col("b")) & ~(pl.col("b") > pl.col("a")).fill_null(False)).height
        if moved:
            out[n] = moved
    return out


def candidates_check(old: Path, new: Path) -> dict:
    """{coluna: linhas} que mudam nos candidatos de liquidez além do último pregão que avança; vazio sem o arquivo."""
    if not old.exists() or not new.exists():
        return {}
    a, b = pl.read_parquet(old), pl.read_parquet(new)
    if a.columns != b.columns or a.height != b.height:
        return {"linhas_ou_colunas": abs(a.height - b.height)}
    return {n: a[n].ne_missing(b[n]).sum() for n in a.columns if n not in LAST_BAR and a[n].ne_missing(b[n]).any()} | backwards(a, b)


def window_values(panel: pl.DataFrame, keys: pl.DataFrame) -> pl.DataFrame:
    """As janelas do passo na forma das correções de retorno (``retornos.compare``): com os preços da linha, ou ``suspend`` sem retorno."""
    from marketdata.cadeia_base.retornos import _keyed

    return _keyed(panel).join(keys, on=KEY, how="semi").select(
        *KEY, pl.when(pl.col("return_yahoo_adj_3m").is_null()).then(pl.lit("suspend")).otherwise(pl.lit("mercado_estendido")).alias("correction_type"),
        pl.col("entry_adjusted_3m").cast(pl.Float64).alias("entry_adjusted"), pl.col("exit_adjusted_3m").cast(pl.Float64).alias("exit_adjusted"))


def provenance_check(old: pl.DataFrame, new: pl.DataFrame) -> int:
    """Quantas linhas mudam de procedência sem ler série da B3 (só o arquivo delas muda de caminho e de sha256)."""
    columns = sorted(PROVENANCE & set(old.columns) & set(new.columns))
    if not columns:
        return 0
    j = old.select(*KEY, "provider_symbol", *columns).join(new.select(*KEY, *columns), on=KEY, how="inner", suffix="__b")
    return j.filter(pl.any_horizontal(*[pl.col(n).cast(pl.String).ne_missing(pl.col(n + "__b").cast(pl.String)) for n in columns])
                    & ~pl.col("provider_symbol").str.ends_with(".B3").fill_null(False)).height


def _formation_manifest(c, old: dict, new: dict, before: dict, after: dict) -> dict:
    from marketdata.cadeia_base.formacao import flat

    a, b = (flat({k: v for k, v in m.items() if k != "inputs"}) for m in (old, new))
    changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    loose = [k for k in changed if not any(k == f or k.startswith((f + ".", f + "[")) for f in MANIFEST_FIELDS)]
    ia, ib = ({key(c, k): v for k, v in m["inputs"].items()} for m in (old, new))
    ok = True
    listed = lambda v: v if isinstance(v, list) else [v]
    for name in (n for n in after["inputs"] if before["inputs"].get(n) != after["inputs"][n]):
        for x, y in zip(listed(before["inputs"][name]), listed(after["inputs"][name])):
            if x != y:
                ok &= ia.pop(key(c, x), None) == sha(x) and ib.pop(key(c, y), None) == sha(y)
    return {"campos_mudados": changed, "fora_do_esperado": loose, "insumos_ok": ok and ia == ib, "ok": not loose and ok and ia == ib}


def _compare_run(c, run: str) -> tuple:
    from marketdata.cadeia_base.retornos import DERIVED_FILES, _derived_files, _keyed

    source, target = origin(c)["formacao"] / run, folder(c) / "formacao" / run
    old, new = source / "resultado", target / "resultado"
    before, after = (read_json(p / "formacao.json") for p in (source, target))
    names = [{p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file()} for d in (old, new)]
    derived = {*DERIVED_FILES, "calendario.parquet", CANDIDATES}
    out = {"arquivos_so_num_lado": sorted(names[0] ^ names[1]),
           "arquivos_diferentes": sorted(n for n in names[0] & names[1] if n not in derived and sha(old / n) != sha(new / n)),
           "candidatos_fora": candidates_check(old / CANDIDATES, new / CANDIDATES), "calendario_so_cresce": begins_with(new / "calendario.parquet", old / "calendario.parquet")}
    origin_panel, panel = (pl.read_parquet(d / PANEL_TABLE) for d in (old, new))
    kept = before["inputs"] == after["inputs"]  # só a A, com o mercado dela (other_market): nada muda, e as datas abertas continuam abertas
    declared = open_windows(_keyed(origin_panel))["formation_date"].unique().sort().to_list() if kept else ligada(c)[OPTIONAL]
    out["painel"], cells = compare_formation(origin_panel, panel, bars_of(after, pl.read_parquet(new / "calendario.parquet")), declared)
    out["derivados"], source_cells = _derived_files(old, new, open_windows(_keyed(origin_panel)), _keyed(panel), PROVENANCE)
    loose = provenance_check(*(_keyed(pl.read_parquet(p / FORMATION_FILES["returns"])) for p in (old, new)))
    if loose:
        out["derivados"]["procedencia_fora_das_series_b3"] = loose
    out["manifest"] = _formation_manifest(c, read_json(old / "manifest.json"), read_json(new / "manifest.json"), before, after)
    out["ok"] = (not (out["arquivos_so_num_lado"] or out["arquivos_diferentes"] or out["derivados"] or out["candidatos_fora"]) and out["calendario_so_cresce"] and out["painel"]["ok"]
                 and out["manifest"]["ok"])
    return out, cells if source_cells is None else pl.concat([cells, source_cells])


def conferir_formacao(c) -> dict:
    """Etapa 3: as formações com o mercado estendido contra as de origem; aprovadas, as camadas (as mesmas) e a configuração da base."""
    from marketdata.cadeia_base.retornos import _keyed

    guard_published(c)
    config = _approved_config(c)
    out, target, source = folder(c), base_folder(c), origin(c)
    assert_writable(c, out)
    for p in (out / "camadas", target):
        if p.exists():
            raise SystemExit(f"{p} já existe")
    runs = {run: _compare_run(c, run) for run in ("A", "B")}
    receipt = {"tudo_ok": all(r[0]["ok"] for r in runs.values()), **{k: r[0] for k, r in runs.items()}, "mercado": config["mercado"], "identidade": identity(c, *modules(*IDENTITY))}
    if not receipt["tudo_ok"]:
        write_json(c.O / "mercado/formacao.json", receipt)
        unclosed = runs["B"][0]["painel"].get("datas_ainda_abertas", {"ok": True})
        if not unclosed["ok"]:
            raise SystemExit(f"continuam sem pregão de saída as datas {unclosed['no_painel']}, e mercado_estendido.{OPTIONAL} declara {unclosed['declaradas']}: "
                             "estenda o mercado (e o CDI e os fatores) até o primeiro pregão a partir da data seguinte de formação, ou declare as datas")
        raise SystemExit("a formação com o mercado estendido mudou além das janelas abertas no corte: ver mercado/formacao.json")
    formation = out / "formacao/B/resultado"
    panel = _keyed(pl.read_parquet(formation / PANEL_TABLE))
    still_open = open_windows(_keyed(pl.read_parquet(source["formacao"] / "B/resultado" / PANEL_TABLE)))
    window_values(panel, still_open).sort(KEY).write_parquet(out / "formacao/B/janelas_do_passo.parquet", compression="zstd")
    # o preparo tira o estado do horizonte da cobertura do mercado, que muda: toda janela aberta conta como mudada
    cells = pl.concat([runs["B"][1], still_open.with_columns(pl.lit("return_yahoo_adj_3m").alias("coluna"))]).unique().sort(*KEY, "coluna")
    cells.write_csv(c.O / "mercado/celulas_mudadas.csv")
    (out / "camadas").mkdir(parents=True)
    for name in LAYER_OUTPUTS:
        shutil.copy2(source["camadas"] / name, out / "camadas" / name)
    cfg = read_json(source["base"] / "base.json")
    new = json.loads(json.dumps(cfg))
    swapped = {k: formation / f for k, f in FORMATION_FILES.items() if k in cfg["inputs"]}
    for k, p in swapped.items():
        new["inputs"][k] = absolute(c, p)
    new["output"] = absolute(c, target / "resultado")
    new["market_coverage_end"] = config["fim"]
    new["assessment_date"] = max(str(cfg["assessment_date"])[:10], config["fim"])
    write_json(target / "base.json", new)
    receipt |= {"origem": rel(c, source["base"] / "base.json"), "origem_sha256": sha(source["base"] / "base.json"), "configuracao_sha256": sha(target / "base.json"),
                "datas_da_configuracao": {k: [cfg[k], new[k]] for k in ("market_coverage_end", "assessment_date")},
                "celulas_mudadas_sha256": sha(c.O / "mercado/celulas_mudadas.csv"), "janelas_sha256": sha(out / "formacao/B/janelas_do_passo.parquet"),
                "trocados": {k: {"antes": cfg["inputs"][k], "depois": new["inputs"][k], "depois_sha256": sha(new["inputs"][k])} for k in swapped}}
    write_json(c.O / "mercado/formacao.json", receipt)
    print(json.dumps({"tudo_ok": True, "janelas_abertas": runs["B"][0]["painel"]["janelas_abertas"], "configuracao": str(target / "base.json")}, ensure_ascii=False))
    return receipt


# --- etapa 5 ----------------------------------------------------------------------------------------------------------------------------------------

def conferir(c) -> dict:
    """Etapa 5: a base com o mercado estendido contra a de origem."""
    from marketdata.cadeia_base.decisoes import read_side
    from marketdata.cadeia_base.retornos import compare
    from marketdata.utils.files import compute_text_sha256

    guard_published(c)
    _approved_config(c)
    formation = approved(c, "mercado/formacao.json", modules(*IDENTITY))
    target, result_folder = base_folder(c) / "base.json", base_folder(c) / "resultado"
    cells, windows = c.O / "mercado/celulas_mudadas.csv", folder(c) / "formacao/B/janelas_do_passo.parquet"
    if sha(target) != formation["configuracao_sha256"] or sha(cells) != formation["celulas_mudadas_sha256"] or sha(windows) != formation["janelas_sha256"]:
        raise SystemExit("a configuração da base, as células mudadas ou as janelas não são as de conferir-formacao-mercado: rode-a de novo")
    sides = {"a": read_side(origin(c)["base"] / "resultado"), "b": read_side(result_folder)}
    if sides["b"]["manifest"].get("configuration_sha256") != compute_text_sha256(target):
        raise SystemExit("a base com o mercado estendido foi preparada com outra configuração (configuration_sha256 do manifest)")
    out = compare(sides, read_json(target), pl.read_csv(cells, infer_schema_length=0), pl.read_parquet(windows), marks=frozenset(), untouched=PROVENANCE | LAST_BAR)
    out["manifest"] = capitalizacao.base_manifest(c, sides["a"]["manifest"], sides["b"]["manifest"], formation["trocados"])
    ok = out["tudo_ok"] and out["manifest"]["ok"]
    files = {p.relative_to(result_folder).as_posix(): sha(p) for p in sorted(result_folder.rglob("*")) if p.is_file()}
    summary = {"tudo_ok": ok, "conferencia": out, "sha256": files | {"base.json": sha(target)}, "identidade": identity(c, *modules(*BASE_IDENTITY))}
    write_json(c.O / "mercado/conferencia.json", summary)
    print(json.dumps({"tudo_ok": ok, "elegibilidade": out["elegibilidade"], "fora": {n: t["fora"] for n, t in out["tabelas"].items()}}, ensure_ascii=False, default=str))
    if not ok:
        raise SystemExit("a base com o mercado estendido mudou além do que as janelas abertas explicam: ver mercado/conferencia.json")
    return summary


def approved_market(c) -> dict:
    """A conferência aprovada, com a identidade atual e cada arquivo da base igual ao registrado."""
    _approved_config(c)
    summary = approved(c, "mercado/conferencia.json", modules(*BASE_IDENTITY))
    bad = [n for n, h in summary["sha256"].items() if sha(base_folder(c) / n if n == "base.json" else base_folder(c) / "resultado" / n) != h]
    if bad:
        raise SystemExit(f"a base com o mercado estendido não é a que a conferência aprovou: {bad[:5]}")
    return summary


def current(c) -> tuple:
    """(pasta, sha256 dos arquivos) da base de que o passo seguinte parte."""
    before = capitalizacao.current(c)
    return (base_folder(c), approved_market(c)["sha256"]) if ligada(c) else before
