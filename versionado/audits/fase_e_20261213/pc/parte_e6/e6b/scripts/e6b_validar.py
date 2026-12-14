"""E6b: valida as propostas com os leitores do master, sozinhas e somadas ao registro, às propostas abertas da E7/E8 e às da E6 (as 6 chaves
que a E6b refaz saem da E6; confere que o depois é o mesmo). Uso: python e6b_validar.py <e6b> <parte_e6> <parte_e7> <parte_e8>"""
import json, sys
from pathlib import Path
import polars as pl
from marketdata.live.capitalizacao import validar_erro_provado, ler_erro_provado
c = pl.col
B, E6, E7, E8 = (Path(x) for x in sys.argv[1:5])
K = ["company_id", "ano_mes"]; COLS = ["company_id", "ano_mes", "antes", "depois", "documento", "sha256", "motivo", "camada"]
ler = lambda p: pl.read_csv(p, infer_schema_length=0).select(COLS)
d = ler(B / "erro_provado_proposto_e6b.csv")
base = ler_erro_provado(Path("versionado/live/capitalizacao")).select(COLS).cast(pl.String)
e6 = ler(E6 / "erro_provado_proposto_e6.csv")
ab = pl.concat([ler(E7 / "erro_provado_proposto_e7.csv"), ler(E8 / "erro_provado_proposto_e8.csv"), ler(E8 / "decisao_gol_2025_06_e8.csv")])
sobre = d.join(e6, on=K, suffix="_e6")
r = {"linhas": d.height, "por_companhia": dict(d.group_by("company_id").len().rows()), "sozinho": "passa" if validar_erro_provado(d) is not None else "",
     "chaves_ja_no_registro": d.join(base, on=K, how="semi").height, "chaves_nas_propostas_e7_e8": d.join(ab, on=K, how="semi").height,
     "chaves_que_refazem_a_e6": sobre.height,
     "mesmo_depois_da_e6": int(((sobre["depois"].cast(pl.Float64) / sobre["depois_e6"].cast(pl.Float64) - 1).abs() < 1e-9).sum()),
     "chaves_novas": d.join(e6, on=K, how="anti").height}
assert r["chaves_ja_no_registro"] == 0 and r["chaves_nas_propostas_e7_e8"] == 0
r["com_registro_e7_e8_e6"] = f"passa ({validar_erro_provado(pl.concat([base, ab, e6.join(d, on=K, how='anti'), d])).height} linhas)"
(B / "validacao_e6b.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), "utf8")
print(json.dumps(r, ensure_ascii=False, indent=1))
