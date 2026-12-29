"""Etapas da capitalização nova da base (fase F, F4): o valor de mercado entra num passo próprio, depois da trava e antes das decisões.

A trava compara a base nova com a anterior só pelo que o painel mudou, e a configuração da formação só troca o painel. Uma tabela de capitalização
nova (a base inteira da F2) muda o valor de mercado de muitas linhas por uma causa que não é o painel, e a trava a reprovaria. Como na base
capunica de 04/12/2026 (tag arquivo-pre-c1, versionado/audits/base_capunica_20261204) e nas decisões da base (``decisoes``, "Dois passos, cada um
com controle"), a troca é isolada: mesmo painel, mesmo mercado, mesma configuração, só a tabela muda.

1. ``configurar-capitalizacao``: copia as configurações das formações A e B que a cadeia aprovou e troca só ``inputs.market_capitalization`` e a saída.
2. ``formation`` (o motor), A e B.
3. ``conferir-formacao-capitalizacao``: contra as formações da trava, só mudam as colunas do valor de mercado, e em toda linha elas são a célula da
   tabela anterior (antes) e da nova (depois). Todo outro arquivo é igual byte a byte. Todo valor que muda tem de estar na lista das diferenças que a
   base inteira gravou (diferencas_vigente.csv), com o mesmo antes e o mesmo depois, e leva daí a correção que o mudou. Aprovada, refaz a marca ``capitalizacao_viva_corrigida`` e
   grava a configuração da base: a que a trava aprovou, com a formação nova, a marca e a saída trocadas.
4. ``prepare-estimation`` (o motor).
5. ``conferir-capitalizacao``: contra a base da trava, nenhuma linha entra nem sai; uma coluna só muda se o mapa de colunas a liga ao valor de mercado,
   e só em linha cuja formação mudou; as variáveis são recalculadas do valor de mercado gravado; a cópia winsorizada é recalculada pelos limites
   gravados, e um limite só muda em variável e data com linha mudada.

A marca (regra b, pesquisador, 05/12/2026: a marca cobre a linha cujo valor veio de correção da curadoria viva): com a tabela da base inteira, a
lista das correções é o log_marca.csv dela, um log só. A marca passa a ser exatamente a desse log. As marcas das correções antigas (unit, direitos
econômicos, quantidade documental, v15.3, v17) dizem que correção a linha teve naquela versão e seguem como estão; o recibo conta em quantas linhas
marcadas o valor mudou.

A marca ``capitalizacao_prova_posterior`` (pesquisador, 13/12/2026, cartão "Corrige, com a data da prova"): o valor do mês foi corrigido por um documento
entregue depois do mês. O número é o certo para o mês, mas quem investia então não o tinha; o estudo que quiser só o que se sabia filtra por ela. Desde
24/12/2026 (pesquisador, cartão "Marcar todas, numa coluna só"; auditoria do programa, achado D1) a marca cobre, além do registro do erro provado
(``erro_provado_prova_posterior``), as correções que a própria FF3 faz com documento posterior ao mês (PROOF_COLUMNS: FRE desmentido ou mantido por
informação posterior, distribuição do RAD, leitura descartada ou corrigida, tesouraria pela posição ou pela versão posterior, mudança sem data, conversão
desmentida, movimento que não houve). Uma coluna da FF3 só marca a linha se a data da prova dela é posterior à data de informação da linha (``a``) ou está
vazia; o FRE mantido por informação posterior marca sempre (ALWAYS), e a data dele nunca é até ``a``. O FRE só confirmado depois (``fre_confirmacao_posterior`` sem ``fre_mantido_por_informacao_posterior``) não marca: o documento posterior repete um
número que já era público e que a seleção da época já usaria. A lista ``capitalizacao/prova_posterior.csv`` traz, por linha da formação, as colunas que
marcaram e a data da prova mais tardia. A tabela sem a coluna do erro provado não dá a marca.

A pasta <staging>/base_capitalizacao tem o formato do staging de uma cadeia (formacao/, camadas/, base/): a base seguinte a usa em
``staging_anterior``. Liga-se com ``capitalizacao_nova`` na configuração da cadeia: {"tabela": <parquet>, "log_marca": <csv>}. A pasta tem de ser a saída
de ``atualizar capitalizacao --base-inteira --comparar <a tabela que a formação da trava leu>``: a do mês novo tem os mesmos nomes de arquivo, mas o log
dela só traz o mês novo e apagaria a marca das outras correções.
"""
import json
import shutil
from pathlib import Path

import polars as pl

from marketdata.cadeia_base.comum import (CAPITALIZATION_MARKS, FORMATION_FILES, KEY, LAYER_OUTPUTS, PANEL_TABLE, absolute, approved, assert_writable, exact_differs,
                                          guard_published, identity, key, lookup, modules, read_json, real, rel, sha, write_json)

IDENTITY = ("comum", "config", "capitalizacao")
VALUE = "market_value"
VALUE_COLUMNS = {VALUE: "me_documental", "market_value_date": "d", "market_value_reference": "mktcap_serie_v2"}
FILLED = "market_signals.filled.market_value"
FORMATION_MANIFEST = {"config.inputs.market_capitalization", "config.output", FILLED}
MARK = "capitalizacao_viva_corrigida"
(PROOF,) = CAPITALIZATION_MARKS  # capitalizacao_prova_posterior
PROOF_COLUMN = "erro_provado_prova_posterior"  # capitalizacao.COLUNAS_DATA_PROVA
# coluna de prova posterior da tabela -> coluna com a data da prova (e04_capitalizacao). A primeira é a do registro do erro provado; as outras, da própria FF3.
PROOF_COLUMNS = {PROOF_COLUMN: "erro_provado_data_prova",
                 "fre_desmentido_prova_posterior": "fre_desmentido_data_prova",
                 "fre_mantido_por_informacao_posterior": "fre_data_informacao_posterior",
                 "fre_rad_distribuicao_prova_posterior": "fre_rad_distribuicao_data_prova",
                 "leitura_descartada_prova_posterior": "leitura_descartada_data_prova",
                 "leitura_corrigida_prova_posterior": "leitura_corrigida_data_prova",
                 "tesouraria_prova_posterior_ON": "tesouraria_data_prova_ON", "tesouraria_prova_posterior_PN": "tesouraria_data_prova_PN",
                 "tes_uso_de_versao_posterior_ON": "tes_pub_versao_ON", "tes_uso_de_versao_posterior_PN": "tes_pub_versao_PN",
                 "uso_de_versao_posterior_ON": "pub_ON", "uso_de_versao_posterior_PN": "pub_PN",
                 "mudanca_sem_data_prova_posterior": "mudanca_sem_data_data_prova",
                 "conversao_desmentida_prova_posterior": "conversao_desmentida_data_prova",
                 "movimento_que_nao_houve_prova_posterior": "movimento_que_nao_houve_data_prova"}
