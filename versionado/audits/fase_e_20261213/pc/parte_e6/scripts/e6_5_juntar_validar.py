"""E6, passo final: junta as propostas dos itens 1, 2 e 4 (mensal e dezembro), separa as diferenças abaixo de 0,01% (listadas à parte, sem
proposta), e passa tudo pelos leitores do master (validar_erro_provado), sozinhas e somadas ao registro, e também somadas às propostas abertas da
E7 e da E8. Chave repetida entre itens ou já no registro para. Saídas: erro_provado_proposto_e6.csv, erro_provado_dezembro_proposto_e6.csv,
erro_provado_menor_que_0_01_e6.csv, validacao_e6.json. Uso: python e6_5_juntar_validar.py <pasta_saidas_e6> <parte_e7> <parte_e8> <saida>"""
import json, sys
from pathlib import Path
import polars as pl
from marketdata.live.capitalizacao import validar_erro_provado, ler_erro_provado
c = pl.col
S, E7, E8, O = (Path(x) for x in sys.argv[1:5])
R = Path("versionado/live/capitalizacao"); K = ["company_id", "ano_mes"]
COLS = ["company_id", "ano_mes", "antes", "depois", "documento", "sha256", "motivo", "camada"]
ler = lambda p: pl.read_csv(p, infer_schema_length=0).select(COLS) if p.is_file() and p.stat().st_size > 2 else pl.DataFrame(schema={k: pl.String for k in COLS})
partes = {"mensal": [ler(S / "e6_1_erro_provado.csv"), ler(S / "e6_2_erro_provado.csv")],
          "dezembro": [ler(S / "e6_1_erro_provado_dezembro.csv"), ler(S / "e6_2_erro_provado_dezembro.csv"), ler(S / "e6_4_erro_provado_dezembro.csv")]}
master = {"mensal": ler_erro_provado(R), "dezembro": pl.read_csv(R / "erro_provado_dezembro.csv", infer_schema_length=0)}
abertas = {"mensal": [ler(E7 / "erro_provado_proposto_e7.csv"), ler(E8 / "erro_provado_proposto_e8.csv"), ler(E8 / "decisao_gol_2025_06_e8.csv")],
           "dezembro": [ler(E8 / "erro_provado_dezembro_proposto_e8.csv")]}
out, menores = {}, []
for fin, ps in partes.items():
    d = pl.concat(ps)
    assert d.select(K).is_duplicated().sum() == 0, (fin, "chave repetida entre itens")
    v = d.with_columns((c("depois").cast(pl.Float64) / c("antes").cast(pl.Float64) - 1).abs().alias("dif"))
    menores.append(v.filter(c("dif") < 1e-4).with_columns(pl.lit(fin).alias("finalidade")))
    d = v.filter(c("dif") >= 1e-4).drop("dif")
    nome = "erro_provado_proposto_e6" if fin == "mensal" else "erro_provado_dezembro_proposto_e6"
    d.write_csv(O / f"{nome}.csv")
    r = {"linhas": d.height, "por_item": {"item1": ps[0].height, "item2": ps[1].height} | ({"item4": ps[2].height} if fin == "dezembro" else {}),
         "menores_que_0_01": menores[-1].height}
    if d.height:
        validar_erro_provado(d); r["sozinho"] = "passa"
    base = master[fin].select(COLS).cast(pl.String)
    r["chaves_ja_no_registro"] = d.join(base, on=K, how="semi").height
    assert r["chaves_ja_no_registro"] == 0
    r["com_o_registro"] = f"passa ({validar_erro_provado(pl.concat([base, d])).height} linhas)"
    ab = pl.concat(abertas[fin])
    r["chaves_nas_propostas_abertas_e7_e8"] = d.join(ab, on=K, how="semi").height
    r["com_o_registro_e7_e8"] = f"passa ({validar_erro_provado(pl.concat([base, ab.join(d, on=K, how='anti'), d])).height} linhas)"
    out[nome] = r
pl.concat(menores).write_csv(O / "erro_provado_menor_que_0_01_e6.csv")
(O / "validacao_e6.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf8")
print(json.dumps(out, ensure_ascii=False, indent=1))
