import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
OUT = r"C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/revisao_v11_20261004/evidencias/E04_inconclusivos_parciais_lupa/verificacao.json"
rec = json.load(open(os.path.join(AQUI, "recalc_out.json"), encoding="utf-8"))

comum = ("Fontes: os sha256 dos 41 arquivos de fontes/ conferem com fontes.json (41/41); o verificador reextraiu o texto com pdftotext. "
         "Recálculo independente: fechamentos brutos da COTAHIST v11 (mercado 010) nas pontas, com fator 1/(1 - D/fechamento da véspera) no dia ex e D tirado do documento.")

itens = [
    dict(id="E04-01", veredito="confirmado", decisao_final="corrigir",
         valor_final="6,1588% (série B3; era 11,2216% no Yahoo); conhecido em 2014-06-30",
         motivo="Fato relevante e ata da RCA de 28/04/2014 (RAD/CVM, sha256 c071355c…) conferidos no PDF: por ação ON, JCP 0,330422717 + dividendo 0,419240612 = 0,749663329; ex em 29/04/2014. Na COTAHIST, a véspera fecha a 17,95 (28/04); em 29/04 há marca EDJ e a distribuição passa de 125 para 126; não há outro evento na janela. O recálculo independente (16,81 → 17,10, com fator 1/(1-0,04176)) dá 6,1588%, igual à série B3 (series_b3.parquet: 9,068485 → 9,626992, segmento 0, volumes 17.000 e 21.300). No Yahoo, a barra de 28/04 fecha na mínima (17,39 na escala da COTAHIST) e o provento vale 1,98 vez o do documento. " + comum),
    dict(id="E04-02", veredito="confirmado", decisao_final="corrigir",
         valor_final="53,0740% (série B3; era 59,7596% no Yahoo); conhecido em 2021-01-04",
         motivo="Aviso de 11/11/2020, fato relevante de 30/10/2020 e ata de 11/11/2020 conferidos: por ação ON, dividendo 1,038798995 + JCP 0,782471970 = 1,821270965; data com em 11/11 e ex em 12/11/2020. Na COTAHIST, a véspera fecha a 44,50; em 12/11 há marca EDJ e a distribuição passa de 136 para 137; é o único evento da janela. O recálculo independente (39,80 → 58,43, com fator 1/(1-0,04093)) dá 53,0740%, igual à série B3 (31,214807 → 47,781745). O Yahoo aplica 8,11%, 1,98 vez o documento. " + comum),
    dict(id="E04-03", veredito="confirmado", decisao_final="corrigir",
         valor_final="53,5682% (série B3; era 59,0809% no Yahoo); conhecido em 2014-01-02",
         motivo="Aviso e ata da RCA de 13/11/2013 conferidos: dividendo 0,27435405 + JCP 0,06858851 = 0,34294256 por ação; ex em 14/11/2013. Na COTAHIST, a véspera fecha a 12,52 (o Yahoo traz 12,17, conferido em precos.parquet); em 14/11 há marca EDJ e a distribuição passa de 243 para 244; não há outro evento. O recálculo independente (9,40 → 14,04) dá 53,5682%, igual à série B3. Os outros 10 pregões divergentes formam 5 pares que se anulam (verificacao_dias_divergentes.csv). " + comum),
    dict(id="E04-04", veredito="confirmado", decisao_final="manter",
         valor_final="16,3101% (Yahoo, como na v9; a série B3, com 10,5419%, está errada nesta janela); conhecido em 2025-03-31",
         motivo="Aviso de 13/03/2025 conferido: JCP ajustado para R$ 1,57550924 por ação, devido aos acionistas de 13/03/2025 e pago em quatro parcelas iguais de 0,39387731 (os avisos e a ata de 18/02/2025 trazem a mesma data com). cash_VLID_1.json (sha256 b5303c63…, conferido) tem 4 registros de 0,39387731 com data com em 13/03/2025. Na COTAHIST, a véspera fecha a 24,22; em 14/03 há marca EJ e a distribuição passa de 146 para 147. O recálculo independente com o total (21,50 → 23,38) dá 16,3102%, contra 16,3101% no Yahoo; com uma só parcela, dá os 10,5419% da série B3. As repetições são parcelas, e a série B3 conta só uma. " + comum),
    dict(id="E04-05", veredito="confirmado", decisao_final="corrigir",
         valor_final="29,9107% (série B3; era 24,5133% no Yahoo); conhecido em 2023-06-30",
         motivo="Aviso e ata da AGOE de 27/04/2023 conferidos: R$ 7.963.367,68, ou 0,0458966269653469 por ação, sobre cerca de 173,5 milhões de ações. A base é anterior ao grupamento 4:1 das 176 milhões de ações, aprovado na mesma AGOE com data base de 27/04/2023 (fato relevante conferido). Na COTAHIST, a véspera fecha a 0,84 (ação antiga); em 28/04 há marca EDG, a distribuição passa de 117 para 118 e o fechamento, já agrupado, é 3,27. O recálculo independente, 3,93 × 0,25 / 0,80 × 1/(1-0,05464) - 1, dá 29,9107%, igual à série B3 (segmento 1). O Yahoo aplica 0,0459 sobre o preço agrupado de 3,36 (1,37%), um quarto do correto. " + comum),
    dict(id="E04-06", veredito="confirmado", decisao_final="corrigir",
         valor_final="0,7220% (série B3; era -2,4478% no Yahoo); conhecido em 2014-06-30",
         motivo="Aviso de 23/04/2014 conferido: dividendo 0,6984873955 + JCP 0,1253789352 = 0,8238663307 por ação ON; ex em 24/04/2014. A ata da RCA traz o JCP; '23 de abril de 2013' no aviso e '23 de março' na ata são erros de digitação, e a marca EDJ os desmente. Na COTAHIST, a véspera fecha a 22,32; em 24/04 há marca EDJ e a distribuição passa de 168 para 169; não há outro evento. O recálculo independente (23,70 → 22,99) dá 0,7220%, igual à série B3 e ao retorno_b3 do E03. O Yahoo aplica só o JCP (0,56%). " + comum),
    dict(id="E04-07", veredito="confirmado", decisao_final="corrigir",
         valor_final="-25,8409% (série B3; era -28,0731% no Yahoo); conhecido em 2015-06-30",
         motivo="Aviso e ata da AGO de 28/04/2015 conferidos: dividendo de 0,414990696 por ação aos titulares de 28/04/2015; ex em 29/04/2015. Na COTAHIST, a véspera fecha a 12,45; há marca ED e a distribuição passa de 126 para 127; é o único evento. O recálculo independente (13,81 → 9,90) dá -25,8409%, igual à série B3. O Yahoo aplica 0,33%, um décimo do valor. " + comum),
    dict(id="E04-08", veredito="confirmado", decisao_final="corrigir",
         valor_final="17,2753% (série B3; era 15,0813% no Yahoo); conhecido em 2017-06-30",
         motivo="Dois avisos conferidos. O de 10/04/2017 traz JCP 0,432306667 + dividendo 0,061832683 = 0,49413935, com corte em 12/04 e ex em 13/04. O de 27/04/2017 traz JCP 0,099763077 + dividendo 0,229714663 = 0,32947774, com corte em 02/05 e ex em 03/05. A ata da AGOE de 08/06 confirma o primeiro. Na COTAHIST, há marca EDJ e a distribuição passa de 144 para 145 (13/04) e de 145 para 146 (03/05); não há outro evento. O recálculo independente (22,62 → 25,63, com os dois fatores) dá 17,2753%, igual à série B3. O Yahoo omite o JCP do primeiro evento (aplica 0,27%) e acerta o segundo (1,28%). " + comum),
    dict(id="E04-09", veredito="confirmado", decisao_final="corrigir",
         valor_final="-0,1591% (série B3; era -4,8206% no Yahoo); conhecido em 2026-03-31",
         motivo="Fato relevante de 30/12/2025 (v2) e ata da RCA reapresentada (v2) conferidos: dividendo total de 0,13188276162 (0,01884039452 do lucro + 0,1130423671 da reserva), aos acionistas de 05/01/2026, ex em 06/01/2026. A ata v1 (protocolo 1462610), também entregue em 30/12/2025 e baixada pelo coletor, dizia acionistas de 30/12/2025 e ex em 02/01/2026, o dia de entrada; com essa data, o provento ficaria fora da janela. O coletor não citou essa versão. A COTAHIST resolve o conflito: em 02/01 e 05/01 a distribuição continua 119 e não há marca; em 06/01/2026 há marca ED e a distribuição passa de 119 para 120 (véspera 2,44). A v2 é reapresentação espontânea. O recálculo independente (2,52 → 2,38) dá -0,1591%, igual à série B3 (segmento 4). O Yahoo aplica só a parcela do lucro (0,77%). " + comum),
    dict(id="E04-10", veredito="confirmado", decisao_final="suspender",
         valor_final="NA: a janela fica fora e o motivo passa de endpoint_not_observed para quebra de ajuste (subscrição de 23/07/2014); a saída seria conhecida em 2014-09-30",
         motivo="Aviso de 22/07/2014 conferido: 33,50155619487 ações novas por ação a R$ 0,25, ex-subscrição em 23/07/2014. A COTAHIST (BDI 58) registra negócio nas duas pontas: em 01/07, 0,58 com 44 negócios e 239.800 ações; em 30/09, 0,28 com 56 negócios e 285.100 ações. Em 23/07 há marca ES e a distribuição passa de 103 para 104. O direito LUPA1 (BRLUPAD02OR1) negociou em 17 pregões: 2.845 negócios, 183.927.500 direitos, de 0,01 a 0,05. Os cenários de lupa3_cenarios.csv foram recalculados e conferem: de -19,4% a +110,0% com um direito por ação nova; de -50,8% a -46,9% com um direito por ação antiga; +9,61% no teórico da B3, com preço ex teórico de 0,25985. O Yahoo é uma série constante com volume zero (1.163,49 e 2.599,83), e o +123,45% é artefato. A decisão se afasta da leitura literal do contraponto 4, porque o direito negociou. Mesmo assim, atende ao critério de fechamento e ao contraponto 8: não há evidência mecânica conclusiva. Além do tick (0,01 × 33,50 = 56,8% do preço), o verificador achou outras inconsistências. A ação fechou a 0,50 no dia ex, contra 0,26 no teórico, o que daria R$ 0,25 de valor intrínseco por direito, e o direito negociou a 0,01-0,05. O dinheiro de quem subscreveu vai para os credores (art. 171, § 2º). E a homologação foi parcial, com cancelamento de 847 milhões de ações. A base não muda, porque a linha já estava fora na v9. A regra (iii) proposta precisa do aval do pesquisador."),
]

