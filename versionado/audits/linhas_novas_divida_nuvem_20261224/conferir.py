"""As linhas novas da dívida e do risco sacado, data a data: o que a rodada mudou contra a conta direta nos balanços da CVM. Não muda nada: só confere.

    python versionado/audits/linhas_novas_divida_nuvem_20261224/conferir.py <árvore antes> <árvore depois> <rodadas> <zips da CVM> <companhias, separadas por vírgula>

``<rodadas>`` tem ``antes_<visão>`` e ``depois_<visão>``, cada uma com ``reg/analytical_long.parquet`` (visões: pit e restated). A conta direta usa as medições das duas chaves da dívida em cada
árvore (``divida_pela_nota_20261224/medir.py`` e ``divida_outras_obrigacoes_20261223/medir.py``) sobre a última versão de cada documento, em toda data, com ou sem linha na base da
v17. Grava ``soma_por_data.csv``."""
import csv
import importlib.util
import os
import sys
from pathlib import Path

import polars as pl

HERE, C = Path(__file__).resolve().parent, pl.col
TOLERANCE = 2100  # a fonte publica em milhares, e a chave soma duas parcelas


def expected(tree, zips, companies):
    """{(companhia, data): soma das duas chaves}; o ITR vale sobre a DFP da mesma data."""
    os.chdir(tree)
    path = Path("versionado/audits/divida_pela_nota_20261224/medir.py").resolve()
    spec = importlib.util.spec_from_file_location("medir_nota", path)
    note = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(note)
    other, codes = note.neighbour, [c[7:] for c in companies]
    t = other.balance(zips).filter(C("cvm").is_in(codes))
    out = {}
    for (cvm, end, kind), g in t.group_by("cvm", "DT_REFER", "tipo"):
        out[cvm, end, kind] = sum(v for *_, v in note.counted(list(g.select("CD_CONTA", "DS_CONTA", "valor").iter_rows()), end, "BR_CVM_" + cvm)[0])
    other.PARENTS = [p for parents in other.OTHER_PARENTS.values() for p in parents]
    own = C("CD_CONTA").is_in(["2", "2.01.04", "2.02.01"]) | pl.any_horizontal(C("CD_CONTA").str.starts_with(p + ".") for p in other.PARENTS + ["2.01.04", "2.02.01"])
    for r in other.found(t.filter(own)).iter_rows(named=True):
        out[r["cvm"], r["DT_REFER"], r["tipo"]] += r["fora"]
    return {("BR_CVM_" + cvm, end): v for (cvm, end, _), v in sorted(out.items())}


def main(before, after, runs, zips, companies):
    if len(sys.argv) == 6:  # cada árvore no seu processo: as duas têm o mesmo pacote marketdata
        import json
        import subprocess
        side = [{tuple(k): v for k, v in json.loads(subprocess.run([sys.executable, __file__, *sys.argv[1:], tree], check=True, capture_output=True, text=True,
                 env={**os.environ, "PYTHONPATH": tree}).stdout.splitlines()[-1])} for tree in (before, after)]
    rows = []
    for view in ("pit", "restated"):
        total = [pl.scan_parquet(Path(runs) / f"{s}_{view}/reg/analytical_long.parquet").filter(C("variable") == "gross_debt_reported").select(
            "company_id", C("reference_date").cast(pl.String).alias("data"), C("value").cast(pl.Float64)).collect() for s in ("antes", "depois")]
        for company, end, old, new in total[0].join(total[1], on=["company_id", "data"], suffix="_depois").sort("company_id", "data").iter_rows():
            moved, direct = (new or 0) - (old or 0), side[1].get((company, end), 0) - side[0].get((company, end), 0)
            if moved or direct:
                rows.append([view, company, end, old, new, moved, direct, abs(moved - direct) <= TOLERANCE])
    with open(HERE / "soma_por_data.csv", "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows([["visao", "company_id", "data", "divida_antes", "divida_depois", "mudou", "conta_direta", "bate"], *rows])
    for view in ("pit", "restated"):
        own = [r for r in rows if r[0] == view]
        print(view, len(own), "datas,", sum(r[-1] for r in own), "batem;", [(r[1], r[2], r[5], r[6]) for r in own if not r[-1]])


if __name__ == "__main__":
    if len(sys.argv) == 7:
        import json
        print(json.dumps([[list(k), v] for k, v in expected(sys.argv[6], sys.argv[4], sys.argv[5].split(",")).items()]))
    else:
        main(*sys.argv[1:5], sys.argv[5].split(","))
