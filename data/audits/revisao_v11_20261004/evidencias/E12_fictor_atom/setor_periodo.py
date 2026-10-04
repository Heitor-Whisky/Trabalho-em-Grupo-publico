"""E12: setor por período, datas da cisão/alienação de controle e índice de entregas do FCA (CVM 015423 e 027677).

Só leitura (fontes/ desta pasta e tabelas/ geradas por analisar.py); grava em tabelas/.
Uso (da raiz): python data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/setor_periodo.py
Rodar depois de extrair_fre.py e analisar.py.
"""
from pathlib import Path
import io, zipfile

import pandas as pd

PASTA = Path('data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom')
T = PASTA / 'tabelas'
CNPJS = {'00.359.742/0001-08', '23.994.857/0001-70'}


def fca_indice():
    partes = []
    for z in sorted((PASTA / 'fontes').glob('fca_cia_aberta_*.zip')):
        ano = z.stem[-4:]
        with zipfile.ZipFile(z) as zz:
            df = pd.read_csv(io.BytesIO(zz.read(f'fca_cia_aberta_{ano}.csv')), sep=';', encoding='latin1', dtype=str)
        f = df[df['CNPJ_CIA'].isin(CNPJS)].copy()
        f.insert(0, 'arquivo_zip', z.name)
        partes.append(f)
    d = pd.concat(partes, ignore_index=True)
    geral = pd.read_csv(T / 'fca_geral.csv', dtype=str)
    geral = geral[['CNPJ_Companhia', 'Data_Referencia', 'Versao', 'ID_Documento', 'Nome_Empresarial', 'Setor_Atividade',
                   'Descricao_Atividade', 'Situacao_Emissor', 'Data_Situacao_Emissor']]
    d = d.merge(geral, left_on=['CNPJ_CIA', 'ID_DOC'], right_on=['CNPJ_Companhia', 'ID_Documento'], how='left')
    d['observacao'] = d['Setor_Atividade'].isna().map(
        {True: 'versão sem linha no fca_cia_aberta_geral (os dados abertos guardam só a última versão do ano)', False: ''})
    d = d.drop(columns=['CNPJ_Companhia', 'ID_Documento', 'Data_Referencia', 'Versao'])
    d.to_csv(T / 'fca_indice_entregas.csv', index=False, encoding='utf-8')
    return d


def comp():
    c = pd.read_csv(T / 'composicao_resultado_anual.csv')
    return {(r.referencia[:4] if r.documento == 'DFP' else '9M' + r.referencia[:4]): r for r in c.itertuples()}


