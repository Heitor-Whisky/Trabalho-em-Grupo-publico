"""Linhas finais (propostas, não aplicadas) da 016705: 2 de quantidades (ata 1087964) e 3 de descartes da tesouraria de 34.968.050 PN (prova IPE 1091281), com conferência dos trechos nos textos extraídos e sha256 dos PDFs."""
import sys, re, csv, hashlib, unicodedata
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
IPE, TX, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sha = {p: hashlib.sha256((IPE / f'{p}.pdf').read_bytes()).hexdigest() for p in ('1087964', '1090853', '1091281', '1154367')}
idx = {r['protocolo']: r for r in csv.DictReader(open(IPE / 'indice.csv', encoding='utf-8', newline=''))}
for p in sha: assert idx[p]['sha256'] == sha[p], p
txt = {p: re.sub(r'\s+', ' ', (TX / f'{p}.txt').read_text(encoding='utf-8')) for p in sha}
def sem(s):  # só letras ASCII e dígitos: o mapa de fonte de 1087964/1091281 troca os acentos e o travessão
    return re.sub(r'[^a-z0-9]', '', ''.join(ch for ch in s.lower() if ord(ch) < 128))
def confere(trecho, p):
    return {'literal': trecho in txt[p], 'sem_acentos_espacos': sem(trecho) in re.sub(r'[^a-z0-9]', '', ''.join(ch for ch in txt[p].lower() if ord(ch) < 128))}
# ---- quantidades
ART5 = ("Artigo 5º Com o aporte de capital realizado o capital social da Companhia passa a ser de R$ 4.665.090.000,00 (quatro bilhões, seiscentos e sessenta e cinco milhões e noventa mil reais), "
        "dividido em 116.574.000 (cento e dezesseis milhões quinhentas e setenta e quatro mil) ações ordinárias e 116.574.000 (cento e dezesseis milhões, quinhentos e setenta e quatro mil) ações preferenciais, "
        "todas sob a forma nominativa e totalmente integralizadas.")
for p in ('1087964', '1154367'): print('art. 5º em', p, confere(ART5, p))
obs_q = ("art. 5º do estatuto consolidado na ata da AGE de 19/04/2023 (IPE 1087964, entregue em 19/04/2023; reapresentações 1091281 de 27/04/2023 e 1154367 de 26/10/2023 com os mesmos números). "
         "Ordem: (A) grupamento de 40 PN para 1 PN (553.320 -> 13.833 PN; ON sem mudança), depois (B) aumento de R$ 4.662.406.680,00 por cessão de ativos, com emissão de 116.560.167 PN totalmente subscritas e "
         "integralizadas na assembleia; a ata não escreve prazo, homologação posterior, data de crédito nem de início de negociação; pelo critério da FF3, vale a data do ato. O texto extraído do PDF de 1087964 "
         "tem o mapa de fonte trocado (acentos viram outros símbolos): o trecho confere sem acentos e espaços; confere literal em 1154367. Tesouraria vazia: as 34.968.050 PN que a ata diz 'reservadas em "
         "Tesouraria' (item B) foram subscritas e integralizadas em nome da subscritora (boletim e cláusula 3.2 da cessão em 1091281; fato relevante 1090853 de 26/04/2023 sem menção a tesouraria nem a "
         "aquisição pela companhia; conta de ações em tesouraria R$ 0 e DMPL sem aquisição nos ITR de 2023); ver os descartes E5as_016705_*_PN")
url = idx['1087964']['url']
Q = [[f'Q_016705_1087964_{e}', 'BR_CVM_016705', e, 'ATA', '1087964', '2023-04-19', '2023-04-19', '116574000', '', '', url, sha['1087964'], ART5, obs_q] for e in ('ON', 'PN')]
# ---- descartes
BOL = ("HERMES AGRO TRADE INVESTIMENTOS LTDA., Inscrita no CNPJ (MF) sob nº 47.229.720/0001-97, com sede na cidade de Itajaí – SC, na Rua Manoel Vieira Garção, nº 10 – sala 302 – Box 220, Centro, "
       "CEP: 88.301-425 – AÇÕES SUBSCRITAS: 116.560.167 (cento e dezesseis milhões, quinhentos e sessenta mil, cento e sessenta e sete) Ações Preferenciais – VALOR INTEGRALIZADO (R$) 4.662.406.680,00")
C32 = ("3.2. . O pagamento pela presente cessão será feito pela Cessionária, através de Emissão de Ações Preferenciais da Cessionária (Ybyra S/A), no valor da presente cessão, no total equivalente a "
       "116.560.167 (cento e dezesseis milhões, quinhentos e sessenta mil, cento e sessenta e sete) Ações Preferenciais, subscrevendo-as em nome da Cedente (Hermes Agro Trade Investimentos Ltda.), "
       "reservando 30 % (trinta por cento) em Tesouraria da Cessionária, o que equivale a 34.968.050 (trinta e quatro milhões, novecentos e sessenta e oito mil e cinquenta) Ações Preferencias "
       "subscritas em nome da Cedente (Hermes Agro Trade Investimentos Ltda.).")