lacunas = [
    "Fora do escopo do E04 e sem tema responsável: CVCB3 2023-03-31 (Yahoo 27,89% contra 17,79% na B3; barra do Yahoo de 14/06/2023 inconsistente com a COTAHIST) e TIMS3 2023-03-31 (provento de 11/04/2023, Yahoo/B3 = 4,33). As duas janelas são 'divergente_inconclusivo' na v9 e ficaram fora da base por falta de variável. O E05 corrige o lucro da CVCB3 2023-03-31, que pode entrar na v11 com o retorno não resolvido. A TIMS3 entra se a regra do escopo individual (contraponto 6) a alcançar. CLSC4 2013-09-30 e CMIG3 2012-09-30 seguem fora por histórico; a AXIA3 2012-03-31 está suspensa pelo plano. Não bloqueia o E04, mas precisa de decisão antes da fase 3.",
    "HBOR3: o coletor não citou a ata v1 de 30/12/2025 (ex em 02/01/2026), substituída pela v2 e pelo fato relevante (ex em 06/01/2026). A COTAHIST resolve o conflito, e a decisão não muda. Não bloqueia.",
    "Formato: o correcoes.csv/.parquet do E04 usa as colunas tipo, evidencia, retorno e retorno_conhecido_em; a v9 (correcoes.parquet da revisao_v9) e o E03 usam evidence, return e correction_type. É preciso mapear as colunas ao aplicar as correções na formação v11. Os valores estão corretos. Não bloqueia.",
    "Coerência com o E03: o E03 manteve com Yahoo e alerta as demais omissões parciais (148 no total, 28 de 1 a 5 pp). Aqui, as 4 parciais com aviso conferido (e mais a TPIS3) eram todas erro do Yahoo. É uma questão de coerência para o pesquisador, não um defeito do E04.",
    "LUPA3: a regra (iii) do coletor (resolução do tick do direito) acrescenta um critério ao contraponto 4 e precisa do aval do pesquisador. O E10 deve aplicar o mesmo teste às outras subscrições da LUPA3 que estão na base v9 com o Yahoo: 2017-09-30, 2018-09-30, 2019-03-31, 2020-12-31, 2022-12-31 e 2023-06-30. Não bloqueia, porque a base não muda.",
    "Série B3: proventos repetidos que são parcelas (VLID3 em 14/03/2025 e 01/12/2025) são contados uma vez só. A pendência já foi registrada pelo coletor e não afeta a base, porque a v9 usa o Yahoo nas duas janelas.",
    "Procedimento: os índices IPE de 2014, 2025 e 2026 foram baixados de novo, embora E15, E01 e E09 já os tivessem (sha256 idênticos). O conteúdo não muda; o tema soma cerca de 16 MB.",
]

