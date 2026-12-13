"""Passo 1: as pré-condições da cadeia e a previsão da mudança, antes de qualquer rodada. Os outros passos exigem um preflight.json aprovado e atual (comum.approved_preflight:
comum.py, este arquivo, o manifest da capitalização e o catálogo com o sha256 de quando ele aprovou, e o retrato das pastas protegidas).

Executar da raiz: python data/audits/base_capunica_20261204/preflight.py
O que se confere, e por quê:
- a capitalização única (comum.capitalization): o sha256 do parquet é o que o manifest.json da curadoria registra agora (não é fixado: as decisões de 05/12/2026 já
  estão nela, mas qualquer nova regravação tem de recomeçar a cadeia), as partes são A, B e C e a origem é a capitalização da auditoria que a rodada3_base leu. Contra essa origem, célula a célula (comum.capitalization_diff): mesmas
  linhas, colunas antigas iguais, me_documental mudado só em linha mensal com correcao_unica e com me_documental_antes_unica igual ao valor antigo;
- a base vigente (data/live/bases/viva_20261125_rodada3): todo arquivo com o sha256 da lista versionada da execução de 03/12/2026, sem arquivo a mais ou a menos;
- o catálogo: rodada3_base é o latest e cita esta base com os mesmos sha256; capunica_base está livre;
- as formações da rodada3 (C:/motor_execucoes/rodada3_formacao/<A|B>): a configuração e o manifest existem, a capitalização lida é a da auditoria (OLD_CAP_SHA), e o painel
  da B é o que a rodada3_base leu (sha256 no manifest da base);
- os insumos que a base vai manter (todo insumo do manifest da viva_20261125_rodada3 fora dos três arquivos da formação B) existem com o sha256 registrado: uma falta aqui
  pararia a preparação depois das formações;
- o retrato das pastas protegidas e só de leitura (preflight/protegidos.json), que a trava e a cópia conferem de novo.
A previsão (preflight/previsao.json e as listas em preflight/): quantas linhas de cada correcao_unica a formação B da rodada3 lê (pelo mês da formação), quantas ganham,
perdem ou mudam de valor, por data; o mesmo em base_principal e na população da winsorização (observacoes_auditadas, formation_eligible), com as datas cujos limites de
bm, ln_bm e bm_pl_total podem andar e uma estimativa das linhas que entram ou saem de complete_mercado. A previsão da marca (preflight/previsao_marca.json e previsao_marca_*.csv), para a regra de comum.REGRA_MARCA e também para a outra: quantas linhas da formação B da
rodada3, de base_principal e de observacoes_auditadas ganham capitalizacao_viva_corrigida pelo log da regra b (comum.mark_log, casado pelo mês de market_value_date, como
marketdata/live/base.row_flags faz), por origem, e quantas já estavam marcadas. Na regra a, nenhuma linha ganha a marca.
É informativa: a comparação da formação, marcas.py e a trava provam o resultado.
Saídas: preflight.json e preflight/ (apagados no início, salvo depois de copiar.py ou do release capunica_base: então o script para antes de apagar).
"""
import json
import sys
from pathlib import Path

import polars as pl

from comum import (CAPITALIZATION, CATALOG, FORMATION, FORMATION_FILES, KEY, LIVE, MARK, MARKS, NEW_BASE, NEW_LABEL, O, OLD_BASE, OLD_BASE_LIST, OLD_BASE_SHA,
                   OLD_CAP_SHA, OLD_CAPITALIZATION, OLD_FORMATION, OLD_LABEL, PANEL_TABLE, REGRA_MARCA, RUN_BASE, SNAPSHOT, STAGING, assert_writable, capitalization,
                   capitalization_diff, close, corrections, guard_published, mark_log, norm, old_base_inputs, on_formation, preflight_identity, read_json, rel, sha,
                   snapshot, write_json)