# colunas da FF3 que marcam sempre, sem o teste da data (revisão independente do PR 213, A1): a coluna só é verdadeira quando o registro refeito com os
# documentos entregues até o corte tiraria o FRE; uma data até ``a`` na coluna da data é de documento que não confirma o número (023574, 11/2019 a 03/2020:
# a versão 2 do ITR de 12/11/2019 repete o número antigo e só a DFP de 30/03/2020 confirma o do FRE). Valor: as colunas de data que valem na falta da própria.
ALWAYS = {"fre_mantido_por_informacao_posterior": ("fre_data_confirmacao",)}
OLD_MARKS = ("capitalizacao_unit", "capitalizacao_unit_alupar", "capitalizacao_direitos_economicos", "capitalizacao_quantidade_documental",
             "capitalizacao_corrigida", "capitalizacao_v17_corrigida")
FIELDS = ("tabela", "log_marca")
WHOLE_BASE = "base_inteira"
DIFFERENCES = "diferencas_vigente.csv"  # capitalizacao.SAIDA_DIFERENCAS_VIGENTE
RULES = "regras.json"
BASE_LINE = "linha_base"  # a tabela nova mudou o valor sem correção do pacote: é a linha-base (FF3) que mudou
TOLERANCE = 1e-9


def ligada(c) -> dict:
    """{"tabela", "log_marca"} como caminhos, ou {} sem ``capitalizacao_nova`` na configuração da cadeia."""
    raw = c.raw.get("capitalizacao_nova")
    if raw is None:
        return {}
    if not isinstance(raw, dict) or set(raw) != set(FIELDS) or not all(isinstance(v, str) and v for v in raw.values()):
        raise SystemExit(f"capitalizacao_nova pede exatamente {list(FIELDS)}, com o caminho de cada um")
    return {k: c.path(raw[k]) for k in FIELDS}


def folder(c) -> Path:
    return c.BASE_STAGING / "base_capitalizacao"


def base_folder(c) -> Path:
    return folder(c) / "base"


def table_manifest(c) -> dict:
    """O manifest da pasta da tabela nova, só se ela é a saída da base inteira."""
    path = ligada(c)["tabela"].parent / "manifest.json"
    manifest = read_json(path)
    if manifest.get("modo") != WHOLE_BASE:
        raise SystemExit(f"capitalizacao_nova pede a saída da base inteira; {path} é do modo {manifest.get('modo')!r}")
    return manifest


def rules_file(c, manifest: dict) -> Path:
    """O regras.json com que a tabela foi feita, ainda o mesmo."""
    recorded = (manifest.get("regras") or {}).get(RULES) or {}
    path = c.path(recorded["caminho"]) if recorded.get("caminho") else None
    if path is None or not path.is_file() or sha(path) != recorded.get("sha256"):
        raise SystemExit(f"o {RULES} com que a capitalização nova foi feita não está mais em {path}")
    return path


def check_log(c) -> None:
    """O log da marca refeito da própria tabela: um log de outra saída, ou só de parte dos meses, deixaria a marca errada sem aviso."""
    from marketdata.live.capitalizacao import log_marca_base_inteira

    files = ligada(c)
    table = pl.read_parquet(files["tabela"])
    missing = {"me_documental_linha_base", "correcao_base_inteira"} - set(table.columns)
    if missing:
        raise SystemExit(f"a tabela da capitalização nova não tem {sorted(missing)}: não é a da base inteira")
    expected = log_marca_base_inteira(table, read_json(rules_file(c, table_manifest(c)))).cast(pl.String)
    if not expected.equals(pl.read_csv(files["log_marca"], infer_schema_length=0).cast(pl.String)):
        raise SystemExit(f"{files['log_marca']} não é o log que a própria tabela dá (log_marca_base_inteira)")


def checked_inputs(c) -> dict:
    """O sha256 da tabela nova, do log e da lista das diferenças, iguais aos que o manifest da base inteira registrou (saidas_sha256)."""
    files = ligada(c)
    if not files:
        raise SystemExit("a configuração da cadeia não tem capitalizacao_nova: o valor de mercado fica o da base anterior")
    recorded = table_manifest(c).get("saidas_sha256") or {}
    out = {}
    for name, path in {**files, "diferencas": files["tabela"].parent / DIFFERENCES}.items():
        if not path.is_file():
            raise SystemExit(f"capitalizacao_nova.{name}: falta {path}" + (" (rode a base inteira com --comparar)" if name == "diferencas" else ""))
        out[name] = sha(path)
        if path.parent != files["tabela"].parent or recorded.get(path.name) != out[name]:
            raise SystemExit(f"capitalizacao_nova.{name}: {path} não é a saída que o manifest.json da tabela registrou")
    return out


def _day(column: str) -> pl.Expr:
    return pl.col(column).cast(pl.String).str.slice(0, 10)


def _keyed(frame: pl.DataFrame) -> pl.DataFrame:
    return frame.with_columns(pl.col("company_id").cast(pl.String), _day("formation_date").alias("formation_date"))


