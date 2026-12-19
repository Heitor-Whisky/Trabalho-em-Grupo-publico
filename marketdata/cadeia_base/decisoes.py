"""Etapas das decisões da base (B3 da fase F; decisão do pesquisador de 19/12/2026, cartão "Dois passos, cada um com controle").

A cadeia faz a base nova como fez a anterior: a configuração da base anterior com os insumos do painel novo, e a trava compara as duas, célula a célula,
só pelo que o painel mudou. Uma decisão de método tomada depois da base anterior muda colunas de todas as linhas, e a trava a reprovaria. Por isso a
decisão entra num passo próprio, depois da trava e antes da cópia:

1. ``configurar-decisoes``: parte da configuração que a trava aprovou (<staging>/base/base.json) e liga as decisões da configuração da cadeia
   (``decisoes_da_base``), gravando <staging>/base_decisoes/base.json. A configuração só pode mudar nas chaves das decisões e na saída.
2. ``prepare-estimation`` (o motor) sobre ela.
3. ``conferir-decisoes``: compara a base com as decisões com a que a trava aprovou. Só podem mudar as colunas das decisões ligadas (``COLUNAS``) e,
   quando a amostra muda, as colunas que dependem da população (winsorização e cenários). Uma linha só entra ou sai da amostra principal se a variável
   da decisão mudou de vazia para preenchida (ou o contrário) nela. Fora disso, reprova.

A cópia (``copiar``) leva a base com as decisões quando a configuração as tem, e só com a conferência aprovada.

Decisões que esta etapa sabe ligar, iguais para todas as companhias:
- ``debt_without_leases`` (B2 de 08/12/2026, PENDENCIAS 0q): ``debt_assets_pct`` sobre a dívida bruta sem arrendamento (marketdata/live/base.py).
- ``fca_situation`` (E9 de 13/12/2026): situação do emissor, situação do registro e nome do FCA vigente na formação (``quality_flags.fca_situation``),
  que o controle ``cadastro_na_data`` do quality-gate lê. Só marca: nenhuma linha sai.
"""
import json

import polars as pl

from marketdata.cadeia_base.comum import approved, assert_writable, guard_published, identity, modules, read_json, sha, write_json

IDENTITY = ("comum", "config", "decisoes")
DECISOES = ("debt_without_leases", "fca_situation")
FCA_COLUMNS = ("situacao_emissor_fca_na_data", "situacao_registro_fca_na_data", "nome_fca_na_data")
# colunas que cada decisão pode mudar: por prefixo (a variável e as que levam o nome dela: _winsor, _available_from, _known_at_signal) ou por nome novo
COLUNAS = {"debt_without_leases": {"prefixos": ("debt_assets_pct",), "novas": ()},
           "fca_situation": {"prefixos": (), "novas": FCA_COLUMNS}}
DEBT = "debt_assets_pct"
POPULATION = ("_winsor",)  # colunas que dependem da população da winsorização: mudam em toda linha quando a amostra muda
BASE_FILES = ("base_principal.parquet", "observacoes_auditadas.parquet")
KEY = ["company_id", "formation_date"]


def ligadas(c) -> list:
    """As decisões ligadas na configuração da cadeia (``decisoes_da_base``: {nome: true}); nome desconhecido para."""
    raw = c.raw.get("decisoes_da_base") or {}
    unknown = sorted(set(raw) - set(DECISOES))
    if unknown:
        raise SystemExit(f"decisoes_da_base com decisão que a cadeia não sabe ligar: {unknown} (conhecidas: {list(DECISOES)})")
    return [d for d in DECISOES if raw.get(d) is True]


def folder(c):
    return c.BASE_STAGING / "base_decisoes"


def apply(cfg: dict, decisions: list) -> dict:
    """A configuração ``cfg`` com as decisões ligadas."""
    from marketdata.live.base import debt_without_leases

    out = json.loads(json.dumps(cfg))
    if "debt_without_leases" in decisions:
        out = debt_without_leases(out)
    if "fca_situation" in decisions:
        if not (out.get("inputs") or {}).get("fca_archives"):
            raise SystemExit("fca_situation pede inputs.fca_archives na configuração da base (os FCAs que fca_sector já lê)")
        out.setdefault("quality_flags", {})["fca_situation"] = True
    return out


def changed_keys(before: dict, after: dict) -> list:
    return sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))


def configurar(c):
    """Etapa ``configurar-decisoes``: <staging>/base_decisoes/base.json, da configuração que a trava aprovou, com as decisões ligadas."""
    from marketdata.cadeia_base.copiar import approved_lock

    guard_published(c)
    decisions = ligadas(c)
    if not decisions:
        raise SystemExit("a configuração da cadeia não liga decisão da base (decisoes_da_base): a cópia leva a base da trava")
    lock = approved_lock(c)
    source = c.RUN_BASE / "base.json"
    if sha(source) != (lock.get("sha256") or {}).get("base.json"):
        raise SystemExit("a configuração da base não é a que a trava aprovou: rode a trava de novo")
    out_dir = folder(c)
    assert_writable(c, out_dir)
    if out_dir.exists():
        raise SystemExit(f"{out_dir} já existe")
    cfg = read_json(source)
    new = apply(cfg, decisions)
    new["output"] = str((out_dir / "resultado").resolve())
    changed = changed_keys(cfg, new)
    allowed = {"features", "sensitivity_scenarios", "quality_flags", "output"}
    if set(changed) - allowed:
        raise SystemExit(f"as decisões mudaram a configuração além das chaves delas: {changed}")
    out_dir.mkdir(parents=True)
    target = out_dir / "base.json"
    target.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    summary = {"tudo_ok": True, "decisoes": decisions, "origem": str(source), "origem_sha256": sha(source), "configuracao": str(target),
               "configuracao_sha256": sha(target), "chaves_mudadas": changed, "identidade": identity(c, *modules(*IDENTITY))}
    write_json(c.O / "decisoes/configuracao.json", summary)
    print(json.dumps({"configuracao": str(target), "decisoes": decisions, "chaves_mudadas": changed}, ensure_ascii=False))
    return summary


