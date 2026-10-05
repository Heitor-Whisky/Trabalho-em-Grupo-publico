import json
from collections import Counter
import pandas as pd

E = 'data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/'
res = json.load(open(E + 'resultado.json', encoding='utf-8'))
opa = pd.read_csv(E + 'opa.csv', dtype=str).set_index(['company_id', 'formation_date'])
det = pd.read_csv(E + 'opa_detalhe.csv', dtype=str).set_index(['company_id', 'formation_date'])


def s(x):
    return x if isinstance(x, str) else None


def linha(cid, fd, extra=None):
    r = opa.loc[(cid, fd)]
    d = det.loc[(cid, fd)]
    o = dict(company_id=cid, formation_date=fd, provider_symbol=r['provider_symbol'], entry=r['entry'],
             exit=r['exit'], entry_adjusted=float(r['entry_adjusted']),
             exit_adjusted=(float(r['exit_adjusted']) if s(r['exit_adjusted']) else None),
             entry_volume=float(r['entry_volume']), ramo=d['ramo'], leilao=d['leilao'],
             settlement_date=s(r['settlement_date']))
    if o['exit_adjusted'] is not None:
        o['retorno'] = round(o['exit_adjusted'] / o['entry_adjusted'] - 1, 6)
        o['retorno_conhecido_em'] = r['exit']
    if extra:
        o.update(extra)
    return o


V = {}

# ---------------- OPA incluídas (confirmadas)
V['E08-009539-2026-03-31'] = ('confirmado', 'incluir', linha('BR_CVM_009539', '2026-03-31'),
    'Edital item 4.1: R$ 8,75 + SELIC de 01/04/2026 até a liquidação. O FR de 22/04/2026 fixa R$ 8,84, e o FR de 27/04/2026 confirma 8,84 por ON/PN (total R$ 214.420.706,24 = 24.255.736 x 8,84). Leilão em 24/04 e liquidação em 28/04, dentro da janela. Entrada em 01/04, antes do leilão (R1). COTAHIST: fechamento 8,69, 41 negócios, R$ 156.289; dist_number 49 constante. Sem provento no IPE na janela.')
V['E08-014176-2019-09-30'] = ('confirmado', 'incluir', linha('BR_CVM_014176', '2019-09-30'),
    'FR de 21/11/2019: preço unitário R$ 49,39, liquidação em 25/11/2019, dentro da janela. Entrada em 01/10, antes do leilão de 21/11 (R1). COTAHIST: fechamento 48,58, R$ 621.619; dist_number 131 constante até o último pregão (26/11). Sem aviso de provento no IPE.')
V['E08-015539-2026-03-31'] = ('confirmado', 'incluir', linha('BR_CVM_015539', '2026-03-31'),
    'Edital item 3.2: R$ 32,50 + SELIC, menos proventos com data ex 02/01/2026 (antes da entrada), atualizado até a liquidação em 24/04/2026 (10º dia útil, item 6.1.1). FR de 09/04/2026: R$ 33,77 por ação. Entrada em 01/04, antes do leilão de 09/04 (R1), com tempo para habilitação. O JCP declarado em 28/04/2026 é posterior ao leilão e não cabe a quem vendeu. COTAHIST: 33,36, R$ 241,4 mi; dist_number constante.')
V['E08-017892-2025-09-30'] = ('confirmado', 'incluir', linha('BR_CVM_017892', '2025-09-30'),
    'Ramo R2 correto: o leilão de 11/09/2025 foi antes da entrada em 01/10. O FR de 11/09 é um PDF só com imagem (texto vazio), mas o preço de 14,38 e a liquidação em 16/09/2025 aparecem no FR de 27/11/2025, que aprova o resgate compulsório a 14,38 + SELIC desde 16/09. O aviso de 08/12/2025 informa R$ 14,89 pagos em 12/12/2025, dentro da janela. A negociação terminou em 03/10/2025 com a conversão de registro (FR de 03/10); o último pregão foi em 02/10. Sem provento no IPE no intervalo.')