def monthly(path, columns) -> pl.DataFrame:
    """As linhas mensais da tabela de capitalização, com os nomes que a formação lhes dá (market_signals.market_value)."""
    source = pl.read_parquet(real(path), columns=["company_id", "ano_mes", "finalidade", *[VALUE_COLUMNS[n] for n in columns]])
    return (source.filter(pl.col("finalidade") == "mensal")
            .select("company_id", pl.col("ano_mes").cast(pl.String), *[(_day(VALUE_COLUMNS[n]) if n == "market_value_date" else pl.col(VALUE_COLUMNS[n])).alias(n)
                                                                    for n in columns]))


def configurar(c) -> dict:
    """Etapa 1: <staging>/base_capitalizacao/formacao/{A,B}/formacao.json, das que a trava aprovou, com a tabela nova."""
    from marketdata.cadeia_base.copiar import approved_lock

    guard_published(c)
    digests = checked_inputs(c)
    check_log(c)
    compared = ((table_manifest(c).get("insumos") or {}).get("comparar") or {}).get("sha256")
    approved_lock(c)
    out = folder(c)
    assert_writable(c, out)
    if out.exists():
        raise SystemExit(f"{out} já existe")
    formation = approved(c, "formacao/comparacao.json", modules("comum", "config", "formacao"))["sha256"]
    configs, summary = {}, {}
    for run in ("A", "B"):
        source = c.FORMATION / run
        if sha(source / "resultado" / PANEL_TABLE) != formation.get(f"painel_{run}"):
            raise SystemExit(f"a formação {run} não é a que comparar-formacao aprovou")
        cfg = read_json(source / "formacao.json")
        old = (cfg.get("inputs") or {}).get("market_capitalization")
        if not old or cfg.get("market_signals") is None:
            raise SystemExit(f"a formação {run} não lê capitalização (inputs.market_capitalization e market_signals)")
        recorded = read_json(source / "resultado/manifest.json")["inputs"]
        if lookup(c, recorded, old) != sha(old):
            raise SystemExit(f"a capitalização da formação {run} não é mais a que ela leu: {old}")
        if compared != sha(old):
            raise SystemExit(f"a base inteira listou as diferenças contra outra tabela, não contra a que a formação {run} leu ({old}): refaça-a com --comparar nela")
        new = json.loads(json.dumps(cfg))
        new["inputs"]["market_capitalization"] = absolute(c, ligada(c)["tabela"])
        new["output"] = absolute(c, out / "formacao" / run / "resultado")
        configs[run] = new
        summary[run] = {"origem": rel(c, source / "formacao.json"), "origem_sha256": sha(source / "formacao.json"), "capitalizacao_antes": rel(c, old),
                        "capitalizacao_antes_sha256": sha(old)}
    for run, new in configs.items():
        write_json(out / "formacao" / run / "formacao.json", new)
        summary[run]["configuracao_sha256"] = sha(out / "formacao" / run / "formacao.json")
    result = {"tudo_ok": True, **summary, "capitalizacao": digests, "base_da_trava_sha256": sha(c.RUN_BASE / "resultado/base_principal.parquet"),
              "identidade": identity(c, *modules(*IDENTITY))}
    write_json(c.O / "capitalizacao/configuracao.json", result)
    print(json.dumps({"formacoes": [str(out / "formacao" / r / "formacao.json") for r in configs]}, ensure_ascii=False))
    return result


def _approved_config(c) -> dict:
    """O recibo da etapa 1, com a tabela, o log e a base da trava ainda os que ela viu."""
    config = approved(c, "capitalizacao/configuracao.json", modules(*IDENTITY))
    if checked_inputs(c) != config["capitalizacao"]:
        raise SystemExit("a tabela da capitalização nova ou o log mudaram depois de configurar-capitalizacao: recomece o passo")
    if sha(c.RUN_BASE / "resultado/base_principal.parquet") != config["base_da_trava_sha256"]:
        raise SystemExit("a base da trava mudou depois de configurar-capitalizacao: recomece o passo")
    for run in ("A", "B"):
        if sha(folder(c) / "formacao" / run / "formacao.json") != config[run]["configuracao_sha256"]:
            raise SystemExit(f"a configuração da formação {run} mudou depois de configurar-capitalizacao")
    return config


def compare_values(old: pl.DataFrame, new: pl.DataFrame, table_old: pl.DataFrame, table_new: pl.DataFrame) -> tuple:
    """(resumo, linhas mudadas): o painel da formação dos dois lados. Só as colunas do valor de mercado mudam, e em toda linha elas são a célula da tabela
    do seu lado no mês da formação (vazio onde a tabela não tem a linha). Linhas mudadas: KEY, com o antes e o depois do valor e da data."""
    old, new = _keyed(old), _keyed(new)
    out = {"colunas_iguais": old.columns == new.columns, "linhas_iguais": old.select(KEY).equals(new.select(KEY)), "colunas_fora": [], "fora_da_tabela": {}}
    empty = old.clear().select(KEY)
    if not out["colunas_iguais"] or not out["linhas_iguais"] or old.select(KEY).is_duplicated().any():
        return out | {"ok": False}, empty
    values = [n for n in VALUE_COLUMNS if n in old.columns]
    both = pl.concat([old, new.rename({n: n + "__b" for n in new.columns})], how="horizontal")
    differs = {n: exact_differs(n, n + "__b", old.schema[n], new.schema[n]) for n in old.columns if n not in KEY}
    flags = both.select(*[e.fill_null(True).alias(n) for n, e in differs.items()])
    out["colunas_fora"] = sorted(n for n in flags.columns if n not in values and flags[n].any())
    for side, frame, table in (("antes", old, table_old), ("depois", new, table_new)):
        j = frame.with_columns(pl.col("formation_date").str.slice(0, 7).alias("ano_mes")).join(table, on=["company_id", "ano_mes"], how="left", suffix="__t")
        for n in values:
            bad = j.filter(exact_differs(n, n + "__t", frame.schema[n], table.schema[n])).height
            if bad:
                out["fora_da_tabela"][f"{side}:{n}"] = bad
    changed = both.filter(pl.Series(flags.select(pl.any_horizontal(values)).to_series())).select(
        *KEY, *[pl.col(n + s).alias(n + t) for n in values for s, t in (("", "_antes"), ("__b", "_depois"))])
    moved = exact_differs(f"{VALUE}_antes", f"{VALUE}_depois", old.schema[VALUE], new.schema[VALUE])
    kind = (pl.when(~moved).then(pl.lit("so_data_ou_referencia")).when(pl.col(f"{VALUE}_antes").is_null()).then(pl.lit("ganha"))
            .when(pl.col(f"{VALUE}_depois").is_null()).then(pl.lit("perde")).otherwise(pl.lit("troca")))
    changed = changed.with_columns(kind.alias("mudanca"))
    out["linhas"], out["mudancas"] = {"total": old.height, "mudadas": changed.height}, dict(sorted(changed.group_by("mudanca").len().iter_rows()))
    out["ok"] = not out["colunas_fora"] and not out["fora_da_tabela"]
    return out, changed


