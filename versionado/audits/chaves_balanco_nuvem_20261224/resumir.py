"""python resumir.py: junta as comparações de cada estado contra a base sem a chave e grava resumo.json, celulas_linha_repetida.csv e datas_linha_repetida.csv. Lê as saídas de rodar.py em CHAVES."""
from comparar import *
HERE, ROOT = Path(__file__).resolve().parent, Path(os.environ["CHAVES"])
BASES = {"B": "A", "C": "A", "D": "A", "E": "A", "S": "A", "L": "A", "G": "A", "F": "E", "FL": "EL", "SL": "L"}
IGUAL = ("value", "status", "reasons", "knowledge_date", "observation_document")


def comparar(pasta, estado, base, visao):
    a, b = (ROOT / pasta / f"{e}_{visao}/reg/analytical_long.parquet" for e in (base, estado))
    if not (a.exists() and b.exists()):
        return None
    b = cel(b)
    companhias = b["company_id"].unique().to_list()
    a = cel(a).filter(c("company_id").is_in(companhias))
    if estado == "SL":  # SL roda só nas 24 companhias do risco sacado dentro das 114
        companhias = a["company_id"].unique().to_list()
    j = a.join(b, on=K, how="full", coalesce=True, suffix="_b", nulls_equal=True)
    m = j.filter(~pl.all_horizontal([c(x).eq_missing(c(x + "_b")) for x in IGUAL]))
    return len(companhias), j.height, m.drop("h", "h_b")


if __name__ == "__main__":
    controle = set(json.loads((ROOT / "companhias.json").read_text())["controle"])
    resumo, repetida = {}, []
    for visao in SUF:
        for estado, base in BASES.items():
            for pasta in ("out", "extra", "extra2", "extra3", "extra4"):
                r = comparar(pasta, estado, base, visao)
                if r is None:
                    continue
                n, celulas, m = r
                resumo[f"{estado} contra {base}, {visao}, {pasta}"] = dict(companhias=n, celulas=celulas, mudam=m.height, companhias_que_mudam=m["company_id"].n_unique(), controles_que_mudam=len(set(m["company_id"]) & controle),
                    valor_vira_vazio=m.filter(c("value").is_not_null() & c("value_b").is_null()).height, vazio_vira_valor=m.filter(c("value").is_null() & c("value_b").is_not_null()).height,
                    variaveis=dict(m.group_by("variable").len().sort("len", "variable", descending=[True, False]).iter_rows()))
                if estado == "L":
                    repetida.append(m.with_columns(pl.lit(visao).alias("visao")))
    (HERE / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1) + "\n", "utf8")
    t = pl.concat(repetida).select("visao", *K, "value", "value_b", "reasons", "reasons_b").rename({"value": "antes", "value_b": "depois", "reasons": "causa_antes", "reasons_b": "causa_depois"}).sort("visao", *K)
    t.write_csv(WT / "versionado/audits/linha_repetida_20261224/celulas.csv")
    print(json.dumps(resumo, ensure_ascii=False, indent=1))
