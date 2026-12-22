"""Três linhas de descarte da tesouraria de 34.968.050 PN da 016705 (130588, 133130, 133131) com prova no IPE 1091281 (boletim de subscrição e contrato de cessão), e conferência do trecho no texto extraído."""
import sys, re, csv, hashlib, unicodedata
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
PDF, TXT, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sha = hashlib.sha256(PDF.read_bytes()).hexdigest()
t = re.sub(r'\s+', ' ', TXT.read_text(encoding='utf-8'))
SEG = ["AÇÕES SUBSCRITAS: 116.560.167 (cento e dezesseis milhões, quinhentos e sessenta mil, cento e sessenta e sete) Ações Preferenciais VALOR INTEGRALIZADO (R$) 4.662.406.680,00",
       "3.2. . O pagamento pela presente cessão será feito pela Cessionária, através de Emissão de Ações Preferenciais da Cessionária (Ybyra S/A), no valor da presente cessão, no total equivalente a "
       "116.560.167 (cento e dezesseis milhões, quinhentos e sessenta mil, cento e sessenta e sete) Ações Preferenciais, subscrevendo-as em nome da Cedente (Hermes Agro Trade Investimentos Ltda.), "
       "reservando 30 % (trinta por cento) em Tesouraria da Cessionária, o que equivale a 34.968.050 (trinta e quatro milhões, novecentos e sessenta e oito mil e cinquenta) Ações Preferencias "
       "subscritas em nome da Cedente (Hermes Agro Trade Investimentos Ltda.)."]
esq = lambda s: re.sub(r'[^a-z0-9]', '', re.sub(r'[à-ÿ]', '', s.lower()))
tk = re.sub(r'[^a-z0-9]', '', t.lower())
for s in SEG:
    print('literal:', re.sub(r'\s+', ' ', s) in t, '| sem acentos e espaços:', esq(s) in tk, '|', s[:70])
trecho = ' | '.join(SEG)
casos = [('130588', 'ITR 06/2023 v1 entregue em 2023-08-21', '133130 (2023-12-15) repete; a reapresentação 139530 (2024-07-09) traz 0 (as versões 135600 e 138081 não estão no PC)'),
         ('133130', 'ITR 06/2023 v2 entregue em 2023-12-15', 'a reapresentação 139530 (2024-07-09) traz 0 (as versões 135600 e 138081 não estão no PC)'),
         ('133131', 'ITR 09/2023 v1 entregue em 2023-12-15', 'a reapresentação 135601 (2024-04-09, a primeira com 0) e a 139577 (2024-07-11) trazem 0')]
with open(OUT, 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['caso', 'company_id', 'especie', 'doc_id', 'campos', 'motivo', 'evidencia_disponivel_desde', 'evidencia_doc', 'sha256', 'trecho_literal', 'nota'])
    for d, quem, rep in casos:
        w.writerow([f'E5as_016705_{d}_PN', 'BR_CVM_016705', 'PN', d, 'tesouraria',
                    f'{quem} com tesouraria de 34.968.050 PN (30% das PN novas): pelo boletim de subscrição e pelo contrato de cessão anexos à ata da AGE de 19/04/2023, essas PN foram subscritas e integralizadas '
                    f'pela subscritora e ficaram em nome dela; a "reserva em Tesouraria" era compromisso da subscritora com terceiros, não aquisição pela companhia. Na própria versão descartada a conta de ações em '
                    f'tesouraria é R$ 0 e a DMPL não traz aquisição (só o aumento de capital de R$ 4.662.406.680); {rep}, como o item 15.1 dos FRE seguintes (135772, 145166, 155935)',
                    '2023-04-27', 'IPE 1091281 (boletim de subscrição e contrato de cessão)', sha, trecho,
                    'documentos contrários lidos: FRE 128640 v3 (DistribuicaoCapital: 81.605.950 PN em circulação = 116.574.000 - 34.968.050) e ata 1087964 ("deixará reservado em Tesouraria, 30% (trinta por cento), '
                    'das novas ações emitidas"). O texto extraído do PDF de 1091281 tem o mapa de fonte trocado no boletim (acentos viram outros símbolos): o 1º segmento confere sem acentos e espaços; '
                    'a cláusula 3.2 confere literal. Pendente: fato relevante 1090853 (26/04/2023, "Aquisição de Ações de Emissão da Própria Companhia"), não lido'])
print(OUT.read_text(encoding='utf-8'))
