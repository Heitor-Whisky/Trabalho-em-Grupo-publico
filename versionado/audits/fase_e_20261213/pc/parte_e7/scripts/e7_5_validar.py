"""E7, passo 5: validação das propostas com os leitores do master e o efeito na trava. Só leitura do repositório: as regras são copiadas para
<saida>/regras_rascunho, e as propostas são somadas lá. Cenários: base (master), +conferidas, +conferidas+erro provado (>= 0,01%), + as menores,
+ as de ressalva. Saída: validacao_e7.json. Uso: python -m marketdata conferir --teto 4 e7_5_validar.py <saida>"""
import json, shutil, sys
from pathlib import Path
import polars as pl
from marketdata.live import liquidez_classe as lc
from marketdata.live.capitalizacao import validar_erro_provado, ler_erro_provado
c = pl.col
S = Path(sys.argv[1]); R = Path("versionado/live/capitalizacao"); TMP = S / "regras_rascunho"
K = ["company_id", "ano_mes"]
TRAVA = ["liquidez_classe_alta_acima_do_limite", "liquidez_classe_queda_acima_do_limite"]
out = {}
ep = pl.read_csv(S / "erro_provado_proposto_e7.csv", infer_schema_length=0)
me = pl.read_csv(S / "erro_provado_menor_que_0_01_e7.csv", infer_schema_length=0)
master = ler_erro_provado(R)
for nome, d in (("proposto", ep), ("menor", me)):
    validar_erro_provado(d)
    junto = validar_erro_provado(pl.concat([master, d]))
    out[f"erro_provado_{nome}"] = {"linhas": d.height, "sozinho": "passa", "com_o_registro": f"passa ({junto.height} linhas)",
                                   "chaves_ja_no_registro": d.join(master, on=K, how="semi").height}
validar_erro_provado(pl.concat([master, ep, me]))
out["erro_provado_todas_com_o_registro"] = "passa"
prop = json.loads((S / "proposta_liquidez_conferida_e7.json").read_text("utf8"))
if TMP.exists(): shutil.rmtree(TMP)
shutil.copytree(R, TMP)
base_conf = json.loads((R / lc.CONFERIDAS).read_text("utf8"))
def com(entradas):
    d = dict(base_conf); d["conferidas"] = base_conf["conferidas"] + entradas
    (TMP / lc.CONFERIDAS).write_text(json.dumps(d, ensure_ascii=False), "utf8")
    return lc.ler_conferidas(TMP)
conf0 = lc.ler_conferidas(R)
conf1 = com(prop["conferidas"])
conf2 = com(prop["conferidas"] + prop["com_ressalva"])
out["ler_conferidas"] = {"master": len(conf0), "mais_conferidas": len(conf1), "mais_ressalva": len(conf2)}
regra, units = lc.ler_regra(R), lc.ler_units(R)
cot = pl.read_parquet(S / "cotahist_2009_2026.parquet")
TAB = {"v15_3": Path("C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"),
       "v2_24_bruta": Path("C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet")}
ep_m = set(master.select(K).iter_rows()); ep_p = set(ep.select(K).iter_rows()); ep_n = set(me.select(K).iter_rows())
CEN = {"master": (conf0, set()), "mais_conferidas": (conf1, set()), "mais_conferidas_e_erro_provado": (conf1, ep_p),
       "mais_conferidas_erro_provado_e_menores": (conf1, ep_p | ep_n), "tudo_com_ressalva": (conf2, ep_p | ep_n)}
for t, cam in TAB.items():
    tab = pl.read_parquet(cam)
    classes, _ = lc.medir(tab, cot, regra, units)
    r = {}
    for nome, (conf, dec) in CEN.items():
        fix, casos = lc.decisoes(classes, regra, decididas=dec, conferidas=conf)
        tr = casos.filter(c("caso").is_in(TRAVA) & (c("finalidade") == "mensal"))
        sem = tr.filter(~pl.struct(K).map_elements(lambda s: (s["company_id"], s["ano_mes"]) in ep_m, return_dtype=pl.Boolean))
        r[nome] = {"trava": tr.height, "trava_sem_prova": sem.height, "ja_decidida": casos.filter(c("caso") == "liquidez_classe_linha_ja_decidida").height,
                   "mudam_pela_regra": fix.height}
        if nome != "master":
            novas = fix.join(pl.DataFrame(list(conf.keys()), schema=K, orient="row"), on=K, how="semi").filter(c("@documento").str.contains("trava liberada"))
            r[nome]["liberadas_pela_trava"] = sorted(f"{a} {b}: {x:.0f} -> {y:.0f}" for a, b, x, y in novas.filter(
                pl.struct(K).map_elements(lambda s: (s["company_id"], s["ano_mes"]) not in conf0, return_dtype=pl.Boolean)).select(*K, "@antes", "@depois").iter_rows())
    out[t] = r
(S / "validacao_e7.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf8")
print(json.dumps(out, ensure_ascii=False, indent=1))