V['E08-019763-2023-06-30'] = ('confirmado', 'incluir', linha('BR_CVM_019763', '2023-06-30'),
    'FR de 11/07/2023: preço R$ 23,73, liquidação em 14/07/2023, dentro da janela. Entrada em 03/07, antes do leilão de 11/07 (R1). Os proventos do aviso de 18/05/2023 têm data com anterior à entrada (último evento B3 em 11/04/2023); dist_number 135 constante. COTAHIST: 23,62, R$ 206,2 mi.')
V['E08-019771-2016-03-31'] = ('confirmado', 'incluir',
    linha('BR_CVM_019771', '2016-03-31', {'provento_somado': 0.09659104633, 'provento_data_com': '2016-04-29',
                                          'provento_data_ex': '2016-05-02'}),
    'O item 3.6.6 do edital reduz o preço pelos dividendos declarados até o leilão e garante o dividendo a quem é titular na data com. FR de 03/05/2016: R$ 10,15 - 0,0965910463 = R$ 10,06. FR de 17/05/2016: preço 10,06, liquidação em 20/05. O dividendo tem data com 29/04 e data ex 02/05 (evento B3 e marca dist_number 105 para 106), então cabe a quem é titular desde 01/04: saída de 10,15659. ATENÇÃO: o entry_adjusted_3m da v9 é 9,656292, porque a série já foi ajustada por esse mesmo dividendo. Use o entry_adjusted desta tabela (fechamento bruto 9,75). Combinar 9,656292 com 10,15659 conta o dividendo duas vezes (+5,18%).')
V['E08-019925-2023-09-30'] = ('confirmado', 'incluir', linha('BR_CVM_019925', '2023-09-30'),
    'Edital item 3.8: R$ 64,00 + SELIC, menos a restituição de capital de 63,05 (já paga), ajustado pelo grupamento 25:1 = 114,01 em 14/09. FR de 16/10/2023: preço unitário R$ 115,16, liquidação em 18/10/2023. Entrada em 02/10, antes do leilão de 16/10 (R1). O fechamento de 410,01 é um negócio real no lote padrão (112 negócios, 13.400 ações, R$ 7,78 mi), num mercado descolado da OPA desde o grupamento (780 em 20/09, 128 em 18/10). A regra está cumprida (volume B3 > 0). O retorno de -71,91% é atípico e fica registrado nas lacunas como questão de universo e liquidez, não de retorno.')
V['E08-020451-2025-09-30'] = ('confirmado', 'incluir', linha('BR_CVM_020451', '2025-09-30'),
    'FR de 04/12/2025: preço final R$ 2,13, liquidação em 09/12/2025, dentro da janela. Entrada em 01/10, antes do leilão de 04/12 (R1). COTAHIST: 2,25, 16 negócios, R$ 4.031 (volume baixo, mas > 0); dist_number 116 constante. Sem provento no IPE.')
V['E08-021482-2018-03-31'] = ('confirmado', 'incluir', linha('BR_CVM_021482', '2018-03-31'),
    'Ramo R2 correto: o leilão de 09/03/2018 foi antes da entrada em 02/04. FR de 07/05/2018: resgate compulsório aprovado na AGOE de 30/04/2018 a R$ 11,63 (11,50 + SELIC desde 14/03), pago em 15/05/2018, dentro da janela. Último pregão em 30/04; dist_number 103 constante. COTAHIST: 11,40, R$ 39.908.')
V['E08-021946-2019-03-31'] = ('confirmado', 'incluir', linha('BR_CVM_021946', '2019-03-31'),
    'Ramo R2 correto: o leilão foi no próprio pregão de entrada (01/04/2019, 15h), com a habilitação já encerrada. O FR de 22/04/2019 aprova o resgate a 26,84 + SELIC desde 04/04. Os comunicados de 24/04 e 26/04 informam R$ 26,96 pagos em 30/04/2019, dentro da janela. dist_number 131 constante até o último pregão (22/04). COTAHIST: 26,99, R$ 4,17 mi.')
V['E08-022136-2016-06-30'] = ('confirmado', 'incluir', linha('BR_CVM_022136', '2016-06-30'),
    'FR de 25/08/2016: preço unitário R$ 65,00, liquidação em 30/08/2016, dentro da janela. Entrada em 01/07, antes do edital (25/07) e do leilão (25/08) (R1). COTAHIST: 62,72 com só 2 negócios e 200 ações (R$ 12.544; acima de zero, mas fino). dist_number 106 constante. Sem provento no IPE.')