print('boletim em 1091281', confere(BOL, '1091281')); print('cláusula 3.2 em 1091281', confere(C32, '1091281'))
FR = "que neste ato subscreveu 116.560.167 (cento e dezesseis milhões, quinhentos e sessenta mil, cento e sessenta e sete) ações preferenciais, conforme Laudo de Incorporação."
print('fato relevante 1090853', confere(FR, '1090853'), '| "tesouraria" em 1090853:', 'tesour' in txt['1090853'].lower())
assert idx['1091281']['entrega'] == '2023-04-27'
casos = [('130588', 'ITR 06/2023 v1 entregue em 2023-08-21', '133130 (2023-12-15) repete; a reapresentação 139530 (2024-07-09) traz 0 (as versões 135600 e 138081 não estão no PC), como a reapresentação do ITR 09/2023 135601 (2024-04-09)'),
         ('133130', 'ITR 06/2023 v2 entregue em 2023-12-15', 'a reapresentação 139530 (2024-07-09) traz 0 (as versões 135600 e 138081 não estão no PC), como a reapresentação do ITR 09/2023 135601 (2024-04-09)'),
         ('133131', 'ITR 09/2023 v1 entregue em 2023-12-15', 'a reapresentação 135601 (2024-04-09, a primeira com 0) e a 139577 (2024-07-11) trazem 0')]
D = []
for d, quem, rep in casos:
    mot = (f'{quem} com tesouraria de 34.968.050 PN (30% das PN novas): pelo boletim de subscrição e pela cláusula 3.2 do contrato de cessão anexos à ata da AGE de 19/04/2023, essas PN foram subscritas e '
           f'integralizadas pela subscritora e ficaram em nome dela; a ata liga a "reserva em Tesouraria" a um compromisso entre um acionista e um banco credor, sem aquisição pela companhia. Na própria versão '
           f'descartada a conta de ações em tesouraria é R$ 0 e a DMPL não traz aquisição (só o aumento de capital de R$ 4.662.406.680); {rep}, como o item 15.1 dos FRE seguintes (135772, 145166, 155935)')
    nota = ('documentos contrários lidos: FRE 128640 v3 (DistribuicaoCapital: 81.605.950 PN em circulação = 116.574.000 - 34.968.050), ata 1087964 ("deixará reservado em Tesouraria, 30% (trinta por cento), '
            'das novas ações emitidas") e a própria cláusula 3.2 ("reservando 30 % (trinta por cento) em Tesouraria da Cessionária"); a favor: fato relevante 1090853 (26/04/2023, sha256 ' + sha['1090853'] +
            ') diz só que a subscritora "neste ato subscreveu 116.560.167 ... ações preferenciais", sem tesouraria nem aquisição pela companhia; o comunicado 1315084 (12/12/2024) repete o padrão para outro '
            'aumento ("Permanecerão em tesouraria um percentual de 30% dessas novas ações emitidas conforme acordado com o banco credor"). O texto extraído do PDF de 1091281 tem o mapa de fonte trocado no '
            'boletim (acentos e travessões viram outros símbolos): o 1º segmento confere sem acentos e espaços; a cláusula 3.2 confere literal')
    D.append([f'E5as_016705_{d}_PN', 'BR_CVM_016705', 'PN', d, 'tesouraria', mot, '2023-04-27', 'IPE 1091281 (boletim de subscrição e contrato de cessão)', sha['1091281'], BOL + ' | ' + C32, nota])
for nome, cab, rows in (('proposta_quantidades_016705_final.csv', ['caso', 'company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref', 'data_pub', 'emitidas', 'tesouraria', 'mudanca_possivel_desde', 'url', 'sha256', 'trecho_literal', 'observacao'], Q),
                        ('proposta_descartes_016705_final.csv', ['caso', 'company_id', 'especie', 'doc_id', 'campos', 'motivo', 'evidencia_disponivel_desde', 'evidencia_doc', 'sha256', 'trecho_literal', 'nota'], D)):
    with open(OUT / nome, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(cab); w.writerows(rows)
    b = (OUT / nome).read_bytes(); print(nome, 'sha256', hashlib.sha256(b).hexdigest(), 'linhas', b.count(b'\n'))
    for i, l in enumerate(b.decode('utf-8').split('\n')[1:-1]): print('  linha', i + 1, 'sha256', hashlib.sha256(l.encode('utf-8')).hexdigest()[:16])