OUT = O / "preflight"
MARKET = ("market_value", "ln_me", "bm", "ln_bm", "bm_pl_total")


def check(results: dict, name: str, ok: bool, **detail) -> bool:
    results[name] = {"ok": bool(ok), **detail}
    return bool(ok)


def listed() -> dict:
    """{arquivo: sha256} da lista versionada (formato sha256sum: '<sha> *./<arquivo>')."""
    out = {}
    for line in OLD_BASE_LIST.read_text("utf8").splitlines():
        if line.strip():
            digest, name = line.split(" ", 1)
            out[name.lstrip("*").removeprefix("./")] = digest
    return out


def old_base_files() -> dict:
    expected = listed()
    found = {p.relative_to(OLD_BASE).as_posix(): sha(p) for p in sorted(OLD_BASE.rglob("*")) if p.is_file()} if OLD_BASE.exists() else {}
    wrong = sorted(n for n in set(expected) | set(found) if expected.get(n) != found.get(n))
    key_files = {n: found.get(n) == v for n, v in OLD_BASE_SHA.items()}
    return {"arquivos": len(found), "na_lista": len(expected), "diferentes": wrong[:30], "principais": key_files, "ok": not wrong and all(key_files.values())}


def catalog() -> dict:
    c = read_json(CATALOG)
    entry = (c.get("releases") or {}).get(OLD_LABEL)
    receipt = read_json(LIVE / OLD_LABEL / "release.json") if (LIVE / OLD_LABEL / "release.json").exists() else {}
    base = receipt.get("base") or {}
    recorded = base.get("sha256") or {}
    same = all(recorded.get(n) == OLD_BASE_SHA[n] for n in ("base_principal.parquet", "observacoes_auditadas.parquet", "config_used.json"))
    ok = (c.get("latest") == OLD_LABEL and entry is not None and NEW_LABEL not in (c.get("releases") or {}) and not (LIVE / NEW_LABEL).exists()
          and norm(base.get("pasta", "")) == norm(rel(OLD_BASE)) and same)
    return {"latest": c.get("latest"), "base_do_release": base.get("pasta"), "sha256_iguais": same, "rotulo_novo_livre": NEW_LABEL not in (c.get("releases") or {}),
            "ok": ok}


def old_formations(inputs: dict) -> dict:
    out = {}
    for run in ("A", "B"):
        folder = OLD_FORMATION / run
        cfg_path, manifest_path = folder / "formacao.json", folder / "resultado/manifest.json"
        if not cfg_path.exists() or not manifest_path.exists():
            out[run] = {"ok": False, "erro": f"ausente: {folder}"}
            continue
        cfg, manifest = read_json(cfg_path), read_json(manifest_path)
        recorded = {norm(k): v for k, v in manifest["inputs"].items()}
        cap = cfg["inputs"].get("market_capitalization", "")
        cap_ok = norm(cap).endswith(norm("ff3_capitalizacao_auditoria_20261128/" + OLD_CAPITALIZATION.name)) and recorded.get(norm(cap)) == OLD_CAP_SHA
        out[run] = {"capitalizacao": cap, "capitalizacao_ok": cap_ok, "ok": cap_ok, "code_identity": manifest.get("code_identity")}
        if run == "B":
            panel = folder / "resultado" / PANEL_TABLE
            read_by_base = inputs.get(norm(panel)) or inputs.get(norm(panel.resolve()))
            out[run] |= {"painel_lido_pela_base": read_by_base, "painel": sha(panel) if panel.exists() else None}
            out[run]["ok"] = cap_ok and read_by_base is not None and read_by_base == out[run]["painel"]
    return out