def explained(changed: pl.DataFrame, differences: pl.DataFrame) -> tuple:
    """(resumo, linhas mudadas com a coluna ``correcao``): cada valor mudado tem de estar na lista das diferenças da base inteira, no mês da formação, com o
    mesmo antes e o mesmo depois. A lista não traz diferença até a tolerância dela (capitalizacao.TOL): essa conta à parte, como arredondamento."""
    from marketdata.live.capitalizacao import TOL

    before, after = pl.col(f"{VALUE}_antes"), pl.col(f"{VALUE}_depois")
    listed = (differences.filter(pl.col("finalidade") == "mensal")
              .select("company_id", pl.col("ano_mes").cast(pl.String), pl.col("me_vigente").cast(pl.Float64), pl.col("me_base_inteira").cast(pl.Float64),
                      pl.col("correcao_base_inteira").cast(pl.String).fill_null(BASE_LINE).alias("correcao"), pl.lit(True).alias("@listed")))
    j = (changed.with_columns(pl.col("formation_date").str.slice(0, 7).alias("ano_mes"))
         .join(listed, on=["company_id", "ano_mes"], how="left", maintain_order="left"))
    same = before.eq_missing(pl.col("me_vigente")) & after.eq_missing(pl.col("me_base_inteira"))
    rounding = ((after - before).abs() <= TOL * before.abs()).fill_null(False) & pl.col("@listed").is_null()
    kind = (pl.when(pl.col("mudanca") == "so_data_ou_referencia").then(pl.lit(None, pl.String)).when(pl.col("@listed").fill_null(False) & same).then(pl.col("correcao"))
            .when(rounding).then(pl.lit("arredondamento")).otherwise(pl.lit("@sem_explicacao")))
    j = j.with_columns(kind.alias("correcao"))
    loose = j.filter(pl.col("correcao") == "@sem_explicacao")
    counts = {f"{k}|{m}": n for k, m, n in j.filter(pl.col("correcao").is_not_null()).group_by("correcao", "mudanca").len().sort("correcao", "mudanca").iter_rows()}
    return ({"ok": not loose.height, "por_correcao_e_mudanca": counts, "sem_explicacao": [list(r) for r in loose.select(KEY).head(50).rows()], "linhas_sem_explicacao": loose.height},
            j.select(*changed.columns, "correcao"))


def unexplained_marks(changed: pl.DataFrame, marks: pl.DataFrame) -> pl.DataFrame:
    """As linhas com marca de correção antiga e valor mudado que o log novo não cobre: a marca diz o que se corrigiu então, não de onde vem o valor de hoje."""
    old = [n for n in OLD_MARKS if n in marks.columns]
    if not old:
        return changed.clear().with_columns(pl.lit(None, pl.String).alias("marcas_antigas"))
    names = pl.concat_str([pl.when(pl.col(n) == "true").then(pl.lit(n)) for n in old], separator="|", ignore_nulls=True).alias("marcas_antigas")
    moved = changed.filter(pl.col("mudanca") != "so_data_ou_referencia")
    return moved.join(marks.filter(pl.col(MARK) != "true").select(*KEY, names).filter(pl.col("marcas_antigas") != ""), on=KEY, how="inner")


def formation_manifest(c, old: dict, new: dict, before, after, filled: tuple) -> dict:
    """O manifest da formação: mudam a capitalização, a saída e a contagem de valores de mercado preenchidos, recontada nos dois painéis."""
    from marketdata.cadeia_base.formacao import flat

    a, b = ({k: v for k, v in flat({k: v for k, v in m.items() if k != "inputs"}).items()} for m in (old, new))
    changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    ia, ib = ({key(c, k): v for k, v in m["inputs"].items()} for m in (old, new))
    ca, cb = key(c, before), key(c, after)
    inputs = ia.pop(ca, None) == sha(before) and ib.pop(cb, None) == sha(after) and ia == ib
    counts = (a.get(FILLED), b.get(FILLED)) == filled
    loose = sorted(set(changed) - FORMATION_MANIFEST)
    return {"campos_mudados": changed, "fora_do_esperado": loose, "insumos_ok": inputs, "preenchidos": list(filled), "preenchidos_ok": counts,
            "ok": not loose and inputs and counts}


def _compare_formation(c, run: str) -> tuple:
    old, new = c.FORMATION / run / "resultado", folder(c) / "formacao" / run / "resultado"
    before, after = (read_json(p.parent / "formacao.json")["inputs"]["market_capitalization"] for p in (old, new))
    names = [{p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file()} for d in (old, new)]
    out = {"arquivos_so_num_lado": sorted(names[0] ^ names[1]),
           "arquivos_diferentes": sorted(n for n in names[0] & names[1] if n not in (PANEL_TABLE, "manifest.json") and sha(old / n) != sha(new / n))}
    a, b = pl.read_parquet(old / PANEL_TABLE), pl.read_parquet(new / PANEL_TABLE)
    values = [n for n in VALUE_COLUMNS if n in a.columns]
    out["painel"], changed = compare_values(a, b, monthly(before, values), monthly(after, values))
    filled = tuple(int(f[VALUE].is_not_null().sum()) for f in (a, b))
    out["manifest"] = formation_manifest(c, read_json(old / "manifest.json"), read_json(new / "manifest.json"), before, after, filled)
    out["ok"] = not out["arquivos_so_num_lado"] and not out["arquivos_diferentes"] and out["painel"]["ok"] and out["manifest"]["ok"]
    return out, changed


