"""Linhagem das regressoras da base v16.2: o procedimento da v15 (data/audits/didatico_v15_20261025/preparar_metadados_v15.py) com a
trilha PIT v16.2 e a trava contra os metadados da v16.1 (os que a base v16.1 lê), aceitando mudança só nas companhias de
allowed_changes do release-panel v16.2. Nenhuma companhia nova, nenhuma chave nova e nenhuma ausente.
Executar da raiz, depois do release-panel v16.2: python data/audits/didatico_v16_2_20261030/preparar_metadados_v16_2.py
Saídas: metadados_v16_2.parquet, resumo_metadados_v16_2.json.
"""
import json

from _v16_2 import D161, O, PIT, RELEASE, load, rename

M = load("data/audits/didatico_v15_20261025/preparar_metadados_v15.py")
M.O, M.PIT, M.RELEASE = O, PIT, RELEASE
M.PREVIOUS = D161 / "metadados_v16_1.parquet"

if __name__ == "__main__":
    M.main()  # stops (after writing) if a company outside allowed_changes changes
    rename([("metadados_v15.parquet", "metadados_v16_2.parquet"), ("resumo_metadados_v15.json", "resumo_metadados_v16_2.json")])
    s = json.loads((O / "resumo_metadados_v16_2.json").read_text("utf8"))
    new = {r["company_id"] for r in s["alteradas_por_companhia"] if r["novas"]}
    if s["companhias_inesperadas"] or s["chaves_v13_ausentes"] or new:
        raise SystemExit(f"metadados v16.2: inesperadas {s['companhias_inesperadas']}, ausentes {s['chaves_v13_ausentes']}, chaves novas {sorted(new)}")
