"""Passo 10: as formações A e B sobre o painel da rodada4, cada uma contra a da capunica (a refeita pelo passo 7a, C:/motor_execucoes/vivo_capunica_refeita/formacao, provada
igual à da capunica em base_viva/capunica_refeita/prova.json), arquivo por arquivo e sem tolerância.

Executar da raiz, depois das duas formações: python data/audits/rodada4_20261205/comparar_formacao.py
O mecanismo: em cada data, a formação copia para a linha (companhia, data) as colunas da demonstração escolhida no painel, na reference_date dela. Então uma célula da formação
só pode mudar se a célula do painel na mesma (company_id, reference_date, coluna) mudou, e tem de ser cópia fiel (antes = painel da rodada3, depois = painel da rodada4) com a
classe da célula do painel (painel/celulas_painel.csv, de conferir_painel.py: excecao, acompanha, derivada, companheira, resumo ou ruido). A demonstração escolhida não
pode mudar (nenhum documento novo, as datas de entrega são as mesmas): uma linha que troca de referência, nova ou retirada reprova.
Colunas: v10d_ticker (a cópia de ticker) sai de painel_formacao.parquet e de demonstracoes_anteriores.parquet, declarada (comum.FORMATION_DROPPED); nenhuma outra coluna sai
ou entra. selecao_instrumentos.csv perde só a coluna v10d_ticker (formation_panel.py a grava só quando existe) e o resto tem de ser igual, linha a linha e na mesma
ordem. Os outros arquivos (retornos, candidatos, calendário, por data) têm de ser iguais byte a byte. No manifest mudam só o painel (o antigo com
o sha256 do painel da rodada3, o novo com o da rodada4), a saída e a identidade do código (formation_panel.py mudou com a saída do ticker: registrada, não reprova); as
contagens statements_serving_two_dates e instrument_carried_rows, se mudarem, reprovam.
Saídas em base_viva/formacao/: comparacao.json e celulas_<A|B>.csv (tabela, chave, reference_date, coluna, coluna_painel, classe, regra, antes, depois, prova).
"""
import json
import sys
from pathlib import Path

import polars as pl

from base_comum import (ACCEPTED_FORMATION, B_O, FORMATION_CELL, OLD_PANEL, PANEL, PANEL_CELLS, PANEL_CONFERENCE, approved_base_preflight, classify_formation_cells, dropped_check,
                        formation_digests, guard_published, panel_sources, same_but_dropped)
from comum import (FORMATION, FORMATION_DROPPED, KEY, OLD_FORMATION, PANEL_TABLE, _text, approved, exact_differs, norm, read_json, require_snapshot, sha,
                   write_json)

PREVIOUS = "demonstracoes_anteriores.parquet"
STATEMENT_TABLES = {PANEL_TABLE: KEY, PREVIOUS: ["formation_date", "company_id", "reference_date"]}
# Tabelas que só perdem a coluna declarada: formation_panel.py grava v10d_ticker em selecao_instrumentos.csv só quando ela existe; o resto do arquivo tem de ficar igual.
DROPPED_ONLY = ("selecao_instrumentos.csv",)
MANIFEST_CHANGES = {"config.inputs.panel", "config.output"}


def read(path: Path) -> pl.DataFrame:
    frame = pl.read_parquet(path) if path.suffix == ".parquet" else pl.read_csv(path, infer_schema_length=0)
    return frame.with_columns(pl.col(c).cast(pl.String).str.slice(0, 10) for c in ("formation_date", "reference_date") if c in frame.columns)


def flat(value, prefix=""):
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            out |= flat(v, f"{prefix}.{k}" if prefix else str(k))
        return out
    return {prefix: value}


def manifest_check(old: dict, new: dict, old_sha: str, new_sha: str) -> dict:
    a, b = flat({k: v for k, v in old.items() if k != "inputs"}), flat({k: v for k, v in new.items() if k != "inputs"})
    changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    code = [k for k in changed if k == "code" or k.startswith("code_identity") or k.startswith("code")]
    loose = [k for k in changed if k not in MANIFEST_CHANGES and k not in code]
    ia, ib = ({norm(k): v for k, v in m["inputs"].items()} for m in (old, new))
    pa, pb = ([k for k in i if k.endswith("/painel_fundamentos.parquet")] for i in (ia, ib))
    inputs_ok = (len(pa) == 1 and len(pb) == 1 and ia[pa[0]] == old_sha and ib[pb[0]] == new_sha
                 and {k: v for k, v in ia.items() if k != pa[0]} == {k: v for k, v in ib.items() if k != pb[0]})
    return {"campos_mudados": changed, "identidade_do_codigo": {k: [a.get(k), b.get(k)] for k in code}, "fora_do_esperado": loose, "insumos_ok": inputs_ok,
            "ok": not loose and inputs_ok}


