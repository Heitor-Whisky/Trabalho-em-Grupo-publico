import json, os
import pandas as pd
R = r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
E = os.path.join(R, r"data\audits\revisao_v11_20261004\evidencias\E16_janelas_novas_divergentes")
c = pd.read_csv(os.path.join(E, "correcoes.csv"))
dec = pd.read_csv(os.path.join(E, "decisoes.csv"))
COLS = ["company_id", "formation_date", "entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume",
        "entry_segment", "exit_segment", "return", "provider_symbol"]


def vf(cid, fd):
    r = c[(c.company_id == cid) & (c.formation_date == fd)]
    assert len(r) == 1
    r = r.iloc[0]
    out = {}
    for k in COLS:
        v = r[k]
        if k in ("entry_volume", "exit_volume", "entry_segment", "exit_segment"):
            out[k] = int(v)
        elif k in ("entry_adjusted", "exit_adjusted", "return"):
            out[k] = float(v)
        else:
            out[k] = str(v)
    return out


PONTAS = "Pontas, provider_symbol e retorno do Yahoo iguais aos de resultado_sem_correcoes/retornos_formacao.parquet (uma linha por chave)."
B3OK = ("Linha de correcoes.csv (= correcoes.parquet) igual à série B3 nas pontas (adjusted_close, volume e segmento; segmento único, "
        "sem quebra na janela); recálculo independente pela COTAHIST bruta")