def kept_inputs(inputs: dict) -> dict:
    """Os insumos da rodada3_base que a base nova mantém (todos menos os três da formação B): existem com o sha256 registrado."""
    cfg = read_json(OLD_BASE / "base_rodada.json")
    bad, checked = [], 0
    for name, value in cfg["inputs"].items():
        if name in FORMATION_FILES:
            continue
        for p in (value if isinstance(value, list) else [value]):
            checked += 1
            digest = inputs.get(norm(p))
            if digest is None or not Path(p).exists() or sha(p) != digest:
                bad.append(f"{name}: {p}")
    return {"conferidos": checked, "ausentes_ou_diferentes": bad, "ok": not bad}


def forecast(fixes: pl.DataFrame) -> dict:
    """A previsão sobre a formação B da rodada3 e a base rodada3_base, gravada em preflight/."""
    out = {}
    formation = pl.read_parquet(OLD_FORMATION / "B/resultado" / PANEL_TABLE, columns=[*KEY, "market_value"])
    f = on_formation(formation, fixes)
    wrong = f.filter(~pl.struct("market_value", "antes").map_elements(lambda r: close(r["market_value"], r["antes"]), return_dtype=pl.Boolean))
    f.select("company_id", "formation_date", "correcao_unica", "mudanca", "antes", "depois").sort(KEY).write_csv(OUT / "previsao_formacao_B.csv")
    out["formacao_B"] = {"linhas_lidas": f.height, "por_correcao_e_mudanca": _counts(f, "correcao_unica", "mudanca"),
                         "datas_com_mudanca": _counts(f.filter(pl.col("mudanca") != "na_na"), "formation_date"),
                         "valor_lido_diferente_do_antes": wrong.height, "exemplos": wrong.head(10).rows()}
    cfg = read_json(OLD_BASE / "config_used.json")
    mercado = [f_ for f_ in (cfg.get("feature_sets") or {}).get("mercado", [])]
    columns = list(pl.read_parquet_schema(OLD_BASE / "base_principal.parquet"))
    extra = [c for c in (*MARKET, "complete_mercado", "complete_mercado_anterior", "signal_date") if c in columns and c not in KEY]
    others = [c for c in mercado if c not in ("ln_me", "ln_bm")]
    admissible = [f"{c}_admissible" if f"{c}_admissible" in columns else c for c in others]
    base = pl.read_parquet(OLD_BASE / "base_principal.parquet", columns=[*KEY, *dict.fromkeys(extra + [c for c in admissible if c in columns])])
    b = on_formation(base, fixes)
    complete = pl.all_horizontal([pl.col(c).fill_null(False) if c.endswith("_admissible") else pl.col(c).is_not_null() for c in admissible if c in b.columns])
    b = b.with_columns(complete.alias("@demais_completas"))
    b.select("company_id", "formation_date", "correcao_unica", "mudanca", "antes", "depois", *[c for c in ("complete_mercado", "@demais_completas") if c in b.columns]) \
        .sort(KEY).write_csv(OUT / "previsao_base_principal.csv")
    enter = b.filter((pl.col("mudanca") == "na_valor") & ~pl.col("complete_mercado").fill_null(False) & pl.col("@demais_completas")) if "complete_mercado" in b.columns else b.clear()
    leave = b.filter((pl.col("mudanca") == "valor_na") & pl.col("complete_mercado").fill_null(False)) if "complete_mercado" in b.columns else b.clear()
    out["base_principal"] = {"linhas_lidas": b.height, "por_correcao_e_mudanca": _counts(b, "correcao_unica", "mudanca"),
                             "datas_com_mudanca": _counts(b.filter(pl.col("mudanca") != "na_na"), "formation_date"),
                             "complete_mercado_pode_entrar": enter.height, "complete_mercado_sai": leave.height,
                             "nota": "complete_mercado_pode_entrar é estimativa: as demais regressoras do conjunto mercado admissíveis e o ln_bm dependendo de bm > 0"}
    obs_columns = list(pl.read_parquet_schema(OLD_BASE / "observacoes_auditadas.parquet"))
    want = [c for c in (*KEY, "market_value", "formation_eligible", "signal_date") if c in obs_columns]
    obs = on_formation(pl.read_parquet(OLD_BASE / "observacoes_auditadas.parquet", columns=want), fixes)
    if "formation_eligible" in obs.columns:
        obs = obs.filter(pl.col("formation_eligible").fill_null(False))
    moved = obs.filter(pl.col("mudanca") != "na_na")
    date = "signal_date" if "signal_date" in moved.columns else "formation_date"
    out["populacao_winsorizacao"] = {"linhas_elegiveis_lidas": obs.height, "por_correcao_e_mudanca": _counts(obs, "correcao_unica", "mudanca"),
                                     "datas_cujos_limites_de_bm_ln_bm_bm_pl_total_podem_andar": sorted(set(moved[date].cast(pl.String).str.slice(0, 10).to_list()))}
    return out


