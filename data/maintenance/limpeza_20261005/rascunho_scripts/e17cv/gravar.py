# Grava verificacao.json do E17c (verificador independente). Valores documentais lidos de correcoes.csv (iguais ao meu recalculo).
import csv, json
from pathlib import Path

ROOT = Path.cwd()
EV = ROOT / "data/audits/revisao_v11_1_20261004/evidencias/E17c_subscricoes_auditoria"
S = Path(r"C:\Users\hcarr\AppData\Local\Temp\claude\c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo\02401a8a-3ca3-496f-82f6-245f1b639bc8\scratchpad\e17cv")
rec = json.loads((S / "recalc.json").read_text("utf8"))
cor = {f"{r['company_id']}|{r['formation_date']}": r for r in csv.DictReader(open(EV / "correcoes.csv", encoding="utf-8"))}

def val(k):
    v = float(cor[k]["return"])
    assert abs(v - rec[k]["retorno"]) < 1e-12, (k, v, rec[k]["retorno"])
    return {"return": v}

I = []
def item(k, dec, motivo, rot=None):
    I.append({"id": k, "veredito": "confirmado", "decisao_final": dec,
              "valor_final": val(k) if dec == "documental" else None,
              "rotulo_final": rot if rot else ("corrigido_documental" if dec == "documental" else ("concordante" if dec == "manter" else None)),
              "motivo": motivo})

item("BR_CVM_020702|2013-06-30", "suspend",
     "E17c-01 VIVR3. Aviso 389189 (sha256 conferido; texto re-extraído com pdftotext): 37,278996% = 0,37278996 debênture conversível (VN R$ 1,00, ao par) "
     "por ação, ex 07/08/2013, cessão permitida. COTAHIST: VIVR11 (BRVIVRD01M17, DIR DEB, fator 1) negociou 07/08 a 29/08/2013 (11 pregões, 113 negócios), "
     "último fechamento R$ 0,01 (preço mínimo; de 14/08 em diante máx = mín = 0,01). Pontas brutas R$ 0,27 (01/07, vol. R$ 117.497) e R$ 0,24 (30/09, "
     "vol. R$ 513.572), sem provento B3 nem outra mudança de distribuição. Banda de um tique 0,01 × 0,37279 ÷ 0,27 = 1,3807 pp > 1 pp no piso: cotação "
     "censurada, faixa −11,1111% a −9,7304%; regra iii 1,553% ≤ p95 9,59% (meu cálculo; coletor 9,70%). Yahoo −11,1111% sem ajuste: pela regra do piso "
     "adotada na v11, suspende. Confirmado.")
item("BR_CVM_023310|2023-03-31", "documental",
     "E17c-02 CVCB3. Fato relevante 1113621 (sha256 conferido): exclusão da preferência, prioridade de subscrição e 'Não será admitida a negociação ou "
     "cessão, total ou parcial, dos Direitos de Prioridade'; bônus (1 por 2 ações) só aos subscritores (1113621/1116010, preço R$ 3,30). Nenhum DIR "
     "CVCB negociou em 2023 na COTAHIST; o CE 061/2023-VNC da B3 diz que a dist 114→115 de 29/06 não tem efeito financeiro; sem provento B3 na janela. "
     "Retorno passivo pela COTAHIST bruta 3,51 ÷ 2,98 − 1 = 17,7852% (vol. R$ 50.465.998 e R$ 59.874.113; linhas 103607 e 203979), como no precedente "
     "E16-13 (IFCM3 2023-09-30); Yahoo 27,8944% embute fator 1,0858 em 14/06 (2,98 ÷ 2,744451). Igual à auditoria (17,785234899%). A série B3 é contínua "
     "na janela (segmento 2, sem quebra em 29/06): b3_series daria o mesmo valor; documental é admissível. Confirmado.")
item("BR_CVM_025496|2023-06-30", "manter",
     "E17c-03 JALL3. Aviso 1135771 (= 1135770, mesmo PDF; sha256 conferido): 0,03168254 nova ação por ação (3,168254%, igual ao suplemento B3), ex "
     "21/08/2023, cessão permitida. JALL1 (BRJALLD01OR5) negociou 21/08 a 14/09 (18 pregões, 3.885 negócios), último fechamento R$ 2,97 (fora do piso). "
     "Dividendo B3 R$ 0,44260702986 (ex 01/08, marca ED e dist 103→104). Recálculo: (8,72 + 0,44260703 + 0,03168254 × 2,97) ÷ 7,65 − 1 = 21,0027% "
     "contra Yahoo 20,2677% (+0,73 pp, ≤ 1 pp; inclui caixa contra reinvestimento). Banda 0,0041 pp; regra iii 0,005% ≤ p95 4,0%. Mantém o Yahoo, "
     "rótulo concordante (a auditoria também sugeria manter). Confirmado.")
