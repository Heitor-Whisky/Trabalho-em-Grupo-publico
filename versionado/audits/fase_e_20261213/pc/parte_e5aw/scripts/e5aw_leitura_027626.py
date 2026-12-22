"""E5aw (2): leitura, nos arquivos da CVM que já estão no PC (insumos do corte de 30/11/2026), dos documentos do período da 027626 02/2025: quadro 17.1 (capital social)
do FRE 145130 v6 e dos FRE vizinhos, e composição do capital do DFP 146049 (12/2024) e do ITR 147926 (03/2025) e dos ITR de 2024. Mostra o sha256 de cada zip. Só leitura.
Uso: e5aw_leitura_027626.py <pasta insumos_corte_20261130>"""
import sys, zipfile, hashlib, io, csv
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
B = Path(sys.argv[1]); CNPJ = None; CVM = '027626'
def ler(z, membro):
    with zipfile.ZipFile(z) as zf:
        return list(csv.DictReader(io.TextIOWrapper(zf.open(membro), encoding='latin-1'), delimiter=';'))
for ano in ('2024', '2025'):
    z = B / 'fre' / f'fre_cia_aberta_{ano}.zip'
    print(f'\n== {z.name} sha256 {hashlib.sha256(z.read_bytes()).hexdigest()}')
    for m in (f'fre_cia_aberta_capital_social_{ano}.csv',):
        for r in ler(z, m):
            if r.get('ID_Documento') in ('145130', '148989'):
                CNPJ = r.get('CNPJ_Companhia') or CNPJ
                print('  ', m, {k: v for k, v in r.items() if k in ('ID_Documento', 'Versao', 'Data_Referencia', 'Tipo_Capital', 'Data_Autorizacao_Aprovacao', 'Valor_Capital',
                                                                 'Quantidade_Acoes_Ordinarias', 'Quantidade_Acoes_Preferenciais', 'Quantidade_Total_Acoes')})
for tipo, ano in (('dfp', '2024'), ('itr', '2024'), ('itr', '2025')):
    z = B / 'cvm' / tipo / f'{tipo}_cia_aberta_{ano}.zip'
    print(f'\n== {z.name} sha256 {hashlib.sha256(z.read_bytes()).hexdigest()}')
    rows = ler(z, f'{tipo}_cia_aberta_composicao_capital_{ano}.csv')
    alvo = [r for r in rows if r.get('CNPJ_CIA') == CNPJ]
    if not alvo: print('   colunas:', list(rows[0].keys()))
    for r in alvo: print('  ', {k: v for k, v in r.items() if k in ('ID_DOC', 'VERSAO', 'DT_REFER', 'DENOM_CIA', 'QT_ACAO_ORDIN_CAP_INTEGR', 'QT_ACAO_PREF_CAP_INTEGR', 'QT_ACAO_TOTAL_CAP_INTEGR',
                                                                    'QT_ACAO_ORDIN_TESOURO', 'QT_ACAO_TOTAL_TESOURO')} | {'_cols_qt': [k for k in r if k.startswith('QT_')][:3]})
