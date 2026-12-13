"""Recontagem dos cenários de sensibilidade pelo conjunto de linhas (pedido da revisão independente, 12/12/2026, item 4).

Etapa recontar-cenarios da cadeia, um lado por vez (pesado, ~2 GB): python -m marketdata cadeia-base <config> recontar-cenarios --lado a (e depois b).
Cópia fiel de data/audits/rodada5_base_20261212/recontar_cenarios.py da 3ª revisão independente (repositório privado, commit bed99965).
Roda o prepare-estimation do motor (estimation_preparation.execute) com a configuração gravada do lado, para uma pasta nova em <motor>/<trava.pasta_dos_cenarios>/<lado>,
e grava, de cada chamada a prepare_frame, as chaves da amostra e as colunas de que a prova por linha precisa (motivos, elegibilidade e os testes por regressora). A captura só
vale se a execução refaz o lado: base_principal.parquet e sensibilidade.parquet iguais aos gravados (A = a base anterior, B = o staging da base nova).
Saídas: cenarios/<lado>_chamadas.json (configuração de cada chamada, em ordem), cenarios/<lado>_membros.parquet e cenarios/<lado>_auditoria.parquet.
"""
import json
import sys
from pathlib import Path

import pandas as pd
import polars as pl

import marketdata.services.estimation_preparation as ep
import marketdata.services.preparation.scenarios as sc
from marketdata.cadeia_base.comum import approved_preflight, assert_writable, guard_published, sha
from marketdata.cadeia_base.recalcular_marcas import capture_folder

KEY = ["company_id", "formation_date"]


def wanted(cfg: dict, columns) -> list:
    """As colunas da auditoria de que a prova por linha precisa, com a configuração da chamada."""
    names = [f["name"] for f in cfg["features"]]
    extra = [f"{n}{s}" for n in names for s in ("", "_known_at_signal", "_mixed_scope")]
    extra += [f"{v}__internal_gap" for v in (cfg.get("internal_gap_policy") or {}).get("variables", [])]
    extra += list(cfg.get("positive_denominators") or [])
    return [c for c in dict.fromkeys([*KEY, "reference_date", "signal_date", "formation_eligible", "prior_eligible_formations",
                                     "statement_fallback_used", "exclusion_reasons", *extra]) if c in columns]


def main(c, side: str):
    OUT = c.O / "cenarios"
    SIDES = {"a": (c.OLD_BASE / "base_rodada.json", c.OLD_BASE), "b": (c.RUN_BASE / "base.json", c.RUN_BASE / "resultado")}
    if side not in SIDES:
        raise SystemExit(f"lado desconhecido: {side} (use a ou b)")
    config, recorded = SIDES[side]
    # guardas da cadeia, que o script não tinha (revisão do PR 75): a base registrada não é refeita, o preflight aprovado vale, escrita só na pasta das capturas e nos recibos
    guard_published(c)
    approved_preflight(c)
    assert_writable(c, capture_folder(c) / side, OUT)
    cfg = json.loads(Path(config).read_text("utf8"))
    # _3: a primeira captura não via as chamadas de scenarios.py (demonstracao_anterior); a _2 foi interrompida para guardar também signal_date,
    # prior_eligible_formations, statement_fallback_used e o número de substituições de fallback_panel. _4 (2ª revisão independente): grava a identidade
    # deste script no resultado e guarda a entrada da primeira chamada (painel e metadados), que recalcular_marcas.py usa para a marca do escopo B3
    work = capture_folder(c) / side
    if work.exists():
        sys.exit(f"{work} já existe: a recontagem grava sempre em pasta nova")
    work.mkdir(parents=True)
    cfg["output"] = str(work / "resultado")
    (work / "base.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), "utf8")
    calls, members, audits, substituted = [], [], [], []
    original_fallback = sc.fallback_panel

    def fallback(*args, **kwargs):
        p, m, n = original_fallback(*args, **kwargs)
        substituted.append({"regra": args[4] if len(args) > 4 else kwargs.get("rule"), "substituted_rows": int(n)})
        return p, m, n

    sc.fallback_panel = fallback
    original = ep.prepare_frame

    def capture(panel, meta, c, where="estimation_preparation"):
        audit, sample, losses = original(panel, meta, c)
        i = len(calls)
        if i == 0:
            pd.to_pickle({"panel": panel, "meta": meta, "cfg": {k: v for k, v in c.items()}}, work / "entrada_prepare_frame.pkl")
        calls.append({k: v for k, v in c.items() if k not in ("inputs", "output")} | {"@modulo": where})
        members.append(pl.from_pandas(sample[KEY].astype(str)).with_columns(pl.lit(i).alias("chamada"), pl.col("formation_date").str.slice(0, 10)))
        cols = wanted(c, audit.columns)
        a = audit[cols].copy()
        a["exclusion_reasons"] = a["exclusion_reasons"].map(lambda x: list(x) if x is not None else [])
        for k in ("formation_date", "reference_date"):
            a[k] = a[k].astype(str).str.slice(0, 10)
        audits.append(pl.from_pandas(a).with_columns(pl.lit(i).alias("chamada")))
        return audit, sample, losses

    ep.prepare_frame = capture
    sc.prepare_frame = lambda panel, meta, c: capture(panel, meta, c, "scenarios")
    ep.execute(str(work / "base.json"))
    OUT.mkdir(exist_ok=True)
    same = {n: sha(work / "resultado" / n) == sha(recorded / n) for n in ("base_principal.parquet", "sensibilidade.parquet", "observacoes_auditadas.parquet",
                                                                          "cenarios_linhas_adicionais.parquet")}
    (OUT / f"{side}_substituicoes.json").write_text(json.dumps(substituted, ensure_ascii=False), "utf8")
    (OUT / f"{side}_chamadas.json").write_text(json.dumps(calls, ensure_ascii=False, default=str), "utf8")
    pl.concat(members).write_parquet(OUT / f"{side}_membros.parquet")
    pl.concat(audits, how="diagonal_relaxed").write_parquet(OUT / f"{side}_auditoria.parquet")
    result = {"script": {"arquivo": Path(__file__).name, "sha256": sha(Path(__file__))}, "entrada_prepare_frame": {
                  "arquivo": str(work / "entrada_prepare_frame.pkl"), "sha256": sha(work / "entrada_prepare_frame.pkl")}, "lado": side, "chamadas": len(calls), "chamadas_de_scenarios": sum(c["@modulo"] == "scenarios" for c in calls), "refaz_o_lado": same, "tudo_ok": all(same.values())}
    (OUT / f"{side}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf8")
    print(json.dumps(result, ensure_ascii=False))
    if not result["tudo_ok"]:
        sys.exit("a execução não refaz o lado: a captura não vale")