item("BR_CVM_025682|2026-06-30", "suspend",
     "E17c-04 VVEO3. Aviso 1538683 (sha256 conferido): 3,0600879315689 novas ações por ação a R$ 0,90 (306,00879315689% no suplemento B3), ex 02/07/2026; "
     "prorrogação do exercício até 31/08 (1556028), negociação do direito até 26/08. VVEO1 (BRVVEOD01OR5) negociou 40 pregões (6.531 negócios; 16 no "
     "último), último fechamento R$ 0,01 em 26/08 (preço mínimo). Pontas R$ 0,70 (01/07, vol. R$ 1.814.369) e R$ 0,79 (30/09, vol. R$ 603.700); sem "
     "provento B3. Banda 0,01 × 3,06009 ÷ 0,70 = 4,3716 pp > 1 pp no piso: faixa 12,8571% a 17,2287% (igual à auditoria, que pedia suspender). Regra "
     "iii 4,372% ≤ p95 9,72%. Yahoo 12,8571% sem ajuste; regra do piso da v11 suspende. Confirmado.")
item("BR_CVM_025747|2024-12-31", "documental",
     "E17c-05 IFCM3. Aviso 1352121 (sha256 conferido): 0,85529442303 nova ação por ação a R$ 0,07, ex 31/03/2025 (o percentual escrito '85,52942303%' "
     "tem um dígito a menos; diferença imaterial). IFCM1 (BRIFCMD03OR9) só negociou na saída dentro da janela: 31/03/2025, 674 negócios, R$ 250.531, "
     "fechamento R$ 0,04 (mínima do dia, 4 tiques; igual ao valor intrínseco 0,11 − 0,07). Pontas R$ 0,06 (02/01, vol. R$ 289.621) e R$ 0,11 (31/03, "
     "vol. R$ 16.293.322); sem provento nem outro evento (grupamento de 31/07 é posterior). Recálculo (0,11 + 0,85529442303 × 0,04) ÷ 0,06 − 1 = "
     "140,3530% contra Yahoo 120,2565% (fator teórico, log 0,1835): +20,10 pp. Banda de um tique 14,2549 pp fora do piso: como as 4 do E10, corrige e "
     "marca subscricao_banda_maior_1pp (cenário sem_subscricoes_incertas); é a única do E17c com a marca. Regra iii 7,775% ≤ p95 17,9%. Igual à "
     "auditoria (140,352961535%). Confirmado.")
item("BR_CVM_025747|2025-03-31", "suspend",
     "E17c-06 IFCM3. Aviso 1361015 (sha256 conferido): preferência a debêntures conversíveis, 0,9273913 da 1ª série e 0,1315893 da 2ª série por ação "
     "(VN R$ 1,00), ex 17/04/2025, cessão permitida. IFCM11 (BRIFCMD01M15) e IFCM12 (BRIFCMD02M14), DIR fator 1, negociaram 17/04 a 13/05 (16 pregões "
     "cada) e fecharam a R$ 0,01 (preço mínimo) em 13/05; a ligação série-código não importa porque os dois estão no mínimo. Pontas R$ 0,12 (01/04, "
     "vol. R$ 4.857.405) e R$ 0,06 (30/06, vol. R$ 352.328); o direito IFCM1 de 31/03 é anterior à entrada. Banda 0,01 × 1,0589806 ÷ 0,12 = 8,8248 pp "
     "> 1 pp no piso (cada série sozinha: 7,73 e 1,10 pp); faixa −50,0000% a −41,1752%. Regra iii 11,77% ≤ p95 17,9%. Yahoo −50% sem ajuste; suspende. "
     "Confirmado.")
item("BR_CVM_025747|2025-06-30", "suspend",
     "E17c-07 IFCM3. Grupamento 20:1 em 31/07/2025 (ata 1395727 e aviso 1405589; marca EG e dist 104→105 na COTAHIST; ausente do suplemento B3; o "
     "Yahoo aplica a mesma razão). Subscrição ex 12/09/2025: 1,451857486 nova ação por ação no aviso 1421773, rerratificada em 14/09 para 1,120771853 "
     "a R$ 0,38 (ata 1423347, aviso 1423700, fato 1423741). IFCM1 (BRIFCMD04OR7) ainda negociava na saída: fechamento R$ 0,01 em 30/09 (mínimo). Pontas "
     "R$ 0,05 (01/07, vol. R$ 548.940) e R$ 0,20 × 0,05 ação (30/09, vol. R$ 449.281): sem direito −80,0000%; com um tique −78,8792%. Banda "
     "0,01 × 0,05 × 1,120771853 ÷ 0,05 = 1,1208 pp > 1 pp no piso (1,45 pp com a proporção inicial; 22,4 pp na fórmula literal sem ações acumuladas): "
     "suspende em qualquer leitura documentada. Regra iii 3,86% ≤ p95 ~19-21%. Confirmado.")