parecer = (
    "Os 10 itens resistem à tentativa de refutação. Os sha256 das 41 fontes conferem, e os valores por ação, as datas com e as datas ex foram relidos nos PDFs. "
    "O retorno foi recalculado sem a série B3 e sem o Yahoo, só com fechamentos brutos da COTAHIST e os proventos dos documentos. "
    "O recálculo reproduz a série B3 até a 4ª casa decimal nas 8 correções: BRAP3 2014, 6,1588%; BRAP3 2020, 53,0740%; CSNA3 2013, 53,5682%; TPIS3 2023, 29,9107%; LEVE3 2014, 0,7220%; CYRE3 2015, -25,8409%; GRND3 2017, 17,2753%; HBOR3 2025, -0,1591%. Na VLID3 2024, reproduz o Yahoo (16,3102% contra 16,3101%). "
    "Em nenhuma janela a COTAHIST mostra evento além dos documentados. As pontas da série B3 conferem com correcoes.csv, e não há sobreposição com as correções do E03, da v9 ou das falsas ausências. "
    "Não há uso de informação posterior à formação: cada retorno se torna conhecido na saída da janela, a última em 31/03/2026, antes do corte de 01/10/2026. "
    "A LUPA3 30/06/2014 fica suspensa (NA). A decisão se afasta da leitura literal do contraponto 4, mas está correta pelo critério de fechamento e pelo contraponto 8, e o verificador achou mais evidência de preços inconsistentes. "
    "Decisão final: 8 corrigir pela série B3 (BRAP3 x2, CSNA3, TPIS3, LEVE3, CYRE3, GRND3, HBOR3), 1 manter (VLID3, Yahoo) e 1 suspender (LUPA3). "
    "As lacunas não bloqueiam o E04. A principal é a CVCB3 2023-03-31, que pode entrar na v11 pelo E05 com um retorno inconclusivo que nenhum tema trata."
)