V['E08-022454-2026-06-30'] = ('confirmado', 'incluir', linha('BR_CVM_022454', '2026-06-30'),
    'FR de 20/07/2026: preço R$ 6,02 (laudo de R$ 5,59 + SELIC desde 31/12/2025 até a liquidação), liquidação em 22/07/2026, dentro da janela. Entrada em 01/07, antes do leilão de 20/07 (R1). O provider_symbol da v9 é SHOW3.SA (na v9 a entrada veio do Yahoo), mas o fechamento da COTAHIST em 01/07 também é 5,90, com R$ 131.473. dist_number constante. Sem provento no IPE.')
V['E08-025569-2025-03-31'] = ('confirmado', 'incluir', linha('BR_CVM_025569', '2025-03-31'),
    'FR de 28/04/2025: R$ 30,71 = 28,59 (Parcela do Fechamento) + 2,12 (Parcela Contingente, com condição verificada no leilão e paga na liquidação), liquidação em 30/04/2025. Entrada em 01/04, antes do leilão de 28/04 (R1). O dividendo da AGO de 28/04 (data com 30/04, data ex 02/05) é posterior ao negócio do leilão e não cabe a quem vendeu, então a exclusão está correta. ATENÇÃO: o entry_adjusted_3m da v9 é 30,102709, já ajustado por esse dividendo. Use o entry_adjusted desta tabela (30,30). Com o valor da v9 o retorno vira +2,02%, creditando um dividendo que o vendedor não recebeu.')

# ---------------- GOLL54 2025-12-31: corrigido
V['E08-019569-2025-12-31'] = ('corrigido', 'manter',
    {'resumo': 'sem retorno de OPA pela regra do plano: a saída de bolsa foi por incorporação com troca de ações',
     'alternativa_se_usuario_estender_regra': linha('BR_CVM_019569', '2025-12-31'),
     'ultimo_pregao_cotahist': '2026-03-27', 'ultimo_fechamento_por_acao': 0.00975},
    'A OPA de 19/02/2026 (R$ 11,45 por lote de 1.000, liquidação em 23/02) foi só para saída do Nível 2. Depois dela o GOLL54 continuou negociando no segmento básico até 27/03/2026, entre 0,0112 e 0,0116 por ação. A negociação terminou por causa da incorporação da GOL pela GLA (FR de 25-26/03/2026): cada PN vira 35 ON da GLA, que não é listada, com eficácia em 01/04/2026. O contraponto 3 do plano deixa de fora a saída por incorporação com troca de ações, e o rótulo "OPA em dinheiro" para a forma de saída está errado. Ainda assim, qualquer titular tinha como sair em dinheiro a 0,01145 até 25/03: pelo leilão, pelas aquisições remanescentes (com SELIC) ou pelo recesso (reembolso de 11,45 por lote, pago em 27/03). Por isso o R1 a +88,01% é uma extensão defensável, mas a decisão é do usuário. A janela também está como no_instrument na v9 e depende de o E09 adotar o GOLL54. O preço da OPA só ficou conhecido depois da entrada (a cotação saltou de 0,00625 para 0,00975 em 12/01/2026).')

# ---------------- suspensões confirmadas
V['E08-006815-2023-03-31'] = ('confirmado', 'suspender',
    {'resumo': 'janela suspensa; limite inferior só com o dinheiro',
     'linha_limite_inferior': linha('BR_CVM_006815', '2023-03-31',
                                    {'exit_dinheiro_limite_inferior': 121.95,
                                     'retorno_limite_inferior': round(121.95 / 100 - 1, 6)})},
    'O item 4.5 do edital define o "Preço da OPA" como o preço fixo (R$ 121,83 + SELIC = 121,95, segundo o comunicado de 03/05/2023; FR de 04/05/2023, liquidação em 08/05) MAIS o Earn Out Contingente (item 4.5.1, ligado à ação da marca iPhone, ARE 1.266.095/RJ). Esse adicional não foi pago até a saída da janela. Como o valor de saída integral não é conhecido em 30/06/2023, a janela fica suspensa, com limite inferior de +21,95%. Entrada em 03/04, na data do edital; COTAHIST 100,00, R$ 1,08 mi.')
