"""E7, passo 1: as linhas que a trava da liquidez ainda segura sem prova no master atual, nas tabelas v15.3 e 2.24 bruta (como na P10).

Código e registros: os do worktree (master público be0ddb4d ou mais novo): marketdata.live.liquidez_classe e versionado/live/capitalizacao
(liquidez_classe.json, liquidez_conferida.json, composicao_units.json, erro_provado.csv). Cotações: os 18 zips COTAHIST 2009-2026 de
C:/motor_execucoes/cotahist_20261208, lidos por ler_cotahist do master. Só leitura; nada grava no motor nem em versionado/live.

Para cada tabela: medir + decisoes com as conferidas do master; trava = casos alta/queda acima do limite; sem prova = trava menos as linhas
do erro_provado.csv do master. Saídas em <saida>: classes_<tabela>.parquet, casos_<tabela>.parquet, trava_e7.csv (uma linha por companhia e mês,
com as tabelas em que aparece e as classes), classes_trava_e7.csv e e7_1_resultado.json.

Uso: python -m marketdata conferir --teto 4 e7_1_trava.py <saida>
"""
import glob
import hashlib
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.live import liquidez_classe as lc

c = pl.col
SAIDA = Path(sys.argv[1])
SAIDA.mkdir(parents=True, exist_ok=True)
REGRAS = Path("versionado/live/capitalizacao")
TAB = {"v15_3": Path("C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/"
                     "capitalizacao_documental_contemporanea.parquet"),
       "v2_24_bruta": Path("C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/"
                           "contemporanea/dados/capitalizacao_documental.parquet")}
TRAVA = ["liquidez_classe_alta_acima_do_limite", "liquidez_classe_queda_acima_do_limite"]
K = ["company_id", "ano_mes"]

regra, conf, units = lc.ler_regra(REGRAS), lc.ler_conferidas(REGRAS), lc.ler_units(REGRAS)
ep = pl.read_csv(REGRAS / "erro_provado.csv", infer_schema_length=0)
ep_chaves = set(ep.select(K).iter_rows())
zips = sorted(glob.glob("C:/motor_execucoes/cotahist_20261208/COTAHIST_A20*.ZIP"))
assert len(zips) == 18, zips
cot_cache = SAIDA / "cotahist_2009_2026.parquet"
if cot_cache.exists():
    cot = pl.read_parquet(cot_cache)
else:
    cot = lc.ler_cotahist(zips)
    cot.write_parquet(cot_cache)
res = {"regra": regra.get("version"), "conferidas": len(conf), "units": len((units or {}).get("units") or []),
       "erro_provado_linhas": ep.height, "cotacoes": cot.height,
       "zips": {Path(z).name: hashlib.sha256(Path(z).read_bytes()).hexdigest() for z in zips},
       "tabelas": {n: hashlib.sha256(p.read_bytes()).hexdigest() for n, p in TAB.items()}}
linhas, classes_t = [], []
for nome, cam in TAB.items():
    tab = pl.read_parquet(cam)
    classes, _mapa = lc.medir(tab, cot, regra, units)
    _fix, casos = lc.decisoes(classes, regra, conferidas=conf)
    classes.write_parquet(SAIDA / f"classes_{nome}.parquet")
    casos.write_parquet(SAIDA / f"casos_{nome}.parquet")
    t = casos.filter(c("caso").is_in(TRAVA) & (c("finalidade") == "mensal"))
    t = t.with_columns(pl.struct(K).map_elements(lambda s: (s["company_id"], s["ano_mes"]) in ep_chaves, return_dtype=pl.Boolean)
                       .alias("no_erro_provado"))
    res[nome] = {"trava": t.height, "com_erro_provado": int(t["no_erro_provado"].sum()), "sem_prova": int((~t["no_erro_provado"]).sum()),
                 "casos": dict(sorted(casos.group_by("caso").len().iter_rows()))}
    linhas.append(t.with_columns(pl.lit(nome).alias("tabela")))
    classes_t.append(classes.join(t.select(*K, "finalidade"), on=K + ["finalidade"], how="semi").with_columns(pl.lit(nome).alias("tabela")))
todas = pl.concat(linhas)
sp = (todas.filter(~c("no_erro_provado")).group_by(K).agg(c("tabela").sort().str.join(","), c("caso").first(), c("me_documental").first())
      .sort(K))
cl = pl.concat(classes_t, how="diagonal_relaxed")
cols = [x for x in ["company_id", "ano_mes", "tabela", "classe", "q", "p_hoje", "preco_novo", "origem", "mais_liquida", "meses_anteriores_com_negocio",
                    "series", "sem_negocio_no_mes", "ultima_data", "unit", "preco_unit", "me_documental"] if x in cl.columns]
cl.select(cols).sort(K + ["tabela"]).write_csv(SAIDA / "classes_trava_e7.csv")
resumo = (cl.filter(c("tabela") == cl["tabela"].max()).group_by(K).agg(
    pl.format("{} q={} {}->{} {}", c("classe"), c("q").round(0), c("p_hoje").round(4), c("preco_novo").round(4), c("origem")).str.join(" | ")
    .alias("classes")))
sp = sp.join(resumo, on=K, how="left")
sp.write_csv(SAIDA / "trava_e7.csv")
res["sem_prova_uniao"] = sp.height
res["sem_prova_por_ano"] = dict(sorted(sp.group_by(c("ano_mes").str.slice(0, 4)).len().iter_rows()))
res["sem_prova_por_companhia"] = dict(sorted(sp.group_by("company_id").len().iter_rows()))
(SAIDA / "e7_1_resultado.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf8")
print(json.dumps({k: v for k, v in res.items() if k != "zips"}, ensure_ascii=False, indent=1))