M = {
"E16-01": ("confirmado", "b3_series", f"Barra parada do Yahoo na entrada. O LUPA3.SA fica em 13475,455 (= R$ 7,97, fechamento de 21/10/2011 no k = 0,000591 da saída) com volume 0 de 26/10/2011 a 08/02/2012, enquanto a COTAHIST negocia todo dia (BDI 02, dist 102 constante): em 02/01/2012, R$ 4,56 com 439.700 ações. Sem provento, marca ou registro B3 na janela. A regra da v9 corrige (mecânica e estrita), e a conferência das pontas também: consenso. {B3OK}: 5,10/4,56 − 1 = 11,8421% (dif. 8e−16). A janela anterior (LUPA3 2011-09-30) já foi corrigida na v9 com a mesma saída oficial, e a cadeia fica coerente. {PONTAS}"),
"E16-02": ("confirmado", "b3_series", f"Ata do CA 362070 (sha256 conferido): um único JCP de R$ 17.010.000, ou R$ 0,190493 por PN, posição 27/12/2012, ex 28/12/2012. A B3 tem um só registro PN de 0,190493 (com 27/12/2012). O fator do Yahoo em 28/12 (1,050004 sobre o pré-ex de 8,00) equivale a R$ 0,381, o dobro. Série B3 = aviso. {B3OK} com o JCP reinvestido no ex: (8,00/7,60) × 8,00/(8,00 − 0,190493) − 1 = 7,8308% (dif. 3e−16). Pontas compatíveis (k = 1). {PONTAS}"),
"E16-03": ("confirmado", "b3_series", f"Aviso 354867 e ata 357714: dividendo de R$ 0,288 por ação, inscritos em 06/11/2012, ex 07/11/2012 (COTAHIST dist 127→128, marca D). B3 0,288. O Yahoo omite: o fator ajustado fica constante, e o fechamento de 06/11 cai para 4,97 × 3 = 14,91 (≈ 15,20 − 0,288) contra 15,20 oficiais. {B3OK}: (16,43/13,90) × 15,20/(15,20 − 0,288) − 1 = 20,4843% (dif. 5e−16). {PONTAS}"),
"E16-04": ("confirmado", "b3_series", f"Ata 361207 e aviso 361228 (.doc, texto lido): dividendos de R$ 0,833 + JCP de R$ 0,075 = R$ 0,908 bruto por ação, data base 14/12/2012, ex 17/12/2012. B3 (recuperadas) 0,833 + 0,075. O fator do Yahoo (1,030005 sobre o pré-ex de 22,74) equivale a R$ 0,662, 0,73 do valor. {B3OK}: (22,19/23,68) × 22,74/(22,74 − 0,908) − 1 = −2,3949% (dif. 2e−16). Pontas compatíveis (k = 1,028277 constante). {PONTAS}"),
"E16-05": ("confirmado", "b3_series", f"Barra do Yahoo fora do nível na saída (01/07/2013): 2765,91 × k mediano 0,0010358 = R$ 2,865, fora da grade de tique. A abertura e a máxima do Yahoo também divergem (2,955 e 2,97 contra 2,89 e 2,91 na COTAHIST). O fechamento oficial é R$ 2,91, com 7.103.600 ações e bid/ask 2,91/2,92. Nos demais pregões, o k fica em 0,001036, e a razão de volume é constante. Desvio de −1,56% contra o limite de 0,64%. Sem evento na janela. A regra da v9 corrige: consenso. {B3OK}: 2,91/3,95 − 1 = −26,3291%. {PONTAS}"),
"E16-06": ("confirmado", "b3_series", f"Ata do CA 397729: JCP de R$ 0,1183 bruto por PN, posição 23/10/2013, ex 24/10/2013 (COTAHIST dist 121→122, marca J). B3 PN 0,1183. O Yahoo omite: fator constante, com o fechamento de 23/10 rebaixado para 1,841071 × 5,6 = 10,31 (≈ 10,43 − 0,1183) contra 10,43 oficiais. {B3OK} (segmento 1 nas duas pontas): (10,03/10,39) × 10,43/(10,43 − 0,1183) − 1 = −2,3574% (dif. 3e−16). {PONTAS}"),
"E16-07": ("confirmado", "b3_series", f"Barra parada do Yahoo na saída (02/01/2015): HOOT4.SA 4,2 (= R$ 0,42) com volume 0, contra negócio oficial de R$ 0,41 (5.000 ações, bid/ask 0,41/0,42). Correção textual do achado, sem efeito no valor: o Yahoo repete o fechamento de 30/12/2014 (4,2, volume 21.000), e não o de 18/12/2014. Nos pregões com negócio nas duas fontes, k = 0,1 exato (p95 = 0, limite 0,5%), e o desvio é de 2,41%. Sem evento na janela. A regra da v9 corrige: consenso. {B3OK}: 0,41/0,53 − 1 = −22,6415%. {PONTAS}"),
"E16-08": ("confirmado", "b3_series", f"Barra parada do Yahoo na entrada (01/10/2014): LUPA3.SA em 2599,83 com volume 0 de 23/07 a 04/11/2014, o que equivale a R$ 0,58 no k de 0,000223 após 05/11. Na COTAHIST, R$ 0,14 com 21.773.400 ações. A subscrição (marca S, dist 103→104) é de 23/07/2014, antes da entrada; na janela, a dist fica em 104, sem marca nem registro B3. A regra da v9 corrige: consenso. {B3OK} (segmento 2): 0,07/0,14 − 1 = −50,0000%. As duas pontas estão em BDI 58, e o alerta bdi58_na_janela continua (precedente do E04). A janela anterior (LUPA3 2014-06-30) segue suspensa pelo E04/E10. {PONTAS}"),
"E16-09": ("confirmado", "b3_series", f"Extensão coerente: a decisão fica. É a mesma barra parada do E16-07, agora na entrada (02/01/2015): Yahoo R$ 0,42 com volume 0 contra R$ 0,41 oficiais com negócio. Dois fatos tornam a conferência das pontas decisiva, e não inferencial. (a) Nos pregões com negócio nas duas fontes, k = 0,1 exato (p95 = 0): os 2,41% são impressão parada, não ruído; o padrão do papel é o Yahoo repetir o fechamento anterior com volume 0 sempre que a COTAHIST tem negócio pequeno (06/10, 13-14/10, 14/11, 15-17/12/2014 etc.). (b) Coerência da cadeia: o E16-07 usa R$ 0,41 na saída em 02/01/2015; manter R$ 0,42 na entrada daqui embutiria +2,4% espúrio entre as duas janelas. Há precedente no E03b (RADL3 2013 e MOVI3 2019, corrigidas por preço de ponta). A regra da v9 fica inconclusiva só porque a entrada está fora de (entrada, saída]. {B3OK}: 0,39/0,41 − 1 = −4,8780%. {PONTAS}"),
"E16-10": ("confirmado", "manter", "Manutenção sustentada pela regra. A única diferença é a saída (31/03/2016): Yahoo 111.940.296 × 4,02e−8 = R$ 4,50 (na grade e dentro de mínima/máxima 4,26–4,64) contra R$ 4,52 oficiais (296.700 ações, bid 4,50). Desvio de −0,443%, abaixo do piso de 0,5%. O Yahoo tem volume 0 em toda a janela (base k nos pregões COTAHIST, p95 = 0), e a barra não é parada. Registro para auditoria: o k fica exatamente em 4,02e−8 nos outros 59 pregões, então o desvio em relação ao oficial é identificado, mas o piso o absorve; em abril de 2016, fora da janela, o Yahoo tem desvios de −1,2% a +0,9%. Alternativa B3 = 4,52/1,65 − 1 = 173,94% (+1,21 pp; 0,44% em log). Sem efeito de cadeia, porque a janela seguinte entra em 01/04, onde o k é exato. Sem evento na janela. Entrada e saída e PDGR3.SA iguais às da formação. Fica o alerta divergencia_1_5pp."),
"E16-11": ("confirmado", "b3_series", f"Extensão coerente: a decisão fica. Barra parada do Yahoo na saída (30/06/2016): R$ 11,49 (o fechamento de 29/06) com volume 0, contra negócio oficial de R$ 11,30 (500 ações). Nos pregões com negócio nas duas fontes, o k fica em 1,000224 exato (p95 = 0); o desvio de 1,67% é impressão parada. O papel repete o padrão: o Yahoo com volume 0 e fechamento anterior sempre que a COTAHIST tem lote pequeno (01/04, 27/04, 03/05, 24 e 27/05, 02/06). A entrada (01/04/2016) também é barra parada do Yahoo (10,6676 contra 10,68, −0,09%, dentro do piso), e a série B3 usa o fechamento oficial nas duas pontas. O dividendo de R$ 0,02 (aviso 513022: com 25/04, ex 26/04/2016; COTAHIST dist 110→111 em 27/04, primeiro negócio) confere na B3 e no Yahoo e não explica nada da diferença. {B3OK}: (11,30/10,68) × 12,50/(12,50 − 0,02) − 1 = 5,9748%. A regra da v9 fica inconclusiva pelo ruído das barras de volume 0, que o p95 da conferência exclui. {PONTAS}"),
"E16-12": ("confirmado", "documental", f"Fato relevante 1007260 e aviso 1007264 (sha256 conferidos): subscrição privada de 28,3749772539% sobre a posição de 16/08/2022, a R$ 5,01, ex 17/08/2022, com direito negociável (cessão permitida). A COTAHIST muda a dist 100→101 sem marca ex, e o suplemento B3 não tem esse registro, por isso a série B3 ignora o direito (16,09%). O Yahoo embute fator de 1,0647 em 17/08 (23,84%). Portões do E10 reproduzidos: IFCM1 (BRIFCMD01OR3, BDI 10) com 18 pregões e 14.340.100 direitos de 17/08 a 12/09/2022, antes da saída; último fechamento R$ 0,50 em 12/09, longe do piso; tique × proporção / véspera (6,99) = 0,041% contra p95 ≈ 9% (bruto de 9,5%; o coletor dá 9,12% para o anormal); banda de um tique de 0,058 pp; nenhuma outra quebra. Com o Yahoo a 4,86 pp do reconstruído, a tabela do E10 manda corrigir. Recálculo: (5,70 + 0,283749772539 × 0,50)/4,91 − 1 = 18,9791% (dif. 3e−17); entrada e saída brutas da COTAHIST, volumes 668.600/821.600. {PONTAS}"),
"E16-13": ("confirmado", "b3_series", f"Extensão coerente: a decisão fica b3_series, sem suspender. O caminho literal existe no código do E10 (reconstruir.py: prioridade_sem_direito_negociavel → direito_observado = False → não reconstruível → suspender se o Yahoo embute fator teórico). Ele nunca foi exercido na v9, porque nenhum registro PRIORIDADE SUBS caiu numa janela. A extensão não é ad hoc. A convenção do E10 é sem capital novo (vende-se o direito). Na oferta 1170249/1170251/1174038 há exclusão do direito de preferência, prioridade (cortes em 05/12/2023, limite ≥ 0,484076 ação nova por ação) e 'Não será admitida a negociação ou cessão, total ou parcial, dos Direitos de Prioridade'. Não há direito a vender. O retorno de quem não põe capital novo é exatamente o caminho bruto do preço, e não um valor desconhecido entre o bruto e o bruto mais o direito. A suspensão serve para valores desconhecidos, e aqui nada é desconhecido. A COTAHIST mantém a dist 101 em toda a janela, sem marca. O suplemento B3 não tem registro, mas é incompleto (também não traz a subscrição de 08/2022), então a evidência forte é a dist da COTAHIST. O Yahoo aplica 1,66% em 06/12. O que fica de fora, por desenho: o subscritor pagou R$ 1,60 com o papel entre 1,53 e 1,69 e recebeu 1/3 de bônus IFCM11 (R$ 0,22 a 0,28 a partir de 18/12), algo como R$ 0,04 por ação antiga (≈ 2,5% de 1,63), próximo do fator do Yahoo. A regra da v9 corrige (fator do Yahoo sem evento): consenso. Sugere-se o alerta prioridade_intransferivel_sem_ativo para rastrear o precedente. {B3OK}: 1,73/1,38 − 1 = 25,3623%. {PONTAS}"),
"E16-14": ("confirmado", "b3_series", f"Barra do Yahoo fora do nível na saída (30/09/2025): 3,195166 = 3,32/1,03907, fora da grade de tique, contra R$ 3,32 oficiais (6.056.300 ações). O Yahoo escala os pregões de 30/09 a 08/10/2025 por 1/1,03907, com o volume multiplicado pelo mesmo fator. É o fator da subscrição (suplemento B3 SUBSCRICAO de 103,08945839% a R$ 3,00, com 08/10, ex 09/10/2025; COTAHIST dist 101→102 e marca S em 09/10), aplicado sete pregões antes. O ex cai depois da saída, e a janela não tem evento: segmento 1 sem quebra. A regra da v9 corrige: consenso. {B3OK}: 3,32/5,20 − 1 = −36,1538%. {PONTAS}"),
"E16-15": ("confirmado", "documental", f"Reconstrução coerente com a convenção documental do E03b. Avisos 1453789/1453796 (dividendo de R$ 0,042480334, com 11/12, ex 12/12/2025) e 1462001 (R$ 200 mi = R$ 0,566404454 por ação, com 29/12, ex 30/12/2025, seis parcelas nominais de 2026 a 2028 sem atualização; as bonificadas não recebem). Ata e aviso reapresentados 1462202/1462077: bonificação de 10,229824%, igual ao fator da B3. A B3 tem seis registros (2 × 0,077880612, 2 × 0,092040724, 2 × 0,113280891), que somam 0,566404454: são parcelas (regra 2 do E04), e a série contou cada valor uma vez (0,283202). O Yahoo aplica 1,123001/1,10229824, isto é, R$ 0,6243 por ação antiga, pagando também as bonificadas. Nenhuma fonte confere. Mesma convenção do E03b: bonificadas sem provento como CMIG3 2013 e EZTC3 2015; valor declarado sem desconto como PMAM3 2016. (4,89 × 1,10229824 + 0,042480334 + 0,566404454)/4,55 − 1 = 31,8489% (dif. 0). Sensibilidades: a primeira versão de 10,488971% (= 37.037.037/353.104.568 ex-tesouraria) daria 32,13% (+0,28 pp), mas a reapresentada (base com tesouraria) é a operante e bate com a B3; com reinvestimento no ex daria 31,73%. {PONTAS}"),
"E16-16": ("confirmado", "b3_series", f"Barra parada do Yahoo na entrada (01/10/2025, primeiro pregão do WDCN3): o Yahoo repete R$ 3,62, o fechamento do LVTC3 em 30/09 (21.100 ações), com volume 0. A COTAHIST registra R$ 3,69 no WDCN3 (8.300 ações, 41 negócios). A junção de linhagem LVTC3→WDCN3 em 01/10/2025 não tem evento: B3 sem registro e preço contínuo. Nos demais pregões, k = 1. A regra da v9 corrige: consenso. {B3OK}: 2,62/3,69 − 1 = −28,9973%. A janela anterior sai em 30/09, e não em 01/10, então a cadeia não é afetada. {PONTAS}"),
"E16-17": ("confirmado", "manter", "Manutenção sustentada: Yahoo confirmado. O fato relevante 1459160, reapresentado em 1459677 (que só muda a 3ª parcela de 0,341323 para 0,341322), e a RCA 1462725 dão R$ 300 mi = R$ 1,023968 por ação, com 08/01, ex 09/01/2026, em três parcelas anuais de 2026 a 2028 sem atualização. A B3 tem os três registros (0,341323 ×2 e 0,341322), e a série somou 0,682645, contando as duas parcelas iguais como uma. O fator do Yahoo (1,10254 sobre 11,01) equivale a R$ 1,023969: |dif|/pré-ex = 8,4e−8 ≤ 1e−4. Só o Yahoo confere. Pontas iguais à COTAHIST (k = 1), sem outro evento. Yahoo = (14,03/11,01) × 11,01/(11,01 − 1,023968) − 1 = 40,4962%. Sensibilidade de convenção: sem reinvestimento (documental) daria 36,73% (−3,77 pp), porque o provento é 9,3% do preço e é reinvestido num papel que sobe até a saída; série B3, 35,85%. Sem linha em correcoes.csv; o alerta passa a yahoo_confirmado."),
}

