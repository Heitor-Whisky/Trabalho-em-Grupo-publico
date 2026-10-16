# -*- coding: utf-8 -*-
"""E10 - consolida a proporção de cada subscrição a partir dos avisos lidos (documentos.py extrair) e grava
tabelas/proporcoes_avisos.csv, que reconstruir.py e decidir.py usam.

Executar da raiz do projeto: python <pasta>/revisar_proporcoes.py

Regras automáticas (o documento tem de ter sido entregue até o dia ex):
  confirmar_b3  -> 'confirmado' se o percentual do registro B3 aparece no texto (vários formatos decimais) ou se uma
                   proporção lida no texto confere com ele (diferença relativa < 1e-4).
  ler_proporcao -> candidatos lidos no texto em trechos de direito de preferência ('percentual de X%', 'X nova(s) ação(ões)
                   para cada Y', 'fator de proporção'); fora os trechos de diluição. Vale o valor mais citado; 'confirmado'
                   só se houver um único valor (ou um valor citado em mais de um documento) e, quando o Yahoo embute fator
                   no dia ex e o preço de subscrição foi lido, se a proporção implícita no fator conferir (diferença < 2%).
  Revisão manual: MANUAL abaixo (lida no texto em textos/, com o trecho citado) prevalece sobre a regra automática.
Status: confirmado | divergente | nao_encontrado | revisar.
"""
import hashlib
import json
import math
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
PASTA = Path(__file__).resolve().parent
TAB = PASTA / "tabelas"
REL = str(PASTA.relative_to(ROOT)).replace("\\", "/")
E09 = "data/audits/revisao_v11_20261004/evidencias/E09_instrumentos_gol_azul"

# Revisão manual: (company_id, data_ex) -> campos. Preenchida depois da leitura dos textos.
MANUAL = {
    ("BR_CVM_019569", "2025-06-12"): {
        "source_ticker": "GOLL4", "direito_ticker": "GOLL2", "objeto": "PR", "direitos_por_acao": 2861.323243930590, "preco_subscricao": 0.01,
        "documento": f"{E09}/fontes/CVM_GOL_2025-06-06_Aviso_aumento_capital.pdf", "data_entrega": "2025-06-06",
        "trecho": "direito de subscrição de: ... (b) ações preferenciais no percentual de 286.132,3243930590% sobre a quantidade de ações "
                  "preferenciais detida pelo respectivo acionista na Data de Corte (11/06/2025); ex-Direito de Preferência a partir de 12/06/2025; "
                  "preço de emissão R$0,01 por ação preferencial; direitos negociados em lote de 1.000 com fator de cotação de R$ por lote de 1.000",
        "status": "confirmado", "metodo": "manual (texto do E09)", "finalidade": "ler_proporcao"},
    ("BR_CVM_020060", "2014-07-23"): {
        "source_ticker": "LUPA3", "direito_ticker": "LUPA1", "objeto": "OR", "direitos_por_acao": 33.50155619487, "preco_subscricao": 0.25,
        "documento": f"{REL}/fontes/ipe_LUPA_433081.pdf", "data_entrega": "2014-07-22",
        "trecho": "Aviso aos Acionistas de 22/07/2014 (aumento de capital da recuperação extrajudicial): 33,50155619487 ações novas por ação, "
                  "a R$ 0,25, ex-subscrição em 23/07/2014 (mesma leitura do E04-10)",
        "status": "confirmado", "metodo": "manual (texto lido no E04)", "finalidade": "ler_proporcao"},
}


