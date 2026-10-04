"""E14, consolidação: junta as medições em resumo.json e resultado.json e grava as tabelas por companhia e por data
da regra recomendada. Só lê os JSON e as tabelas desta pasta. Executar da raiz, por último:
    python data/audits/revisao_v11_20261004/evidencias/E14_cotahist_vs_yahoo/consolidar_e14.py
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
E = ROOT / "data/audits/revisao_v11_20261004/evidencias/E14_cotahist_vs_yahoo"
T = E / "tabelas"
load = lambda n: json.loads((E / n).read_text("utf8"))
med, ad, rc, inv = load("resumo_medicao.json"), load("resumo_adendo.json"), load("resumo_recomendada.json"), load("inverso_bruta.json")
V9 = med["base"]["v9"]


def pct(x, base):
    return round(100 * x / base, 2)


def main():
    # ---------------------------------------------------------------- tabelas da regra recomendada (BDI v2 para as 335)
    d = pl.read_csv(T / "regra_recomendada_linhas.csv", try_parse_dates=True).filter(pl.col("politica_bdi") == "v2_todas")
    cnt = lambda col, val, name: (pl.col(col) == val).sum().alias(name)
    aggs = [cnt("selecao", "troca_papel", "troca_papel"), cnt("selecao", "ganha_liquidez", "ganha_liquidez"), cnt("selecao", "perde_liquidez", "perde_liquidez"),
            cnt("base", "entra", "base_entra"), cnt("base", "sai", "base_sai"), cnt("base", "fica_com_outro_papel", "base_fica_com_outro_papel")]
    comp = d.group_by("company_id", "name", "recuperada").agg(*aggs, pl.col("formation_date").min().alias("primeira_data"),
                                                              pl.col("formation_date").max().alias("ultima_data")).sort("company_id")
    comp.write_csv(T / "regra_recomendada_por_companhia.csv")
    d.group_by("formation_date").agg(*aggs).sort("formation_date").write_csv(T / "regra_recomendada_por_data.csv")

    # ---------------------------------------------------------------- números de apoio
    ano = pl.read_csv(T / "pregoes_divergentes_por_ano.csv")
    zero = ano.filter(pl.col("tipo") == "direto_yahoo_volume_zero")
    zero_1116 = int(zero.filter(pl.col("ano").is_between(2011, 2016))["len"].sum())
    zero_tot = int(zero["len"].sum())
    conc = dict((t, (p, s)) for t, p, s in med["pregoes"]["divergencias_por_tipo"])
    agree = med["pregoes"]["concordancia"]
    stale = {(g, c): (n, f) for g, c, n, f in ad["preco_parado"]["por_grupo"]}
    rv2 = next(v for v in rc["variantes"] if v["politica_bdi"] == "v2_todas")
    rpg = next(v for v in rc["variantes"] if v["politica_bdi"] == "por_grupo")
    var = {v["politica_bdi"]: v for v in ad["variantes_bdi"]}
    pa = ad["pontas_acrescentadas"]
    pa_tipo = dict(pa["por_tipo"])
    so_cot = sum(n for t, n in pa["por_tipo"] if t.startswith("so_cotahist"))
    parado_ou_diverge = pa_tipo.get("so_cotahist:yahoo_parado_b3_mexeu", 0) + pa_tipo.get("so_cotahist:variacao_diverge", 0)
    pb = dict(ad["pontas_parte_b"]["por_classe"])
    inv_bruta = {a: (n, s) for a, n, s in inv["por_achado"]}
    perdas_liq = pl.read_csv(T / "liquidez_muda_candidatos.csv").filter(pl.col("liquidez_muda") == "perde")

    resumo = {
        "tema": "E14: regra geral 'a COTAHIST prevalece sobre o volume do Yahoo' (presença da liquidez e pontas da janela de retorno), medida contra a formação v9",
        "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "referencia": {"formacao": "data/audits/formacao_v9_20261003", "base": "data/exports/mestrado_didatico_v9_20261003 (8.679 linhas incluídas)",
                       "cotahist": "data/research/cotahist_vista_v11_20261004/anos (mercado 010, 2010 a 01/10/2026)",
                       "codigo_congelado": "ref/formation_panel_v9.py (sha256 igual ao 'code' do manifesto da formação v9)"},
        "metodo": {
            "presenca": "Mesmo calendário (4.146 pregões), mesma janela de um ano e mesma cobertura (barra com preço ajustado do Yahoo); pregão negociado = barra do Yahoo com negócio na COTAHIST à vista da linhagem B3 do candidato (ticker antigo até o primeiro pregão do novo), no lugar de volume do Yahoo > 0. Política de presença 0,95, cobertura 1,0, ON > PN > Unit, como na v9.",
            "pontas": "Negócio na entrada e na saída = quantidade da COTAHIST > 0 no lugar do volume do Yahoo; preço continua o ajustado do Yahoo; as 23 correções da v9 aplicadas como na formação.",
            "bdi": "Por grupo: v1 = 02/05/06/07/08 para as 277; v2 = v1 + 58 para as 58 recuperadas (lista da round14, reasons com recovered_round14_boundary_review). Variantes unificadas: v1 e v2 para as 335.",
            "base": "Motivos de mercado e maturação (4 datas anteriores utilizáveis) recalculados; os demais motivos de exclusão da v9 mantidos.",
            "candidatos_com_serie_b3": "As 4.870 linhas candidato-data com série B3 (sem Yahoo) já mediam a presença pela COTAHIST da mesma política; não mudam (portão 4)."},
        "verificacoes": {"medicao": med["verificacoes"], "adendo": ad["verificacoes"], "recomendada": rc["verificacoes"],
                         "zips_cotahist_bruta_conferem_manifest_v11": all(z["confere_manifest_v11"] for z in inv["zips"].values())},
        "a_presenca_liquidez": {
            "linhas_candidato_data": med["candidatos_data"]["linhas"], "com_serie_yahoo": med["candidatos_data"]["serie_yahoo"], "com_serie_b3": med["candidatos_data"]["serie_b3"],
            "por_grupo": {"candidatos_ganham": rpg["candidatos_ganham"], "candidatos_perdem": rpg["candidatos_perdem"],
                          "selecao_troca_papel": rpg["selecao_troca_papel"], "selecao_ganha_liquidez": rpg["selecao_ganha_liquidez"],
                          "selecao_perde_liquidez": rpg["selecao_perde_liquidez"], "companhias_com_mudanca_de_selecao": rpg["companhias_com_mudanca_de_selecao"]},
            "v2_todas": {"candidatos_ganham": rv2["candidatos_ganham"], "candidatos_perdem": rv2["candidatos_perdem"],
                         "selecao_troca_papel": rv2["selecao_troca_papel"], "selecao_ganha_liquidez": rv2["selecao_ganha_liquidez"],
                         "selecao_perde_liquidez": rv2["selecao_perde_liquidez"], "companhias_com_mudanca_de_selecao": rv2["companhias_com_mudanca_de_selecao"]},
            "troca_papel_por_classe_v9": med["selecao"]["a1"]["troca_papel_por_classe"],
            "trocas_de_papel": "Braskem BRKM5→BRKM3 (11 datas, 2013-09 a 2016-03), Inepar INEP4→INEP3 (2), Marcopolo POMO4→POMO3 (2), Metalúrgica Gerdau GOAU4→GOAU3 (2), Randon RAPT4→RAPT3 (2), Manguinhos RPMG4→RPMG3 (1), Comgás CGAS5→CGAS3 (1): a ON passa a ter presença ≥ 0,95 pela B3; Whirlpool WHRL3→WHRL4 em 2025-03-31 (ON cai de 238 para 237 de 250 pregões, limiar; o pregão a menos é volume repetido pelo Yahoo em 17/07/2024).",
            "perdas_candidato_data_por_grupo": perdas_liq.select("company_id", "ticker", "formation_date", "pregoes_yahoo", "pregoes_cotahist", "expected_sessions").rows(),
            "explicacao_perdas": "TASA4 (4) e PRIO3 (4): negócios em BDI 58 em 09-10/2013 e 02-03/2014, fora da v1; somem com v2. VLID3 (2): pregões de 2010 sob ABNB3, antecessor fora da linhagem dos candidatos. WHRL3 (1): limiar; na janela de 2025-03-31 o Yahoo repete em 17/07/2024 o volume do pregão anterior (1.600), sem negócio na B3, e a presença cai de 238 para 237 de 250 (0,948)."},
        "b_pontas": {"ganham_ponta": med["pontas_b"]["ganha_ponta"], "perdem_ponta": med["pontas_b"]["perde_ponta"],
                     "entradas_direto": med["pontas_b"]["entrada_direto"], "saidas_direto": med["pontas_b"]["saida_direto"],
                     "entradas_inverso": med["pontas_b"]["entrada_inverso"], "saidas_inverso": med["pontas_b"]["saida_inverso"],
                     "base_ganha": med["base"]["b"]["ganha"], "base_perde": med["base"]["b"]["perde"],
                     "preco_do_yahoo_nas_15_pontas_recuperadas": pb},
        "base_v9": {
            "v9": V9,
            "so_a_presenca_por_grupo": {k: rpg[k] for k in ["incluidas", "base_entra", "base_sai", "base_fica_com_outro_papel", "liquido", "companhias_afetadas_na_base"]},
            "so_a_presenca_v2_todas": {k: rv2[k] for k in ["incluidas", "base_entra", "base_sai", "base_fica_com_outro_papel", "liquido", "companhias_afetadas_na_base",
                                                           "entra_liquidez_na_data", "entra_maturacao_em_cascata", "entra_recuperadas", "entra_companhias", "entra_top3"]},
            "so_b_pontas": med["base"]["b"],
            "regra_completa_a_mais_b": {k: {kk: v[kk] for kk in ["incluidas", "ganha", "perde", "liquido", "incluidas_nos_dois_trocam_papel", "companhias_afetadas"]}
                                        for k, v in var.items()},
            "regra_completa_ganhos": ad["ganhos"],
            "pontas_das_linhas_acrescentadas_pela_regra_completa": {"pontas": pa["pontas"], "so_a_cotahist_conta_negocio": so_cot,
                                                                     "com_preco_do_yahoo_parado_ou_divergente": parado_ou_diverge,
                                                                     "linhas_com_ponta_so_cotahist": pa["linhas_com_ponta_so_cotahist"],
                                                                     "linhas_com_ponta_parada_ou_divergente": pa["linhas_com_ponta_parada_ou_divergente"], "por_tipo": pa["por_tipo"]},
            "variacao_percentual": {"so_a_v2_todas": pct(rv2["liquido"], V9), "regra_completa_por_grupo": pct(var["por_grupo"]["liquido"], V9)}},
        "pregoes_yahoo_x_cotahist": {
            "grade": agree, "direto_yahoo_volume_zero": conc["direto_yahoo_volume_zero"], "direto_sem_barra_yahoo": conc["direto_sem_barra_yahoo"],
            "direto_yahoo_volume_zero_2011_2016": zero_1116, "fracao_2011_2016": round(zero_1116 / zero_tot, 4)},
        "sentido_inverso": {
            "pregoes_yahoo_com_volume_sem_negocio_na_cotahist": agree["yahoo_com_volume"] - agree["ambos"],
            "por_tipo": {t: conc[t] for t in conc if t.startswith("inverso")},
            "sem_registro_na_vista_conferido_na_cotahist_bruta": {a: {"pregoes": n, "simbolos": s} for a, (n, s) in inv_bruta.items()},
            "fracionario_volume_yahoo_igual_quantidade": inv["fracionario_volume_yahoo_igual_quantidade"],
            "pontas": {"entradas": med["pontas_b"]["entrada_inverso"], "saidas": med["pontas_b"]["saida_inverso"]},
            "liquidez_candidato_data_perdem": {"por_grupo": rpg["candidatos_perdem"], "v2_todas": rv2["candidatos_perdem"]}},
        "preco_parado_yahoo": {
            "criterio": "variação diária do fechamento: Yahoo (fechamento do dia sobre o anterior) contra COTAHIST (fechamento por unidade sobre o último negócio); tolerância 0,2 p.p.",
            "yahoo_volume_zero_com_negocio_na_b3": {c: {"pregoes": stale[("yahoo_volume_zero_cotahist_negocio", c)][0], "fracao": stale[("yahoo_volume_zero_cotahist_negocio", c)][1]}
                                                    for g, c in stale if g == "yahoo_volume_zero_cotahist_negocio"},
            "controle_volume_nos_dois": {c: {"pregoes": stale[("controle_volume_nos_dois", c)][0], "fracao": stale[("controle_volume_nos_dois", c)][1]}
                                         for g, c in stale if g == "controle_volume_nos_dois"},
            "pdg": dict(ad["preco_parado"]["pdg"])},
        "politica_bdi": {
            "v1_x_v2_nas_277_linhas_liquidez": med["candidatos_data"]["v1_vs_v2_nas_277"]["linhas_liquidez_muda"],
            "v2_x_v1_nas_58_linhas_liquidez": med["candidatos_data"]["v2_vs_v1_nas_58"]["linhas_liquidez_muda"],
            "ganhos_das_58_que_dependem_do_bdi58": med["candidatos_data"]["v2_vs_v1_nas_58"]["ganhos_que_dependem_do_bdi58"],
            "qualquer_bdi_x_politica": med["candidatos_data"]["qualquer_bdi_vs_politica"],
            "variantes_regra_completa": ad["variantes_bdi"], "variantes_so_presenca": rc["variantes"]},
        "isin": {"pregoes_do_proprio_ticker_com_outro_isin": med["isin"]["pregoes_do_proprio_ticker_com_outro_isin"], **ad["isin_2026"]},
        "memoria": {"medir_e14_recomendada_pico_gb": rc["pico_memoria_gb"], "medir_e14_adendo_observado_gb": 5.62, "nota": "o adendo passou do limite de ~3 GB; rodá-lo sozinho"},
        "insumos_sha256": med["insumos"], "cotahist_sha256": med["cotahist"], "cotahist_bruta_zips": inv["zips"],
    }
    rec = {
        "decisao": "principal só a presença (a), com BDI v2 unificado; a regra completa (a + b) vira cenário",
        "principal": f"Presença da liquidez pela COTAHIST, com BDI 02/05/06/07/08/58 para as 335. As pontas continuam exigindo volume na fonte do preço (Yahoo; série B3 para quem não tem Yahoo). Base: {V9} → {rv2['incluidas']} (+{rv2['base_entra']}, −{rv2['base_sai']}); {rv2['base_fica_com_outro_papel']} linhas ficam com outro papel; {rv2['selecao_troca_papel']} trocas de papel em 8 companhias.",
        "cenario": f"Regra completa (presença + pontas pela COTAHIST): {var['v2_todas']['incluidas']} linhas com v2 (+{var['v2_todas']['ganha']}, −{var['v2_todas']['perde']}). Não vai para a principal: nas pontas que só a COTAHIST valida, o preço do Yahoo está parado ou diverge da B3 em 8 de 15 pontas da parte (b) e em {parado_ou_diverge} de {so_cot} pontas das linhas acrescentadas.",
        "por_que_a_passa": [
            f"Efeito limitado: {pct(rv2['liquido'], V9)}% da base; {rv2['base_sai']} saídas; {rv2['base_fica_com_outro_papel']} linhas incluídas trocam de papel (a regra de classe por volume trocava 1.089 para ganhar 4).",
            f"Ganhos explicados: vêm todos de pregões em que o Yahoo tem barra com volume 0 e a B3 registrou negócio ({conc['direto_yahoo_volume_zero'][0]} pregões em {conc['direto_yahoo_volume_zero'][1]} símbolos, {round(100 * zero_1116 / zero_tot)}% em 2011–2016). Nesses pregões o fechamento do Yahoo fica parado enquanto o da B3 muda em {round(100 * stale[('yahoo_volume_zero_cotahist_negocio', 'yahoo_parado_b3_mexeu')][1])}% dos casos (controle: {round(100 * stale[('controle_volume_nos_dois', 'yahoo_parado_b3_mexeu')][1], 2)}%): o Yahoo não registrou o negócio.",
            f"Perdas explicadas: com v2, só {rv2['candidatos_perdem']} linhas candidato-data perdem a liquidez (VLID3 ×2, lacuna de linhagem; WHRL3 ×1, limiar). As {rv2['base_sai']} saídas da base são trocas para a ON (INEP3, RAPT3 ×2) com ponta sem volume no Yahoo.",
            f"Unifica a base de medida: as {med['candidatos_data']['serie_b3']} linhas com série B3 já mediam a presença pela COTAHIST."],
        "por_que_v2": f"Com a política por grupo, 5 das 7 perdas da regra completa vêm só do BDI 58 (TASA4 e PRIO3, 2013–2014). Com v1 para as 335, saem {var['v1_todas']['perde']} linhas (27 delas das recuperadas). Com v2, as 277 só mudam nessas 8 linhas candidato-data.",
        "por_que_b_nao_passa": "Validar a ponta pela COTAHIST mantendo o preço do Yahoo mede o retorno com um preço que o provedor não atualizou. Isso só é aceitável com o preço da B3 na ponta (série B3 de retorno total, como nas 23 correções); até lá, fica como cenário.",
    }
    resumo["recomendacao"] = rec
    (E / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1, default=str), encoding="utf8")

    arquivos = sorted(str(p.relative_to(ROOT)).replace("\\", "/") for p in E.rglob("*") if p.is_file() and "__pycache__" not in p.parts) + \
        [str((E / n).relative_to(ROOT)).replace("\\", "/") for n in ["resultado.json"] if not (E / n).exists()]
    resultado = {
        "tema": resumo["tema"],
        "resumo": (f"Presença pela COTAHIST: {rv2['candidatos_ganham']} linhas candidato-data ganham a liquidez e {rv2['candidatos_perdem']} perdem (BDI v2); "
                   f"{rv2['selecao_troca_papel']} trocas de papel; base {V9} → {rv2['incluidas']} (+{rv2['base_entra']}, −{rv2['base_sai']}, {rv2['base_fica_com_outro_papel']} com outro papel). "
                   f"Pontas pela COTAHIST: +{med['pontas_b']['ganha_ponta']} janelas, nenhuma perda, sentido inverso nulo. Porém o preço do Yahoo está parado em 8 das 15 pontas recuperadas. "
                   f"Regra completa: {var['por_grupo']['incluidas']} (por grupo) ou {var['v2_todas']['incluidas']} (v2). "
                   f"Recomendação: {rec['decisao']}."),
        "itens": [
            {"item": "a_presenca_liquidez", "achado": "ganhos vêm de pregões com volume 0 no Yahoo e negócio na B3; perdas vêm do BDI 58 (resolvido com v2), da linhagem do VLID3 e do limiar do WHRL3",
             "numeros": resumo["a_presenca_liquidez"]["v2_todas"], "por_grupo": resumo["a_presenca_liquidez"]["por_grupo"], "tabelas": ["tabelas/liquidez_candidatos.parquet", "tabelas/liquidez_muda_candidatos.csv"]},
            {"item": "troca_de_papel", "achado": resumo["a_presenca_liquidez"]["trocas_de_papel"],
             "numeros": {"trocas": rv2["selecao_troca_papel"], "incluidas_v9_ficam_com_outro_papel": rv2["base_fica_com_outro_papel"]}, "tabelas": ["tabelas/regra_recomendada_linhas.csv"]},
            {"item": "b_pontas", "achado": "14 janelas passam de observed_without_volume_at_endpoint para observed; nenhuma ponta perde o negócio; preço do Yahoo parado em 8 das 15 pontas",
             "numeros": resumo["b_pontas"], "tabelas": ["tabelas/sentido_direto_pontas.csv", "tabelas/sentido_inverso_pontas.csv", "tabelas/pontas_parte_b_classe.csv"]},
            {"item": "base_v9", "achado": "efeito na base por variante", "numeros": {"so_a_v2": resumo["base_v9"]["so_a_presenca_v2_todas"], "so_b": med["base"]["b"],
                                                                                    "a_mais_b": resumo["base_v9"]["regra_completa_a_mais_b"]},
             "tabelas": ["tabelas/regra_recomendada_por_companhia.csv", "tabelas/regra_recomendada_por_data.csv", "tabelas/variantes_bdi_regra_completa.csv",
                         "tabelas/variantes_bdi_perdas.csv", "tabelas/base_ganhos_decomposicao.csv", "tabelas/linhas_companhia_data.csv"]},
            {"item": "sentido_inverso", "achado": "Yahoo com volume e COTAHIST sem negócio: fracionário, data deslocada, BDI 58, antecessor ABNB3 e 125 pregões sem nenhum registro na B3; nenhuma ponta afetada",
             "numeros": resumo["sentido_inverso"], "tabelas": ["tabelas/sentido_inverso_pregoes.csv", "tabelas/sentido_inverso_cotahist_bruta.csv", "tabelas/pregoes_divergentes_por_simbolo.csv"]},
            {"item": "preco_parado_yahoo", "achado": "com volume 0 no Yahoo e negócio na B3, o fechamento do Yahoo fica parado em 49% dos pregões (controle 0,19%); PDG é exceção (só o volume falta)",
             "numeros": resumo["preco_parado_yahoo"], "tabelas": ["tabelas/preco_yahoo_parado_por_grupo.csv", "tabelas/preco_yahoo_parado_por_simbolo.csv", "tabelas/pontas_linhas_acrescentadas.csv"]},
            {"item": "politica_bdi", "achado": "unificar em v2 (com 58) elimina as perdas espúrias; v1 para as 335 tiraria 34 linhas, 27 delas das recuperadas",
             "numeros": {k: resumo["politica_bdi"][k] for k in ["v1_x_v2_nas_277_linhas_liquidez", "v2_x_v1_nas_58_linhas_liquidez", "ganhos_das_58_que_dependem_do_bdi58"]},
             "tabelas": ["tabelas/variantes_bdi_regra_completa.csv", "tabelas/regra_recomendada_variantes.csv"]},
        ],
        "regra_proposta": {
            "principal": "Chave liquidity_presence_source = 'cotahist' (desligada na v11-a, ligada na principal se a comparação contra a v11-a repetir esta medição): pregão negociado na janela de liquidez = pregão do calendário com barra do Yahoo e quantidade > 0 na COTAHIST à vista (mercado 010) da linhagem B3 do candidato, BDI 02/05/06/07/08/58 para todas as companhias; calendário, janela, cobertura, limiares e prioridade de classe inalterados; volume financeiro do desempate inalterado; negócio nas pontas continua pelo volume da fonte do preço.",
            "cenario": "Chave endpoint_trade_source = 'cotahist' só como cenário; para a principal, exigiria o preço da B3 (série de retorno total) na ponta em que o Yahoo não tem volume.",
            "bdi": "Política única v2 (02/05/06/07/08/58) para as 335, também nas séries B3 suplementares."},
        "arquivos_gravados": arquivos,
        "pendencias": [
            "Medido contra a v9 congelada; repetir a comparação contra a v11-a quando a chave existir (o plano pede a comparação contra a v11-a).",
            "VLID3: os pregões de 2010 estão sob ABNB3, antecessor fora da linhagem dos candidatos. Corrigir a linhagem; afeta só as formações de 2011-06 e 2011-09, que estão fora da base.",
            "RIAA3 e SAUD3: em 2026, pregões do próprio ticker com outro ISIN (BRRIAAACNOR2 desde 05/02/2026; BRSAUDACNOR9 desde 05/05/2026). Nenhuma linha muda nesta medição; confirmar a identidade do emissor antes de casar a COTAHIST só pelo ticker.",
            "Cenário das pontas com preço B3: 14 janelas na parte (b) e 58 linhas acrescentadas pela regra completa têm ponta que só a COTAHIST valida.",
            "125 pregões (59 símbolos) com volume no Yahoo e nenhum registro na COTAHIST bruta: artefato do provedor, sem efeito na regra (a); só documentado.",
            "Memória: medir_e14_adendo.py chegou a ~5,6 GB, acima do limite de ~3 GB; rodá-lo sozinho ou dividi-lo antes de repetir. medir_e14_recomendada.py teve pico de 2,46 GB.",
        ],
        "usou_rede": False,
    }
    (E / "resultado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(rec, ensure_ascii=False, indent=1))
    print(resultado["resumo"])


if __name__ == "__main__":
    main()
