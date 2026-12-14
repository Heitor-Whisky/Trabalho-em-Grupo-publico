"""GOL (019569), passo 5: o efeito da entrada direitos_economicos na base inteira das duas tabelas (v15.3 e 2.24 bruta), pelo código do master
(capitalizacao.estruturais_base_inteira), com a ordem da base inteira: as linhas que o erro provado já decide (registro do master, mensal) ficam
de fora. Para cada tabela: as linhas mensais que mudam (antes, depois, causa) e as que ficam antes da prova (vão à curadoria, sem mudar valor);
também com as 4 linhas de 2025-07 a 2025-10 (passo 3) e com elas mais as 13 de 2015-03 a 2016-03 (passo 4) somadas ao registro. A v15.3 já tem a
ON a 1/35 de 2016-04 em diante (camada correcao_v12_3): aplicar a regra de novo divide duas vezes, e o efeito real nela é zero nesses meses. A
conferência é a 2.24 bruta depois da regra igual à v15.3 de antes, de 2016-04 a 2026-05 sem 2025-07 a 2025-10.
Uso: python gol_5_efeito.py <entrada_gol_estruturais.json> <saida>"""
import json, sys
from pathlib import Path
import polars as pl
from marketdata.live import capitalizacao as cap
c = pl.col
entrada, saida = json.loads(Path(sys.argv[1]).read_text("utf8")), Path(sys.argv[2])
R = Path("versionado/live/capitalizacao")
TAB = {"v15_3": "C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet",
       "v2_24_bruta": "C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet"}
est = cap.validar_estruturais({"regras": [entrada], "pendentes": []})
reg = cap.ler_erro_provado(R)
dec_master = {(a, b) for a, b in reg.filter(c("company_id") == entrada["company_id"]).select("company_id", "ano_mes").iter_rows()}
propostas = {(entrada["company_id"], m) for m in ("2025-07", "2025-08", "2025-09", "2025-10")}
desdobro = {(entrada["company_id"], m) for m in pl.read_csv(saida / "erro_provado_desdobro_proposto_gol.csv", infer_schema_length=0)["ano_mes"]}
depois_224 = {}
res, partes = {}, []
for nome, f in TAB.items():
    tab = pl.read_parquet(f).filter(c("company_id") == entrada["company_id"])
    for cenario, dec in (("registro_do_master", dec_master), ("com_as_4_linhas_propostas", dec_master | propostas),
                          ("com_as_4_e_as_13_do_desdobro", dec_master | propostas | desdobro)):
        fix, antes = cap.estruturais_base_inteira(tab, est, dec)
        q = tab.filter(c("finalidade") == "mensal").select("ano_mes", "q_ON", "q_PN", "p_PN", "estimada_ON", "doc_ON")
        fix = fix.join(q, on="ano_mes", how="left").with_columns(pl.lit(nome).alias("tabela"), pl.lit(cenario).alias("cenario"),
                                                                ((c("@depois") / c("@antes") - 1) * 100).round(2).alias("variacao_pct"))
        muda = fix.filter((c("@depois") - c("@antes")).abs() > 0.5)
        ja_1_35 = fix.join(tab.filter(c("finalidade") == "mensal").select("ano_mes", "me_ON"), on="ano_mes").filter(
            (c("me_ON") - c("q_ON") * c("p_PN") / 35).abs() <= 1)  # linhas em que a tabela já tem a ON a 1/35: a regra divide de novo
        partes.append(fix)
        antigos = fix.filter(c("q_ON") < 1e9)  # quantidade de ON de antes do desdobramento (141,7 milhões) depois da entrega de 23/03/2015
        res[f"{nome}:{cenario}"] = {
            "linhas_decididas_pela_regra": fix.height, "linhas_que_mudam": muda.height,
            "meses_que_mudam": f"{muda['ano_mes'].min()} a {muda['ano_mes'].max()}" if muda.height else None,
            "linhas_iguais": fix.height - muda.height, "antes_da_prova_curadoria": antes.height,
            "antes_da_prova_meses": f"{antes['ano_mes'].min()} a {antes['ano_mes'].max()}" if antes.height else None,
            "linhas_com_quantidade_de_antes_do_desdobramento": antigos.height,
            "meses_quantidade_antiga": antigos["ano_mes"].sort().to_list(),
            "decididas_pelo_registro": len(dec), "causas": dict(fix.group_by("@correcao").len().iter_rows()),
            "linhas_que_ja_tinham_a_ON_a_1_35_dupla_aplicacao": ja_1_35.height,
            "meses_dupla_aplicacao": f"{ja_1_35['ano_mes'].min()} a {ja_1_35['ano_mes'].max()}" if ja_1_35.height else None}
        if nome == "v2_24_bruta" and cenario == "com_as_4_e_as_13_do_desdobro":
            depois_224 = dict(fix.select("ano_mes", "@depois").iter_rows())
v15 = dict(pl.read_parquet(TAB["v15_3"]).filter((c("company_id") == entrada["company_id"]) & (c("finalidade") == "mensal")).select("ano_mes", "me_documental").iter_rows())
meses = [m for m in depois_224 if "2016-04" <= m <= "2026-05" and m not in {x for _, x in propostas}]
dif = {m: depois_224[m] - v15[m] for m in meses if abs(depois_224[m] - v15[m]) > max(1.0, 1e-9 * abs(v15[m]))}
res["conferencia_2_24_depois_igual_v15_3_antes"] = {"meses": len(meses), "de": min(meses), "ate": max(meses), "diferentes": len(dif),
                                                     "exemplos": dict(list(dif.items())[:5])}
pl.concat(partes, how="diagonal_relaxed").sort("tabela", "cenario", "ano_mes").write_csv(saida / "gol_efeito_linhas.csv")
(saida / "gol_efeito.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")
print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
