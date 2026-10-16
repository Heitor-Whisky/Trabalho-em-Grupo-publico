"""E12: extrai do FRE (CVM dados abertos) as linhas da companhia 015423 (Fictor/Atom/Inepar Telecom)
e da 027677 (Atom Educação). Grava tabelas em tabelas/fre_<tabela>.csv.

Uso (da raiz): python data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/extrair_fre.py
"""
from pathlib import Path
import csv, io, zipfile

import pandas as pd

PASTA = Path('data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom')
CODIGOS = {'015423', '027677', '15423', '27677'}
CNPJS = {'00.359.742/0001-08', '23.994.857/0001-70'}  # Fictor/Atom/Inepar Telecom; Atom Educação
TABELAS = ['', 'historico_emissor', 'participacao_sociedade', 'informacao_financeira', 'capital_social',
           'posicao_acionaria', 'transacao_parte_relacionada', 'distribuicao_capital']


def main():
    saida = PASTA / 'tabelas'
    saida.mkdir(exist_ok=True)
    acum = {t: [] for t in TABELAS}
    for zpath in sorted((PASTA / 'fontes').glob('fre_cia_aberta_*.zip')):
        ano = zpath.stem[-4:]
        with zipfile.ZipFile(zpath) as z:
            for t in TABELAS:
                nome = f'fre_cia_aberta_{t + "_" if t else ""}{ano}.csv'
                if nome not in z.namelist():
                    continue
                texto = z.read(nome).decode('latin1')
                linhas = list(csv.reader(io.StringIO(texto), delimiter=';', quotechar='"'))
                cab = linhas[0]
                # linhas com ';' sem aspas no texto livre: o excedente é reunido no último campo
                regs = [r[:len(cab) - 1] + [';'.join(r[len(cab) - 1:])] if len(r) > len(cab) else r + [''] * (len(cab) - len(r))
                        for r in linhas[1:]]
                df = pd.DataFrame(regs, columns=cab, dtype=str)
                if 'CD_CVM' in df.columns:
                    f = df[df['CD_CVM'].str.lstrip('0').isin({c.lstrip('0') for c in CODIGOS})].copy()
                elif 'CNPJ_Companhia' in df.columns:
                    f = df[df['CNPJ_Companhia'].isin(CNPJS)].copy()
                else:
                    continue
                f.insert(0, 'arquivo_zip', zpath.name)
                acum[t].append(f)
    for t, partes in acum.items():
        if partes:
            d = pd.concat(partes, ignore_index=True)
            d.to_csv(saida / f'fre_{t or "indice"}.csv', index=False, encoding='utf-8')
            print(t or 'indice', len(d))
    # FCA (formulário cadastral): setor de atividade e descrição declarados, por documento
    partes = []
    for zpath in sorted((PASTA / 'fontes').glob('fca_cia_aberta_*.zip')):
        ano = zpath.stem[-4:]
        with zipfile.ZipFile(zpath) as z:
            nome = f'fca_cia_aberta_geral_{ano}.csv'
            if nome not in z.namelist():
                continue
            linhas = list(csv.reader(io.StringIO(z.read(nome).decode('latin1')), delimiter=';', quotechar='"'))
            cab = linhas[0]
            df = pd.DataFrame([r[:len(cab)] + [''] * (len(cab) - len(r)) for r in linhas[1:]], columns=cab, dtype=str)
            f = df[df['CNPJ_Companhia'].isin(CNPJS)].copy()
            f.insert(0, 'arquivo_zip', zpath.name)
            partes.append(f)
    if partes:
        d = pd.concat(partes, ignore_index=True)
        d.to_csv(saida / 'fca_geral.csv', index=False, encoding='utf-8')
        print('fca_geral', len(d))


if __name__ == '__main__':
    main()