def mark_rows(formation: pl.DataFrame, log: pl.DataFrame) -> pl.DataFrame:
    """As linhas da formação cujo mês do valor de mercado está no log, como live/base.row_flags liga a marca."""
    months = log.select("company_id", pl.col("ano_mes").cast(pl.String)).unique()
    return (_keyed(formation).select(*KEY, _day("market_value_date").str.slice(0, 7).alias("ano_mes"))
            .join(months, on=["company_id", "ano_mes"], how="semi").select(KEY))


def late_proof(table: pl.DataFrame) -> pl.DataFrame | None:
    """Os meses da tabela cujo valor depende de documento entregue depois do mês, ou None na tabela sem a coluna do erro provado. Colunas: company_id,
    ano_mes, ``colunas`` (as de PROOF_COLUMNS que marcaram, separadas por ";") e ``data_prova`` (a mais tardia, AAAA-MM-DD, ou vazia). A coluna do erro
    provado vale como a tabela a traz; uma coluna da FF3 só marca se a data da prova dela é posterior à data de informação da linha (``a``) ou está vazia,
    menos as de ALWAYS, que marcam sempre e nunca gravam data até ``a`` (a data da confirmação quando posterior, senão vazia)."""
    if PROOF_COLUMN not in table.columns:
        return None
    hits, dates = [], []
    for flag, date in PROOF_COLUMNS.items():
        if flag not in table.columns:
            continue
        on = pl.col(flag).cast(pl.Boolean).fill_null(False)
        day = pl.col(date).cast(pl.String).str.slice(0, 10) if date in table.columns else pl.lit(None, pl.String)
        if flag in ALWAYS and "a" in table.columns:
            after = lambda d: pl.when(d > pl.col("a").cast(pl.String).str.slice(0, 10)).then(d)
            other = [after(pl.col(k).cast(pl.String).str.slice(0, 10)) for k in ALWAYS[flag] if k in table.columns]
            day = pl.coalesce([after(day), *other])
        elif flag != PROOF_COLUMN and "a" in table.columns:
            on = on & (day.is_null() | (day > pl.col("a").cast(pl.String).str.slice(0, 10)))
        hits.append(pl.when(on).then(pl.lit(flag)))
        dates.append(pl.when(on).then(day))
    out = table.filter(pl.col("finalidade") == "mensal").select(
        "company_id", pl.col("ano_mes").cast(pl.String), pl.concat_str(hits, separator=";", ignore_nulls=True).alias("colunas"),
        pl.max_horizontal(dates).alias("data_prova"))
    return out.filter(pl.col("colunas") != "")


def proof_columns_report(table: pl.DataFrame, late: pl.DataFrame | None) -> dict | None:
    """Para o recibo: as colunas de PROOF_COLUMNS que a tabela não traz e os meses que cada uma marcou."""
    if late is None:
        return None
    count = lambda flag: late.filter(pl.col("colunas").str.split(";").list.contains(flag)).height
    return {"ausentes_da_tabela": [f for f in PROOF_COLUMNS if f not in table.columns], "meses_por_coluna": {f: count(f) for f in PROOF_COLUMNS if f in table.columns}}


def new_marks(marks: pl.DataFrame, formation: pl.DataFrame, log: pl.DataFrame, late: pl.DataFrame | None = None) -> pl.DataFrame:
    """A tabela de marcas com ``capitalizacao_viva_corrigida`` igual ao log novo ("true"/"false") e, com ``late``, ``capitalizacao_prova_posterior`` igual aos
    meses dele; as outras colunas e a ordem não mudam."""
    if MARK not in marks.columns:
        raise SystemExit(f"a tabela de marcas da base não tem {MARK}")
    if late is None and PROOF in marks.columns:
        raise SystemExit(f"a base anterior tem {PROOF}, mas a tabela nova não tem {PROOF_COLUMN}: refaça-a com a data da prova")
    for name, months in ((MARK, log), (PROOF, late)):
        if months is not None:
            hit = mark_rows(formation, months).with_columns(pl.lit("true").alias("@hit"))
            marks = marks.join(hit, on=KEY, how="left", maintain_order="left").with_columns(pl.col("@hit").fill_null("false").alias(name)).drop("@hit")
    return marks