C, R, N = "confirmado", "rejeitado", "nao_encontrado"
# (ticker, dia ex, direitos por ação antiga, protocolo do documento, trecho, status, observação)
MANUAL_TK = [
    ("CGRA3", "2024-04-22", 0.0357993219, "160420240104539811-26", "ação ordinária: proporção de 0,0357993219 novas ações ordinárias para cada 1 (uma) ordinária", C, None),
    ("JFEN3", "2024-04-22", 10.7093860685209, "190420240104540106-90", "O percentual de subscrição (ações a serem emitidas/ações atuais excluindo ações em tesouraria) é de 1070,93860685209%", C, None),
    ("LAME3", "2019-12-10", 0.009651056, "021220190304380112-79", "O acionista titular de 1 ação ... ordinária ou preferencial, ao final do dia 09 de dezembro de 2019, terá o direito de subscrever 0,009651056 ação da respectiva espécie", C, None),
    ("LAME3", "2021-01-05", 0.009425438, "181220200304418311-79", "O acionista titular de 1 ação ... ordinária ou preferencial, ao final do dia 4 de janeiro de 2021, terá o direito de subscrever 0,009425438 ação da respectiva espécie", C, None),
    ("PMAM3", "2024-09-27", 6.5562, "230920240204555812-50", "cada ação ... dará ao seu titular o direito de subscrever 6,56 ... de novas ações (percentual de 655,62% ...)", C, "usa-se o percentual 655,62% (6,56 é o arredondamento)"),
    ("PMAM3", "2025-05-13", 6.16677863532467, "060520250285143811-64", "cada ação da Companhia dará ao seu titular o direito de subscrever 6,166778635324670 novas ações, percentual de 616,6778635324670%", C, None),
    ("SLED4", "2019-11-11", 0.9413934974, "031120190104377212-67", "os acionistas detentores de ações preferenciais poderão subscrever 0,9413934974 ações preferenciais", C, "ata do conselho (parecer sobre aumento de capital)"),
    ("SLED4", "2020-03-04", None, None, "direito SLED13 a bônus de subscrição (cada bônus dá 1 ON e 4 PN); o aviso não traz a quantidade de bônus por ação", R, "objeto não acionário sem proporção por ação"),
    ("TELB4", "2017-10-02", 3.188142452004, "240820170104300711-17", "PROPORÇÃO DO DIREITO DE SUBSCRIÇÃO ... PREFERENCIAIS 318,8142452004% PREFERENCIAL", C, None),
    ("TELB4", "2019-11-01", 0.368089736294, "011120190104377009-80", "Os acionistas que detêm ações preferenciais (PN) terão o direito de subscrever 36,8089736294% das ações preferenciais", C, None),
    ("RAPT4", "2016-04-12", 0.1462012143, "110420160104247110-03", "os titulares de ações preferenciais poderão subscrever 14,62012143% em ações preferenciais", C, None),
    ("COCE5", "2024-12-13", 0.1096319643786, "281120240204554712-07", "Proporcionalidade (%) por classe: PNA -> PNA 10,96319643786 e ON 0,39823446486 (ON -> ON 11,36143090273)", C,
     "só a parte PNA (COCE11); a parte em ON (0,398%) não entra (direito ON a R$ 64,17 acima do mercado)"),
    ("CGAS5", "2015-05-04", 0.0175458, "300420150104212411-24", "Para determinar a quantidade de ações a subscrever, o acionista deve multiplicar a quantidade de ações, ordinárias ou preferenciais de classe A, ... por 0,0175458", C, None),
    ("CGAS5", "2016-04-27", 0.0266431, "260420160104248610-29", "... deve multiplicar a quantidade de ações, ordinárias ou preferenciais de classe A, que possuir em 26 de abril de 2016 por 0,0266431", C, None),
    ("CGAS3", "2018-05-02", 0.0152645, "250420180104321511-42", "... deve multiplicar a quantidade de ações, ordinárias ou preferenciais de classe A, que possuir em 30 de abril de 2018 por 0,0152645", C, None),
    ("GFSA3", "2017-12-21", 0.737949705621, "201220170104308907-04", "cada ação ordinária conferirá ao seu titular o direito a subscrição de 0,737949705621 ação ordinária", C, None),
    ("GFSA3", "2019-04-24", 0.637842894, "090420190304357110-19", "cada ação ordinária conferirá ao seu titular o direito a subscrição de 0,637842894 ação ordinária", C, None),
    ("GFSA3", "2020-05-15", 0.63898893274, "110520200304396211-05", "Cada ação ordinária de emissão da Companhia dará direito à subscrição de 0,63898893274 nova ação", C, None),
    ("GFSA3", "2020-08-21", 0.487155039580817, "170820200304406013-40", "Cada ação ordinária de emissão da Companhia dará direito à subscrição de 0,4871550395808170 nova ação", C, None),
    ("GFSA3", "2022-11-30", 0.67316072413, "241120220304489005-79", "Cada ação ordinária ... dará direito à subscrição de 0,67316072413 nova ação (aviso de 28/11/2022, que substitui o de 25/11/2022: 0,40448766775261)", C, None),
    ("GFSA3", "2023-03-21", 0.557458275396, "100320230404500011-34", "Percentual de Subscrição ... Considerando o Aumento de Capital Máximo: 55,7458275396%", C, "percentual do aumento máximo (base do crédito dos direitos)"),
    ("GFSA3", "2024-03-18", 1.0107614764, "110320240204559913-36", "Percentual de Subscrição ... Considerando o Aumento de Capital Máximo: 101,07614764%", C, "percentual do aumento máximo"),
    ("GFSA3", "2024-08-09", 1.00659455885535, "050820240104550913-22", "Percentual de Subscrição ... Considerando o Aumento de Capital Máximo: 100,659455885535%", C, "percentual do aumento máximo"),
    ("GFSA3", "2017-03-17", 0.07416734322, "160320170104281010-15", "o Direito de Preferência será assegurado na proporção de 0,07416734322 ações ordinárias de emissão de Tenda para cada ação ordinária de Gafisa", C,
     "direito de aquisição de ações da Tenda (não é subscrição de ações da Gafisa)"),
    ("GFSA3", "2019-08-22", None, None, "fato relevante e ata de 15/08/2019 não trazem a proporção por ação", N, None),
    ("RSID3", "2022-03-02", 0.1683593506, "220220220204461414-57", "cada 1 (uma) ação ordinária conferirá ao seu titular o direito à subscrição de 0,1683593506 ações ordinárias (aviso de 23/02/2022; ex em 02/03/2022)", C, None),
    ("UGPA3", "2021-06-28", 1.23352455546346, "280620210104437511-69", "O Direito de Preferência será assegurado na proporção de 1,23352455546346 ações ordinárias de emissão da Extrafarma para cada ação ordinária da Companhia", C,
     "direito de aquisição de ações da Extrafarma (não é subscrição de ações da Ultrapar); 1 direito UGPA1 = 1 ação da Extrafarma"),
    ("TIET3", "2019-08-13", 1 / 69.89504000042, "070820190104368410-52", "na proporção de 1 nova ação de mesma espécie para cada 69,89504000042 ações ou units de sua titularidade, equivalente a 1,43071668604%", C, None),
    ("LIQO3", "2020-01-10", 7.3397468716, "060120200104383605-25", "terão direito de preferência de subscrição de 7,3397468716 novas ações de emissão da Companhia para cada ação detida", C, None),
    ("GOLL4", "2019-05-03", 0.160142595, "260420190204358500-19", "Cada 1 (uma) ação preferencial da Companhia dará ao acionista que a detenha o direito de subscrever 0,160142595 Bônus de Subscrição", C, "direito a bônus de subscrição (GOLL12)"),
    ("GOLL4", "2019-08-30", 0.043290616, "260820190204370312-10", "Cada 1 (uma) ação preferencial ... o direito de subscrever 0,043290616 Bônus de Subscrição", C, "direito a bônus de subscrição (GOLL13)"),
    ("GOLL4", "2021-05-05", 0.05976086, "280420210304431413-72", "cada ação preferencial conferirá ao seu titular o direito a subscrição de 0,05976086 ação preferencial", C, None),
    ("GOLL4", "2022-04-13", 0.1707720228319, "070420220204474614-16", "a cada 1 (uma) ação preferencial será conferido ao seu titular o direito à subscrição de 0,1707720228319 ação preferencial", C, None),
    ("GOLL4", "2023-08-18", 4.52268204173, "140820230204515212-52", "Cada 1 (uma) ação preferencial da Companhia dará ao acionista que a detenha o direito de subscrever 4,52268204173 Bônus de Subscrição", C, "direito a bônus de subscrição (GOLL14)"),
    ("RNAR3", "2015-04-27", None, None, "aviso, fato relevante e atas de 24 e 27/04/2015 não trazem a proporção por ação (só mínimo e máximo de ações)", N, None),
    ("RENT3", "2023-03-29", 0.0044744055, "230320230104500813-44", "proporção de 0,0044744055 nova ação ordinária para cada 1 (uma) ação ... Data de Corte 28/03/2023", C, None),
    ("RENT3", "2023-09-28", 0.0073327451, "270920230104519610-86", "a quantidade de novas ações ... passará a ser equivalente à proporção de 0,0073327451 nova ação ordinária para cada 1 (uma) ação (fato relevante de 27/09/2023)", C, None),
    ("RENT3", "2023-12-27", 0.0035879965, "201220230104528011-82", "proporção de 0,0035879965 nova ação ordinária para cada 1 (uma) ação ... Data de Corte 26/12/2023", C, None),
    ("ENBR3", "2016-05-05", 0.27426757, "020520160204249212-73", "ação ordinária da Companhia conferirá ao seu titular o direito de preferência para subscrever 0,27426757 nova ação ordinária", C, None),
    ("EQTL3", "2024-05-02", 0.015254016, "250420240204540711-06", "Cada ação ordinária já existente dará ao seu titular o direito de subscrever até 0,015254016 ações", C, None),
    ("EQTL3", "2024-08-21", 0.065876885, "140820240104551812-05", "Cada ação ordinária já existente dará ao seu titular o direito de subscrever até 0,065876885 ações", C, None),
    ("LUPA3", "2017-12-22", None, None, "direito LUPA11 a debêntures conversíveis: 'Percentual de subscrição ... as Debêntures: 319,3584217051%' em valor nominal; unidade do direito ambígua", R, "objeto não acionário"),
    ("LUPA3", "2023-02-22", 0.2062304881311171, "130220230204497014-32", "cada ação dará ao seu titular o direito de subscrever 0,2062304881311171 novas ações", C, None),
    ("CCXC3", "2016-06-17", 0.333333333, "100620160304253113-06", "cada 1 (uma) ação ordinária atual conferirá ao seu titular o direito de à subscrição de 0,333333333 nova ação ordinária", C, None),
    ("PDGR3", "2025-04-14", 1.1286944, "070420250204587312-01", "cada 1 (uma) ação ordinária conferirá ao seu titular o direito a subscrição de 1,1286944 ações ordinárias (aviso de 09/04/2025)", C, None),
    ("PDGR3", "2025-08-13", 21.1447056, "070820250374541996-71", "cada 1 (uma) ação ordinária conferirá ao seu titular o direito a subscrição de 21,1447056 ações ordinárias", C, None),
    ("FRIO3", "2017-08-04", 0.649337652072659, "020820170104294912-15", "cada 1 (uma) ação ordinária conferirá ao seu titular o direito à subscrição de 0,649337652072659 Ações ordinárias", C, None),
    ("VIVR3", "2021-02-02", 0.447300844, "260120210104422211-75", "proporção esta que será de 0,447300844 novas ações para cada ação de sua titularidade (equivalente a 44,7300844%)", C, "ata do conselho de 26/01/2021"),
    ("VIVR3", "2021-05-24", 0.318499198, "170520210104433311-00", "proporção esta que será de 0,318499198 novas ações para cada ação de sua titularidade (equivalente a 31,8499198%)", C, "ata do conselho de 17/05/2021"),
    ("VIVR3", "2024-06-19", 11.43288573, "130620240104545611-34", "proporção esta que será 11,43288573 novas ações para cada ação de sua titularidade (equivalente a 1143,2885729%)", C, None),
    ("BEEF3", "2015-03-18", 0.021210181, "160320150304207912-30", "à razão de até 0,021210181 novas ações para cada ação detida pelos acionistas em tal data", C, None),
    ("BEEF3", "2016-01-26", 0.5194756648, "221220150104239110-29", "cada ação ordinária já existente dará ao seu titular o direito de subscrever até 0,5194756648 novas ações ordinárias", C, None),
    ("BEEF3", "2018-10-16", 0.740347022, "151020180104338809-72", "cada ação ordinária existente dará ao seu titular o direito de subscrever até 0,740347022 novas ações ordinárias (AGE de 15/10/2018)", C, None),
    ("BTOW3", "2016-06-01", 0.3198372581, "310520160104252105-98", "terá o direito de subscrever 0,3198372581 (31,98372581%) ação de emissão da Companhia", C, None),
    ("BTOW3", "2017-03-27", 0.321202059111, "250320170104281907-75", "terá o direito de subscrever 0,321202059111 (32,1202059111%) ação de emissão da Companhia", C, None),
    ("BTOW3", "2019-08-23", 0.140094476984, "190820190204369613-21", "terá o direito de subscrever 0,140094476984 (14,0094476984%) ação de emissão da Companhia", C, None),
    ("BTOW3", "2020-07-27", 0.06628977891, "210720200104403311-96", "terá o direito de subscrever 0,06628977891 (6,628977891%) ação de emissão da Companhia", C, None),
    ("AMER3", "2022-02-01", 0.02224267, "280120220104458912-08", "O acionista titular de uma ação ... em 31 de janeiro de 2022 terá o direito de subscrever 0,02224267 ação de emissão da Companhia", C, None),
    ("BBRK3", "2018-05-21", 0.581204036, "110520180304323112-03", "novas ações que representem 58,12% do número de ações (0,581204036 nova ação por ação)", C, None),
    ("BBRK3", "2022-02-02", 1.27031213285, "270120220104458813-52", "à proporção de até 1,270312132850 ação para cada ação de sua titularidade", C, None),
    ("ALSC3", "2016-09-14", 0.246885964, "120920160304262511-86", "cada 1 (uma) ação ordinária conferirá ao seu titular o direito à subscrição de 0,246885964 ações ordinárias", C, None),
    ("LLIS3", "2022-08-19", None, None, "fatos relevantes de 20/07 e 18/08/2022 não trazem a proporção por ação", N, None),
    ("LLIS3", "2022-12-22", None, None, "documentos achados tratam das sobras e da homologação do aumento de agosto", N, None),
    ("RNEW3", "2021-03-05", 5.6023608075986, "260220210104425611-98", "Cada ação ordinária (RNEW3) dará ao seu titular o direito de subscrever 5,6023608075986 novas ações ordinárias", C, None),
    ("RNEW3", "2021-06-28", 0.554466933, "220620210104436911-76", "Cada ação ordinária (RNEW3) dará ao seu titular o direito de subscrever 0,554466933 novas ações ordinárias", C, None),
    ("RNEW3", "2022-07-04", 1.5, "210620220204473313-94", "Cada ação ordinária (RNEW3) dará ao seu titular o direito de subscrever 1,5 novas ações ordinárias (percentual de 150,00%)", C, None),
    ("RNEW3", "2025-03-13", 2.004136891272, "241020240104572305-75", "Ações Ordinárias no percentual de 200,4136891272% sobre a quantidade de Ações Ordinárias detida pelo respectivo acionista na Data de Corte", C, None),
    ("RNEW3", "2025-08-06", 0.0027179117, "310720250117643620-43", "Cada ação ordinária (RNEW3) dará ao seu titular o direito de subscrever 0,0027179117 novas ações ordinárias", C, None),
    ("PGMN3", "2024-01-29", 0.08580527, "260120240104531710-80", "os direitos de subscrição ... foram ajustados de forma que cada acionista poderá subscrever 0,085805270 nova ação para cada 1 (uma) ação", C, None),
    ("AZUL4", "2025-02-26", 2.1529335058, "200220250104570814-10", "(ii) 2,1529335058 Novas Ações Preferenciais para cada ação preferencial ... detida ... na Data de Corte", C, None),
    ("SEQL3", "2024-04-09", None, None, "direitos SEQL11 e SEQL12 a debêntures mandatoriamente conversíveis (0,9496 da 1ª série e 0,2566 da 2ª série por ação)", R, "objeto não acionário em duas séries"),
    ("SEQL3", "2025-02-10", 0.52297387, "070220250104569511-28", "na proporção de aproximadamente 0,52297387 Novas Ações para cada ação (valor máximo do aumento)", C, None),
    ("SEQL3", "2025-04-07", 0.45954443677, "040420250104575110-51", "na proporção de aproximadamente 0,45954443677 Novas Ações para cada ação (valor máximo do aumento)", C, None),
    ("RRRP3", "2023-04-20", 0.18125089468, "120420230104503213-29", "Cada ação de emissão da Companhia terá direito de subscrever 0,18125089468 ação", C, None),
    ("IDNT3", "2015-05-13", 0.5841887409521, "080520150104213512-20", "na proporção 58,41887409521% de suas participações no capital social da Companhia (ata de 2015)", C, None),
    ("VIVR3", "2018-03-16", 139.4897520974722, "120320180104317113-32", "proporção esta que será 139,4897520974722 novas ações para cada ação de sua titularidade (equivalente a 13.948,97520974722%)", C, None),
    ("FJTA4", "2018-10-15", None, None, "direitos FJTA12, FJTA16 e FJTA18 a bônus de subscrição em séries; o aviso não liga cada código à quantidade por ação", R, "objeto não acionário"),
    ("IGBR3", "2021-01-04", None, None, "direito de aquisição de 100% das ações da RJS na proporção da participação; sem quantidade por ação", R, None),
    ("LIGT3", "2024-10-30", None, None, "direitos LIGT11/LIGT13 a debêntures conversíveis e bônus de subscrição", R, "objeto não acionário"),
    ("BIOM3", "2023-12-13", None, None, "o valor lido (272,04%) é o de sobras por ação subscrita; os avisos baixados não trazem a proporção do direito de preferência", N, None),
    ("MBLY3", "2024-10-23", None, None, "o valor lido (0,098789) é a troca de ações da Tok&Stok; os avisos baixados não trazem a proporção do direito de preferência", N, None),
    ("SEQL3", "2025-08-28", None, None, "direito a debêntures (até 0,01590091314% de debêntures por ação)", R, "objeto não acionário"),
    ("BTOW3", "2014-06-06", 0.5987451433876, "RAD428403-0", "O acionista titular de 1 (uma) ação ... no dia 5 de junho de 2014 ... terá o direito de subscrever 0,5987451433876 ação de emissão da Companhia", C, None),
    ("BPHA3", "2014-05-07", 0.416041924, "RAD424171-0", "à razão de 41,60% em relação à posição acionária atual (0,416041924 nova ação para cada ação detida em tal data)", C, None),
    ("TRPL4", "2014-07-21", 0.06058226, "RAD432913-0", "cada ação detida pelos acionistas, conforme posição acionária em 18 de julho de 2014, dará o direito de subscrever o percentual de 6,058226% em ações preferenciais", C, None),
    ("OSXB3", "2013-05-24", 0.019755, "RAD382489-0", "terão direito de preferência na subscrição do aumento de capital social em questão, à razão de 0,019755 ações por ação detida nesta data", C, None),
    ("JBDU3", "2013-06-18", 1.0, "RAD385025-0", "Os acionistas terão o direito de preferência para subscrever 100% em novas ações, com relação à posição possuída de cada espécie e classe de ação", C, None),
    ("JBDU3", "2014-07-23", 1.0, "RAD433127-0", "Os acionistas terão o direito de preferência para subscrever 100% em novas ações, com relação à posição possuída de cada espécie e classe de ação", C, None),
    ("CGAS5", "2014-04-29", 0.0170935, "RAD421596-0", "o acionista deve multiplicar a quantidade de ações, ordinárias ou preferenciais de classe A, que possuir em 28 de abril de 2014 por 0,0170935", C, None),
    ("PFRM3", "2014-05-13", 0.4652, "RAD423268-0", "o percentual de ações que os acionistas terão direito a subscrever durante o período de exercício do direito de preferencia ... corresponde a 46,52% sobre as suas re[spectivas participações]", C, None),
    ("GOLL4", "2014-05-30", 0.024498888, "RAD427779-0", "Os acionistas da Companhia poderão subscrever 0,024498888 ação preferencial decorrente do Aumento de Capital por cada ação detida", C, None),
    ("VAGR3", "2014-12-01", 0.387173154, "RAD447565-0", "Cada ação ordinária conferirá direito de preferência para subscrever 0,387173154 novas ações ordinárias emitidas no âmbito do Aumento de Capital", C, None),
    ("DMMO3", "2021-11-26", 0.643805373, "221120210204452213-17", "aviso retificado: 'cada ação ordinária existente dará ao seu titular o direito de subscrever até 0,6438053730 nova ação ordinária' (antes 0,6438008189)", C, None),
    ("PRML3", "2014-10-29", None, None, "aviso e ata de outubro de 2014 baixados não trazem a proporção por ação", N, None),
    ("GOLL4", "2015-07-16", None, None, "avisos de 26/05 e 10/07/2015 baixados não trazem a proporção por ação", N, None),
    ("COCE5", "2025-07-18", None, None, "o percentual do registro B3 (10,849255% a R$ 71,23) não aparece no fato relevante, nas atas nem na AGE baixados", "revisar", None),
]


