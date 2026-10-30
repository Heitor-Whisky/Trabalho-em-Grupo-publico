"""Trava da base v16.2 contra a v16.1: cada linha nova ou retirada e cada célula alterada tem uma causa lida fora da base.

Executar da raiz, depois da base v16.2: python data/audits/didatico_v16_2_20261030/trava_v16_2.py
É a trava da v16 (data/audits/didatico_v16_20261028/trava_v16.py) com as constantes trocadas, como na v16.1:
- A: a base v16.1; B: a v16.2 (nos rótulos da saída, "v15_5" é a v16.1 e "v16" é a v16.2);
- causas lidas fora da base: as linhas alteradas da formação v16.2 contra a v16.1 (linhas_alteradas_formacao_v16_2.csv), os metadados de
  linhagem v16.2 contra os da v16.1 e o catálogo da regra B3 da v16.2 contra o da v16.1; as correções de valor são as da v16;
- nenhuma companhia nova: toda linha nova ou retirada tem de ser de uma companhia com demonstração alterada (causa contabil);
- nenhuma coluna nova (o ok da trava da v16, que exigia new_v16 como a única nova, é refeito exigindo nenhuma);
- source_entry/exit_snapshot comparados pelo caminho resolvido (as formações v16.1 e v16.2 leem a série B3 da pasta da v16: o texto é o
  mesmo, e a comparação resolvida fica por consistência com a v16.1);
- dicionário: nenhuma variável muda (a errata do beta já está na v16.1).
Saídas nesta pasta: trava_v16_2.json e celulas_alteradas_v16_2.csv.
"""
import json
import sys

from _v16_2 import BASE, BASE_V161, D16, D161, FORMATION_LOCK, LINEAGE, O, ROOT, load

L = load("data/audits/didatico_v16_20261028/trava_v16.py")
L.A, L.B, L.O = BASE_V161, BASE, O
L.FORMATION_ROWS = FORMATION_LOCK
L.LINEAGE_A, L.LINEAGE_B = D161 / "metadados_v16_1.parquet", LINEAGE
L.B3_A, L.B3_B = D161 / "equivalencia_escopo_b3.csv", O / "equivalencia_escopo_b3.csv"
L.CORRECTIONS = D16 / "correcoes_valor_v16.csv"
L.FORMATION_LOCK = ROOT / "data/audits/formacao_v16_2_20261030/trava_formacao_v16_2.json"
L.RUMO = "__nenhuma__"
L.DICTIONARY_CHANGES = set()

SNAPSHOT_COLUMNS = ("source_entry_snapshot", "source_exit_snapshot")
SNAPSHOT_DIRS = (ROOT / "data/audits/formacao_v16_1_20261029", ROOT / "data/audits/formacao_v16_2_20261030")
_diff = L.T.diff


def _resolved(s, folder):
    import polars as pl
    return s.map_elements(lambda v: str((folder / v.replace("\\", "/")).resolve()), return_dtype=pl.String, skip_nulls=True)


def diff(x, y):
    m = _diff(x, y)
    if x.name in SNAPSHOT_COLUMNS and y.name in SNAPSHOT_COLUMNS:
        m = m & (_resolved(x, SNAPSHOT_DIRS[0]) != _resolved(y, SNAPSHOT_DIRS[1])).fill_null(True)
    return m


L.T.diff = diff


def main():
    try:
        L.main()
    except SystemExit:
        pass  # decided below: the v16 lock requires new_v16 as the only new column
    for a, b in (("trava_v16.json", "trava_v16_2.json"), ("celulas_alteradas_v16.csv", "celulas_alteradas_v16_2.csv")):
        if (O / a).exists():
            (O / a).replace(O / b)
    res = json.loads((O / "trava_v16_2.json").read_text("utf8"))
    base = res["base_principal.parquet"]
    base["ok"] = (not base["colunas_novas"] and not base["colunas_retiradas"] and not base["linhas_fora_das_causas"]
                  and not base["fora_das_causas"] and base["linhas_novas"]["rumo"] == 0)
    res["dicionario"]["ok"] = res["dicionario"]["ok"] and not res["dicionario"]["alteradas"] and not res["dicionario"]["novas"]
    res["tudo_ok"] = all(v["ok"] for v in res.values() if isinstance(v, dict) and "ok" in v)
    (O / "trava_v16_2.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({"tudo_ok": res["tudo_ok"], "base": {k: base[k] for k in ("linhas", "companhias", "linhas_novas", "linhas_retiradas",
                                                                               "linhas_fora_das_causas", "fora_das_causas", "conjuntos")}},
                     ensure_ascii=False, default=str))
    if not res["tudo_ok"]:
        sys.exit("a v16.2 difere da v16.1 além das causas (trava_v16_2.json)")


if __name__ == "__main__":
    main()
