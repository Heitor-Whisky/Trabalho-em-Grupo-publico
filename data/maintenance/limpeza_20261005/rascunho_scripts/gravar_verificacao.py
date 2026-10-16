import csv, json
T = 'data/audits/revisao_v11_1_20261004/evidencias/E16b_janelas_refeitas'
ret = {f"{r['company_id']}|{r['formation_date']}": float(r['return']) for r in csv.DictReader(open(f'{T}/correcoes.csv', encoding='utf-8'))}

M = {}
M['BR_CVM_004820|2013-12-31'] = (
    "E16b BRKM3.SA 2013-12-31, janela 02/01/2014 (R$ 16,00; 5.800 ações) a 31/03/2014 (R$ 13,98; 500 ações), a mesma da formação v11.1 sem correções "
    "(provider_symbol BRKM3.SA, Yahoo −8,4947%, observed). Causa confirmada: o Yahoo aplica em 27/03/2014 o fator 1,047271, igual a R$ 0,606188 sobre a véspera de R$ 13,43, "
    "que é o dividendo de 2013 com ex em 10/04/2014, depois da saída. "
    "(1) Documentos (sha256 de fontes.json conferido; texto extraído por mim com PyMuPDF, sem usar textos/; 410416, 415379, 418023 e 418936 rebaixados do RAD com sha256 idêntico). "
    "O edital 415379 adia a AGO 'originalmente agendada para realizar-se no dia 26/03/2014' para 09/04/2014. Ele é datado de 25/03/2014 e tem entrega em 24/03/2014 no índice IPE, que também lista em 21/03/2014 um comunicado de 'Alteração do Calendário de Eventos' (415224; o RAD devolveu página vazia e o documento não foi aberto). "
    "Na proposta 418023 (Anexo 9-1-II), o dividendo unitário proposto é de R$ 0,606188802, a data de declaração é a AGO de 09/04/2014, e 'Não houve qualquer antecipação de dividendos ou a declaração de juros sobre capital próprio' em balanços intermediários. "
    "O aviso 418936 dá R$ 0,606188802 por ação ON, PNA ou PNB, ex a partir de 10/04/2014 e Brazilian Record Date em 09/04. A ata 427020 dá R$ 482.593.324,83 e R$ 0,606188802 por ação. "
    "(2) COTAHIST v11 (BDI 02): 'ON N1' e distribuição 110 em todos os pregões de 02/01 a 09/04/2014. Em 27/03 o fechamento sobe de 13,43 para 13,84, sem marca. 'ON ED N1' e 110→111 só em 10/04/2014. "
    "(3) Eventos B3 (eventos_b3_20261002): só os três registros DIVIDENDO de 0,606188802 (ON, PNA, PNB), com último dia com em 09/04/2014. Não há outro evento em dinheiro ou em ações da BRKM de 06/2013 a 12/2014. As outras três coletas não têm BRKM. "
    "Nos eventos vinculados da série, o único é o de 10/04/2014. "
    "Índice IPE de 01/11/2013 a 15/07/2014: nenhum outro aviso ou fato relevante de provento; o 419532 só muda o ex dos ADRs para 16/04. "
    "(4) Série B3 BRKM3.B3 (serie_b3_20261002): segmento 1 nas duas pontas, sem quebra e sem evento na janela; ajustados 9,780241116 → 8,545485675, como no CSV, com volume 5.800/500, igual à COTAHIST. "
    "(5) Recálculo próprio: 13,98/16,00 − 1 = −12,6250% (|dif| ao CSV de 1e−16). Sem provento na janela, a convenção não importa: documental = série B3. "
    "(6) A BRKM5.SA do Yahoo tem o fator (1,038799; R$ 0,606189) na data certa, 10/04/2014, o que explica o rótulo 'concordante' herdado da BRKM5. "
    "(7) apply_return_corrections(strict=True) sobre a formação v11.1 sem correções, com CSV e parquet por load_return_corrections: aplicada, return_original = Yahoo, mesmo provider_symbol, e as demais 17.686 linhas ficam inalteradas. "
    "Não tentei refutar a decisão pela disponibilidade: o aviso (09/04/2014) é posterior à saída, mas o retorno é o dos fechamentos oficiais, conhecido na saída. Decisão b3_series confirmada, sem mudança de valor.")
M['BR_CVM_004820|2014-03-31'] = (
    "E16b BRKM3.SA 2014-03-31, janela 01/04/2014 (R$ 13,49; 2.000 ações) a 30/06/2014 (R$ 11,25; 11.900 ações), a mesma da formação v11.1 (BRKM3.SA, Yahoo −16,6049%, observed). "
    "O dividendo de R$ 0,606188802 tem ex em 10/04/2014, dentro da janela, pelos mesmos documentos conferidos no item anterior: aviso 418936, ata 427020, proposta 418023 e edital 415379. "
    "Na COTAHIST, 'ON ED N1' e distribuição 110→111 em 10/04, com véspera de R$ 13,32 em 09/04. Não há outra marca nem mudança de distribuição até 30/06. "
    "Na B3, um único registro ON (com 09/04/2014; fechamento pré-ex de 13,32 no próprio registro), e nada mais da BRKM até 12/2014. "
    "Série BRKM3.B3: segmento 1, sem quebra, um único evento (10/04, R$ 0,606189, fator 1,047680 = 13,32/(13,32 − 0,606188802)); ajustados 8,245965791 → 7,204611527, como no CSV. "
    "No Yahoo, o fator fica constante (1,629743) de 27/03 a 30/06, sem provento na janela, e o retorno é o de preço puro (11,25/13,49 − 1 = −16,6049%). "
    "A barra do Yahoo de 09/04 (12,71 contra 13,32 na COTAHIST) não é ponta. "
    "Recálculo próprio pela COTAHIST, com o dividendo do aviso reinvestido no ex: (11,25/13,49) × 13,32/(13,32 − 0,606188802) − 1 = −12,6287% (|dif| ao CSV de 8e−17). "
    "A série confere com o único evento da janela, e o Yahoo, não. Pela regra do E03/E03b/E16, a decisão é b3_series. "
    "Sensibilidade pela convenção documental (soma à saída): −12,1113%. Não muda a decisão, porque o ex está no meio da janela e a convenção da base para b3_series é reinvestir. "
    "apply_return_corrections(strict=True) na formação v11.1: aplicada, com mesmo provider_symbol e mesmas datas. Decisão b3_series confirmada, sem mudança de valor.")