def mark_hits(frame: pl.DataFrame, log: pl.DataFrame) -> pl.DataFrame:
    """As linhas de ``frame`` (company_id, formation_date, market_value_date) acertadas pelo log da marca, pelo mês de market_value_date, com as origens."""
    k = log.group_by("company_id", "ano_mes").agg(pl.col("origem").unique().sort().str.join("|").alias("origem"))
    f = frame.select("company_id", pl.col("formation_date").cast(pl.String).str.slice(0, 10),
                     pl.col("market_value_date").cast(pl.String).str.slice(0, 7).alias("ano_mes"))
    return f.join(k, on=["company_id", "ano_mes"], how="inner").sort(KEY)


def mark_forecast(log: pl.DataFrame) -> dict:
    """Quantas linhas ganham a marca na regra b, na formação B da rodada3 (contra o marcas.csv que a rodada3_base leu), em base_principal e em observacoes_auditadas
    (contra a coluna da marca de cada uma). As linhas da única são também comparadas com o casamento pelo mês da formação (o que comparar_formacao.py usa): um desencontro
    aqui vai parar marcas.py."""
    out = {"regra_escolhida": REGRA_MARCA, "nota": "regra a: nenhuma linha ganha a marca; regra b: as contagens abaixo",
           "log": {"linhas": log.height, "por_origem": _counts(log, "origem")}}
    flags_path = (read_json(OLD_BASE / "base_rodada.json")["inputs"] or {}).get("row_flags")
    marked = pl.read_csv(flags_path, infer_schema_length=0).filter(pl.col(MARK) == "true").select(KEY) if flags_path and Path(flags_path).exists() else None
    formation = pl.read_parquet(OLD_FORMATION / "B/resultado" / PANEL_TABLE, columns=[*KEY, "market_value_date"])
    tables = {"formacao_B": (formation, marked)}
    dates = formation.select("company_id", pl.col("formation_date").cast(pl.String).str.slice(0, 10), "market_value_date")
    for name in ("base_principal", "observacoes_auditadas"):  # a data do valor de mercado é a da linha da formação B (a marca é calculada sobre ela)
        columns = list(pl.read_parquet_schema(OLD_BASE / f"{name}.parquet"))
        frame = pl.read_parquet(OLD_BASE / f"{name}.parquet", columns=[*KEY, *([MARK] if MARK in columns else [])]).with_columns(
            pl.col("formation_date").cast(pl.String).str.slice(0, 10)).join(dates, on=KEY, how="left")
        was = frame.filter(pl.col(MARK).fill_null(False)).select("company_id", pl.col("formation_date").cast(pl.String).str.slice(0, 10)) if MARK in columns else None
        tables[name] = (frame, was)
    lists = []
    for name, (frame, was) in tables.items():
        hit = mark_hits(frame, log)
        new = hit.join(was, on=KEY, how="anti") if was is not None else hit
        unica = hit.filter(pl.col("origem").str.contains("unica:"))
        by_formation = on_formation(frame.select(KEY), corrections().filter(pl.col("mudanca") != "na_na")).select(KEY)
        out[name] = {"linhas": frame.height, "marcadas_hoje": was.height if was is not None else None, "acertadas_pelo_log": hit.height,
                     "acertadas_pela_unica": unica.height, "ganham_a_marca": new.height, "marcadas_depois": (was.height if was is not None else 0) + new.height,
                     "ganham_por_origem": _counts(new.with_columns(pl.col("origem").str.split("|")).explode("origem"), "origem"),
                     "ganham_por_data": _counts(new, "formation_date"), "companhias_que_ganham": new["company_id"].n_unique(),
                     "unica_pelo_mes_da_formacao": by_formation.height,
                     "desencontro_mes_valor_vs_formacao": unica.select(KEY).join(by_formation, on=KEY, how="anti").height
                     + by_formation.join(unica.select(KEY), on=KEY, how="anti").height}
        lists.append(new.with_columns(pl.lit(name).alias("tabela")))
    if lists:
        pl.concat(lists).select("tabela", *KEY, "ano_mes", "origem").write_csv(OUT / "previsao_marca.csv")
    return out