V['E08-022551-2019-03-31'] = ('confirmado', 'suspender',
    {'resumo': 'janela suspensa; limite inferior só com o dinheiro',
     'linha_limite_inferior': linha('BR_CVM_022551', '2019-03-31',
                                    {'exit_dinheiro_limite_inferior': 22.13,
                                     'retorno_limite_inferior': round(22.13 / 22.44 - 1, 6)})},
    'FR de 07/05/2019: Preço da Oferta de R$ 24,55 = R$ 22,13 à vista (liquidação em 10/05/2019) + R$ 2,42 de parcela retida em escrow, que só é liberada a partir do 3º aniversário do fechamento (itens 2.3.1 e 3.4 do edital). Como parte do preço não foi paga nem é conhecida na saída da janela (01/07/2019), a janela fica suspensa, com limite inferior de -1,38%. dist_number 100 constante.')
V['E08-020842-2018-12-31'] = ('confirmado', 'suspender', {'resumo': 'janela suspensa (R2 sem resgate; OPA mista)'},
    'O leilão foi em 11/12/2018 (o FR diz "nesta data"; o edital indicava 10/12), antes da entrada em 02/01/2019: ramo R2. A oferta principal era mista (R$ 19,85 + 0,1998 ação RHI Magnesita), com alternativa em dinheiro de R$ 35,56. Não houve resgate compulsório, só aquisições supervenientes por iniciativa do titular. O registro foi cancelado em 23/01/2019; último pregão em 22/01/2019.')
V['E08-024317-2025-09-30'] = ('confirmado', 'suspender', {'resumo': 'janela suspensa (R2 sem resgate)'},
    'FR de 08/09/2025: R$ 3,50, liquidação em 22/09/2025, antes da entrada em 01/10 (R2). Depois do leilão a ofertante ficou com 79,27% e cerca de 20% continuaram em circulação. Como isso passa de 5%, o resgate compulsório é impossível. Restaram aquisições supervenientes (3,50 + IPCA), só a pedido do titular, até 23/12/2025. Conversão de registro e último pregão em 02/12/2025. O IPE de 2026, até 03/10/2026, não traz resgate.')
V['E08-025399-2026-06-30'] = ('confirmado', 'suspender', {'resumo': 'janela suspensa (R2 sem resgate pago na janela)'},
    'FR de 27/05/2026: R$ 33,82, liquidação em 29/05 e aquisições supervenientes de 30/05 a 29/06/2026, tudo antes da entrada em 01/07 (R2). Os FRs de 23/06 e 30/06/2026 dizem que o squeeze-out ficou possível, mas ele não foi aprovado. O FR de 14/07/2026 cancela o registro e promete o resgate "oportunamente". O IPE de 2026, até 03/10/2026, não tem AGE de resgate nem pagamento. Último pregão em 13/07/2026.')

# ---------------- GOLL54 fora de escopo
for i, t in [('E08-019569-2025-06-30', 'O GOLL54 negociou na saída da janela (30/09/2025), então não houve perda por saída de bolsa; o caso é do E09'),
             ('E08-019569-2025-09-30', 'O GOLL54 negociou na saída da janela (02/01/2026), então não houve perda por saída de bolsa; o caso é do E09'),
             ('E08-019569-2026-03-31', 'O GOLL54 não teve pregão depois de 27/03/2026 (incorporação pela GLA, com eficácia em 01/04/2026), então não há entrada'),
             ('E08-019569-2026-06-30', 'O GOLL54 não teve pregão depois de 27/03/2026, então não há entrada')]:
    V[i] = ('confirmado', 'manter', {'resumo': 'fora do escopo do E08'},
            t + '. Conferido na COTAHIST v11, onde o último pregão do GOLL54 é 27/03/2026.')

# ---------------- CESP3: corrigido (subtipo)
V['E08-002577-2021-12-31'] = ('corrigido', 'manter',
    {'resumo': 'sem mudança (janela continua fora); o subtipo passa a incorporação mista'},
    'O FR de 24/03/2022 mostra que cada ação da CESP recebeu 1,544114302635 ON VTRM e 0,022434625149 PN VTRM, esta resgatada em dinheiro a R$ 17,8296 (cerca de R$ 0,40 por ação da CESP). É uma incorporação de ações mista, não uma troca pura. A decisão continua a mesma, porque incorporações ficam fora. Com a mudança, as contagens do LEIA_ME passam a 16 de troca e 10 mistas.')