M['BR_CVM_002461|2013-09-30'] = (
    "E16b CLSC4.SA 2013-09-30, janela 01/10/2013 (R$ 17,82; 12.000 ações) a 02/01/2014 (R$ 15,99; 90.000 ações), a mesma da formação v11.1 sem correções (CLSC4.SA, Yahoo +4,8203%, observed). "
    "(1) Documentos (sha256 conferido; 404704 rebaixado do RAD idêntico; o 404786 o RAD devolveu como página vazia, mas o seu texto repete os termos da ata). "
    "A ata do CA 404704 e o aviso 404786 dão um único JCP de R$ 49.214.940,00, a R$ 1,20400470 por ON e R$ 1,32440517 por PN. Detentores em 30/12/2013, ações 'ex-juros sobre capital próprio' a partir de 31/12/2013. "
    "(2) COTAHIST: não há pregão em 31/12/2013. Em 02/01/2014, 'PN EX N2' e distribuição 107→108; de 03/01 em diante, 'PN EJ N2' (ex-juros, e não EDJ). "
    "A marca 'EX' de 02/01/2014 é a do primeiro pregão do ano: aparece em dezenas de papéis (BRFS3, ITUB3/4, VIVT3/4, SANB3/4, RENT3…), seguida da marca específica de cada um. "
    "(3) Eventos B3: um só JCP PN de 1,32440517 (último dia com 30/12/2013, pré-ex 18,40) e um ON de 1,2040047. O seguinte é o dividendo de 0,20086818, com data com em 30/04/2014, fora da janela. "
    "Não há evento em dinheiro nem em ações de 01/10/2013 a 29/12/2013, e proventos_repetidos.csv não tem registro da CLSC4 em 2013. "
    "Índice IPE de 01/09/2013 a 28/02/2014: o único aviso de provento é o de 13/12/2013; não há fato relevante, e a AGE de 06/12/2013 é reforma estatutária. "
    "(4) Série CLSC4.B3 (serie_b3_20261002): segmento 0, sem quebra, um único evento (02/01/2014, fator 18,40/(18,40 − 1,32440517) = 1,077561); ajustados 10,130582127 → 9,795286598, como no CSV. "
    "(5) O Yahoo aplica em 02/01/2014 o fator 1,168166, igual a R$ 2,648810 = 2 × 1,32440517. Na CLSC3.SA, aplica R$ 2,408009 = 2 × 1,20400470. A duplicação é do Yahoo, nas duas classes, e não um segundo JCP. "
    "(6) Recálculo próprio: (15,99/17,82) × 18,40/(18,40 − 1,32440517) − 1 = −3,3097% (|dif| ao CSV de 2e−16). "
    "(7) Convenção, com ex na própria saída: quem tinha a ação em 30/12 recebe o JCP, e o fechamento de saída já é ex, então o provento entra na janela uma vez. "
    "O E03b fixou b3_series quando a série confere, mesmo com ex na saída: LEVE3 2012-09-30 (ex 02/01/2013), MOVI3 2019-06-30 (ex 30/09/2019) e CLSC4 2021-12-31 (ex 31/03/2022). Só a CLSC4 2023-06-30 ficou documental, porque a série errou. "
    "O E16-02 (EUCA4: JCP único que o Yahoo dobra) também ficou b3_series. "
    "Sensibilidade: pela convenção documental (soma à saída, que aqui coincide com o retorno exato do pregão ex, (P_ex + D)/P_pré), o retorno seria −2,8372% (+0,47 pp). "
    "A diferença é só o fator P/(P − D) aplicado no pregão de saída, e o precedente desempata a favor da série. "
    "(8) A janela seguinte (2013-12-31) entra em 02/01/2014, já ex: Yahoo = B3 = 3,1895%, sem dupla contagem. "
    "apply_return_corrections(strict=True) na formação v11.1: aplicada, com mesmo provider_symbol; nenhuma chave em comum com as 307 da v11 nem com E17a/b/c ou E19. "
    "Decisão b3_series confirmada, sem mudança de valor.")

ordem = ['BR_CVM_004820|2013-12-31', 'BR_CVM_004820|2014-03-31', 'BR_CVM_002461|2013-09-30']
out = {"tema": "E16b", "verificador": "independente", "data": "2026-10-04",
       "itens": [{"id": k, "veredito": "confirmado", "decisao_final": "b3_series", "valor_final": {"return": ret[k]},
                  "rotulo_final": "corrigido_para_b3", "motivo": M[k]} for k in ordem]}
assert set(ret) == set(ordem)
with open(f'{T}/verificacao.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
    f.write('\n')
print({k: ret[k] for k in ordem})
