"""E04 - monta resultado.json a partir das tabelas de verificar.py e de fontes.json (rodar verificar.py antes).

Uso (da raiz do projeto):
    python data/audits/revisao_v11_20261004/evidencias/E04_inconclusivos_parciais_lupa/gerar_resultado.py
"""
import json
from pathlib import Path

import polars as pl

PASTA = Path(__file__).resolve().parent
REL = "data/audits/revisao_v11_20261004/evidencias/E04_inconclusivos_parciais_lupa"
FONTES = {Path(d["arquivo"]).name: d for d in json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))}


def br(v, nd=4):
    return f"{v:.{nd}f}".replace(".", ",")


def fonte(nome_bin):
    d = FONTES[nome_bin]
    return f"{REL}/fontes/{nome_bin} (sha256 {d['sha256'][:16]}…, {d['url'][:60]}…)"


def main():
    ex = pl.read_csv(PASTA / "verificacao_dia_ex.csv")
    cor = pl.read_csv(PASTA / "correcoes.csv")
    jan = pl.read_csv(PASTA / "verificacao_janelas.csv")
    cen = pl.read_csv(PASTA / "lupa3_cenarios.csv")
    tab = [f"{REL}/verificacao_dia_ex.csv", f"{REL}/verificacao_dias_divergentes.csv", f"{REL}/verificacao_janelas.csv"]

    def r_ex(i, dia=None):
        x = ex.filter(pl.col("id") == i)
        return (x.filter(pl.col("dia_ex") == dia) if dia else x).row(0, named=True)

    def r_j(i):
        return jan.filter(pl.col("id") == i).row(0, named=True)

    def r_c(cid, fd):
        return cor.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).row(0, named=True)

    def item_corrigir(i, empresa, ticker, cid, fd, disp, achado, bins, obs=""):
        j = r_j(i)
        c = r_c(cid, fd)
        assert abs(c["retorno"] - j["retorno_b3"]) < 1e-12
        return dict(id=i, empresa=empresa, ticker=ticker, company_id=cid, data_formacao=fd, data_disponibilidade_evidencia=disp,
                    achado=achado, decisao="corrigir", criterio_fechamento_atendido=True,
                    valor_original=f"{br(100 * j['retorno_yahoo'])}% (Yahoo, base v9)",
                    valor_proposto=f"{br(100 * c['retorno'])}% (série B3, segmento {c['entry_segment']}; entrada {c['entry']} ajustado {c['entry_adjusted']:.6f}, "
                                   f"saída {c['exit']} ajustado {c['exit_adjusted']:.6f}; volumes {c['entry_volume']} e {c['exit_volume']}); retorno conhecido em {c['exit']}",
                    evidencias=[fonte(b) for b in bins] + [f"{REL}/textos/{Path(b).stem}.txt" for b in bins] + tab + [f"{REL}/correcoes.csv"],
                    observacao=obs)

    itens = []
    e = r_ex("E04-01")
    itens.append(item_corrigir(
        "E04-01", "BRADESPAR S.A.", "BRAP3", "BR_CVM_018724", "2014-03-31", "2014-04-28",
        f"Ata da RCA de 28/04/2014 (fato relevante): por ação ON, JCP R$ 0,330422717 + dividendo R$ 0,419240612 = R$ 0,749663329, ex em 29/04/2014. "
        f"A série B3 aplica exatamente esse valor ({br(100 * e['b3_serie_fracao'], 2)}% do fechamento de R$ 17,95). O Yahoo aplica {br(100 * e['yahoo_fracao'], 2)}% "
        f"(R$ {br(e['yahoo_provento_implicito_base_dia_ex'])} por ação, {br(e['yahoo_razao_sobre_documento'], 2)} vezes o documento; não corresponde a nenhum valor do documento) "
        f"e, além disso, tem a barra de 28/04/2014 com fechamento R$ 17,39 (a mínima do dia) em vez de R$ 17,95. Os dois erros explicam a diferença de 4,66% em log na janela.",
        ["BRAP3_2014_2014-04-28_Fato_Relevan__Pagamento_de_dividendos_e_juro_0.bin"],
        "A mesma razão de 1,98 entre o valor do Yahoo e o do documento aparece em 2014 e em 2020 (E04-02), mas não se tenta explicá-la."))
    e = r_ex("E04-02")
    itens.append(item_corrigir(
        "E04-02", "BRADESPAR S.A.", "BRAP3", "BR_CVM_018724", "2020-09-30", "2020-11-11",
        f"Aviso aos acionistas de 11/11/2020 (e ata da RCA): por ação ON, dividendo R$ 1,038798995 + JCP R$ 0,782471970 = R$ 1,821270965, ex em 12/11/2020. "
        f"A série B3 aplica esse valor ({br(100 * e['b3_serie_fracao'], 2)}% de R$ 44,50). O Yahoo aplica {br(100 * e['yahoo_fracao'], 2)}% "
        f"(R$ {br(e['yahoo_provento_implicito_base_dia_ex'])}, {br(e['yahoo_razao_sobre_documento'], 2)} vezes o documento). Único pregão divergente da janela.",
        ["BRAP3_2020_2020-11-11_Aviso_aos_Ac_Outros_aviso_Aprovar_proposta_da_Diretoria_0.bin",
         "BRAP3_2020_2020-10-30_Fato_Relevan__Proposta_para_pagamento_de_div_0.bin",
         "BRAP3_2020_2020-11-27_Reunião_da_A_Conselho_de_Pagamento_de_dividendos_e_Juro_0.bin"]))
    e = r_ex("E04-03")
    itens.append(item_corrigir(
        "E04-03", "CIA SIDERURGICA NACIONAL", "CSNA3", "BR_CVM_004030", "2013-09-30", "2013-11-13",
        f"Aviso aos acionistas de 13/11/2013 (e extrato da ata da RCA): dividendo R$ 0,27435405 + JCP R$ 0,06858851 = R$ 0,34294256 por ação, ex em 14/11/2013. "
        f"A série B3 aplica esse valor ({br(100 * e['b3_serie_fracao'], 2)}% de R$ 12,52). O Yahoo aplica {br(100 * e['yahoo_fracao'], 2)}% "
        f"(R$ {br(e['yahoo_provento_implicito_base_dia_ex'])}, {br(e['yahoo_razao_sobre_documento'], 2)} vezes o documento) e tem a barra de 13/11/2013 com fechamento "
        f"R$ 12,17 em vez de R$ 12,52. Outros 10 pregões divergem em pares que se anulam (barras do Yahoo diferentes da COTAHIST).",
        ["CSNA3_2013_2013-11-13_Aviso_aos_Ac_Outros_aviso_Pagamento_de_Dividendos_Interm_0.bin",
         "CSNA3_2013_2013-11-13_Reunião_da_A_Conselho_de_Distribuição_de_dividendos_int_0.bin"]))
    e = r_ex("E04-04")
    j = r_j("E04-04")
    itens.append(dict(
        id="E04-04", empresa="VALID SOLUÇÕES S.A.", ticker="VLID3", company_id="BR_CVM_020028", data_formacao="2024-12-31",
        data_disponibilidade_evidencia="2025-03-13",
        achado=(f"Aviso de 13/03/2025 (ajuste do de 18/02/2025, com a ata da RCA): JCP de R$ 1,57550924 por ação aos acionistas de 13/03/2025, pago em quatro parcelas "
                f"iguais de R$ 0,39387731. Todas as parcelas pertencem a quem tinha a ação na data com; o dia ex (14/03/2025) carrega o total. O Yahoo aplica "
                f"{br(100 * e['yahoo_fracao'], 2)}% (R$ {br(e['yahoo_provento_implicito_base_dia_ex'])}, confere com o documento). A B3 lista os mesmos 4 registros de "
                f"R$ 0,39387731 ({e['b3_registros']} registros, soma {br(e['b3_soma_registros'], 8)}), e a série B3 conta um só ({br(100 * e['b3_serie_fracao'], 2)}%): "
                f"as repetições são as parcelas, não duplicatas."),
        decisao="manter", criterio_fechamento_atendido=True,
        valor_original=f"{br(100 * j['retorno_yahoo'])}% (Yahoo, base v9)",
        valor_proposto=f"manter {br(100 * j['retorno_yahoo'])}% (Yahoo); a série B3 ({br(100 * j['retorno_b3'])}%) está errada nesta janela; retorno conhecido em 2025-03-31",
        evidencias=[fonte("VLID3_2025_2025-03-13_Aviso_aos_Ac_Outros_aviso_Dividendos_Juros_sobre_Capital_0.bin"),
                    fonte("VLID3_2025_2025-02-18_Aviso_aos_Ac_Outros_aviso_Dividendos_Juros_sobre_Capital_0.bin"),
                    fonte("VLID3_2025_2025-02-18_Reunião_da_A_Conselho_de_Distribuição_de_Dividendos_Jur_0.bin"),
                    f"{REL}/textos/VLID3_2025_2025-03-13_Aviso_aos_Ac_Outros_aviso_Dividendos_Juros_sobre_Capital_0.txt",
                    "data/research/eventos_b3_20261002/respostas/cash_VLID_1.json (sha256 b5303c63ab834df7…)",
                    "data/research/serie_b3_20261002/proventos_repetidos.csv (VLID3.B3 2025-03-14, 4 repetições)"] + tab,
        observacao=("Nenhuma linha em correcoes.csv. Mesmo padrão em VLID3 30/09/2025 (4 x R$ 0,37646831702, data com 28/11/2025; o Yahoo aplica 6,38%; a v9 já usa o Yahoo, "
                    "como 'yahoo_confirmado'). A regra de contar uma vez os proventos repetidos da série B3 fica como pendência.")))
    e = r_ex("E04-05")
    itens.append(item_corrigir(
        "E04-05", "TPI - TRIUNFO PARTICIP. E INVEST. S.A.", "TPIS3", "BR_CVM_019330", "2023-03-31", "2023-04-27",
        f"Aviso aos acionistas e ata da AGOE de 27/04/2023: dividendo de R$ 0,0458966269653469 por ação (R$ 7.963.367,68 / 173,5 milhões de ações em circulação, "
        f"base anterior ao grupamento 4:1 de 176 milhões para 44 milhões de ações, aprovado na mesma AGOE com a mesma data base). Por ação depois do grupamento, "
        f"R$ 0,1836. A série B3 aplica {br(100 * e['b3_serie_fracao'], 2)}% (R$ 0,0459 sobre R$ 0,84, confere). O Yahoo aplica {br(100 * e['yahoo_fracao'], 2)}%: "
        f"usa o valor por ação antiga sobre o preço já agrupado (R$ 3,36), um quarto do correto.",
        ["TPIS3_2023_2023-04-27_Aviso_aos_Ac_Outros_aviso_Dividendos_Juros_sobre_Capital_0.bin",
         "TPIS3_2023_2023-04-27_Assembleia_AGO_E_Deliberar_a_manutenção_do_func_0.bin",
         "TPIS3_2023_2023-04-27_Fato_Relevan__Grupamento_de_Ações_0.bin"]))
    e = r_ex("E04-06")
    itens.append(item_corrigir(
        "E04-06", "MAHLE METAL LEVE S.A.", "LEVE3", "BR_CVM_008575", "2014-03-31", "2014-04-23",
        f"Omissão parcial. Aviso aos acionistas de 23/04/2014: dividendo R$ 0,6984873955 + JCP R$ 0,1253789352 = R$ 0,8238663307 por ação ON, ex em 24/04/2014. "
        f"A série B3 aplica o total ({br(100 * e['b3_serie_fracao'], 2)}% de R$ 22,32). O Yahoo aplica só o JCP ({br(100 * e['yahoo_fracao'], 2)}%, "
        f"R$ {br(e['yahoo_provento_implicito_base_dia_ex'])}) e omite o dividendo.",
        ["LEVE3_2014_2014-04-23_Aviso_aos_Ac_Outros_aviso_Dividendos_Juros_sobre_Capital_0.bin",
         "LEVE3_2014_2014-04-23_Reunião_da_A_Conselho_de_Distribuição_de_juros_sobre_o_0.bin",
         "LEVE3_2014_2014-04-23_Assembleia_AGO_Destinação_dos_Resultados_Dist_0.bin"],
        "A ata da RCA traz 'a partir de 23 de março de 2014' como data ex, erro de digitação: o aviso e a marca EDJ da COTAHIST dão 24/04/2014."))
    e = r_ex("E04-07")
    itens.append(item_corrigir(
        "E04-07", "CYRELA BRAZIL REALTY S.A.", "CYRE3", "BR_CVM_014460", "2015-03-31", "2015-04-28",
        f"Omissão parcial. Aviso aos acionistas de 28/04/2015: dividendo de R$ 0,414990696 por ação aos acionistas de 28/04/2015 (ex em 29/04/2015, marca ED). "
        f"A série B3 aplica esse valor ({br(100 * e['b3_serie_fracao'], 2)}% de R$ 12,45). O Yahoo aplica {br(100 * e['yahoo_fracao'], 2)}% "
        f"(R$ {br(e['yahoo_provento_implicito_base_dia_ex'])}), um décimo do valor.",
        ["CYRE3_2015_2015-04-28_Aviso_aos_Ac_Outros_aviso_Dividendos_Juros_sobre_Capital_0.bin",
         "CYRE3_2015_2015-04-28_Assembleia_AGO_i_Aprovação_Resultados_2014_i_0.bin"],
        "Não se confunde com a suspensão da CYRE3 no plano, que é a janela de 2025 (E02)."))
    e1, e2 = r_ex("E04-08", "2017-04-13"), r_ex("E04-08", "2017-05-03")
    itens.append(item_corrigir(
        "E04-08", "GRENDENE S.A.", "GRND3", "BR_CVM_019615", "2017-03-31", "2017-04-10",
        f"Omissão parcial. Aviso de 10/04/2017: JCP R$ 0,432306667 + dividendo R$ 0,061832683 = R$ 0,49413935 por ação, ex em 13/04/2017. O Yahoo aplica só o dividendo "
        f"({br(100 * e1['yahoo_fracao'], 2)}%, R$ {br(e1['yahoo_provento_implicito_base_dia_ex'])}) e omite o JCP. O segundo evento da janela (aviso de 27/04/2017: "
        f"JCP R$ 0,099763077 + dividendo R$ 0,229714663, ex em 03/05/2017) o Yahoo aplica certo ({br(100 * e2['yahoo_fracao'], 2)}%). A série B3 aplica os dois corretamente.",
        ["GRND3_2017_2017-04-10_Aviso_aos_Ac_Outros_aviso_Dividendos_Juros_sobre_Capital_0.bin",
         "GRND3_2017_2017-04-27_Aviso_aos_Ac_Outros_aviso_1_distribuição_antecipada_de_p_0.bin",
         "GRND3_2017_2017-06-08_Assembleia_AGO_E_Destinação_dos_Resultados_Disp_0.bin"],
        "Outros 2 pregões (29 e 30/05/2017) divergem em par que se anula; 15/06/2017 (Corpus Christi) só existe no Yahoo."))
    e = r_ex("E04-09")
    itens.append(item_corrigir(
        "E04-09", "HELBOR EMPREENDIMENTOS S.A.", "HBOR3", "BR_CVM_020877", "2025-12-31", "2025-12-30",
        f"Omissão parcial. Fato relevante de 30/12/2025: dividendo de R$ 0,13188276162 por ação (R$ 0,01884039452 do lucro do exercício + R$ 0,1130423671 da reserva de lucros), "
        f"aos acionistas de 05/01/2026, ex em 06/01/2026. A série B3 aplica o total ({br(100 * e['b3_serie_fracao'], 2)}% de R$ 2,44). O Yahoo aplica só a parcela do lucro "
        f"do exercício ({br(100 * e['yahoo_fracao'], 2)}%, R$ {br(e['yahoo_provento_implicito_base_dia_ex'])}).",
        ["HBOR3_2025_2025-12-30_Fato_Relevan__Distribuição_de_Dividendos_0.bin",
         "HBOR3_2025_2025-12-30_Reunião_da_A_Conselho_de_Distribuição_de_Dividendos_Jur_0.bin"],
        "Janela de 02/01/2026 a 31/03/2026, conhecida antes do corte de 01/10/2026."))
    # LUPA3
    a = cen.filter(pl.col("unidade_do_direito").str.starts_with("1 LUPA1 = "))
    b = cen.filter(pl.col("unidade_do_direito").str.starts_with("1 LUPA1 por"))
    teo = cen.filter(pl.col("cenario").str.starts_with("teórico")).row(0, named=True)
    tick = cen["um_tick_do_direito_sobre_p_com"][0]
    itens.append(dict(
        id="E04-10", empresa="LUPATECH S.A", ticker="LUPA3", company_id="BR_CVM_020060", data_formacao="2014-06-30",
        data_disponibilidade_evidencia="2014-07-22",
        achado=(f"Janela de 01/07/2014 a 30/09/2014. A COTAHIST tem negócio nas duas pontas (BDI 58 'Outros', aceito com alerta nas recuperadas): 44 negócios e 239.800 "
                f"ações na entrada (R$ 0,58), 56 e 285.100 na saída (R$ 0,28). O aviso de 22/07/2014 aprova o aumento de capital da recuperação extrajudicial: 33,50155619487 "
                f"ações novas por ação, a R$ 0,25, ex-subscrição em 23/07/2014. O direito LUPA1 negociou de 23/07 a 15/08/2014 (17 pregões) a R$ 0,01-0,05. O preço do direito "
                f"não basta para reconstruir o retorno: um tick (R$ 0,01) vezes 33,50 equivale a {br(100 * tick, 1)}% do preço da ação antes do evento, e o valor teórico do "
                f"direito é R$ {br(teo['preco_direito'], 4)}, menor que um tick. Com o preço observado, o retorno da janela vai de {br(100 * a['retorno_janela'].min(), 1)}% a "
                f"{br(100 * a['retorno_janela'].max(), 1)}% (um direito por ação nova) ou de {br(100 * b['retorno_janela'].min(), 1)}% a {br(100 * b['retorno_janela'].max(), 1)}% "
                f"(um direito por ação antiga). O ajuste teórico da própria B3 (ofício SAE 2464/14, transcrito no comunicado de 25/07/2014: preço ajustado R$ 0,25, "
                f"oscilação de 23/07 de +92,42%) daria {br(100 * teo['retorno_janela'], 2)}%, mas a reconstrução teórica está vedada pelo plano (contraponto 4). O Yahoo é "
                f"uma série constante (R$ 1.163,49 até 22/07 e R$ 2.599,83 depois), com volume zero na janela inteira: o +123,45% é artefato."),
        decisao="suspender", criterio_fechamento_atendido=False,
        valor_original="123,4510% (Yahoo; fora da base v9 por endpoint_not_observed)",
        valor_proposto=("NA: janela suspensa (fica fora). O motivo passa de endpoint_not_observed para quebra de ajuste: subscrição de 23/07/2014 sem preço de direito "
                        "conclusivo. A saída seria conhecida em 2014-09-30."),
        evidencias=[fonte("LUPA3_2014_2014-07-22_Aviso_aos_Ac_Outros_aviso_Aprovação_do_aumento_do_capita_0.bin"),
                    fonte("LUPA3_2014_2014-07-22_Reunião_da_A_Conselho_de_aprovar_o_aumento_do_capital_s_0.bin"),
                    fonte("LUPA3_2014_2014-07-25_Comunicado_a_Esclarecimen_Negociações_atípicas_de_valore_0.bin"),
                    fonte("LUPA3_2014_2014-08-22_Aviso_aos_Ac_Outros_aviso_prorrogação_do_prazo_para_o_ex_0.bin"),
                    fonte("LUPA3_2014_2014-09-03_Aviso_aos_Ac_Outros_aviso_Subscrição_Prioridade_0.bin"),
                    fonte("LUPA3_2014_2014-09-30_Aviso_aos_Ac_Outros_aviso_Fim_dos_Procedimentos_do_Aumen_0.bin"),
                    f"{REL}/lupa3_cenarios.csv", f"{REL}/lupa3_barras.csv",
                    "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2014.parquet (LUPA3 BDI 58 e LUPA1 BDI 10, ISIN BRLUPAD02OR1)",
                    "data/research/cotahist_b3_recuperadas_20261003/LEIA_ME.md (BDI 58 'Outros' aceito com alerta, política v2)"],
        observacao=("O aviso não diz se cada LUPA1 é o direito a uma ação nova ou o direito de uma ação antiga. Isso não muda a decisão: nas duas leituras o intervalo tem dezenas "
                    "de pontos. Pelo volume (183,9 milhões de direitos negociados, contra cerca de 157,6 milhões de ações antigas, ou 5,28 bilhões / 33,50), a leitura de "
                    "um direito por ação nova é a mais provável. "
                    "Critério de correção não atendido: a suspensão é a saída prevista no critério de fechamento.")))

    pend = [
        ("Série B3: a regra de contar uma vez os proventos repetidos (mesmo valor, data com e aprovação) subestima o retorno quando as repetições são parcelas, "
         "como na VLID3 (14/03/2025 e 01/12/2025, 4 parcelas cada). Na v9 as duas janelas usam o Yahoo, que está certo, e nada muda na base. Quem trata "
         "proventos_repetidos.csv e 10_proventos_repetidos_cenarios.csv (E03 e mercado/) deve conferir os avisos antes de deduplicar."),
        ("LUPA3 30/06/2014: suspensa. Se o pesquisador aceitar o ajuste teórico da B3 (ofício SAE 2464/14), o retorno seria +9,61%. Isso contraria o contraponto 4 "
         "do plano e fica como decisão do pesquisador. O E10 deve aplicar o mesmo teste de resolução do preço do direito às outras subscrições."),
        "LUPA3 30/06/2014: reclassificar o motivo de perda de endpoint_not_observed para quebra de ajuste no registro v11 (fase 2/3).",
        ("Aplicar as 8 linhas de correcoes.csv (tipo b3_series) na formação v11. Não se rodou nenhum script do projeto. As 4 omissões parciais são as que o E03 "
         "adiou para o E04 (coluna sobreposicao de omissoes.csv); os valores foram conferidos contra o E03."),
        ("Nesta retomada não houve download: as 41 fontes da tentativa anterior foram conferidas pelo sha256 contra fontes.json. Os índices IPE da CVM "
         "(ipe_cia_aberta_<ano>.zip) baixados naquela tentativa ficam na pasta fontes/ e somam cerca de 12,8 MB."),
    ]
    regra = (
        "(i) Quando o Yahoo e a série B3 divergem no valor de um provento em dinheiro, decide-se pelo valor por ação e por classe e pela data ex do aviso aos acionistas, "
        "do fato relevante ou da ata (RAD/CVM). Vence a fonte cuja fração aplicada no dia ex confere com o documento (tolerância de 0,05 pp do fechamento da véspera na "
        "COTAHIST). Erros do Yahoo vistos aqui: valor cerca de 2 vezes o correto (BRAP3, CSNA3); só um componente, JCP ou dividendo, ou só a parcela do lucro do exercício "
        "(LEVE3, GRND3, HBOR3); um décimo do valor (CYRE3); valor por ação antiga sobre o preço já agrupado (TPIS3); e barra da véspera diferente da COTAHIST (BRAP3 "
        "28/04/2014 com a mínima do dia, CSNA3 13/11/2013). Nos 9 casos com provento, a série B3 conferiu com o documento em 8. "
        "(ii) Registros da B3 repetidos (mesmo código, valor, data com e aprovação) não são duplicatas quando o aviso atribui todas as parcelas aos acionistas da mesma "
        "data com: somam-se (VLID3). Sem aviso, a janela fica com alerta e não se escolhe a fonte pela série B3. "
        "(iii) Subscrição com direito negociado: só se reconstrói pelo preço observado do direito se um tick do direito, vezes a proporção e dividido pelo preço da "
        "véspera, ficar abaixo do ruído diário do papel (p95 do retorno anormal). Fora disso, e sem negócio do direito, a janela fica suspensa como quebra de ajuste. "
        "O ajuste teórico não se usa (contraponto 4).")
    resumo = (
        "10 casos decididos com fonte primária (RAD/CVM) e verificação mecânica (COTAHIST, série B3, Yahoo). Dos 5 inconclusivos, 4 passam para a série B3 "
        "(BRAP3 31/03/2014: 11,22% → 6,16%; BRAP3 30/09/2020: 59,76% → 53,07%; CSNA3 30/09/2013: 59,08% → 53,57%; TPIS3 31/03/2023: 24,51% → 29,91%) e "
        "VLID3 31/12/2024 mantém o Yahoo (16,31%), porque o JCP de R$ 1,5755 em 4 parcelas pertence inteiro aos acionistas de 13/03/2025 e a série B3 contou só uma parcela. "
        "As 4 omissões parciais passam para a série B3 (LEVE3 31/03/2014: -2,45% → 0,72%; CYRE3 31/03/2015: -28,07% → -25,84%; GRND3 31/03/2017: 15,08% → 17,28%; "
        "HBOR3 31/12/2025: -4,82% → -0,16%). LUPA3 30/06/2014 fica suspensa: há negócio nas duas pontas, mas o direito da subscrição de 23/07/2014 negocia em ticks de "
        "R$ 0,01 que valem 57% do preço da ação, e o retorno pelo preço observado vai de -50,8% a +110,0%. O Yahoo (+123,45%) é série constante sem volume. "
        "correcoes.csv tem 8 linhas b3_series.")
    arquivos = [f"{REL}/{n}" for n in ["resultado.json", "LEIA_ME.md", "correcoes.csv", "correcoes.parquet", "verificacao_dia_ex.csv", "verificacao_dias_divergentes.csv",
                                       "verificacao_janelas.csv", "lupa3_cenarios.csv", "lupa3_barras.csv", "verificar.py", "gerar_resultado.py", "ipe_candidatos.csv",
                                       "fontes.json", "listar_ipe.py", "baixar.py", "baixar_documentos.py", "extrair_texto.py", "explorar.py", "yahoo_dia_ex.py"]]
    arquivos += [f"{REL}/fontes/ (41 arquivos, sha256 em fontes.json)", f"{REL}/textos/ (33 textos extraídos)"]
    out = dict(tema="E04 - inconclusivos com valor de provento divergente, omissões parciais e LUPA3 30/06/2014", resumo=resumo, itens=itens,
               regra_proposta=regra, arquivos_gravados=arquivos, pendencias=pend, usou_rede=True)
    (PASTA / "resultado.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1)[:3000])


if __name__ == "__main__":
    main()
