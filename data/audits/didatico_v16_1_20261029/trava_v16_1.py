"""Trava da base v16.1 contra a v16: cada linha nova ou retirada e cada célula alterada tem uma causa lida fora da base.

Executar da raiz, depois da base v16.1: python data/audits/didatico_v16_1_20261029/trava_v16_1.py
É a trava da v16 (data/audits/didatico_v16_20261028/trava_v16.py) com as constantes trocadas:
- A: a base v16; B: a v16.1 (nos rótulos da saída, "v15_5" é a v16 e "v16" é a v16.1);
- causas lidas fora da base: as linhas alteradas da formação v16.1 contra a v16 (linhas_alteradas_formacao_v16_1.csv), os metadados de
  linhagem v16.1 contra os da v16 e o catálogo da regra B3 da v16.1 contra o da v16; as correções de valor são as da v16;
- nenhuma companhia nova: toda linha nova ou retirada tem de ser de uma companhia com demonstração alterada (causa contabil);
- nenhuma coluna nova (a trava da v16 exigia new_v16 como a única nova; aqui o ok é refeito exigindo nenhuma);
- source_entry/exit_snapshot comparados pelo caminho resolvido (a formação v16.1 lê a série B3 da pasta da v16);
- dicionário: só beta_capm pode mudar (errata da v16: a sucessora da correção 5 é a IMC, não a Méliuz).
Saídas nesta pasta: trava_v16_1.json e celulas_alteradas_v16_1.csv.
"""
import json
import sys

from _v16_1 import BASE, BASE_V16, D16, FORMATION_LOCK, LINEAGE, O, ROOT, load

L = load("data/audits/didatico_v16_20261028/trava_v16.py")
L.A, L.B, L.O = BASE_V16, BASE, O
L.FORMATION_ROWS = FORMATION_LOCK
L.LINEAGE_A, L.LINEAGE_B = D16 / "metadados_v16.parquet", LINEAGE
L.B3_A, L.B3_B = D16 / "equivalencia_escopo_b3.csv", O / "equivalencia_escopo_b3.csv"
L.CORRECTIONS = D16 / "correcoes_valor_v16.csv"
L.FORMATION_LOCK = ROOT / "data/audits/formacao_v16_1_20261029/trava_formacao_v16_1.json"
L.RUMO = "__nenhuma__"

# source_entry/exit_snapshot guardam o caminho da série B3 como escrito na configuração da formação: na v16 o arquivo da própria pasta
# (series_b3_formacao_v16.parquet), na v16.1 o mesmo arquivo lido da pasta da v16 (../formacao_v16_20261028/...). A comparação dessas
# duas colunas é feita no caminho resolvido a partir da pasta de cada formação, não no texto.
SNAPSHOT_COLUMNS = ("source_entry_snapshot", "source_exit_snapshot")
SNAPSHOT_DIRS = (ROOT / "data/audits/formacao_v16_20261028", ROOT / "data/audits/formacao_v16_1_20261029")
_diff = L.T.diff


def _resolved(s, folder):
    import polars as pl
    return s.map_elements(lambda v: str((folder / v.replace("\\", "/")).resolve()), return_dtype=pl.String, skip_nulls=True)


def diff(x, y):
    m = _diff(x, y)
    if x.name in SNAPSHOT_COLUMNS and y.name in SNAPSHOT_COLUMNS:
        # texto igual é o mesmo arquivo (os caminhos da raiz, como os do Yahoo, não dependem da pasta); texto diferente, pelo caminho resolvido
        m = m & (_resolved(x, SNAPSHOT_DIRS[0]) != _resolved(y, SNAPSHOT_DIRS[1])).fill_null(True)
    return m


L.T.diff = diff


def main():
    try:
        L.main()
    except SystemExit:
        pass  # decided below: the v16 lock requires new_v16 as the only new column
    for a, b in (("trava_v16.json", "trava_v16_1.json"), ("celulas_alteradas_v16.csv", "celulas_alteradas_v16_1.csv")):
        if (O / a).exists():
            (O / a).replace(O / b)
    res = json.loads((O / "trava_v16_1.json").read_text("utf8"))
    base = res["base_principal.parquet"]
    base["ok"] = (not base["colunas_novas"] and not base["colunas_retiradas"] and not base["linhas_fora_das_causas"]
                  and not base["fora_das_causas"] and base["linhas_novas"]["rumo"] == 0)
    res["tudo_ok"] = all(v["ok"] for v in res.values() if isinstance(v, dict) and "ok" in v)
    (O / "trava_v16_1.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({"tudo_ok": res["tudo_ok"], "base": {k: base[k] for k in ("linhas", "companhias", "linhas_novas", "linhas_retiradas",
                                                                               "linhas_fora_das_causas", "fora_das_causas", "conjuntos")}},
                     ensure_ascii=False, default=str))
    if not res["tudo_ok"]:
        sys.exit("a v16.1 difere da v16 além das causas (trava_v16_1.json)")


if __name__ == "__main__":
    main()