def sha(p):
    return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()


def fmt_variantes(v):
    return {f"{v:.{k}f}".replace(".", ",") for k in range(2, 12)}


def main():
    X = pl.read_csv(TAB / "proporcoes_extraidas.csv", infer_schema_length=0)
    E = pl.read_parquet(TAB / "eventos_reconstrucao.parquet")
    emap = {(r["company_id"], str(r["data_ex"])): r for r in E.iter_rows(named=True)}
    fontes = {r["arquivo"]: r for r in json.loads((PASTA / "fontes.json").read_text("utf8"))}
    rows = []
    for (cid, dex), g in X.group_by(["company_id", "data_ex"], maintain_order=True):
        e = emap.get((cid, dex))
        if e is None:
            continue
        fin = g["finalidade"][0]
        base = {"company_id": cid, "data_ex": dex, "source_ticker": g["source_ticker"][0], "direito_ticker": e["direito_ticker"],
                "objeto": e["objeto_esperado"], "finalidade": fin}
        cands = []
        for r in g.iter_rows(named=True):
            for a in json.loads(r["achados_json"]):
                cands.append({**a, "documento": f"{REL}/{r['documento']}", "data_entrega": r["data_entrega"], "precos": r["precos_subscricao"]})
        if fin == "confirmar_b3":
            b3 = e["percentual_usado"] / 100
            hit = next((r for r in g.iter_rows(named=True) if r["b3_percentual_no_texto"]), None)
            m = next((c for c in cands if abs(c["direitos_por_acao"] / b3 - 1) < 1e-4), None)
            if hit or m:
                doc = f"{REL}/{hit['documento']}" if hit else m["documento"]
                trecho = (m["trecho"] if m else f"o percentual da B3 ({hit['b3_percentual_no_texto']}) aparece no texto")
                rows.append({**base, "direitos_por_acao": b3, "preco_subscricao": e["b3_preco_subscricao"], "documento": doc,
                             "data_entrega": hit["data_entrega"] if hit else m["data_entrega"], "trecho": trecho.strip(), "status": "confirmado",
                             "metodo": "auto: percentual da B3 no texto do aviso"})
            else:
                vals = sorted({round(c["direitos_por_acao"], 10) for c in cands})
                rows.append({**base, "direitos_por_acao": b3, "preco_subscricao": e["b3_preco_subscricao"], "documento": "; ".join(sorted(set(f"{REL}/{d}" for d in g["documento"]))),
                             "data_entrega": None, "trecho": f"valores lidos: {vals[:8]}", "status": "revisar", "metodo": "auto: percentual da B3 não achado"})
            continue
        if not cands:
            rows.append({**base, "direitos_por_acao": None, "preco_subscricao": None, "documento": "; ".join(sorted(set(f"{REL}/{d}" for d in g["documento"]))),
                         "data_entrega": None, "trecho": None, "status": "nao_encontrado", "metodo": "auto: sem trecho de proporção"})
            continue
        cont = {}
        for c in cands:
            k = round(c["direitos_por_acao"], 9)
            cont.setdefault(k, []).append(c)
        apoio = {v: len({c["documento"] for c in l}) for v, l in cont.items()}
        k, lst = max(cont.items(), key=lambda kv: (apoio[kv[0]], len(kv[1])))
        ndocs = apoio[k]
        unico = len(cont) == 1 or (ndocs >= 2 and sum(1 for v in apoio.values() if v >= 2) == 1)
        precos = sorted({float(p) for c in cands for p in (c["precos"] or "").split("; ") if p})
        verif, s = None, None
        if e["yahoo_tratamento"] == "yahoo_fator_teorico" and precos and e["close_prev"] and e["quebra_so_subscricao"]:
            # proporção implícita no fator que o Yahoo aplicou no dia ex, para cada preço de subscrição lido no texto
            F = math.exp(e["yahoo_log_fator_ex"])
            melhor = None
            for p in precos:
                den = e["close_prev"] - F * p
                if den <= 0:
                    continue
                prop_f = e["close_prev"] * (F - 1) / den
                for v, l in cont.items():
                    d = prop_f / v - 1
                    if melhor is None or abs(d) < abs(melhor[0]):
                        melhor = (d, v, p)
            if melhor is not None:
                verif, k2, s = melhor
                if abs(verif) < 0.02:
                    k, lst, unico = k2, cont[k2], True
        if s is None and precos:
            s = min(precos, key=lambda p: abs(p - (e["close_prev"] or 0)))
        status = "confirmado" if unico and (verif is None or abs(verif) < 0.02) else ("divergente" if verif is not None else "revisar")
        rows.append({**base, "direitos_por_acao": k, "preco_subscricao": s, "documento": lst[0]["documento"], "data_entrega": lst[0]["data_entrega"],
                     "trecho": lst[0]["trecho"].strip(), "status": status,
                     "metodo": f"auto: {len(lst)} citação(ões) em {ndocs} documento(s); {len(cont)} valor(es) distinto(s)"
                               + (f"; proporção implícita no fator do Yahoo difere {100 * verif:.2f}%" if verif is not None else ""),
                     "outros_valores": "; ".join(f"{v:.10g}" for v in sorted(cont) if v != k)})
    for (cid, dex), m in MANUAL.items():
        rows = [r for r in rows if not (r["company_id"] == cid and r["data_ex"] == dex)]
        rows.append({"company_id": cid, "data_ex": dex, **m})
    # revisão manual por ticker (lida nos textos de textos/; o protocolo identifica o documento em fontes/)
    tk_map = {(r["source_ticker"], str(r["data_ex"])): r for r in E.iter_rows(named=True)}
    for tk, dex, val, prot, trecho, status, obs in MANUAL_TK:
        e = tk_map[(tk, dex)]
        cid = e["company_id"]
        doc = None
        if prot:
            achados = sorted((PASTA / "fontes").glob(f"aviso_{tk}_{dex}_*{prot}*.pdf"))
            if len(achados) != 1:
                raise SystemExit(f"documento não único para {tk} {dex} {prot}: {achados}")
            doc = f"{REL}/fontes/{achados[0].name}"
        entrega = next((r["data_entrega"] for r in X.iter_rows(named=True) if prot and prot in r["documento"]), None)
        rows = [r for r in rows if not (r["company_id"] == cid and r["data_ex"] == dex)]
        rows.append({"company_id": cid, "data_ex": dex, "source_ticker": tk, "direito_ticker": e["direito_ticker"], "objeto": e["objeto_esperado"],
                     "finalidade": "confirmar_b3" if e["proporcao_fonte"] == "registro_b3" else "ler_proporcao",
                     "direitos_por_acao": val, "preco_subscricao": None, "documento": doc, "data_entrega": entrega, "trecho": trecho,
                     "status": status, "metodo": "manual: leitura do texto" + (f"; {obs}" if obs else "")})
    out = pl.DataFrame(rows, infer_schema_length=None)
    out = out.with_columns(pl.col("documento").map_elements(
        lambda d: sha(d) if d and ";" not in d and (ROOT / d).exists() else None, return_dtype=pl.Utf8).alias("sha256"))
    out.sort("company_id", "data_ex").write_csv(TAB / "proporcoes_avisos.csv")
    print(out.group_by("finalidade", "status").len().sort("len", descending=True))


if __name__ == "__main__":
    main()