item("BR_CVM_025747|2025-09-30", "manter",
     "E17c-08 IFCM3. Grupamento 20:1 em 07/11/2025 (suplemento B3 fator 0,05; aviso 1441399). Subscrição ex 12/11/2025: 0,015248780 nova ação por ação "
     "grupada a R$ 3,00 (avisos 1436616 e 1437823; 1,524878067% no suplemento B3). IFCM1 (BRIFCMD05OR4) negociou 12/11 a 09/12 (19 pregões, 1.374 "
     "negócios), último fechamento R$ 0,04 (fora do piso). Pontas R$ 0,20 (01/10) e R$ 1,17 (02/01/2026). Recálculo (0,05 × 1,17 + 0,05 × 0,01524878 × "
     "0,04) ÷ 0,20 − 1 = −70,7348% contra Yahoo −70,7500% (+0,015 pp). Banda 0,0038 pp; regra iii 0,006%. Mantém, rótulo concordante. Confirmado.")
item("BR_CVM_025747|2025-12-31", "manter",
     "E17c-09 IFCM3. Duas subscrições: ex 16/01/2026, 0,079192354 por ação a R$ 1,22 (aviso 1466878; 7,9192354% no suplemento B3), IFCM1 BRIFCMD06OR2 "
     "último fechamento R$ 0,01 em 11/02 (mínimo, banda 0,0677 pp ≤ 1 pp: o tique vale); ex 27/03/2026, 0,047876656 a R$ 0,76 (aviso 1493337; 4,787665682% "
     "na B3), IFCM1 BRIFCMD07OR0 fechando R$ 0,25 na saída (269 negócios). Pontas R$ 1,17 (02/01) e R$ 0,88 (31/03). Recálculo (0,88 + 0,079192354 × "
     "0,01 + 0,047876656 × 0,25) ÷ 1,17 − 1 = −23,6956% contra Yahoo −24,0635% (+0,37 pp). Regra iii 0,09% e 0,05%. Mantém, rótulo concordante. "
     "Confirmado.")
item("BR_CVM_026123|2024-03-31", "manter",
     "E17c-10 ONCO3. Aviso 1241938 (sha256 conferido): 0,22700391 nova ação por ação a R$ 13,00, ex 28/05/2024, cessão permitida; sem bônus. ONCO1 "
     "(BRONCOD01OR1) negociou 28/05 a 21/06 (18 pregões, 4.944 negócios), último fechamento R$ 0,01 (mínimo; banda 0,0266 pp ≤ 1 pp, o tique vale). "
     "Pontas R$ 8,52 (01/04) e R$ 5,93 (01/07); sem provento B3. Recálculo (5,93 + 0,0022700391) ÷ 8,52 − 1 = −30,3724% contra Yahoo −30,3991% "
     "(+0,027 pp). Regra iii 0,024% ≤ p95 7,1%. Mantém, rótulo concordante. Confirmado.")
item("BR_CVM_026123|2025-09-30", "documental",
     "E17c-11 ONCO3. Aviso 1430840 (sha256 conferido): 1,03089458391 nova ação por ação a R$ 3,00 (103,08945839% no suplemento B3), ex 09/10/2025; bônus "
     "de subscrição 'como vantagem adicional aos subscritores' (fica fora). ONCO1 (BRONCOD02OR9) negociou 09/10 a 04/11 (19 pregões, 25.168 negócios; "
     "359 no último), fechamento R$ 0,01 em 04/11 (mínimo; banda 0,3032 pp ≤ 1 pp, o tique vale como preço). Pontas R$ 3,40 (01/10, vol. R$ 23.468.914) "
     "e R$ 2,72 (02/01/2026, vol. R$ 13.148.615); sem provento B3. Recálculo (2,72 + 1,03089458391 × 0,01) ÷ 3,40 − 1 = −19,6968% contra Yahoo "
     "−16,8744% (fator teórico, log 0,0383): −2,82 pp, documental. Regra iii 0,318% ≤ p95 13,2%. Igual à auditoria (−19,696795711%). Confirmado.")

