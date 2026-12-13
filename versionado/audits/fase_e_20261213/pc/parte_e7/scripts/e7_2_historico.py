"""E7, passo 2: junta as linhas da trava sem prova (trava_e7.csv) com a classificação que cada uma já recebeu nas partes O3, O4, O4b e P10
(versionado/audits/conferencia_20261209/pc). Só leitura de CSV. Saída: historico_e7.csv."""
import sys
from pathlib import Path
import polars as pl
c = pl.col
S = Path(sys.argv[1]); P = Path("versionado/audits/conferencia_20261209/pc")
K = ["company_id", "ano_mes"]
t = pl.read_csv(S / "trava_e7.csv", infer_schema_length=0)
fontes = {"o3": (P / "parte_o3/classificacao_o3.csv", ["grupo_o3", "subgrupo_o3", "direito_o3", "estatuto_vigente", "janela_ipe"]),
          "o4": (P / "parte_o4/classificacao_o4.csv", ["grupo_o4", "subgrupo_o4", "regra_que_prova_o_direito", "estatuto_seguinte"]),
          "o4b": (P / "parte_o4b/classificacao_o4b.csv", None),
          "p10": (P / "parte_p10/classificacao_p10.csv", ["classificacao_p10"])}
for n, (f, cols) in fontes.items():
    d = pl.read_csv(f, infer_schema_length=0)
    if cols is None:
        cols = [x for x in d.columns if x not in K][:6]
        print(n, d.columns)
    d = d.select(*K, *[pl.col(x).alias(f"{n}:{x}") for x in cols]).unique(K, keep="first")
    t = t.join(d, on=K, how="left")
t.write_csv(S / "historico_e7.csv")
for r in t.iter_rows(named=True):
    print(r["company_id"][7:], r["ano_mes"], "|", " | ".join(f"{k}={(v or '')[:110]}" for k, v in r.items() if ":" in k and v))