conf = []
for o in rec:
    conf.append(dict(
        id=o["id"], ticker=o["ticker"], entrada=o["entry"], saida=o["exit"],
        fech_entrada=o["p_entry"], fech_saida=o["p_exit"], vol_entrada=o["vol_entry"], vol_saida=o["vol_exit"],
        retorno_independente=o["ret_indep"], retorno_serie_b3=o["ret_b3"], retorno_yahoo_v9=o["ret_yahoo"],
        dif_pp_vs_b3=o["diff_pp_vs_b3"],
        eventos=[dict(ex=e["ex"], vespera=e["prev"], fech_vespera=e["prev_close"], provento=e["D"], fracao=e["frac"],
                      marca_ex=e["ex_spec"], distribuicao=f'{e["dist_prev"]}->{e["dist_ex"]}') for e in o["events"]],
    ))

out = dict(
    tema="E04_inconclusivos_parciais_lupa",
    itens=itens,
    lacunas=lacunas,
    parecer=parecer,
    conferencias=dict(
        sha256_fontes="41/41 conferem com fontes.json",
        recalculo_cotahist=conf,
        nota_recalculo="E04-04 usa o JCP total da VLID3 (1,57550924); E04-04b usa uma parcela (0,39387731) e reproduz a série B3.",
        lupa3_pontas_cotahist={"2014-07-01": "0,58; 44 negócios; 239.800 ações; BDI 58",
                               "2014-09-30": "0,28; 56 negócios; 285.100 ações; BDI 58"},
        lupa1="17 pregões (23/07 a 15/08/2014), 2.845 negócios, 183.927.500 direitos, preço de 0,01 a 0,05",
        verificador="Verificador adversarial. Os scripts ficaram no scratchpad; só este arquivo foi gravado na pasta do E04.",
    ),
)
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(out, fh, ensure_ascii=False, indent=1)
print("ok", OUT)