def conferir_formacao(c) -> dict:
    """Etapa 3: as formações com a capitalização nova contra as da trava; aprovadas, a marca, as camadas e a configuração da base."""
    guard_published(c)
    config = _approved_config(c)
    out, target = folder(c), base_folder(c)
    assert_writable(c, out)
    for p in (out / "camadas", target):
        if p.exists():
            raise SystemExit(f"{p} já existe")
    result, rows = {}, {}
    differences = pl.read_csv(ligada(c)["tabela"].parent / DIFFERENCES, infer_schema_length=0)
    for run in ("A", "B"):
        result[run], rows[run] = _compare_formation(c, run)
        if result[run]["ok"]:
            result[run]["explicacao"], rows[run] = explained(rows[run], differences)
            result[run]["ok"] = result[run]["explicacao"]["ok"]
    ok = result["A"]["ok"] and result["B"]["ok"]
    receipt = {"tudo_ok": ok, **result, "capitalizacao": config["capitalizacao"], "identidade": identity(c, *modules(*IDENTITY))}
    if not ok:
        write_json(c.O / "capitalizacao/formacao.json", receipt)
        raise SystemExit("a formação com a capitalização nova mudou além do valor de mercado, ou um valor mudou fora da lista das diferenças: ver capitalizacao/formacao.json")
    changed, formation = rows["B"], out / "formacao/B/resultado"
    changed.sort(KEY).write_csv(c.O / "capitalizacao/linhas_mudadas.csv")
    edges = changed.filter(pl.col("mudanca").is_in(["ganha", "perde"])).sort("mudanca", *KEY)
    edges.write_csv(c.O / "capitalizacao/ganharam_e_perderam_valor.csv")
    log = pl.read_csv(ligada(c)["log_marca"], infer_schema_length=0)
    old_marks = pl.read_csv(c.LAYERS / "marcas.csv", infer_schema_length=0)
    table = pl.read_parquet(ligada(c)["tabela"])
    late = late_proof(table)
    if late is not None:
        proof = _keyed(pl.read_parquet(formation / PANEL_TABLE, columns=[*KEY, "market_value_date"])).select(*KEY, _day("market_value_date").str.slice(0, 7).alias("ano_mes"))
        proof.join(late, on=["company_id", "ano_mes"], how="inner").sort(KEY).write_csv(c.O / "capitalizacao/prova_posterior.csv")
    marks = new_marks(old_marks, pl.read_parquet(formation / PANEL_TABLE, columns=[*KEY, "market_value_date"]), log, late)
    (out / "camadas").mkdir(parents=True)
    for name in LAYER_OUTPUTS:
        if name != "marcas.csv":
            shutil.copy2(c.LAYERS / name, out / "camadas" / name)
    (out / "camadas/marcas.csv").write_text(marks.write_csv(), encoding="utf8", newline="")
    stale = unexplained_marks(changed, marks).sort(KEY)
    stale.write_csv(c.O / "capitalizacao/marcas_antigas_fora_do_log.csv")
    touched = old_marks.join(changed.select(KEY), on=KEY, how="semi")
    count = lambda f, n: int((f[n] == "true").sum())
    source = c.RUN_BASE / "base.json"
    cfg = read_json(source)
    new = json.loads(json.dumps(cfg))
    swapped = {**{k: formation / f for k, f in FORMATION_FILES.items() if k in cfg["inputs"]}, "row_flags": out / "camadas/marcas.csv"}
    for k, p in swapped.items():
        new["inputs"][k] = absolute(c, p)
    new["output"] = absolute(c, target / "resultado")
    write_json(target / "base.json", new)
    receipt |= {"marcas": {"antes": count(old_marks, MARK), "depois": count(marks, MARK), "linhas_do_log": log.height,
                           "prova_posterior": count(marks, PROOF) if PROOF in marks.columns else None,
                           "meses_com_prova_posterior_na_tabela": None if late is None else late.height,
                           "prova_posterior_por_coluna": proof_columns_report(table, late),
                           "marcas_antigas_em_linha_com_valor_mudado": {n: count(touched, n) for n in OLD_MARKS if n in touched.columns},
                           "marcas_antigas_com_valor_mudado_fora_do_log": stale.height},
                "ganharam_e_perderam_valor": edges.height,
                "origem": rel(c, source), "origem_sha256": sha(source), "configuracao_sha256": sha(target / "base.json"),
                "trocados": {k: {"antes": cfg["inputs"][k], "depois": new["inputs"][k], "depois_sha256": sha(new["inputs"][k])} for k in swapped},
                "linhas_mudadas_sha256": sha(c.O / "capitalizacao/linhas_mudadas.csv")}
    write_json(c.O / "capitalizacao/formacao.json", receipt)
    print(json.dumps({"tudo_ok": True, "mudancas": result["B"]["painel"]["mudancas"], "marcas": receipt["marcas"], "configuracao": str(target / "base.json")}, ensure_ascii=False))
    return receipt


def _origins(cfg: dict, columns) -> dict:
    from marketdata.cadeia_base.mapa_colunas import column_map

    return column_map(cfg, list(columns))


def value_features(cfg: dict) -> dict:
    """{nome: variável} das regressoras que leem o valor de mercado (fonte, denominador ou dependência)."""
    reads = lambda f: VALUE in (f.get("source"), f.get("denominator"), *(f.get("dependencies") or []))
    return {f["name"]: f for f in cfg["features"] if reads(f)}


def recalculated(frame: pl.DataFrame, cfg: dict, before: pl.DataFrame) -> dict:
    """As variáveis que leem o valor de mercado, recalculadas dele: {nome: linhas fora}. A variável que ficou vazia também reprova, se a base da trava
    (``before``) a tinha na linha e as parcelas ainda dão um número. Transformação que esta etapa não sabe recalcular reprova."""
    names = [n for n in value_features(cfg) if n in frame.columns and n in before.columns]
    frame = _keyed(frame).join(_keyed(before).select(*KEY, *[(pl.col(n).is_not_null() & ~pl.col(n).cast(pl.Float64).is_nan()).alias("@had_" + n) for n in names]),
                               on=KEY, how="left", maintain_order="left")
    out = {}
    for name, f in value_features(cfg).items():
        if name not in frame.columns:
            continue
        value = pl.col(VALUE).cast(pl.Float64)
        shape = (f.get("transform"), f.get("source") == VALUE, f.get("denominator") == VALUE)
        if shape == ("log_positive", True, False):
            expected = value.log()
        elif shape in (("ratio", False, True), ("log_ratio", False, True)) and f["source"] in frame.columns:
            expected = pl.col(f["source"]).cast(pl.Float64) / value
            expected = expected.log() if shape[0] == "log_ratio" else expected
        else:
            out[name] = "transformação sem recálculo"
            continue
        got = pl.col(name).cast(pl.Float64)
        filled = (got.is_not_null() & ~got.is_nan()).fill_null(False)
        wrong = filled & ~((got - expected).abs() <= TOLERANCE * (1 + expected.abs())).fill_null(False)
        emptied = ~filled & expected.is_finite().fill_null(False) & (pl.col("@had_" + name).fill_null(False) if name in names else pl.lit(False))
        bad = frame.filter(wrong | emptied).height
        if bad:
            out[name] = bad
    return out


