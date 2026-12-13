"""E8, passo 4: as propostas pelos leitores do master (validar_erro_provado), sozinhas e somadas ao registro. Saída: validacao_e8.json."""
import json, sys
from pathlib import Path
import polars as pl
from marketdata.live.capitalizacao import validar_erro_provado, ler_erro_provado
S = Path(sys.argv[1]); R = Path("versionado/live/capitalizacao"); K = ["company_id", "ano_mes"]
out = {}
master = ler_erro_provado(R)
dez_m = pl.read_csv(R / "erro_provado_dezembro.csv", infer_schema_length=0)
for nome, base in (("erro_provado_proposto_e8", master), ("erro_provado_dezembro_proposto_e8", dez_m), ("decisao_gol_2025_06_e8", master), ("gol_tabela_v15_3_e8", None)):
    d = pl.read_csv(S / f"{nome}.csv", infer_schema_length=0)
    validar_erro_provado(d)
    r = {"linhas": d.height, "depois_NA": d["depois"].null_count(), "sozinho": "passa"}
    if base is not None:
        junto = validar_erro_provado(pl.concat([base.select(d.columns).cast(pl.String), d], how="vertical"))
        r |= {"com_o_registro": f"passa ({junto.height} linhas)", "chaves_ja_no_registro": d.join(base.cast({k: pl.String for k in K}), on=K, how="semi").height}
    out[nome] = r
(S / "validacao_e8.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf8")
print(json.dumps(out, ensure_ascii=False, indent=1))