def compare(run: str, cells: pl.DataFrame, panel_columns: list, old_sha: str, new_sha: str) -> tuple:
    old_dir, new_dir = OLD_FORMATION / run / "resultado", FORMATION / run / "resultado"
    files_old = {p.relative_to(old_dir).as_posix() for p in old_dir.rglob("*") if p.is_file()}
    files_new = {p.relative_to(new_dir).as_posix() for p in new_dir.rglob("*") if p.is_file()}
    out = {"so_na_antiga": sorted(files_old - files_new), "so_na_nova": sorted(files_new - files_old), "iguais": [], "diferentes": [], "por_tabela": {}}
    frames = []
    for name in sorted(files_old & files_new):
        a, b = old_dir / name, new_dir / name
        if sha(a) == sha(b):
            out["iguais"].append(name)
            continue
        if name == "manifest.json":
            out["manifesto"] = manifest_check(read_json(a), read_json(b), old_sha, new_sha)
            continue
        if name in DROPPED_ONLY:
            check = same_but_dropped(read(a), read(b), FORMATION_DROPPED)
            out["por_tabela"][name] = {"colunas": check["colunas"], "linhas_so_na_antiga": 0, "linhas_so_na_nova": 0, "celulas": 0, "trocas_de_referencia": 0,
                                       "resto_igual": check["resto_igual"]}
            if not check["ok"]:
                out["diferentes"].append(name)
            continue
        if name not in STATEMENT_TABLES:
            out["diferentes"].append(name)
            continue
        key = STATEMENT_TABLES[name]
        fa, fb = read(a), read(b)
        columns = dropped_check(fa.columns, fb.columns, FORMATION_DROPPED)
        only_old, only_new = fa.join(fb, on=key, how="anti", nulls_equal=True), fb.join(fa, on=key, how="anti", nulls_equal=True)
        common = [c for c in fa.columns if c in fb.columns and c not in key]
        both = fa.select(key + common).join(fb.select(key + common), on=key, how="inner", suffix="@novo", nulls_equal=True)
        parts = []
        for c in common:
            d = both.filter(exact_differs(c, f"{c}@novo", fa.schema[c], fb.schema[c]))
            if d.height:
                parts.append(d.select(*[pl.col(k).cast(pl.String) for k in key], pl.lit(c).alias("coluna"), _text(c, fa.schema[c]).alias("antes"),
                                      _text(f"{c}@novo", fb.schema[c]).alias("depois")))
        diff = pl.concat(parts) if parts else pl.DataFrame(schema={**{k: pl.String for k in key}, "coluna": pl.String, "antes": pl.String, "depois": pl.String})
        if "reference_date" not in diff.columns:
            diff = diff.join(fb.select(*KEY, "reference_date"), on=KEY, how="left")
        moved = diff.filter(pl.col("coluna") == "reference_date") if "reference_date" in common else diff.clear()
        tagged = classify_formation_cells(diff.select("company_id", "formation_date", "reference_date", "coluna", "antes", "depois"), cells,
                                          panel_sources(fb.columns, panel_columns), name)
        frames.append(tagged)
        out["por_tabela"][name] = {"colunas": columns, "linhas_so_na_antiga": only_old.height, "linhas_so_na_nova": only_new.height, "celulas": tagged.height,
                                   "trocas_de_referencia": moved.height,
                                   "por_classe": dict(sorted(tagged.group_by("classe").len().iter_rows())) if tagged.height else {}}
    table = pl.concat(frames).sort("tabela", *KEY, "coluna") if frames else pl.DataFrame(schema=FORMATION_CELL)
    loose = table.filter(~pl.col("classe").is_in(list(ACCEPTED_FORMATION)))
    out["sem_causa"] = {"celulas": loose.height, "exemplos": loose.head(50).rows()}
    out["ok"] = (not out["so_na_antiga"] and not out["so_na_nova"] and not out["diferentes"] and out.get("manifesto", {"ok": True})["ok"] and not loose.height
                 and all(t["colunas"]["ok"] and not t["linhas_so_na_antiga"] and not t["linhas_so_na_nova"] and not t["trocas_de_referencia"]
                         for t in out["por_tabela"].values()))
    if "manifesto" not in out:
        out["ok"] = False  # o manifest cita o painel: igual byte a byte, ele não leu o painel novo
        out["manifesto"] = {"ok": False, "nota": "manifest.json igual ao da capunica: a formação não leu o painel novo"}
    return out, table


def main():
    guard_published()
    pre = approved_base_preflight()
    if pre["checagens"]["painel"]["conferencia"] != PANEL_CONFERENCE:
        raise SystemExit(f"preflight_base.py usou {pre['checagens']['painel']['conferencia']}, e hoje vale {PANEL_CONFERENCE}: rode preflight_base.py de novo")
    painel = approved(PANEL_CONFERENCE)
    require_snapshot()
    out = B_O / "formacao"
    out.mkdir(parents=True, exist_ok=True)
    for name in ("comparacao.json", "celulas_A.csv", "celulas_B.csv"):
        (out / name).unlink(missing_ok=True)
    if sha(PANEL_CELLS) != (painel.get("sha256") or {}).get(PANEL_CELLS.name):
        raise SystemExit(f"painel/{PANEL_CELLS.name} não é o que conferir_painel.py aprovou")
    new_sha, old_sha = pre["checagens"]["painel"]["sha256"], sha(OLD_PANEL)
    if sha(PANEL) != new_sha:
        raise SystemExit("o painel da rodada4 mudou depois de preflight_base.py")
    cells = pl.read_csv(PANEL_CELLS, infer_schema_length=0)
    panel_columns = list(pl.read_parquet_schema(PANEL))
    result = {"painel_sha256": {"rodada3": old_sha, "rodada4": new_sha}, "celulas_painel_por_classe": dict(sorted(cells.group_by("classe").len().iter_rows()))}
    for run in ("A", "B"):
        result[run], table = compare(run, cells, panel_columns, old_sha, new_sha)
        table.write_csv(out / f"celulas_{run}.csv")
    require_snapshot()
    result["tudo_ok"] = result["A"]["ok"] and result["B"]["ok"]
    result["sha256"] = formation_digests()
    write_json(out / "comparacao.json", result)
    print(json.dumps({"tudo_ok": result["tudo_ok"], **{r: {k: result[r][k] for k in ("ok", "sem_causa", "diferentes")} for r in ("A", "B")}}, ensure_ascii=False,
                     default=str)[:4000])
    if not result["tudo_ok"]:
        sys.exit("a formação nova difere da da capunica além do que o painel da rodada4 explica (base_viva/formacao/comparacao.json)")


if __name__ == "__main__":
    main()