def _moved_limits(a: dict, b: dict, by: str, features: set, dates: set) -> list:
    """Os limites de winsorização que mudaram fora das variáveis do valor de mercado ou das datas com linha mudada."""
    out = [f"{s}: tabela só num lado" for s in sorted(set(a) ^ set(b))]
    keys = ["variable"] + ([by] if by else [])
    norm = lambda t: t.select("variable", *([_day(by).alias(by)] if by else []), pl.col("lower").cast(pl.Float64), pl.col("upper").cast(pl.Float64))
    for suffix in sorted(set(a) & set(b)):
        j = norm(a[suffix]).join(norm(b[suffix]), on=keys, how="full", coalesce=True, suffix="_b", nulls_equal=True)
        moved = j.filter(pl.col("lower").ne_missing(pl.col("lower_b")) | pl.col("upper").ne_missing(pl.col("upper_b")))
        allowed = pl.col("variable").is_in(sorted(features)) & (pl.col(by).is_in(sorted(dates)) if by else pl.lit(bool(dates)))
        out += [f"{suffix}: {r}" for r in moved.filter(~allowed).select(keys).head(10).rows()]
    return out


def table_check(a: pl.DataFrame, b: pl.DataFrame, cfg: dict, changed: pl.DataFrame, marked: pl.DataFrame, by: str, late: pl.DataFrame | None = None) -> dict:
    """Uma tabela da base (base_principal ou observacoes_auditadas) contra a da trava: as mesmas linhas e colunas; muda só a coluna que o mapa liga ao valor
    de mercado, em linha mudada; a marca, em linha em que ela mudou; a cópia winsorizada da variável, na data de uma linha mudada. ``late``: as linhas com a
    marca da prova posterior, que pode ser coluna nova; ela tem de estar nessas linhas e só nelas."""
    a, b = _keyed(a), _keyed(b)
    rows = {"antes": a.height, "depois": b.height, "so_num_lado": a.join(b, on=KEY, how="anti").height + b.join(a, on=KEY, how="anti").height}
    out = {"linhas": rows, "colunas_so_num_lado": sorted((set(a.columns) ^ set(b.columns)) - ({PROOF} if late is not None and PROOF in b.columns else set())),
           "colunas_mudadas": {}, "fora": {}}
    origins = _origins(cfg, a.columns)
    features = value_features(cfg)
    allowed = {n for n, src in origins.items() if set(src) & set(VALUE_COLUMNS)} - {"escopo_equivalente_b3"}
    copies = {n for n in a.columns if any(n.startswith(f + "_winsor") for f in features)}
    j = a.join(b, on=KEY, how="inner", suffix="__b")
    dates = j.join(changed.select(KEY), on=KEY, how="semi").select(_day(by)).to_series().unique().to_list() if by else None
    if late is not None:
        got = b.filter(pl.col(PROOF).cast(pl.String).str.to_lowercase() == "true").select(KEY) if PROOF in b.columns else None
        expected = b.select(KEY).join(late, on=KEY, how="semi")
        wrong = expected.height if got is None else got.join(expected, on=KEY, how="anti").height + expected.join(got, on=KEY, how="anti").height
        out["prova_posterior"] = expected.height
        if wrong or got is None:
            out["fora"][PROOF] = wrong
    for n in (n for n in a.columns if n in b.columns and n not in (*KEY, PROOF if late is not None else "")):
        moved = j.filter(exact_differs(n, n + "__b", a.schema[n], b.schema[n]))
        if not moved.height:
            continue
        out["colunas_mudadas"][n] = moved.height
        if n == MARK:
            outside = moved.join(marked, on=KEY, how="anti").height
        elif n in copies:
            outside = moved.filter(~_day(by).is_in(dates)).height if by else (0 if changed.height else moved.height)
        elif n in allowed:
            outside = moved.join(changed, on=KEY, how="anti").height
        else:
            outside = moved.height
        if outside:
            out["fora"][n] = outside
    out["ok"] = not rows["so_num_lado"] and rows["antes"] == rows["depois"] and not out["colunas_so_num_lado"] and not out["fora"]
    return out


def scenarios(a: dict, b: dict, cfg: dict, limit: int) -> dict:
    """A amostra principal e a tabela de perdas não mudam; a contagem de um cenário só muda se ele exige variável do valor de mercado, no máximo pelas
    linhas mudadas."""
    out = {"ok": True, "mudados": {}, "fora": {}}
    patches = dict(cfg.get("sensitivity_scenarios") or [])
    if "sensibilidade" in a and "sensibilidade" in b:
        ca, cb = (dict(zip(t["scenario"].cast(pl.String).to_list(), t["observations"].cast(pl.Int64).to_list())) for t in (a["sensibilidade"], b["sensibilidade"]))
        for name in sorted(set(ca) | set(cb)):
            x, y = ca.get(name), cb.get(name)
            if x == y:
                continue
            out["mudados"][name] = [x, y]
            required = [f for f in value_features({"features": (patches.get(name) or {}).get("features") or []}).values() if f.get("required", True)]
            if x is None or y is None or not required or abs(x - y) > limit:
                out["fora"][name] = [x, y]
    if "filtros_perdas" in a or "filtros_perdas" in b:
        same = "filtros_perdas" in a and "filtros_perdas" in b and a["filtros_perdas"].equals(b["filtros_perdas"])
        out["filtros_perdas_iguais"] = same
        out["ok"] = same
    out["ok"] = out["ok"] and not out["fora"]
    return out


def base_manifest(c, a: dict, b: dict, swapped: dict) -> dict:
    """O manifest da base: o mesmo código, e os insumos só com os trocados diferentes (a formação nova e a marca)."""
    ia, ib = ({key(c, k): v for k, v in (m.get("inputs") or {}).items()} for m in (a, b))
    for s in swapped.values():
        ia.pop(key(c, s["antes"]), None)
        if ib.pop(key(c, s["depois"]), None) != s["depois_sha256"]:
            return {"ok": False, "nota": f"a base não leu {s['depois']} como aprovado"}
    code = a.get("code_sha256") == b.get("code_sha256")
    return {"ok": ia == ib and code, "insumos_iguais": ia == ib, "codigo_igual": code}


