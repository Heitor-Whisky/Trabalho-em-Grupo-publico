"""Linha 'Ações Tesouraria' do item 15.1 do FRE (a da própria companhia, sem acionista relacionado) e movimentação de tesouraria, para as 6 companhias dos descartes E5as."""
import sys, io, zipfile, hashlib, polars as pl
sys.stdout.reconfigure(encoding='utf-8')
B = sys.argv[1]; c = pl.col
casos = {'004537': ('92.012.467/0001-70', (2019, 2020, 2021)), '005380': ('82.643.537/0001-34', (2024, 2025, 2026)), '021180': ('08.613.550/0001-98', (2022, 2023, 2024)),
         '022055': ('61.189.288/0001-89', (2023, 2024, 2025)), '025100': ('08.797.760/0001-83', (2022, 2023)), '025232': ('14.110.585/0001-07', (2020, 2021, 2022))}
for cid, (cn, anos) in casos.items():
    print(f'\n=== {cid}')
    for a in anos:
        zp = f'{B}/fre/fre_cia_aberta_{a}.zip'
        with zipfile.ZipFile(zp) as z:
            pa = pl.read_csv(io.BytesIO(z.read(f'fre_cia_aberta_posicao_acionaria_{a}.csv')), separator=';', encoding='latin1', infer_schema_length=0, quote_char=None, truncate_ragged_lines=True)
            nm = f'fre_cia_aberta_valor_mobiliario_tesouraria_movimentacao_{a}.csv'
            mv = pl.read_csv(io.BytesIO(z.read(nm)), separator=';', encoding='latin1', infer_schema_length=0, quote_char=None, truncate_ragged_lines=True) if nm in z.namelist() else pl.DataFrame({'CNPJ_Companhia': []}, schema={'CNPJ_Companhia': pl.String})
        t = pa.filter(c('CNPJ_Companhia') == cn, c('Acionista').str.contains('Tesouraria'), c('Acionista_Relacionado').is_null())
        print(f'FRE {a} (zip sha256 {hashlib.sha256(open(zp,"rb").read()).hexdigest()[:16]}…) 15.1 tesouraria da companhia:',
              t.select('ID_Documento', 'Versao', 'Data_Referencia', 'Quantidade_Acao_Ordinaria_Circulacao', 'Quantidade_Acao_Preferencial_Circulacao', 'Data_Ultima_Alteracao').rows())
        m = mv.filter(c('CNPJ_Companhia') == cn)
        for r in m.iter_rows(named=True):
            print('   movimentação:', r['ID_Documento'], r['Data_Inicio_Exercicio_Social'], '→', r['Data_Fim_Exercicio_Social'], r['Especie_Acao'], '| inicial', r['Quantidade_Inicial'], '| adquirida', r['Quantidade_Adquirida'],
                  '| alienada', r['Quantidade_Alienada'], '| cancelada', r['Quantidade_Cancelada'], '| final', r['Quantidade_Final'])