itens = []
for _, d in dec.iterrows():
    ver, decf, mot = M[d.id]
    if decf in ("b3_series", "documental"):
        val = vf(d.company_id, d.formation_date)
        assert val["provider_symbol"] == d.provider_symbol
        assert c[(c.company_id == d.company_id) & (c.formation_date == d.formation_date)].iloc[0].correction_type == decf
    elif d.id == "E16-10":
        val = ("manter o Yahoo: retorno 172,7273% (1.7272726741157025), PDGR3.SA, entrada 2016-01-04, saída 2016-03-31; "
               "sem linha em correcoes.csv; alerta divergencia_1_5pp. Alternativa B3 173,9394%.")
    else:
        val = ("manter o Yahoo: retorno 40,4962% (0.40496244119220837), RECV3.SA, entrada 2026-01-02, saída 2026-03-31; "
               "sem linha em correcoes.csv; alerta yahoo_confirmado. Alternativas: documental sem reinvestimento 36,7300%; série B3 35,8528%.")
    itens.append({"id": f"{d.company_id}|{d.formation_date}", "veredito": ver, "decisao_final": decf, "valor_final": val,
                  "motivo": f"{d.id} {d.ticker}. " + mot})

lacunas = [
    "Verificação independente (consenso da v9): esta verificação é a independente que o E16 não tinha. Nas 9 janelas com decisão mecânica corrigir_para_b3 (E16-01, 05, 07, 08, 12, 13, 14, 15 e 16), o consenso está atendido; nas 12 e 15 a correção é documental, mas a regra da v9 também aponta erro do Yahoo. Nas 8 inconclusivas (02, 03, 04, 06, 09, 10, 11 e 17), a decisão repousa em documento ou na conferência das pontas, aqui reproduzidos de forma independente.",
    "Precedentes novos para o plano registrar: (i) conferência das pontas decidindo sozinha uma barra parada do Yahoo (volume 0 contra negócio na COTAHIST, com k exato nos pregões negociados nas duas fontes), E16-09 e E16-11; (ii) oferta com prioridade intransferível tratada como sem ativo distribuído (b3_series), contra a leitura literal do código do E10 (prioridade_sem_direito_negociavel → suspender), E16-13. Sugere-se o alerta prioridade_intransferivel_sem_ativo. Pela leitura literal, a E16-13 sairia da base.",
    "Achado da E16-07 (decisoes.csv e resultado.json): o Yahoo repete o fechamento de 30/12/2014, e não o de 18/12/2014. É só texto, sem efeito no valor.",
    "Convenções misturadas (herdado do E03b): b3_series e o Yahoo mantido reinvestem o provento no ex; a documental não reinveste. Na RECV3 2025-12-31 isso vale 3,77 pp (40,50% contra 36,73%), porque o provento é de 9,3% do preço; na FIQE3, 0,12 pp. Nas duas, os proventos são pagos de 2026 a 2028 e entram pelo valor nominal declarado, sem desconto (PMAM3 2016).",
    "PDGR3 2015-12-31: o piso de 0,5% absorve um desvio identificado de −0,443% na saída (k exato nos outros 59 pregões). A alternativa B3 (173,94%) fica registrada.",
    "Unidade de volume: as linhas documentais do E16 gravam quantidade de ações (como o E03b e as b3_series); o E10 grava volume financeiro. Não afeta o teste de volume positivo da formação; um filtro de liquidez teria de harmonizar.",
    "Fora do escopo do E16: janelas novas da v11 com subscrição e quebra da série B3 (sem_comparacao_b3_quebra), como a ONCO3 2025-09-30 (subscrição de 103,09% a R$ 3,00, ex 09/10/2025; o Yahoo embute ≈ 3,9% e escala 30/09–08/10) e as da IFCM3 em 2025–2026. O E10 só cobriu janelas da v9 e o E16 só as comparáveis; convém confirmar se algum tema as cobre.",
    "Série B3 errada fora destas janelas (já nas pendências do E16): parcelas repetidas da FIQE3 e da RECV3 subcontadas; subscrição da IFCM3 de 17/08/2022 sem ajuste, porque o suplemento B3 não tem o registro. Janelas que usem a série B3 nesses pregões herdam o erro.",
    "LUPA3 2014-09-30: as duas pontas estão em BDI 58. O alerta bdi58_na_janela continua (precedente do E04).",
]
nb = sum(1 for i in itens if i["decisao_final"] == "b3_series")
nd = sum(1 for i in itens if i["decisao_final"] == "documental")
nm = sum(1 for i in itens if i["decisao_final"] == "manter")
parecer = (
    f"Nenhuma das 17 decisões foi refutada: 17 confirmadas, sem mudança de valor. Decisões finais: {nb} b3_series, {nd} documental e {nm} manter, sem suspensão. "
    "Conferência mecânica. Os sha256 dos 27 arquivos de fontes.json conferem, sem arquivo faltando ou fora da lista, e cada fonte tem o seu texto. correcoes.csv e correcoes.parquet são idênticos: 15 linhas, sem chave repetida e sem sobreposição com correções de outros temas. Nas 17 janelas, entrada, saída, provider_symbol e retorno do Yahoo batem com resultado_sem_correcoes/retornos_formacao.parquet. "
    "Recálculo independente. Nas 13 b3_series, entry_adjusted, exit_adjusted, volumes e segmentos são os da série B3 (v9, recuperadas ou v11), com segmento único e sem quebra; o retorno pela COTAHIST bruta, com os proventos dos avisos reinvestidos no ex, bate com o CSV (|dif| ≤ 1e−15). As 2 documentais foram reconstruídas sem diferença. "
    "Causas confirmadas nos dados brutos. Barras paradas do Yahoo com volume 0: LUPA3 2011 e 2014, HOOT4 em 02/01/2015, DASA3 em 30/06/2016 e WDCN3 em 01/10/2025. Barras fora do nível: GFSA3 em 01/07/2013 e ONCO3 em 30/09/2025, esta com o fator da subscrição aplicado antes do ex. Proventos que o Yahoo dobra, omite ou aplica parcialmente, com a série B3 igual ao aviso: EUCA4, GRND3, LIGT3 e SHUL4. Subscrição pelo E10: IFCM3 2022. Fator do Yahoo sem evento: IFCM3 2023. "
    "As três extensões são coerentes, e as decisões ficam. Na HOOT4 2014-12-31 e na DASA3 2016-03-31, o k é exato nos pregões negociados nas duas fontes, a ponta é impressão parada, e a cadeia com a E16-07 exige o mesmo preço em 02/01/2015. Na IFCM3 2023, a prioridade é intransferível: não há direito a vender, e o retorno sem capital novo é o caminho bruto do preço. É o caso mais contestável, porque o código do E10 suspenderia; o precedente deve ficar registrado com um alerta. "
    "As duas manutenções se sustentam. PDGR3 fica por regra (−0,443% contra o piso de 0,5%). RECV3 fica porque o Yahoo confere com o fato relevante (R$ 1,023968) e a série B3 subconta parcelas. "
    "A FIQE3 segue a convenção documental do E03b: bonificadas sem provento e valor declarado sem desconto, com a bonificação reapresentada de 10,229824%, igual à da B3. "
    "Única correção, textual: na E16-07, a barra repete o fechamento de 30/12/2014, e não o de 18/12. Valores finais: os de correcoes.csv, sem alteração."
)
out = {"tema": "E16", "itens": itens, "lacunas": lacunas, "parecer": parecer}
p = os.path.join(E, "verificacao.json")
with open(p, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)

chk = json.load(open(p, encoding="utf-8"))
assert len(chk["itens"]) == 17 and len({i["id"] for i in chk["itens"]}) == 17
n = 0
for i in chk["itens"]:
    if isinstance(i["valor_final"], dict):
        cid, fd = i["id"].split("|")
        r = c[(c.company_id == cid) & (c.formation_date == fd)].iloc[0]
        for k in COLS:
            v = i["valor_final"][k]
            if isinstance(v, float):
                assert abs(v - float(r[k])) < 1e-12, (i["id"], k)
            else:
                assert str(v) == str(r[k]), (i["id"], k)
        n += 1
assert n == 15
print("gravado", p, nb, nd, nm)