def compare(sides: dict, cfg: dict, changed: pl.DataFrame, marked: pl.DataFrame, late: pl.DataFrame | None = None) -> dict:
    """A base com a capitalização nova contra a da trava. ``sides`` como em decisoes.compare; ``changed``: as linhas da formação cujo valor mudou; ``marked``:
    as linhas cuja marca mudou; ``late``: as linhas com a marca da prova posterior (None: a tabela não a dá)."""
    from marketdata.cadeia_base.decisoes import gretl_check, winsor_check

    A, B = sides["a"], sides["b"]
    w = cfg.get("winsorization") or {}
    by = w.get("by")
    changed, marked = _keyed(changed).select(KEY), _keyed(marked).select(KEY)
    late = None if late is None else _keyed(late).select(KEY)
    tables = {n: table_check(A[n], B[n], cfg, changed, marked, by, late) for n in ("base_principal", "observacoes_auditadas")}
    audited = _keyed(B["observacoes_auditadas"]).join(changed, on=KEY, how="semi")
    dates = set(audited.select(_day(by)).to_series().to_list()) if by else ({"todas"} if changed.height else set())
    main = tables["base_principal"]
    gretl = gretl_check(A, B, {"colunas_mudadas": main["colunas_mudadas"], "colunas_mudadas_fora_das_decisoes": main["fora"],
                               "colunas_novas": [] if late is None else [PROOF], "colunas_retiradas": [],
                               "colunas_retiradas_fora_das_decisoes": []}, cfg)
    out = {"tabelas": tables, "variaveis_fora": {n: recalculated(B[n], cfg, A[n]) for n in tables},
           "winsorizacao": {"fora_dos_limites": winsor_check(_keyed(B["base_principal"]), B["limites"], by, bool(w.get("na_inadmissible"))),
                            "limites_mudados_sem_causa": _moved_limits(A["limites"], B["limites"], by, set(value_features(cfg)), dates)},
           "gretl": gretl, "sensibilidade": scenarios(A, B, cfg, audited.height)}
    out["tudo_ok"] = (all(t["ok"] for t in tables.values()) and not any(out["variaveis_fora"].values()) and not out["winsorizacao"]["fora_dos_limites"]
                      and not out["winsorizacao"]["limites_mudados_sem_causa"] and gretl["ok"] and out["sensibilidade"]["ok"])
    return out


def conferir(c) -> dict:
    """Etapa 5: a base com a capitalização nova contra a da trava."""
    from marketdata.cadeia_base.decisoes import read_side
    from marketdata.utils.files import compute_text_sha256

    guard_published(c)
    _approved_config(c)
    formation = approved(c, "capitalizacao/formacao.json", modules(*IDENTITY))
    target, result = base_folder(c) / "base.json", base_folder(c) / "resultado"
    rows = c.O / "capitalizacao/linhas_mudadas.csv"
    if sha(target) != formation["configuracao_sha256"] or sha(rows) != formation["linhas_mudadas_sha256"]:
        raise SystemExit("a configuração da base ou as linhas mudadas não são as de conferir-formacao-capitalizacao: rode-a de novo")
    sides = {"a": read_side(c.RUN_BASE / "resultado"), "b": read_side(result)}
    if sides["b"]["manifest"].get("configuration_sha256") != compute_text_sha256(target):
        raise SystemExit("a base com a capitalização nova foi preparada com outra configuração (configuration_sha256 do manifest)")
    old, new = (pl.read_csv(p / "marcas.csv", infer_schema_length=0) for p in (c.LAYERS, folder(c) / "camadas"))
    late = new.filter(pl.col(PROOF) == "true") if PROOF in new.columns else None
    marked = old.join(new, on=KEY, how="inner", suffix="_b").filter(pl.col(MARK) != pl.col(MARK + "_b"))
    out = compare(sides, read_json(target), pl.read_csv(rows, infer_schema_length=0), marked, late)
    out["manifest"] = base_manifest(c, sides["a"]["manifest"], sides["b"]["manifest"], formation["trocados"])
    ok = out["tudo_ok"] and out["manifest"]["ok"]
    files = {p.relative_to(result).as_posix(): sha(p) for p in sorted(result.rglob("*")) if p.is_file()}
    summary = {"tudo_ok": ok, "conferencia": out, "sha256": files | {"base.json": sha(target)}, "identidade": identity(c, *modules(*IDENTITY, "decisoes", "mapa_colunas"))}
    write_json(c.O / "capitalizacao/conferencia.json", summary)
    print(json.dumps({"tudo_ok": ok, "fora": {n: t["fora"] for n, t in out["tabelas"].items()}, "cenarios": out["sensibilidade"]["mudados"]}, ensure_ascii=False, default=str))
    if not ok:
        raise SystemExit("a base com a capitalização nova mudou além do que a tabela explica: ver capitalizacao/conferencia.json")
    return summary


def approved_capitalization(c) -> dict:
    """A conferência aprovada, com a identidade atual e cada arquivo da base igual ao registrado."""
    _approved_config(c)
    summary = approved(c, "capitalizacao/conferencia.json", modules(*IDENTITY, "decisoes", "mapa_colunas"))
    result = base_folder(c) / "resultado"
    bad = [n for n, h in summary["sha256"].items() if sha(base_folder(c) / n if n == "base.json" else result / n) != h]
    if bad:
        raise SystemExit(f"a base com a capitalização nova não é a que a conferência aprovou: {bad[:5]}")
    return summary


def current(c) -> tuple:
    """(pasta, sha256 dos arquivos) da base de que o passo seguinte parte: a da capitalização nova, conferida, ou a da trava."""
    from marketdata.cadeia_base.copiar import approved_lock

    lock = approved_lock(c)
    return (base_folder(c), approved_capitalization(c)["sha256"]) if ligada(c) else (c.RUN_BASE, lock.get("sha256") or {})