def main():
    fca_indice()
    c = comp()

    def pct(ano):
        r = c.get(ano)
        return None if r is None or pd.isna(r.participacao_financeira) else round(100 * r.participacao_financeira, 1)

    setor = [
        dict(periodo_inicio='2011-01-01', periodo_fim='2017-03-30', regime='Inepar Telecomunicações / Atom Participações (INET3, ATOM3)',
             setor_cvm_fca='Telecomunicações (FCA 2016 v2, entregue em 2016-05-10)',
             atividade='Holding de telecomunicações com atividades paralisadas desde 2000; incluída na RJ do grupo Inepar (2014) até a exclusão em 07/02/2017; pregões em BDI 08 de 02/09/2014 a 22/03/2017',
             participacao_financeira_pct='2016: receita de venda 0; receitas financeiras 206 mil; prejuízo de 146 mil', classificacao='sem_atividade_operacional',
             decisao='excluir', motivo='Fora do período confiável: companhia sem operação (receita nula) e sem continuidade com o negócio seguinte',
             fontes='DFP 2018 doc 93376 nota 1; FRE 2018 doc 81590 quadro 1524 (histórico do emissor); FCA 2016; COTAHIST (INET3/ATOM3 BDI 08)'),
        dict(periodo_inicio='2017-03-31', periodo_fim='2018-12-31', regime='Atom Empreendimentos e Participações (ATOM3): mesa proprietária',
             setor_cvm_fca='Emp. Adm. Part. - Sem Setor Principal; "Holding de instituições não financeiras" (FCA 2017 v6 a 2019 v2)',
             atividade='Mesa proprietária (day trade em índice, dólar e DI na BM&F; arbitragem; títulos públicos e privados; operações de crédito) com capital próprio; área educacional minoritária. FRE 2018 item 7.2: "principal foco operações de daytrade e arbitragem"; estimativa de 80% das receitas vindas de daytrade, títulos e arbitragem',
             participacao_financeira_pct=f"2017: {pct('2017')}; 2018: {pct('2018')} (DFP v3; ITR 2T18 99,6; ITR 3T18 64,1)",
             classificacao='financeira', decisao='excluir',
             motivo='Atividade preponderante = operação com capital próprio em bolsa e crédito (regra de predominância > 50% da receita total)',
             fontes='DFP 2017 (round5 canonical, v2 de 2019-09-16); DFP 2018 doc 93376 notas 1, 12 e 14; FRE 2018 doc 81590 itens 7.1 (quadro 829), 7.2 (quadro 830) e 10.2 (quadro 851); FRE 2019 doc 92982 item 7.2 (quadro 830)'),
        dict(periodo_inicio='2019-01-01', periodo_fim='2024-12-10', regime='Atom Empreendimentos e Participações (ATOM3): educação e publicações financeiras',
             setor_cvm_fca='Emp. Adm. Part. - Sem Setor Principal; "Holding de instituições não financeiras" (FCA 2019 v2 a 2024 v2)',
             atividade='Publicação de conteúdo educacional do segmento financeiro, cursos e treinamentos (Atom Traders Publicações, Atom Editora, Follow, Shark Tank E-school, Cebrac); mesa proprietária residual (ganhos/perdas de capital em 3.06)',
             participacao_financeira_pct=('; '.join(f"{a}: {pct(a)}" for a in ['2019', '2020', '2021', '2022', '2023'])
                                          + f"; 9M2024: {pct('9M2024')}"),
             classificacao='nao_financeira', decisao='incluir',
             motivo='Receita de venda (educação) entre 88,9% e 97,0% da receita total nos exercícios de 2019 a 2023 e nos 9M2024, e acima de 67% em todos os ITRs acumulados de 2019 a 2024 (mínimo 67,8% no 1T20); recuperar por company_periods com start 2020-06-30 (primeira formação com demonstração PIT de 2019 em diante) e end 2024-12-10 (último pregão com a cisão)',
             fontes='DFPs 2019 doc 93381, 2020 doc 101025, 2021 doc 112448, 2022 doc 123524, 2023 doc 134239; ITR 3T24 doc 142822; FRE 2020 doc 102800, 2021 doc 113894, 2022 doc 125676 item 7.2; FRE 2023 doc 134771 itens 1.2/1.3'),
        dict(periodo_inicio='2024-12-11', periodo_fim='2026-10-01', regime='Fictor Alimentos (FICT3, desde 19/12/2024) / FASA S.A. - Em Recuperação Judicial (FASA3)',
             setor_cvm_fca='Emp. Adm. Part. - Alimentos (FCA 2025 v5 e 2026 v9)',
             atividade='Holding pura sem operações próprias em 31/12/2024 (FRE 2024 v4 item 1.2), voltada a proteína animal; RJ desde 17/04/2026 (FCA 2026)',
             participacao_financeira_pct=f"2025: {pct('2025')}", classificacao='nao_financeira_novo_negocio', decisao='excluir',
             motivo='Quebra de continuidade econômica (cisão do negócio educacional e novo objeto social em 11/12/2024); novo negócio sem 5 anos de ITR e DFP',
             fontes='FRE 2024 doc 147979 itens 1.1, 1.2, 1.3, 1.12, 1.14 e 1.16; DFP 2024 doc 147424 nota 1; FCA 2025/2026; COTAHIST (FICT3/FASA3)'),
    ]
    pd.DataFrame(setor).to_csv(T / 'setor_por_periodo.csv', index=False, encoding='utf-8')

    eventos = [
        ('2017-02-07', 'Exclusão da companhia da RJ do grupo Inepar (retirada de "em recuperação judicial")', 'DFP 2018 doc 93376 nota 1'),
        ('2017-03-23', 'ATOM3 passa de BDI 08 para BDI 02 (lote padrão)', 'COTAHIST (tabelas/pregoes_tickers_cotahist.csv)'),
        ('2017-03-31', 'AGE: novo estatuto e objeto social; transferência da mesa proprietária do controlador; início das atividades (regime Atom)', 'DFP 2018 doc 93376 nota 1; FRE 2018 doc 81590 quadros 1527 e 1666 (alterações do estatuto e dos negócios)'),
        ('2019-02-25', 'Fim do contrato de cessão com a WHPH; liquidação das debêntures; fluxos passam a ocorrer na AtomPar', 'DFP 2018 doc 93376 nota 1; DFP 2019 doc 93381 nota 13'),
        ('2024-03-28', 'Fato relevante inicial da reorganização (abertura de capital da Atom Educação e cisão)', 'ITR 3T24 doc 142822 (eventos subsequentes); FRE 027677 doc 144182 item 1.12 (protocolo IPE 1215221)'),
        ('2024-05-10', 'Contrato de compra e venda de ações (alienação de controle para Fictor Holding e AQWA/Conquest)', 'DFP 2024 doc 147424 (relatório da administração); FRE 027677 item 1.12 (IPE 1236881)'),
        ('2024-10-04', 'B3 comunica deferimento da listagem da Atom Educação (condicionado ao registro CVM)', 'ITR 3T24 doc 142822; FRE 027677 doc 144182 item 1.12'),
        ('2024-10-17', 'AGEs aprovam a cisão parcial proporcional com versão à Atom Educação, a alienação de controle e o novo objeto social (eficácia suspensa)', 'ITR 3T24 doc 142822; FRE 015423 doc 147979 item 1.12; DFP 2024 doc 147424 nota 1'),
        ('2024-10-18', 'Registro CVM da Atom Educação e Editora S.A. (CVM 027677, categoria A)', 'FCA 2024/2025 (Data_Registro_CVM); ITR 3T24 doc 142822; FRE 027677 item 1.12'),
        ('2024-11-30', 'Data em que a DFP 2024 diz ter sido "efetivada" a cisão (data contábil; diverge do FRE)', 'DFP 2024 doc 147424 nota 1'),
        ('2024-12-10', 'Último pregão de ATOM3 com direito às ações da Atom Educação (close 3,85; dist 106)', 'COTAHIST (tabelas/pregoes_em_torno_da_cisao.csv)'),
        ('2024-12-11', 'Eficácia da cisão e entrega das ações ATED3; conclusão da alienação de controle; posse da nova diretoria; novo objeto social (proteína animal) em vigor; nova denominação Fictor Alimentos; deferimento JUCESP', 'FRE 015423 doc 147979 itens 1.1, 1.12 e 1.14; FRE 027677 doc 144182 item 1.12; DFP 2024 doc 147424 nota 1; FCA 2024 v2 (Data_Nome_Empresarial)'),
        ('2024-12-11', 'ATOM3 ex-cisão (dist 107; close 2,85) e primeiro pregão de ATED3 (close 1,57)', 'COTAHIST (tabelas/pregoes_em_torno_da_cisao.csv)'),
        ('2024-12-18', 'Último pregão sob o código ATOM3 (ISIN BRATOMACNOR1)', 'COTAHIST'),
        ('2024-12-19', 'Primeiro pregão de FICT3 (ISIN BRFICTACNOR3)', 'COTAHIST'),
        ('2025-05-07', 'Leilão da OPA por alienação de controle (R$ 1,17 por ação; 1.027 ações)', 'FRE 015423 doc 147979 item 1.16'),
        ('2026-02-27', 'FICT3 passa a ser negociada em BDI 08 (recuperação judicial)', 'COTAHIST'),
        ('2026-04-17', 'Situação do emissor "Em Recuperação Judicial ou Equivalente" desde esta data', 'FCA 2026 v9 (Data_Situacao_Emissor)'),
        ('2026-08-31', 'Primeiro pregão de FASA3 (FASA S.A. - Em Recuperação Judicial)', 'COTAHIST; FCA 2026 v9'),
    ]
    pd.DataFrame(eventos, columns=['data', 'evento', 'fontes']).to_csv(T / 'datas_cisao_controle.csv', index=False, encoding='utf-8')
    print('ok')


if __name__ == '__main__':
    main()