def _counts(frame: pl.DataFrame, *by) -> dict:
    return {"|".join(str(v) for v in k): int(n) for *k, n in frame.group_by(*by).len().sort(*by).iter_rows()}


def main():
    guard_published()
    out = O / "preflight.json"
    assert_writable(out, OUT)
    out.unlink(missing_ok=True)
    OUT.mkdir(exist_ok=True)
    for p in OUT.glob("*"):
        if p.is_file():
            p.unlink()
    before = preflight_identity()
    res = {}
    try:
        cap = capitalization()
        diff = capitalization_diff()
        check(res, "capitalizacao", diff["ok"], **cap, contra_a_da_auditoria=diff)
    except SystemExit as error:
        check(res, "capitalizacao", False, erro=str(error))
    for name, found in (("base_vigente", old_base_files()), ("catalogo", catalog())):
        check(res, name, found.pop("ok"), **found)
    inputs = old_base_inputs() if (OLD_BASE / "manifest.json").exists() else {}
    formations = old_formations(inputs)
    check(res, "formacoes_da_rodada3", all(v["ok"] for v in formations.values()), **formations)
    kept = kept_inputs(inputs)
    check(res, "insumos_mantidos", kept.pop("ok"), **kept)
    res["pastas_novas"] = {"informativo": True, **{rel(p): p.exists() for p in (STAGING, FORMATION, MARKS, RUN_BASE, NEW_BASE)}}
    ok = all(v["ok"] for k, v in res.items() if k != "pastas_novas")
    result = {"tudo_ok": ok, "checagens": res, "identidade": before}
    if ok:
        fixes = corrections()
        fixes.write_csv(OUT / "correcoes_unica.csv")
        result["previsao"] = forecast(fixes)
        log = mark_log()
        log.write_csv(OUT / "log_marca.csv")
        result["previsao"]["marca"] = mark_forecast(log)
        result["tudo_ok"] = ok = result["previsao"]["formacao_B"]["valor_lido_diferente_do_antes"] == 0
        write_json(OUT / "previsao.json", result["previsao"])
    write_json(SNAPSHOT, snapshot())
    result["protegidos_sha256"] = sha(SNAPSHOT)
    result["capitalizacao_lida"] = rel(CAPITALIZATION)
    if preflight_identity() != before:
        raise SystemExit("um arquivo conferido mudou durante o preflight: rode de novo")
    write_json(out, result)
    print(json.dumps({"tudo_ok": ok, "reprovadas": [k for k, v in res.items() if k != "pastas_novas" and not v["ok"]],
                      "previsao": {k: v.get("por_correcao_e_mudanca") for k, v in (result.get("previsao") or {}).items()}}, ensure_ascii=False))
    if not ok:
        sys.exit("pré-condição reprovada (preflight.json)")


if __name__ == "__main__":
    main()