SUC = ('sucessão de código, não é saída: o instrumento continua sob outro código da mesma companhia. '
       'O caso vai para a continuidade de instrumento (E09/E13); o E08 não se aplica')
INC = 'incorporação ou fusão com troca de ações, fora da regra pelo contraponto 3 do plano'
MIX = ('incorporação ou fusão mista (ações + dinheiro) ou com opção em dinheiro. Não é OPA com edital, '
       'e as incorporações ficam fora pelo plano')
FAL = 'falência, liquidação ou suspensão, sem valor de saída em dinheiro conhecido'

for r in res['itens']:
    i = r['id']
    if i in V:
        continue
    a = r['achado']
    if a.startswith('outra: sucessão'):
        base = SUC
    elif a.startswith('incorporação/fusão com troca'):
        base = INC
    elif a.startswith('incorporação/fusão mista'):
        base = MIX
    elif a.startswith('outra: falência'):
        base = FAL
    else:
        raise SystemExit('sem regra: ' + i + ' ' + a)
    ev = ', '.join(x for x in r.get('evidencias', []) if x.startswith('fontes/'))
    extra = ''
    if r['ticker'] == 'GETI3':
        extra = (' Os sucessores TIET11, TIET3 e TIET4 estão sob o mesmo company_id da v9, então a janela é '
                 'candidata à continuidade de instrumento (E09/E13).')
    if r['ticker'] == 'BSEV3':
        extra = (' FR de 11/05/2021: cada ação vira 1 ON da Hédera, companhia fechada e sem listagem, '
                 'sem parcela em dinheiro.')
    if r['ticker'] == 'OMGE3':
        extra = (' O PDF do FR de 23/12/2021 é só imagem. Lido visualmente, confirma a incorporação de ações '
                 'pela Omega Energia (MEGA3).')
    if r['ticker'] == 'SQIA3':
        extra = ' O aviso de 08/11/2023 confirma BDR da Evertec mais parcela em dinheiro.'
    V[i] = ('confirmado', 'manter', {'resumo': 'sem mudança (janela continua fora)'},
            f'{base}. Achado conferido: {a}. Documento-chave: {ev} (sha256 conferido).{extra}')

itens = []
for r in res['itens']:
    v = V[r['id']]
    itens.append(dict(id=r['id'], veredito=v[0], decisao_final=v[1], valor_final=v[2], motivo=v[3]))
assert len(itens) == 67 and len({x['id'] for x in itens}) == 67
assert set(V) == {r['id'] for r in res['itens']}