parecer = (
    "Nenhuma das 11 decisões foi refutada: 11 confirmadas, sem mudança de valor ou de decisão (sem correcoes_verificadas.csv). Decisões finais: 3 "
    "documental (CVCB3 2023-03-31 17,7852%; IFCM3 2024-12-31 140,3530%; ONCO3 2025-09-30 −19,6968%), 4 suspend (VIVR3 2013-06-30, VVEO3 2026-06-30, "
    "IFCM3 2025-03-31 e 2025-06-30: direito no preço mínimo com banda de um tique de 1,38, 4,37, 8,82 e 1,12 pp) e 4 manter com rótulo concordante "
    "(JALL3 2023-06-30 +0,73 pp, IFCM3 2025-09-30 +0,02 pp, IFCM3 2025-12-31 +0,37 pp, ONCO3 2024-03-31 +0,03 pp). Recalculei as 11 janelas por conta "
    "própria, sem usar decidir.py: pontas brutas e volumes da COTAHIST à vista v11 (sha256 dos anos conferido contra o manifesto), direitos (código, ISIN, "
    "fator de cotação, último pregão até a saída, negócios), proventos e grupamentos dos suplementos B3 (sha256 conferido contra o manifesto da coleta) "
    "e o retorno do Yahoo da formação v11 sem correções (igual ao decisoes.csv). Os 45 arquivos de fontes/ conferem com fontes.json em sha256 e tamanho; "
    "re-extraí os textos com pdftotext e achei em cada aviso/ata a proporção, o dia ex, a cessão e, quando há, o bônus só para subscritores. As "
    "proporções que a B3 registra (JALL, VVEO, ONCO 2025, IFCM 11/2025, 01/2026 e 03/2026) batem com os avisos. A regra iii passa em todos os eventos "
    "com folga (meu p95 difere do coletor em até ~2 pp pela definição de dia limpo, sem efeito). Nenhuma outra mudança de distribuição sem valor nas "
    "janelas. Os valores da auditoria independente se reproduzem (CVCB3, IFCM3 2024-12, ONCO3 2025-09; VVEO3 suspensa com teto 17,2287%). O "
    "correcoes.csv passa em apply_return_corrections(strict=True) sobre a formação v11 sem correções: 7 aplicadas, documentais iguais ao proposto e "
    "observed, suspensas sem retorno (suspended_by_review), return_original = Yahoo, 17.682 demais janelas inalteradas; junto com as 307 da v11, 314 "
    "aplicadas sem chave repetida. IFCM3 2024-12-31 é a única correção com banda acima de 1 pp (subscricao_banda_maior_1pp).")
lacunas = [
    "CVCB3 2023-03-31: a série B3 é contínua na janela (segmento 2, a mudança de distribuição de 29/06 não é quebra), então b3_series daria o mesmo "
    "17,7852% do precedente E16-13; mantive o tipo documental do coletor (mesmos preços e volumes; muda só a fonte de preço registrada).",
    "ONCO3 2025-09-30 (e, entre os mantidos, IFCM3 2025-12-31 e ONCO3 2024-03-31): direito no preço mínimo com banda até 1 pp, aceito pela regra. A "
    "ressalva (b) da verificação do E10 sugeria pôr esses casos no cenário sem_subscricoes_incertas; a v11 não pôs os 9 análogos do E10 (OIBR3 2018 etc. "
    "têm direito_no_piso=false), e o E17c segue a v11: só IFCM3 2024-12-31 entra no cenário. Decisão do usuário, não erro.",
    "IFCM3 2024-12-31: valor documental com banda de 14,25 pp (direito com um só pregão na janela, o da saída, fechando na mínima do dia). O preço "
    "R$ 0,04 coincide com o valor intrínseco (0,11 − 0,07), mas a sensibilidade é grande; fica marcado para o cenário sem_subscricoes_incertas.",
    "IFCM3 2025-06-30: a suspensão vale com a proporção rerratificada (1,12 pp) e com a inicial (1,45 pp); só uma proporção ≤ 1,0 a mudaria, e nenhum "
    "documento diz isso.",
    "Direitos a debêntures (VIVR11, IFCM11, IFCM12): unidade de uma debênture por direito (fator 1 na COTAHIST), como no precedente SEQL3; os três "
    "fecham no mínimo, então a ligação série-código não muda a decisão.",
    "Não abri a cópia do fato relevante da CVC no site de RI usada pela auditoria; conferi o do RAD/CVM (1113621), que tem o trecho da prioridade "
    "intransferível.",
]
out = {"tema": "E17c", "verificador": "independente", "data": "2026-10-04", "itens": I, "parecer": parecer, "lacunas": lacunas}
(EV / "verificacao.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(I), [(i["id"], i["decisao_final"], i["valor_final"], i["rotulo_final"]) for i in I])
