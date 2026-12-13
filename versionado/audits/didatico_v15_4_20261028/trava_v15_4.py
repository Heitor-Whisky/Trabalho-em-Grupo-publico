"""Trava da base v15.4 contra a v15.3: os dados são iguais; muda só o texto do dicionário e de um cenário.

Executar da raiz, depois da base v15.4: python data/audits/didatico_v15_4_20261028/trava_v15_4.py
Para cada saída registrada no manifesto da base v15.3 (e as mesmas na v15.4):
- tabelas (Parquet e CSV): as mesmas colunas, tipos e linhas, na mesma ordem, e todas as células iguais (nulos iguais; números com
  tolerância relativa de 1e-12). As únicas células que podem mudar: no dicionário, definition e limitation das entradas de TEXT_ENTRIES;
  em sensibilidade, a descrição do cenário SCENARIO;
- config_used.json (a configuração resolvida), chave por chave: só a versão do método, a pasta de saída, a base anterior, a cadeia de
  extends, o texto do cenário e as entradas do dicionário de TEXT_ENTRIES podem mudar;
- demais arquivos: idênticos byte a byte, salvo os de OTHER_TEXT (resumo, restrições do Gretl e portão de qualidade), em que cada linha
  diferente tem de conter um dos textos esperados (versão do método, pasta da entrega, base anterior, dicionário e cenário).
Falha com qualquer outra diferença. Saída: trava_v15_4.json nesta pasta, com o resumo de base_principal no formato que a planilha lê.
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/exports/mestrado_didatico_v15_3_20261027"
B = ROOT / "data/exports/mestrado_didatico_v15_4_20261028"
TEXT_ENTRIES = {"formation_date", "filing_version", "observation_document", "net_income_total_ttm", "revisao_conhecida_nao_usada"}
SCENARIO = "sem_revisao_conhecida_nao_usada"
OTHER_TEXT = {}  # arquivo -> trechos que uma linha diferente pode conter (preenchido abaixo)


def table(p):
    return pl.read_csv(p, infer_schema_length=0) if p.suffix == ".csv" else pl.read_parquet(p)


def cell_diff(a, b, c):
    x, y = a[c], b[c]
    if x.dtype in (pl.Float64, pl.Float32):
        both = (x.is_null() & y.is_null()) | (x.is_nan() & y.is_nan()).fill_null(False) | (x == y).fill_null(False)  # inf == inf
        close = ((x - y).abs() <= 1e-12 * (x.abs() + y.abs())).fill_null(False)
        return ~(both | close)
    if x.dtype.is_nested():
        x, y = (s.map_elements(repr, return_dtype=pl.String, skip_nulls=False) for s in (x, y))
    return ~((x == y).fill_null(False) | (x.is_null() & y.is_null()))


def compare_table(name):
    a, b = table(A / name), table(B / name)
    out = {"linhas": {"v15_3": a.height, "v15_4": b.height}, "colunas_iguais": a.columns == b.columns,
           "tipos_iguais": a.schema == b.schema, "celulas_diferentes": {}, "fora_do_permitido": {}}
    if not (out["colunas_iguais"] and out["tipos_iguais"] and a.height == b.height):
        out["ok"] = False
        return out
    stem = Path(name).stem
    key = a["variable"] if stem == "dicionario" else a[a.columns[0]] if stem == "sensibilidade" else None
    for c in a.columns:
        d = cell_diff(a, b, c)
        n = int(d.sum())
        if not n:
            continue
        out["celulas_diferentes"][c] = n
        where = set(key.filter(d).to_list()) if key is not None else None
        allowed = (stem == "dicionario" and c in ("definition", "limitation") and where <= TEXT_ENTRIES) or \
                  (stem == "sensibilidade" and c != a.columns[0] and where == {SCENARIO} and a.schema[c] == pl.String)
        if not allowed:
            out["fora_do_permitido"][c] = sorted(map(str, where))[:10] if where is not None else n
    if stem == "dicionario":
        out["entradas_alteradas"] = sorted(set(a.filter(pl.any_horizontal([cell_diff(a, b, c) for c in a.columns]))["variable"]))
    if "company_id" in a.columns:
        out["companhias"] = {"v15_3": a["company_id"].n_unique(), "v15_4": b["company_id"].n_unique()}
    out["ok"] = not out["fora_do_permitido"]
    return out


def compare_other(name):
    pa, pb = A / name, B / name
    same = pa.read_bytes() == pb.read_bytes()
    out = {"identico": same}
    if same:
        out["ok"] = True
        return out
    la, lb = pa.read_text("utf8").splitlines(), pb.read_text("utf8").splitlines()
    changed = [y for x, y in zip(la, lb) if x != y]
    allowed = OTHER_TEXT.get(name)
    unexplained = [y[:160] for y in changed if not allowed or not any(t in y for t in allowed)]
    out.update({"linhas": {"v15_3": len(la), "v15_4": len(lb)}, "linhas_diferentes": len(changed), "sem_explicacao": unexplained[:10]})
    out["ok"] = len(la) == len(lb) and not unexplained
    return out


def compare_config():
    """config_used.json, the resolved configuration, key by key: only the version, the output folder, the previous base, the chain of
    extends, the scenario text and the dictionary entries of TEXT_ENTRIES may differ."""
    a, b = (json.loads((p / "config_used.json").read_text("utf8")) for p in (A, B))
    out = {"chaves_so_numa": sorted(set(a) ^ set(b)), "chaves_diferentes": sorted(k for k in a if k in b and a[k] != b[k])}
    bad = [k for k in out["chaves_diferentes"] if k not in {"method_version", "output", "inputs", "dictionary", "scenario_flags",
                                                            "extends_resolved", "dictionary_overrides"}]
    where = lambda v: [str((ROOT / "examples" / x).resolve()) for x in (v if isinstance(v, list) else [v])] if v else v  # relative to examples/
    if a.get("inputs") != b.get("inputs"):
        bad += [f"inputs.{k}" for k in set(a["inputs"]) | set(b["inputs"])
                if k != "previous_sample" and where(a["inputs"].get(k)) != where(b["inputs"].get(k))]
    da, db = ({e["variable"]: e for e in c["dictionary"]} for c in (a, b))
    bad += [f"dictionary.{v}" for v in set(da) | set(db) if da.get(v) != db.get(v) and v not in TEXT_ENTRIES]
    fa, fb = ({f[0]: f for f in c["scenario_flags"]} for c in (a, b))
    bad += [f"scenario_flags.{s}" for s in set(fa) | set(fb) if fa.get(s) != fb.get(s) and not (s == SCENARIO and fa[s][:2] == fb[s][:2])]
    oa, ob = a.get("dictionary_overrides", {}), b.get("dictionary_overrides", {})
    bad += [f"dictionary_overrides.{v}" for v in set(oa) | set(ob) if oa.get(v) != ob.get(v) and v not in TEXT_ENTRIES]
    out["previous_sample"] = {"v15_3": a["inputs"].get("previous_sample"), "v15_4": b["inputs"].get("previous_sample")}
    out["fora_do_permitido"] = sorted(bad) + out["chaves_so_numa"]
    out["ok"] = not out["fora_do_permitido"]
    return out


def main():
    cfg = json.loads((ROOT / "examples/prepare_didactic_panel_v15_4.json").read_text("utf8"))
    texts = [v for x in sorted(TEXT_ENTRIES) for v in cfg["dictionary_overrides"][x].values()]
    scenario_text = next(t for label, _, t in cfg["scenario_flags"] if label == SCENARIO)
    expected = ["didactic-panel-15.4", "mestrado_didatico_v15_4_20261028", "mestrado_didatico_v15_3_20261027", scenario_text] + \
               [json.dumps(t, ensure_ascii=False)[1:80] for t in texts] + [t[:80] for t in texts]
    OTHER_TEXT.update({"summary.json": expected, "restricoes_gretl.inp": [scenario_text], "qualidade/qualidade.json": ["mestrado_didatico_v15_4_20261028"]})
    manifest = json.loads((A / "manifest.json").read_text("utf8"))
    names = sorted(manifest["outputs"])
    res = {"saidas_conferidas": len(names), "ausentes_na_v15_4": [n for n in names if not (B / n).exists()]}
    files = {}
    for n in names:
        if not (B / n).exists():
            continue
        files[n] = compare_config() if n == "config_used.json" else compare_table(n) if n.endswith((".parquet", ".csv")) else compare_other(n)
    res["arquivos"] = files
    res["base_principal.parquet"] = files.get("base_principal.parquet")
    res["arquivos_com_diferenca"] = sorted(n for n, v in files.items() if v.get("celulas_diferentes") or v.get("identico") is False or v.get("chaves_diferentes"))
    res["dicionario"] = {"entradas_alteradas": files["dicionario.csv"].get("entradas_alteradas"),
                         "ok": set(files["dicionario.csv"].get("entradas_alteradas", [])) == TEXT_ENTRIES
                         and set(files["dicionario.parquet"].get("entradas_alteradas", [])) == TEXT_ENTRIES}
    res["tudo_ok"] = not res["ausentes_na_v15_4"] and all(v["ok"] for v in files.values()) and res["dicionario"]["ok"]
    res["code_sha256"] = compute_file_sha256(Path(__file__))
    (O / "trava_v15_4.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k != "arquivos"}, ensure_ascii=False, default=str))
    if not res["tudo_ok"]:
        sys.exit("a v15.4 difere da v15.3 além do texto do dicionário e do cenário esperados (trava_v15_4.json)")


if __name__ == "__main__":
    main()