lacunas = [
    'GOLL54 (formação 2025-12-31): decisão do usuário. Pelo plano a janela fica fora, porque a saída de bolsa foi por '
    'incorporação com troca de ações: cada PN virou 35 ON da GLA, companhia fechada. A alternativa é estender o R1 '
    '(+88,01%), já que havia saída em dinheiro a 0,01145 até 25/03/2026. Nos dois casos, a janela depende de o E09 '
    'adotar o GOLL54, que está como no_instrument na v9.',
    'Universo (não é questão de retorno): nas 19 OPAs, o primeiro documento público sobre a oferta é anterior ou igual '
    'à data de formação, e 12 editais já tinham saído. Cabe ao usuário decidir se ação com OPA pendente entra na formação.',
    'BRPR3 (2023-09-30, -71,91%): o retorno está correto pela regra, mas a entrada a 410,01 vem de um mercado '
    'especulativo, com float de cerca de 17 mil ações, quando o preço da OPA (114 a 115) já era público. '
    'Pede decisão de liquidez e universo.',
    'Base de preço: o entry_adjusted do opa.csv é o fechamento bruto da COTAHIST (close_per_unit), não a série '
    'ajustada da v9. Toda correção tem de substituir entry_adjusted e exit_adjusted ao mesmo tempo. Em ARTR3 e '
    'ELMD3 a v9 traz 9,656292 e 30,102709; misturar as duas bases dá +5,18% e +2,02%, em vez de +4,17% e +1,35%.',
    'Cobertura de proventos: os eventos B3 em dinheiro estão incompletos para várias deslistadas (o último '
    'evento da ELPL3 é de 2017, e o da IGBR3, de 2002). Por isso a conferência também usou o dist_number da COTAHIST '
    'e o índice do IPE (avisos e relatórios de proventos na janela). Nos intervalos sem negociação (STBP3, de 03/10 '
    'a 12/12/2025; MPLU3, de 23/04 a 30/04/2019), a ausência de provento só se apoia na fórmula do resgate '
    '(preço da OPA + SELIC, sem dedução).',
    'PDFs só com imagem: o FR da STBP3 de 11/09/2025 está coberto pelo FR de 27/11/2025 e pelo aviso de 08/12/2025. '
    'O FR da OMGE3 de 23/12/2021 e o aviso de 19/12/2021 foram lidos visualmente. O aviso da ZAMP3 de 22/09/2025 está '
    'coberto pelo FR de 08/09/2025.',
    'IGBR3 e SEDU3: só reabrir se o usuário aceitar como saída o valor pago em dinheiro (+21,95% e -1,38%). '
    'MAGG3, ZAMP3 e NGRD3: a regra alternativa (pedir a aquisição superveniente logo após a entrada) também depende '
    'de decisão do usuário.',
    'Liquidez fina na entrada (a regra de volume > 0 está cumprida): TERI3, com 2 negócios e R$ 12.544, e RDNI3, '
    'com 16 negócios e R$ 4.031.',
]

parecer = (
    'O resultado do E08 se confirma no essencial. '
    'Completude: as 62 janelas da v9 com return_status_3m = adjusted_close_missing_at_endpoint batem uma a uma com '
    'os itens. Nas janelas que têm retorno (observed, observed_without_volume_at_endpoint e '
    'adjustment_break_in_window), nenhum ticker deixou de negociar na COTAHIST antes da saída, então não há saída de '
    'bolsa escondida. Os sha256 dos 283 registros de fontes.json conferem. '
    'Janelas: entrada, saída e fechamento de entrada das 19 OPAs batem com retornos_formacao.parquet e com a COTAHIST '
    'v11 (quote_factor 1, exceto o GOLL54, com 1000). Ramos, preços pagos e datas de leilão, liquidação e resgate '
    'foram conferidos nos FRs e editais, e todas as liquidações caem dentro da janela. '
    'Das 14 inclusões propostas, 13 estão confirmadas: PTNT4 +1,73%, ELPL3 +1,67%, NEOE3 +1,23%, STBP3 +3,26%, '
    'ENBR3 +0,47%, ARTR3 +4,17%, BRPR3 -71,91%, RDNI3 -5,33%, PRML3 +2,02%, MPLU3 -0,11%, TERI3 +3,64%, '
    'SHOW3 +2,03% e ELMD3 +1,35%. '
    'O GOLL54 (formação 2025-12-31) foi corrigido para manter: a saída de bolsa não veio da OPA do Nível 2, e sim da '
    'incorporação na GLA, com troca por ações não listadas. Incluir a +88,01% fica como extensão a decidir pelo '
    'usuário, e depende do E09. '
    'As 5 suspensões (IGBR3, SEDU3, MAGG3, ZAMP3 e NGRD3) estão confirmadas. As 48 janelas fora da regra '
    '(incorporações, sucessões de código e falências) também estão; muda só o subtipo da CESP3, de troca para '
    'mista, sem alterar a decisão. '
    'Para montar as correções, use valor_final dos 13 itens "incluir" e substitua entry_adjusted e exit_adjusted '
    'juntos, na base bruta (ver ARTR3 e ELMD3 nas lacunas).'
)

out = dict(tema='E08_saidas_opa', itens=itens, lacunas=lacunas, parecer=parecer)
with open(E + 'verificacao.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=1)

print(Counter((x['veredito'], x['decisao_final']) for x in itens))
for x in itens:
    vf = x['valor_final']
    if x['decisao_final'] == 'incluir':
        print(x['id'], vf['provider_symbol'], vf['entry'], vf['exit'], vf['entry_adjusted'], vf['exit_adjusted'],
              vf['entry_volume'], vf['retorno'])
