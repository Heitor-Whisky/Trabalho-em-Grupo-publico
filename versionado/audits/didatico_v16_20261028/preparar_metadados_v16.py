"""Linhagem das regressoras da base v16: o procedimento da v15 (data/audits/didatico_v15_20261025/preparar_metadados_v15.py) com a trilha
PIT v16 e a trava contra os metadados da v15.1 (os que a base v15.5 lê), aceitando mudança só nas companhias de allowed_changes do
release-panel v16 e chaves novas só da Rumo Logística. A trava do procedimento da v15 para com qualquer companhia fora de
allowed_changes, depois de gravar as saídas; a Rumo Logística é nova e não está lá, então a parada é capturada e a trava daqui decide
(a única companhia inesperada é a Rumo Logística, nenhuma chave ausente e chaves novas só dela).
Executar da raiz, depois do release-panel v16: python data/audits/didatico_v16_20261028/preparar_metadados_v16.py
Saídas: metadados_v16.parquet, resumo_metadados_v16.json."""
import json

from _v16 import O, PIT, RELEASE, ROOT, RUMO, load, rename

M = load("data/audits/didatico_v15_20261025/preparar_metadados_v15.py")
M.O, M.PIT, M.RELEASE = O, PIT, RELEASE
M.PREVIOUS = ROOT / "data/audits/didatico_v15_1_20261026/metadados_v15_1.parquet"

if __name__ == "__main__":
    try:
        M.main()
    except SystemExit as stop:
        print(f"trava da v15 (decidida abaixo): {stop}")
    rename([("metadados_v15.parquet", "metadados_v16.parquet"), ("resumo_metadados_v15.json", "resumo_metadados_v16.json")])
    s = json.loads((O / "resumo_metadados_v16.json").read_text("utf8"))
    new = {r["company_id"] for r in s["alteradas_por_companhia"] if r["novas"]}
    if s["companhias_inesperadas"] != [RUMO] or s["chaves_v13_ausentes"] or new - {RUMO}:
        raise SystemExit(f"metadados v16: inesperadas {s['companhias_inesperadas']}, ausentes {s['chaves_v13_ausentes']}, "
                         f"chaves novas fora da Rumo Logística {sorted(new - {RUMO})}")
