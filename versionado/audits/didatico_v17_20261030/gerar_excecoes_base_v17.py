"""Exceções nominais de magnitude da trava da base v17: excecoes_base_v17.csv, uma linha por célula da base.

Executar da raiz, uma vez, depois de uma trava com células acima do limite: python data/audits/didatico_v17_20261030/gerar_excecoes_base_v17.py
Uma célula da base só vira exceção se a célula de origem na formação (pelo column_map da trava) estiver em excecoes_formacao_v17.csv, ou se a mesma regra da formação a cobrir:
beta_months_excluded é a mesma coluna; as demais vêm dos mesmos sinais e janelas. O motivo é o lido lá. Célula sem origem lida faz o script falhar.
Sem células acima do limite, o arquivo existente fica como está.
"""
import json
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
FORMATION = O.parent / "formacao_v17_20261030/excecoes_formacao_v17.csv"
CAUSE = {"formacao_sucessao": ["sucessao"], "formacao_retorno": ["retorno_janela", "retorno_sinais"], "formacao_contabil": ["contabil"]}


def main():
    cells = pl.read_csv(O / "trava/trava_mestra_celulas.csv", infer_schema_length=0).filter(pl.col("situacao") == "acima_do_limite")
    if not cells.height:
        print("nenhuma célula acima do limite; arquivo mantido")
        return
    origin = json.loads((O / "trava/trava_v17.json").read_text("utf8"))["column_map"]
    read = pl.read_csv(FORMATION, infer_schema_length=0)
    keys = {(r["causa"], r["company_id"], r["formation_date"], r["coluna"]): r["motivo"] for r in read.iter_rows(named=True)}
    rows, missing = [], []
    for r in cells.iter_rows(named=True):
        names = CAUSE.get(r["causa"], [])
        sources = origin.get(r["coluna"], [r["coluna"]])
        found = [keys[(n, r["company_id"], r["formation_date"], s)] for n in names for s in sources if (n, r["company_id"], r["formation_date"], s) in keys]
        if found:
            rows.append({"causa": r["causa"], "company_id": r["company_id"], "formation_date": r["formation_date"], "coluna": r["coluna"], "valor_a": r["valor_a"], "valor_b": r["valor_b"], "motivo": found[0]})
        else:
            missing.append((r["causa"], r["company_id"], r["formation_date"], r["coluna"]))
    if missing:
        raise SystemExit(f"{len(missing)} células da base sem origem lida na formação: {missing[:12]}")
    pl.DataFrame(rows).sort("causa", "company_id", "formation_date", "coluna").write_csv(O / "excecoes_base_v17.csv")
    print(len(rows))


if __name__ == "__main__":
    main()