def allowed_column(name: str, decisions: list, rows_changed: bool) -> bool:
    for d in decisions:
        spec = COLUNAS[d]
        if name.startswith(spec["prefixos"]) or name in spec["novas"]:
            return True
    return rows_changed and any(p in name for p in POPULATION)


def _text(frame: pl.DataFrame) -> pl.DataFrame:
    return frame.with_columns([pl.col(c).cast(pl.String) for c in frame.columns if c not in KEY]).with_columns(
        [pl.col(k).cast(pl.String).str.slice(0, 10) for k in KEY])


def compare(a: pl.DataFrame, b: pl.DataFrame, decisions: list, audited_a: pl.DataFrame = None, audited_b: pl.DataFrame = None) -> dict:
    """A base com as decisões (``b``) contra a da trava (``a``). ``audited_*``: as observações auditadas (todas as linhas da formação), onde se vê se a
    variável da decisão mudou de vazia para preenchida numa linha que entrou ou saiu da amostra."""
    a, b = _text(a), _text(b)
    gone_cols = sorted(set(a.columns) - set(b.columns))
    new_cols = sorted(set(b.columns) - set(a.columns))
    bad_new = [n for n in new_cols if not allowed_column(n, decisions, False)]
    left = a.join(b.select(KEY), on=KEY, how="anti").select(KEY)
    entered = b.join(a.select(KEY), on=KEY, how="anti").select(KEY)
    rows_changed = bool(left.height or entered.height)
    unproven = []
    if rows_changed:
        if "debt_without_leases" not in decisions or audited_a is None or audited_b is None or DEBT not in audited_a.columns or DEBT not in audited_b.columns:
            unproven = [*left.rows(), *entered.rows()]
        else:
            flip = (_text(audited_a.select(*KEY, DEBT)).join(_text(audited_b.select(*KEY, DEBT)), on=KEY, suffix="_b")
                    .filter(pl.col(DEBT).is_null() != pl.col(f"{DEBT}_b").is_null()).select(KEY))
            moved = pl.concat([left, entered])
            unproven = moved.join(flip, on=KEY, how="anti").rows()
    common = [n for n in a.columns if n in b.columns and n not in KEY]
    joined = a.join(b, on=KEY, suffix="__b")
    diffs = {}
    for n in common:
        count = joined.filter(pl.col(n).ne_missing(pl.col(f"{n}__b"))).height
        if count:
            diffs[n] = count
    bad_cols = sorted(n for n in diffs if not allowed_column(n, decisions, rows_changed))
    ok = not (gone_cols or bad_new or bad_cols or unproven)
    return {"tudo_ok": ok, "colunas_retiradas": gone_cols, "colunas_novas": new_cols, "colunas_novas_fora_das_decisoes": bad_new,
            "linhas": {"antes": a.height, "depois": b.height, "sairam": left.height, "entraram": entered.height,
                       "sem_prova": [list(r) for r in unproven[:20]], "sem_prova_total": len(unproven)},
            "colunas_mudadas": diffs, "colunas_mudadas_fora_das_decisoes": bad_cols}


def conferir(c):
    """Etapa ``conferir-decisoes``: a base com as decisões contra a da trava, arquivo por arquivo (base_principal e observacoes_auditadas)."""
    guard_published(c)
    decisions = ligadas(c)
    config = approved(c, "decisoes/configuracao.json", modules(*IDENTITY))
    target = folder(c) / "base.json"
    if sha(target) != config["configuracao_sha256"]:
        raise SystemExit("a configuração das decisões mudou depois de configurar-decisoes: rode de novo")
    result_a, result_b = c.RUN_BASE / "resultado", folder(c) / "resultado"
    manifest = read_json(result_b / "manifest.json")
    from marketdata.utils.files import compute_text_sha256
    if manifest.get("configuration_sha256") != compute_text_sha256(target):
        raise SystemExit("a base com as decisões foi preparada com outra configuração (configuration_sha256 do manifest)")
    audited_a = pl.read_parquet(result_a / "observacoes_auditadas.parquet")
    audited_b = pl.read_parquet(result_b / "observacoes_auditadas.parquet")
    files = {"base_principal.parquet": compare(pl.read_parquet(result_a / "base_principal.parquet"), pl.read_parquet(result_b / "base_principal.parquet"),
                                               decisions, audited_a, audited_b),
             "observacoes_auditadas.parquet": compare(audited_a, audited_b, decisions, audited_a, audited_b)}
    shas = {n: sha(p) for n, p in ((p.relative_to(result_b).as_posix(), p) for p in sorted(result_b.rglob("*")) if p.is_file())}
    summary = {"tudo_ok": all(f["tudo_ok"] for f in files.values()), "decisoes": decisions, "arquivos": files, "sha256": shas | {"base.json": sha(target)},
               "nao_conferido": "cenários de sensibilidade e exportação do Gretl: só o sha256 (seguem a base principal)",
               "identidade": identity(c, *modules(*IDENTITY))}
    write_json(c.O / "decisoes/conferencia.json", summary)
    print(json.dumps({"tudo_ok": summary["tudo_ok"], **{n: {k: f[k] for k in ("linhas", "colunas_mudadas_fora_das_decisoes", "colunas_novas")}
                                                       for n, f in files.items()}}, ensure_ascii=False, default=str))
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
