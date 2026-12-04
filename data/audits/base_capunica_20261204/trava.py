"""Passo 7: a trava da base viva com a capitalização única contra a viva_20261125_rodada3, pela trava-mestra (marketdata/validation/delivery_lock.py), no molde da trava
da auditoria (data/audits/auditoria_20261128/base_viva/trava.py), com os efeitos indiretos provados um a um.

Executar da raiz, depois de prepare-estimation: python data/audits/base_capunica_20261204/trava.py
A = data/live/bases/viva_20261125_rodada3, B = C:/motor_execucoes/vivo_capunica/base/resultado. Antes de tudo, a base B tem de ter lido a configuração e os insumos aprovados
(comum.approved_base_config) e as pastas protegidas têm de estar como o preflight as viu.

Causas diretas, uma por correcao_unica, cada uma com o nome capitalizacao_unica:<correcao_unica>: as células de market_value da formação B que diferem da da rodada3
(formacao/celulas_B.csv, classificadas por comparar_formacao.py). Pelo column_map da v17 (o do Bloco 8), cada uma cobre, na própria linha, as colunas da base que leem
market_value: market_value, ln_me, bm, ln_bm, bm_pl_total, as marcas de cada uma (_available_from, _known_at_signal, _admissible...) e complete_mercado,
complete_mercado_anterior. Limite relativo 2,0 (ln_bm pode trocar de sinal); NA -> valor e valor -> NA não têm magnitude.

Efeitos indiretos, cada um com a causa explícita propagacao:capitalizacao_unica e uma prova, nunca com exceção genérica:
- limites de winsorização por data (limites_winsorizacao*.parquet): os percentis de bm, ln_bm e bm_pl_total são tirados, em cada data, da população elegível
  (observacoes_auditadas com formation_eligible, só valores admissíveis). Um limite que muda passa só se (1) a variável lê market_value, (2) os percentis recalculados aqui
  sobre a população de A e a de B, com a regra da preparação (marketdata/services/preparation/winsor.py: admissible e quantile do pandas), são os gravados em A e em B, e
  (3) a população da data só difere entre A e B em linhas com causa direta. Então a população de B com os valores de A nessas linhas é a de A: a mudança do limite vem
  toda da capitalização. Cada limite provado entra em winsorization.exceptions da trava-mestra com o motivo que nomeia as linhas (passa mesmo acima de 10%); um limite que
  muda sem prova reprova, qualquer que seja o tamanho (trava/causas/propagacao_limites.csv);
- cópias winsorizadas (_winsor, _winsor_w25) de outras linhas da mesma data: a trava-mestra recalcula toda cópia de B com os limites de B; cada cópia que muda fora das linhas
  com causa direta precisa de um limite provado na data dela (trava/causas/propagacao_copias_winsor.csv);
- cenários (sensibilidade.parquet): a contagem de um cenário é o tamanho da amostra com a configuração do cenário (prepare_frame), e uma linha só entra ou sai se uma
  regressora obrigatória, um denominador positivo ou uma marca de exclusão do cenário ler market_value. Um cenário que muda passa só se a configuração dele tem uma coluna
  assim e a mudança cabe no número de linhas e de companhias com causa direta; main nunca muda (trava/causas/propagacao_cenarios.csv);
- linhas novas ou retiradas de base_principal: só com causa direta numa coluna que decide a amostra e lê market_value. Na configuração da v17 nenhuma lê (ln_me, bm e afins
  são opcionais), então a amostra principal não pode mudar.
Marca (só na regra b, comum.REGRA_MARCA = "b"): a causa marca:capitalizacao_unica, lida de C:/motor_execucoes/vivo_capunica/marcas/marcas_novas.csv (marcas.py), cobre
só a coluna capitalizacao_viva_corrigida, de false para true, nas linhas previstas. Depois da trava-mestra, toda célula dessa coluna, em base_principal e em
observacoes_auditadas, tem de ter essa causa, ir de false para true e cair exatamente nas linhas previstas que estão na tabela; qualquer outra reprova. Na regra a nenhuma
célula da marca pode mudar. Os leitores da marca fora dessas tabelas (marketdata/services/estimation_preparation.py: join_row_flags) são conferidos também:
- cenários (scenario_flags ou exclusion_flags de um cenário que usam a marca): a marca só tira linhas, então um cenário que depende dela passa só se não ganha observação,
  e a mudança cabe nas linhas e companhias da base com marca nova (mais as com causa direta, se o cenário também ler market_value); a causa nomeia marca:capitalizacao_unica;
- exportação: em base_gretl.parquet, a coluna da marca muda só nas linhas previstas (0 -> 1); no resumo do manifest (summary.row_flags) a contagem da marca sobe exatamente
  o número de linhas da base com marca nova (trava/causas/marca_exportacao.json).
Recalculadas, nunca aceitas por causa: as colunas de histórico (que não leem market_value: se mudarem, reprova).
Depois da trava-mestra: em base_principal e observacoes_auditadas, market_value de A é me_documental_antes_unica e de B é me_documental nas linhas com correção, e
ln_me = ln(market_value); observacoes_auditadas (o que o release publica como formation_rows), A contra B, célula a célula: só células em linhas com causa direta e em
colunas que leem market_value, ou cópias winsorizadas de limite provado; nenhuma linha só num lado; mesmo esquema. A identidade do código (code_sha256 dos manifests) tem de
ser a mesma da rodada3_base. Os manifests citam a formação B e a capitalização aprovadas.
Saídas: trava/ (a configuração, a saída da trava-mestra em trava/mestra, as causas e as provas) e trava.json (resumo, com os sha256 que copiar.py confere).
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

import pandas as pd
import polars as pl

from comum import (CAPITALIZATION, CAUSE_PREFIX, FORMATION, KEY, MARK, MARK_CAUSE, MARKS, O, OLD_BASE, OLD_BASE_SHA, PANEL_TABLE, PROPAGATION, REGRA_MARCA, ROOT,
                   RUN_BASE, approved_base_config, approved_capitalization, approved_formation, approved_marks, assert_writable, close, corrections, guard_published,
                   norm, on_formation, read_json, require_snapshot, sha, strings, write_json)

from marketdata.services.preparation.winsor import admissible
from marketdata.validation.delivery_lock import _differs, _text, run

OUT = O / "trava"
CAUSES = OUT / "causas"
B = RUN_BASE / "resultado"
CELLS = O / "formacao/celulas_B.csv"
BLOCO8_LOCK = ROOT / "data/audits/bloco8_20261126/base/trava.py"
SOURCE = "market_value"
BASE_FILES = ("manifest.json", "config_used.json", "base_principal.parquet", "observacoes_auditadas.parquet")
SUFFIXES = {"_winsor": "limites_winsorizacao.parquet", "_winsor_w25": "limites_winsorizacao_w25.parquet"}
RECALCULATED = {"limites_recalculados", "historico_recalculado"}


def bloco8():
    spec = importlib.util.spec_from_file_location("trava_bloco8__capunica", BLOCO8_LOCK)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def write(frame: pl.DataFrame, name: str) -> Path:
    path = CAUSES / name
    frame.unique().sort(frame.columns).write_csv(path)
    return path


def reads_market(map_: dict, column: str) -> bool:
    return column == SOURCE or SOURCE in (map_.get(column) or [])


def direct_cells() -> pl.DataFrame:
    """As células da formação B com causa direta (tabela painel_formacao, classe capitalizacao_unica:*). comparar_formacao.py já recusou qualquer outra."""
    cells = pl.read_csv(CELLS, infer_schema_length=0)
    loose = cells.filter(~pl.col("classe").str.starts_with(CAUSE_PREFIX) | (pl.col("tabela") != PANEL_TABLE) | (pl.col("coluna") != SOURCE))
    if loose.height:
        raise SystemExit("formacao/celulas_B.csv tem célula fora da capitalização única: rode comparar_formacao.py")
    return cells


def winsor_specs(cfg: dict) -> dict:
    """{sufixo: (arquivo de limites, quantis)} da configuração usada; tem de ser o par fixo da trava (SUFFIXES)."""
    w = cfg["winsorization"]
    specs = {"_winsor": (SUFFIXES["_winsor"], list(w["quantiles"]))}
    for alt in cfg.get("winsorization_alternatives") or []:
        specs["_winsor_" + alt["label"]] = (f"limites_winsorizacao_{alt['label']}.parquet", list(alt["quantiles"]))
    if {k: v[0] for k, v in specs.items()} != SUFFIXES:
        raise SystemExit(f"winsorização da configuração diferente da esperada: {specs}")
    if w.get("population") != "formation_eligible" or not w.get("by"):
        raise SystemExit(f"população ou data da winsorização inesperada: {w.get('population')} {w.get('by')}")
    return specs


def population(folder: Path, cfg: dict, variables: list) -> pd.DataFrame:
    """A população da winsorização de uma base (observacoes_auditadas com formation_eligible), com cada variável NA onde não é admissível, como winsor.winsorize faz."""
    by = cfg["winsorization"]["by"]
    columns = list(pl.read_parquet_schema(folder / "observacoes_auditadas.parquet"))
    wanted = [c for c in dict.fromkeys([*KEY, by, "formation_eligible", *[f"{v}{s}" for v in variables for s in ("", "_known_at_signal", "_components_consistent",
                                                                                                                       "_mixed_scope")]]) if c in columns]
    missing = [c for c in [*KEY, by, "formation_eligible", *variables] if c not in columns]
    if missing:
        raise SystemExit(f"observacoes_auditadas sem as colunas da população da winsorização: {missing}")
    frame = pl.read_parquet(folder / "observacoes_auditadas.parquet", columns=wanted).with_columns(
        *[pl.col(c).cast(pl.String).str.slice(0, 10) for c in dict.fromkeys([*KEY[1:], by])]).to_pandas()
    frame = frame.loc[frame.formation_eligible.eq(True)].copy()
    for v in variables:
        frame[v] = frame[v].where(admissible(frame, v, cfg))
    return frame


def limit_proofs(cfg: dict, variables: list, cap_rows: pl.DataFrame) -> tuple:
    """(provas, exceções): cada limite (variável, data, arquivo) que difere entre A e B, com a prova da propagação (docstring do módulo)."""
    specs, by = winsor_specs(cfg), cfg["winsorization"]["by"]
    pa, pb = population(OLD_BASE, cfg, variables), population(B, cfg, variables)
    caps = {(r[0], r[1]): r[2] for r in cap_rows.select(*KEY, "classe").iter_rows()}
    rows = []
    for suffix, (file, (lo, hi)) in specs.items():
        la, lb = (pl.read_parquet(f / file).with_columns(pl.col("signal_date").cast(pl.String).str.slice(0, 10)) for f in (OLD_BASE, B))
        j = la.select("variable", "signal_date", "lower", "upper").join(lb.select("variable", "signal_date", "lower", "upper"), on=["variable", "signal_date"],
                                                                             how="full", coalesce=True, suffix="@b")
        for r in j.iter_rows(named=True):
            if close(r["lower"], r["lower@b"]) and close(r["upper"], r["upper@b"]):
                continue
            v, d = r["variable"], r["signal_date"]
            proof = {"arquivo": file, "variable": v, "signal_date": d, "lower_a": r["lower"], "lower_b": r["lower@b"], "upper_a": r["upper"], "upper_b": r["upper@b"]}
            if v not in variables:
                rows.append(proof | {"provada": False, "motivo": "a variável não lê market_value"})
                continue
            recalculated, values = {}, {}
            for side, p in (("a", pa), ("b", pb)):
                s = p.loc[p[by].eq(d), [*KEY, v]]
                values[side] = s.set_index(KEY)[v]
                recalculated[side] = (float(s[v].quantile(lo)), float(s[v].quantile(hi)))
            same_a = close(recalculated["a"][0], r["lower"]) and close(recalculated["a"][1], r["upper"])
            same_b = close(recalculated["b"][0], r["lower@b"]) and close(recalculated["b"][1], r["upper@b"])
            both = pd.concat({"a": values["a"], "b": values["b"]}, axis=1)
            differs = both.index[[not close(x, y) for x, y in zip(both["a"], both["b"])]]
            outside = [k for k in differs if k not in caps]
            inside = sorted(f"{k[0]} {k[1]} {caps[k]}" for k in differs if k in caps)
            ok = same_a and same_b and not outside and bool(inside)
            reason = (f"{PROPAGATION}: limites de {v}{suffix} em {d} ({r['lower']} -> {r['lower@b']}, {r['upper']} -> {r['upper@b']}); quantis recalculados na população "
                      f"elegível iguais aos gravados em A e em B; a população só difere nas linhas com causa direta: {'; '.join(inside)}")
            rows.append(proof | {"provada": ok, "recalculado_igual_a": same_a, "recalculado_igual_b": same_b, "n_a": int(values["a"].notna().sum()),
                                 "n_b": int(values["b"].notna().sum()), "linhas_com_causa": "; ".join(inside),
                                 "linhas_sem_causa": "; ".join(f"{k[0]} {k[1]}" for k in outside[:20]), "motivo": reason if ok else "sem prova"})
    schema = {"arquivo": pl.String, "variable": pl.String, "signal_date": pl.String, "provada": pl.Boolean, "motivo": pl.String}
    proofs = pl.DataFrame(rows, infer_schema_length=None) if rows else pl.DataFrame(schema=schema)
    proven = proofs.filter(pl.col("provada")) if proofs.height else proofs
    exceptions = [{"variable": v, "signal_date": d, "reason": " | ".join(sorted(set(g["motivo"].to_list())))}
                  for (v, d), g in proven.group_by("variable", "signal_date", maintain_order=True)] if proven.height else []
    return proofs, exceptions


def scenario_flag_columns(cfg: dict, patch: dict) -> list:
    """As colunas das marcas de exclusão do cenário (a configuração com o patch do cenário)."""
    c = {**cfg, **patch}
    return [col for flag in c.get("exclusion_flags") or [] for col in ([flag["column"]] if isinstance(flag["column"], str) else flag["column"])]


def scenario_reads_market(cfg: dict, patch: dict, map_: dict) -> list:
    """As colunas que decidem a amostra no cenário (regressoras obrigatórias, denominadores positivos, marcas de exclusão) e leem market_value."""
    c = {**cfg, **patch}
    out = []
    for f in c.get("features") or []:
        sources = [f.get("source"), f.get("denominator"), *(f.get("dependencies") or [])]
        if f.get("required", True) and SOURCE in sources:
            out.append(f["name"])
    out += [x for x in c.get("positive_denominators") or [] if x == SOURCE]
    out += [col for col in scenario_flag_columns(cfg, patch) if reads_market(map_, col)]
    return out


def scenario_reads_mark(cfg: dict, patch: dict) -> bool:
    """O cenário tira as linhas com a marca capitalizacao_viva_corrigida (scenario_flags vira exclusion_flags no patch do cenário)."""
    return MARK in scenario_flag_columns(cfg, patch)


def scenario_proofs(cfg: dict, map_: dict, cap_in_base: pl.DataFrame, mark_in_base: pl.DataFrame) -> tuple:
    """(provas, exceções) dos cenários cuja linha de sensibilidade.parquet difere entre A e B (docstring do módulo). ``cap_in_base``: as linhas de base_principal com causa
    direta; ``mark_in_base``: as linhas de base_principal com marca nova (vazio na regra a)."""
    sa, sb = (pl.read_parquet(f / "sensibilidade.parquet") for f in (OLD_BASE, B))
    if sorted(sa["scenario"].to_list()) != sorted(sb["scenario"].to_list()):
        raise SystemExit("cenários novos ou retirados: a capitalização não cria nem retira cenário")
    patches = {name: patch for name, patch in cfg.get("sensitivity_scenarios") or []}
    patches |= {label: {"exclusion_flags": (cfg.get("exclusion_flags") or []) + [{"column": column}]} for label, column, _ in cfg.get("scenario_flags") or []
                if label not in patches}
    columns = [c for c in sa.columns if c in sb.columns and c != "scenario"]
    j = sa.join(sb, on="scenario", suffix="@b")
    rows = []
    for r in j.iter_rows(named=True):
        moved = {c: [r[c], r[c + "@b"]] for c in columns if str(r[c]) != str(r[c + "@b"])}
        if not moved:
            continue
        name = r["scenario"]
        reads = scenario_reads_market(cfg, patches[name], map_) if name in patches else []
        mark = scenario_reads_mark(cfg, patches[name]) if name in patches else False
        allowed = pl.concat([f.select(KEY) for f, on in ((cap_in_base, bool(reads)), (mark_in_base, mark)) if on] or [cap_in_base.select(KEY).clear()]).unique()
        n_rows, n_companies = allowed.height, allowed["company_id"].n_unique()
        obs_a, obs_b = r.get("observations") or 0, r.get("observations@b") or 0
        d_obs, d_comp = abs(obs_b - obs_a), abs((r.get("companies@b") or 0) - (r.get("companies") or 0))
        only_mark = mark and not reads
        ok = name != "main" and (bool(reads) or (mark and mark_in_base.height > 0)) and d_obs <= n_rows and d_comp <= n_companies and (not only_mark or obs_b <= obs_a)
        causes = [c for c, on in ((PROPAGATION, bool(reads)), (MARK_CAUSE, mark)) if on]
        reason = (f"{' e '.join(causes)}: o cenário exige {reads + ([MARK] if mark else [])}; mudou {moved}, dentro das {n_rows} linhas e {n_companies} companhias "
                  f"com causa direta ou marca nova" + ("; a marca só tira linhas e o cenário não ganhou observação" if only_mark else ""))
        rows.append({"scenario": name, "mudou": json.dumps(moved, default=str, ensure_ascii=False), "colunas_que_leem_market_value": ", ".join(reads),
                     "le_a_marca": mark, "linhas_admitidas": n_rows, "provada": ok,
                     "motivo": reason if ok else "sem prova: o cenário não exige coluna que leia market_value nem a marca, ou a mudança passa das linhas com causa"})
    schema = {"scenario": pl.String, "mudou": pl.String, "colunas_que_leem_market_value": pl.String, "le_a_marca": pl.Boolean, "linhas_admitidas": pl.Int64,
              "provada": pl.Boolean, "motivo": pl.String}
    proofs = pl.DataFrame(rows, schema=schema) if rows else pl.DataFrame(schema=schema)
    return proofs, {r["scenario"]: r["motivo"] for r in proofs.filter(pl.col("provada")).iter_rows(named=True)}


def sample_columns(cfg: dict, columns: list) -> list:
    """As colunas de base_principal que decidem se a linha entra na amostra (preparation/frame.py), como na trava da rodada3."""
    required = [f["name"] for f in cfg["features"] if f.get("required", True)]
    sets = [f"complete_{k}" for k, v in (cfg.get("feature_sets") or {}).items() if sorted(v) == sorted(required)]
    flags = [c for f in cfg.get("exclusion_flags") or [] for c in ([f["column"]] if isinstance(f["column"], str) else f["column"])]
    return [c for c in dict.fromkeys([*required, *sets, *(cfg.get("positive_denominators") or []), *flags, "statement_age_days"]) if c in columns]


def row_causes(m, map_: dict, deciding: list, cap_rows: pl.DataFrame) -> tuple:
    """Linhas de base_principal só de um lado: causa só se a linha tem causa direta e alguma coluna que decide a amostra lê market_value."""
    a, b = (m.day(pl.read_parquet(p / "base_principal.parquet", columns=KEY)) for p in (OLD_BASE, B))
    market_deciding = [c for c in deciding if reads_market(map_, c)]
    out, info = [], {}
    for direction, frame in (("nova", b.join(a, on=KEY, how="anti")), ("retirada", a.join(b, on=KEY, how="anti"))):
        hit = frame.join(cap_rows.select(KEY), on=KEY, how="semi") if market_deciding else frame.clear()
        path = write(hit, f"linhas_base_{direction}.csv")
        out.append({"name": f"linha_base_{direction}", "direction": direction, "source": {"path": str(path)}})
        info[direction] = {"linhas": frame.height, "com_causa": hit.height}
    return out, info | {"colunas_que_decidem_a_amostra_e_leem_market_value": market_deciding}


def config(m, cfg: dict, map_: dict, causes: list, rows: list, winsor_exceptions: list, scenario_exceptions: dict) -> dict:
    history = {"group": "company_id", "columns": {"company_rows_main": {"count": "rows"},
                                                  "company_rows_common": {"count": "rows", "where": "complete_" + cfg["minimum_observation_scenarios"]["common_set"]},
                                                  "prior_eligible_formations": {"count": "prior_dates", "table": "estado_empresa_data.parquet", "date": "formation_date",
                                                                                "where": "formation_eligible", "predecessors": cfg["maturity_predecessors"]}}}
    return {"labels": {"a": "viva_20261125_rodada3", "b": "viva_20261125_capunica"}, "a": str(OLD_BASE), "b": str(B), "output": str(OUT / "mestra"),
            "table": {"file": "base_principal.parquet", "key": KEY}, "tolerance": m.TOLERANCE, "declared_columns": {"added": [], "removed": [], "type_changes": {}},
            "column_map": map_, "causes": causes, "row_causes": rows,
            "winsorization": {"suffixes": SUFFIXES, "date_column": "signal_date", "source_date_column": "formation_date", "max_relative_change": 0.10,
                              "exceptions": winsor_exceptions},
            "history": history, "dictionary": {"file": "dicionario.parquet", "altered": [], "added": [], "removed": []},
            "scenarios": {"file": "sensibilidade.parquet", "key": "scenario", "tolerance": m.SCENARIO_TOLERANCE, "exceptions": scenario_exceptions, "added": [],
                          "removed": []}}


def winsor_variable(column: str) -> str:
    for suffix in sorted(SUFFIXES, key=len, reverse=True):
        if column.endswith(suffix):
            return column[: -len(suffix)]
    return column


def after_lock(table: pl.DataFrame, map_: dict, cap_rows: pl.DataFrame, proven: pl.DataFrame, dates: pl.DataFrame) -> dict:
    """As células da trava-mestra com a causa de cada uma: direta (capitalizacao_unica:*, só em coluna que lê market_value) ou recalculada; uma cópia winsorizada recalculada
    fora das linhas com causa direta precisa de limite provado na data (propagacao:capitalizacao_unica). Grava propagacao_copias_winsor.csv."""
    direct = table.filter(pl.col("situacao") == "com_causa")
    market = pl.col("causa").str.starts_with(CAUSE_PREFIX) & pl.col("coluna").map_elements(lambda c: reads_market(map_, c), return_dtype=pl.Boolean)
    mark = (pl.col("causa") == MARK_CAUSE) & (pl.col("coluna") == MARK)
    bad_direct = direct.filter(~(market | mark))
    recalculated = table.filter(pl.col("situacao") == "recalculado")
    history = recalculated.filter(pl.col("causa") == "historico_recalculado")
    copies = (recalculated.filter(pl.col("causa") == "limites_recalculados").join(dates, on=KEY, how="left")
              .with_columns(pl.col("coluna").map_elements(winsor_variable, return_dtype=pl.String).alias("variable"))
              .join(cap_rows.select(*KEY, "classe"), on=KEY, how="left"))
    limits = proven.select("variable", "signal_date").unique().with_columns(pl.lit(True).alias("@limite")) if proven.height else \
        pl.DataFrame(schema={"variable": pl.String, "signal_date": pl.String, "@limite": pl.Boolean})
    copies = copies.join(limits, on=["variable", "signal_date"], how="left").with_columns(
        pl.when(pl.col("classe").is_not_null()).then(pl.col("classe")).when(pl.col("@limite").fill_null(False)).then(pl.lit(PROPAGATION))
        .otherwise(pl.lit(None, pl.String)).alias("causa_da_copia"))
    loose = copies.filter(pl.col("causa_da_copia").is_null())
    write(copies.select(*KEY, "signal_date", "coluna", "variable", "mudanca", "valor_a", "valor_b", pl.col("causa_da_copia").fill_null("sem_causa")),
          "propagacao_copias_winsor.csv")
    return {"celulas_diretas": direct.height, "diretas_fora_da_capitalizacao_ou_da_marca_ou_de_coluna_que_nao_le_market_value": bad_direct.head(30).rows(),
            "historico_mudou": history.height, "copias_winsor": copies.height,
            "copias_winsor_por_causa": dict(sorted(copies.group_by(pl.col("causa_da_copia").fill_null("sem_causa")).len().iter_rows())),
            "copias_winsor_sem_limite_provado": loose.select(*KEY, "coluna").head(30).rows(),
            "ok": bad_direct.height == 0 and history.height == 0 and loose.height == 0}


def corrected_values(fixes: pl.DataFrame) -> dict:
    """Nas linhas com correção: market_value de A = me_documental_antes_unica e de B = me_documental (vazio com vazio), e ln_me = ln(market_value) em B (NA sem valor
    positivo), em base_principal e observacoes_auditadas."""
    out, ok = {}, True
    for name in ("base_principal.parquet", "observacoes_auditadas.parquet"):
        frames = {}
        for side, folder in (("a", OLD_BASE), ("b", B)):
            columns = [c for c in (*KEY, "market_value", "ln_me") if c in pl.read_parquet_schema(folder / name)]
            frames[side] = on_formation(pl.read_parquet(folder / name, columns=columns), fixes)
        wrong = []
        for side, f in frames.items():
            target = "antes" if side == "a" else "depois"
            for r in f.iter_rows(named=True):
                mv = r["market_value"]
                good = close(mv, r[target])
                if side == "b" and "ln_me" in r:
                    expected = math.log(mv) if mv is not None and not math.isnan(mv) and mv > 0 else None
                    good &= close(r["ln_me"], expected)
                if not good:
                    wrong.append([side, r["company_id"], r["formation_date"], r["correcao_unica"], mv, r[target]])
        same_rows = frames["a"].select(KEY).sort(KEY).equals(frames["b"].select(KEY).sort(KEY))
        out[name] = {"linhas": {s: f.height for s, f in frames.items()}, "por_correcao_e_mudanca": {
            f"{c}|{m}": n for c, m, n in frames["b"].group_by("correcao_unica", "mudanca").len().sort("correcao_unica", "mudanca").iter_rows()},
            "divergentes": wrong[:30], "mesmas_linhas": same_rows}
        ok &= not wrong and same_rows
    return {"ok": ok, **out}


def audited_rows(m, map_: dict, cap_rows: pl.DataFrame, proven: pl.DataFrame, marks: pl.DataFrame) -> dict:
    """observacoes_auditadas de A contra B, célula a célula: mesmo esquema, nenhuma linha só num lado, e cada célula diferente com causa: direta (linha com causa e coluna
    que lê market_value), marca (capitalizacao_viva_corrigida numa linha de ``marks``, as marcas novas; a direção e o conjunto exato são conferidos por mark_cells) ou
    propagação (cópia winsorizada com limite provado na data). Grava observacoes_auditadas_celulas.csv."""
    a, b = (m.day(pl.read_parquet(p / "observacoes_auditadas.parquet")) for p in (OLD_BASE, B))
    schema = {"so_a": sorted(set(a.columns) - set(b.columns)), "so_b": sorted(set(b.columns) - set(a.columns)),
              "tipos": {c: [str(a.schema[c]), str(b.schema[c])] for c in a.columns if c in b.columns and a.schema[c] != b.schema[c]}}
    only = pl.concat([b.join(a, on=KEY, how="anti").select(KEY), a.join(b, on=KEY, how="anti").select(KEY)])
    columns = [c for c in a.columns if c in b.columns and c not in KEY]
    date = "signal_date" if "signal_date" in b.columns else "formation_date"
    j = a.rename({c: c + "@a" for c in columns}).join(b.rename({c: c + "@b" for c in columns}), on=KEY, how="inner")
    frames = [j.filter(_differs(pl.col(c + "@a"), pl.col(c + "@b"), a.schema[c], b.schema[c], m.TOLERANCE)).select(
        *KEY, (pl.col(date + "@b") if date + "@b" in j.columns else pl.col(date)).cast(pl.String).str.slice(0, 10).alias("signal_date"), pl.lit(c).alias("coluna"),
        _text(pl.col(c + "@a"), a.schema[c]).alias("valor_a"), _text(pl.col(c + "@b"), b.schema[c]).alias("valor_b")) for c in columns]
    empty = {**{k: pl.String for k in KEY}, "signal_date": pl.String, "coluna": pl.String, "valor_a": pl.String, "valor_b": pl.String}
    cells = pl.concat([f.cast(empty) for f in frames]) if frames else pl.DataFrame(schema=empty)
    limits = proven.select("variable", "signal_date").unique().with_columns(pl.lit(True).alias("@limite")) if proven.height else \
        pl.DataFrame(schema={"variable": pl.String, "signal_date": pl.String, "@limite": pl.Boolean})
    cells = (cells.join(cap_rows.select(*KEY, "classe"), on=KEY, how="left").join(marks.select(KEY).unique().with_columns(pl.lit(True).alias("@marca")), on=KEY, how="left")
             .with_columns(pl.col("coluna").map_elements(winsor_variable, return_dtype=pl.String).alias("variable"),
                           pl.col("coluna").map_elements(lambda c: reads_market(map_, winsor_variable(c)), return_dtype=pl.Boolean).alias("@le"),
                           pl.col("coluna").map_elements(lambda c: winsor_variable(c) != c, return_dtype=pl.Boolean).alias("@copia"))
             .join(limits, on=["variable", "signal_date"], how="left"))
    cause = (pl.when((pl.col("coluna") == MARK) & pl.col("@marca").fill_null(False)).then(pl.lit(MARK_CAUSE))
             .when(pl.col("classe").is_not_null() & pl.col("@le")).then(pl.col("classe"))
             .when(pl.col("@copia") & pl.col("@le") & pl.col("@limite").fill_null(False)).then(pl.lit(PROPAGATION)).otherwise(pl.lit(None, pl.String)))
    cells = cells.with_columns(cause.alias("causa"))
    loose = cells.filter(pl.col("causa").is_null())
    write(cells.select(*KEY, "signal_date", "coluna", "valor_a", "valor_b", pl.col("causa").fill_null("sem_causa")), "observacoes_auditadas_celulas.csv")
    mark = mark_cells(cells.with_columns(pl.lit("com_causa").alias("situacao")), marks, b.select(KEY) if MARK in b.columns else b.select(KEY).clear())
    ok = loose.height == 0 and only.height == 0 and not any(schema.values()) and mark["ok"]
    return {"marca": mark, "linhas_so_num_lado": only.height, "colunas_comparadas": len(columns), "celulas": cells.height,
            "por_causa": dict(sorted(cells.group_by(pl.col("causa").fill_null("sem_causa")).len().iter_rows())),
            "por_coluna": dict(sorted(cells.group_by("coluna").len().iter_rows())), "linhas_com_mudanca": cells.select(KEY).n_unique(),
            "sem_causa_por_coluna": loose.group_by("coluna").len().sort("coluna").rows(), "exemplos_sem_causa": loose.select(*KEY, "coluna", "valor_a", "valor_b").head(30).rows(),
            "esquema": schema, "ok": ok}


TRUE, FALSE = {"true", "1"}, {"false", "0"}


def mark_cells(cells: pl.DataFrame, marks: pl.DataFrame, rows: pl.DataFrame) -> dict:
    """As células da coluna da marca (``cells``: chave, coluna, valor_a, valor_b, causa, situacao) contra as marcas novas (``marks``) nas linhas da tabela (``rows``): toda
    célula da marca com a causa marca:capitalizacao_unica, de false para true, e exatamente nas linhas previstas que estão na tabela. Na regra a, ``marks`` é vazio e nenhuma
    célula da marca pode mudar."""
    c = cells.filter(pl.col("coluna") == MARK)
    expected = marks.select(KEY).unique().join(rows.select(KEY).unique(), on=KEY, how="semi").sort(KEY)
    wrong_cause = c.filter((pl.col("causa").fill_null("") != MARK_CAUSE) | (pl.col("situacao") != "com_causa"))
    wrong_way = c.filter(~pl.col("valor_a").str.to_lowercase().is_in(list(FALSE)) | ~pl.col("valor_b").str.to_lowercase().is_in(list(TRUE)))
    got = c.select(KEY).unique().sort(KEY)
    missing, extra = expected.join(got, on=KEY, how="anti"), got.join(expected, on=KEY, how="anti")
    ok = not (wrong_cause.height or wrong_way.height or missing.height or extra.height)
    return {"regra": REGRA_MARCA, "celulas": c.height, "previstas_na_tabela": expected.height, "sem_a_causa_da_marca": wrong_cause.select(*KEY).head(20).rows(),
            "fora_de_false_para_true": wrong_way.select(*KEY, "valor_a", "valor_b").head(20).rows(), "previstas_sem_celula": missing.head(20).rows(),
            "fora_das_previstas": extra.head(20).rows(), "ok": ok}


def mark_exports(cfg: dict, marks: pl.DataFrame) -> dict:
    """Os leitores da marca fora de base_principal e observacoes_auditadas: base_gretl.parquet (a coluna da marca muda só nas linhas previstas, 0 -> 1; as linhas são as
    mesmas) e summary.row_flags do manifest (a contagem da marca sobe exatamente o número de linhas da base com marca nova). Grava marca_exportacao.json."""
    out, ok = {}, True
    base_rows = {side: pl.read_parquet(f / "base_principal.parquet", columns=KEY).with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10))
                 for side, f in (("a", OLD_BASE), ("b", B))}
    expected = marks.select(KEY).unique().join(base_rows["b"], on=KEY, how="semi")
    summaries = {side: (read_json(f / "manifest.json").get("summary") or {}).get("row_flags") or {} for side, f in (("a", OLD_BASE), ("b", B))}
    counts = [summaries["a"].get(MARK), summaries["b"].get(MARK)]
    out["resumo_row_flags"] = {"a": counts[0], "b": counts[1], "marcas_novas_na_base": expected.height}
    if counts[0] is None or counts[1] is None:
        out["resumo_row_flags"]["ok"] = counts[0] is None and counts[1] is None
    else:
        out["resumo_row_flags"]["ok"] = counts[1] - counts[0] == expected.height
    ok &= out["resumo_row_flags"]["ok"]
    aliases = (cfg.get("gretl_export") or {}).get("columns") or {}
    gretl = {side: f / "base_gretl.parquet" for side, f in (("a", OLD_BASE), ("b", B))}
    if not all(p.exists() for p in gretl.values()):
        out["base_gretl"] = {"ok": not any(p.exists() for p in gretl.values()), "nota": "base_gretl.parquet ausente"}
    else:
        from marketdata.services.preparation.dictionary import GRETL_NAMES

        column = aliases.get(MARK) or GRETL_NAMES.get(MARK, MARK)
        keys = [aliases.get(k, k) for k in KEY]
        frames = {side: pl.read_parquet(p) for side, p in gretl.items()}
        present = [column in f.columns for f in frames.values()]
        info = {"coluna": column, "presente": present}
        if not any(present):
            info["ok"] = True
        elif not all(present) or not all(k in f.columns for f in frames.values() for k in keys):
            info["ok"] = False
        else:
            a, b = (f.select(pl.col(keys[0]).cast(pl.String).alias("company_id"), pl.col(keys[1]).cast(pl.String).str.slice(0, 10).alias("formation_date"),
                             pl.col(column).cast(pl.String).str.to_lowercase().alias("v")) for f in frames.values())
            j = a.join(b, on=KEY, how="full", coalesce=True, suffix="@b")
            changed = j.filter(pl.col("v").ne_missing(pl.col("v@b")))
            way = changed.filter(~pl.col("v").is_in(list(FALSE)) | ~pl.col("v@b").is_in(list(TRUE)))
            same_rows = a.select(KEY).sort(KEY).equals(b.select(KEY).sort(KEY))
            got = changed.select(KEY).sort(KEY)
            exact = got.equals(expected.sort(KEY))
            info |= {"mesmas_linhas": same_rows, "mudadas": changed.height, "previstas": expected.height, "fora_de_0_para_1": way.head(20).rows(),
                     "iguais_as_previstas": exact, "ok": same_rows and exact and not way.height}
        out["base_gretl"] = info
    ok &= out["base_gretl"]["ok"]
    write_json(CAUSES / "marca_exportacao.json", out)
    return {"ok": bool(ok), **out}


def origin_proof(cap_sha: str, marks_sha) -> dict:
    """Os manifests citam o que foi aprovado: a base B, a formação B nova com o painel aprovado; a formação B, a capitalização única com o sha256 aprovado; nenhum texto da
    configuração usada cita a formação da rodada3; a identidade do código igual à da rodada3_base e à da formação da rodada3."""
    inputs = {norm(k): v for k, v in read_json(B / "manifest.json")["inputs"].items()}
    formation = read_json(FORMATION / "B/resultado/manifest.json")
    finputs = {norm(k): v for k, v in formation["inputs"].items()}
    approved = approved_formation()["sha256"]["painel_B"]
    used = read_json(B / "config_used.json")
    find = lambda table, tail: [v for k, v in table.items() if k.endswith(norm(tail))]
    manifests = {k: read_json(p / "manifest.json") for k, p in (("A", OLD_BASE), ("B", B))}
    out = {"base_formacao_B": find(inputs, "vivo_capunica/formacao/B/resultado/" + PANEL_TABLE), "painel_B_aprovado": approved,
           "formacao_capitalizacao": find(finputs, "ff3_capitalizacao_unica_20261203/" + CAPITALIZATION.name), "capitalizacao_aprovada": cap_sha,
           "formacao_da_rodada3_citada": sorted({s for s in [*strings(used), *inputs] if "rodada3_formacao" in norm(s)}),
           "codigo": {k: v.get("code_sha256") for k, v in manifests.items()}}
    out["codigo_igual"] = out["codigo"]["A"] is not None and out["codigo"]["A"] == out["codigo"]["B"]
    flags = used.get("inputs", {}).get("row_flags")
    out["marcas"] = {"regra": REGRA_MARCA, "row_flags": flags, "sha256_lido": (inputs.get(norm(flags)) if flags else None), "aprovado": marks_sha}
    if marks_sha is None:  # regra a: a camada da rodada3, a mesma que a viva_20261125_rodada3 leu
        old_inputs = {norm(k): v for k, v in read_json(OLD_BASE / "manifest.json")["inputs"].items()}
        out["marcas"]["ok"] = flags is not None and out["marcas"]["sha256_lido"] == old_inputs.get(norm(flags))
    else:
        out["marcas"]["ok"] = flags is not None and norm(flags) == norm(MARKS / "marcas.csv") and out["marcas"]["sha256_lido"] == marks_sha
    out["ok"] = (out["base_formacao_B"] == [approved] and out["formacao_capitalizacao"] == [cap_sha] and not out["formacao_da_rodada3_citada"] and out["codigo_igual"]
                 and out["marcas"]["ok"])
    return out


def main():
    guard_published()
    cap = approved_capitalization()
    approved_formation()
    base_config = approved_base_config()  # antes de apagar qualquer resultado anterior
    marks_layer = approved_marks()  # None na regra a
    require_snapshot()
    bad = {n: sha(OLD_BASE / n) for n, v in OLD_BASE_SHA.items() if sha(OLD_BASE / n) != v}
    if bad:
        raise SystemExit(f"a viva_20261125_rodada3 mudou: {bad}")
    assert_writable(OUT, O / "trava.json")
    (O / "trava.json").unlink(missing_ok=True)  # um resumo anterior nunca sobrevive a esta execução: copiar.py só lê o desta
    CAUSES.mkdir(parents=True, exist_ok=True)
    (OUT / "mestra").mkdir(exist_ok=True)
    for p in [*CAUSES.glob("*.csv"), OUT / "configuracao.json"]:
        p.unlink(missing_ok=True)
    m = bloco8()
    cfg = read_json(B / "config_used.json")
    old_cfg = read_json(OLD_BASE / "config_used.json")
    other = sorted(k for k in set(cfg) | set(old_cfg) if k not in ("inputs", "output", "flattened_from") and cfg.get(k) != old_cfg.get(k))
    if other:
        raise SystemExit(f"a configuração usada mudou além dos insumos e da saída: {other}")
    columns = list(pl.read_parquet_schema(B / "base_principal.parquet"))
    map_ = m.column_map(cfg, columns)
    cells = direct_cells()
    cap_rows = cells.select(*KEY, "classe").unique()
    classes = sorted(cap_rows["classe"].unique().to_list())
    causes = [m.cause(c, {"kind": "long", "path": str(CELLS), "key": KEY, "column_field": "coluna", "where": {"tabela": PANEL_TABLE, "classe": c}}, limit=2.0)
              for c in classes]
    new_marks_path = MARKS / "marcas_novas.csv"
    if marks_layer is not None:
        causes.append(m.cause(MARK_CAUSE, {"kind": "keys", "path": str(new_marks_path), "key": KEY, "columns": [MARK]}))
        new_marks = pl.read_csv(new_marks_path, infer_schema_length=0).select(KEY).unique()
    else:
        new_marks = pl.DataFrame(schema={k: pl.String for k in KEY})
    variables = sorted({winsor_variable(c) for c in columns if winsor_variable(c) != c and reads_market(map_, winsor_variable(c))})
    proofs, winsor_exceptions = limit_proofs(cfg, variables, cap_rows)
    proofs.write_csv(CAUSES / "propagacao_limites.csv")
    base = m.day(pl.read_parquet(B / "base_principal.parquet", columns=[*KEY, "signal_date"]))
    in_base = base.join(cap_rows, on=KEY, how="semi")
    marks_in_base = base.join(new_marks, on=KEY, how="semi")
    scen, scenario_exceptions = scenario_proofs(cfg, map_, in_base.select(KEY), marks_in_base.select(KEY))
    scen.write_csv(CAUSES / "propagacao_cenarios.csv")
    rows, row_info = row_causes(m, map_, sample_columns(cfg, columns), cap_rows)
    lock = config(m, cfg, map_, causes, rows, winsor_exceptions, scenario_exceptions)
    path = OUT / "configuracao.json"
    write_json(path, lock)
    r = run(path)
    checks = {c["checagem"]: c for c in r["checagens"]}
    mestra = Path(lock["output"])
    table = pl.read_csv(mestra / "trava_mestra_celulas.csv", infer_schema_length=0)
    proven = proofs.filter(pl.col("provada")) if proofs.height else proofs
    after = after_lock(table, map_, cap_rows, proven, base.select(*KEY, "signal_date"))
    after["marca"] = mark_cells(table, new_marks, base.select(KEY))
    after["ok"] = after["ok"] and after["marca"]["ok"]
    fixes = corrections()
    res = {"capitalizacao_sha256": cap["sha256"], "tudo_ok": r["tudo_ok"], "checagens": {k: v["situacao"] for k, v in checks.items()},
           "linhas": {k: checks["linhas"][k] for k in ("novas", "retiradas", "sem_causa")}, "linhas_causas": row_info,
           "celulas_por_causa": dict(sorted(table.group_by(pl.col("causa").fill_null(pl.col("situacao"))).len().iter_rows())),
           "fora_das_causas": table.filter(~pl.col("situacao").is_in(["com_causa", "recalculado"])).group_by("coluna", "situacao").len().sort("coluna").rows(),
           "causas_diretas": classes, "causas_sem_celula": r["causas_sem_celula"], "depois_da_mestra": after,
           "limites": {"mudados": proofs.height, "provados": proven.height, "sem_prova": proofs.filter(~pl.col("provada")).head(30).rows() if proofs.height else [],
                       "excecoes_passadas_a_mestra": winsor_exceptions},
           "cenarios": {"mudados": scen.height, "provados": len(scenario_exceptions), "sem_prova": scen.filter(~pl.col("provada")).rows()},
           "linhas_da_base_com_causa_direta": in_base.height, "regra_marca": REGRA_MARCA, "linhas_da_base_com_marca_nova": marks_in_base.height, "configuracao_da_base": {"configuracao_sha256": base_config["configuracao_sha256"]}}
    res["valores_corrigidos"] = corrected_values(fixes)
    res["observacoes_auditadas"] = audited_rows(m, map_, cap_rows, proven, new_marks)
    res["marca_exportacao"] = mark_exports(cfg, new_marks)
    res["origem"] = origin_proof(cap["sha256"], marks_layer["sha256"]["marcas.csv"] if marks_layer is not None else None)
    require_snapshot()
    ok = (r["tudo_ok"] and after["ok"] and res["valores_corrigidos"]["ok"] and res["observacoes_auditadas"]["ok"] and res["origem"]["ok"] and res["marca_exportacao"]["ok"]
          and (not proofs.height or bool(proofs["provada"].all())) and (not scen.height or bool(scen["provada"].all())))
    res["tudo_ok"] = ok
    res["sha256"] = {**{n: sha(B / n) for n in BASE_FILES}, "base.json": sha(RUN_BASE / "base.json")}
    res["sha256_causas"] = {p.name: sha(p) for p in sorted(CAUSES.glob("*.csv"))}
    res["sha256_fontes_das_causas"] = {"celulas_B.csv": sha(CELLS), **({"marcas_novas.csv": sha(new_marks_path)} if marks_layer is not None else {})}
    write_json(O / "trava.json", res)
    print(json.dumps(res, ensure_ascii=False, default=str)[:6000])
    if not ok:
        sys.exit("a base nova difere da viva_20261125_rodada3 além do que a capitalização única explica (trava.json, trava/mestra e trava/causas)")


if __name__ == "__main__":
    main()
