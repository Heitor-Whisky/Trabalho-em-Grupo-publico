"""E06 (b): regra documental proposta para o documento 125703 da Tenda.

Formato do catálogo documental do projeto (rule_id, match, changes, status, reason, source{uri, local_file,
sha256, locator, availability_basis}, evidence_available_date, reviewed_at), com 'match' em nível de
documento e 'changes.exclude_from' (campo novo: o catálogo atual só corrige datas de contas).
Rodar da raiz do projeto, depois de 01_tenda_125703.py.
"""
import hashlib
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def main():
    resumo = json.loads((OUT / 'resumo_tenda.json').read_text(encoding='utf8'))
    comp = pl.read_csv(OUT / 'comparacao_resumo.csv')
    s1 = comp.filter(pl.col('comparacao').str.starts_with('125703 ÚLTIMO'))
    s2 = comp.filter(pl.col('comparacao').str.starts_with('125703 PENÚLTIMO'))
    fontes = {
        'dfp2023': 'data/raw/cvm/dfp/dfp_cia_aberta_2023.zip',
        'itr2023': 'data/raw/cvm/itr/itr_cia_aberta_2023.zip',
        'dfp2022': 'data/research/round3/raw/dfp_cia_aberta_2022.zip',
    }
    shas = {k: sha(ROOT / v) for k, v in fontes.items()}
    locator = {
        'indice': 'dfp_cia_aberta_2023.csv: CD_CVM 021148, CATEG_DOC DFP, DT_REFER 2023-03-31, ID_DOC 125703, DT_RECEB 2023-05-03; '
                  'itr_cia_aberta_2023.csv: ITR, DT_REFER 2023-03-31, ID_DOC 125713, DT_RECEB 2023-05-03',
        'ultimo_125703_x_ultimo_125713': {'linhas': int(s1['linhas'].sum()), 'iguais': int(s1['iguais'].sum()),
                                          'detalhe': 'BPA, DMPL e DVA 100% iguais nos dois escopos; DRE: 3.01, 3.03, 3.05, 3.09 e 3.11 iguais (só a abertura 3.11.01 '
                                                     'vem zerada no formulário DFP consolidado); DFC: linhas em outra ordem, mesmo multiconjunto de 40 valores não nulos '
                                                     'em cada escopo; BPP: 224 de 233 linhas iguais, diferenças em provisões, passivos de ativos a venda e IR diferido, '
                                                     'com ativo total (1) e PL (2.03) iguais'},
        'penultimo_125703_x_ultimo_124040': {'linhas': int(s2['linhas'].sum()), 'iguais': int(s2['iguais'].sum()),
                                             'detalhe': 'o comparativo do 125703 é o exercício 2022 da DFP 124040: DRE, DFC, DMPL, DVA, DRA e BPA 100% iguais; '
                                                        'BPP: 215 de 232 linhas iguais, diferenças só na abertura de reservas/lucros acumulados, IR diferido e partes relacionadas'},
        'contas_chave': resumo['contas_chave'],
        'tabelas': 'E06_escopo_tenda_rni_schulz/b_tenda/comparacao_resumo.csv, comparacao_conta_a_conta.csv, contas_chave.csv, janelas_por_documento.csv',
    }
    regra = {
        'schema_version': 1,
        'version': 'e06-document-exclusion-proposal-20261004',
        'nota_formato': ('O catálogo documental do projeto (DocumentaryMetadata, documentary_metadata_v2.json) só aceita seletores de conta e mudança '
                         'de start/end; não há regra de exclusão de documento. Esta regra segue o mesmo envelope, com match no nível do documento e '
                         'o campo novo changes.exclude_from, a ser consumido na montagem do inventário de documentos (documents_v11) e na seleção da '
                         'observação (QuarterlyResearch.observations) e da inferência fiscal (KnowledgeQuarters.fiscal_year_end_month e '
                         'estimation_preparation.revenue_growth_period.year_end).'),
        'rules': [{
            'rule_id': 'e06-document-exclusion-tenda-125703',
            'match': {'company_id': 'BR_CVM_021148', 'document_key': 'BR_CVM_021148|DFP|2023-03-31|1|125703', 'document_id': '125703',
                      'document_type': 'DFP', 'reference_date': '2023-03-31', 'filing_version': 1, 'filing_date': '2023-05-03'},
            'changes': {'exclude_from': ['document_selection', 'fiscal_year_inference'],
                        'equivalent_document': 'BR_CVM_021148|ITR|2023-03-31|1|125713',
                        'keep_raw_rows': True},
            'status': 'pending',
            'reason': ('Documento entregue no formulário DFP com DT_REFER 2023-03-31, no mesmo dia do ITR 125713 (1T23). A coluna ÚLTIMO '
                       'reproduz o ITR 1T23 (janela 2023-01-01..2023-03-31 e balanço em 2023-03-31) e a coluna PENÚLTIMO reproduz o exercício 2022 '
                       'da DFP 124040. Não é demonstração anual: não pode indicar exercício encerrado em março nem concorrer com o ITR na escolha do '
                       'documento da referência 2023-03-31. Linhas brutas preservadas; o ITR 125713 fornece a mesma informação.'),
            'source': {
                'uri': 'https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_2023.zip',
                'local_file': fontes['dfp2023'].replace('/', '\\'),
                'sha256': shas['dfp2023'],
                'locator': json.dumps(locator, ensure_ascii=False),
                'availability_basis': 'Recebimento CVM dos dois protocolos (2023-05-03); a evidência está nos próprios documentos',
                'corroborating_sources': [
                    {'uri': 'https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/itr_cia_aberta_2023.zip', 'local_file': fontes['itr2023'].replace('/', '\\'), 'sha256': shas['itr2023']},
                    {'uri': 'https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_2022.zip', 'local_file': fontes['dfp2022'].replace('/', '\\'), 'sha256': shas['dfp2022']},
                    {'uri': 'https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento=125703'},
                    {'uri': 'https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento=125713'}],
            },
            'evidence_available_date': '2023-05-03',
            'reviewed_at': '2026-10-04',
        }],
    }
    (OUT / 'regra_documental_125703.json').write_text(json.dumps(regra, ensure_ascii=False, indent=1), encoding='utf8')

    efeito = pl.read_csv(OUT / 'efeito_base_v9.csv', infer_schema_length=0)
    cal = {r['reference_date']: r for r in resumo['crescimento_ytd_civil']}
    rows = []
    for r in efeito.to_dicts():
        ref = r['reference_date']
        c = cal.get(ref)
        prop = {'2023-03-31': 'documento de observação passa a ser o ITR 125713; crescimento 1T23/1T22 e ativo médio com balanço de 2022-03-31 deixam de faltar; candidata a entrar (+1), sujeita aos demais filtros',
                '2023-06-30': 'exercício fiscal volta a dezembro: crescimento passa a ser o acumulado de 6 meses (não o trimestre); meses esperados 6; alerta de período irregular deixa de existir',
                '2023-09-30': 'exercício fiscal volta a dezembro: o acumulado de 9 meses é publicado pelo ITR; crescimento deixa de ser NA'}.get(ref, 'sem efeito')
        rows.append({**{k: r[k] for k in ['reference_date', 'formation_date', 'observation_document', 'included_main', 'primary_exclusion',
                                           'revenue_growth_pct', 'revenue_growth_months', 'revenue_growth_expected_months', 'revenue_growth_period_irregular']},
                     'revenue_growth_pct_proposto_ytd_civil': c['crescimento_ytd_civil_pct'] if c else None,
                     'documento_proposto': ('BR_CVM_021148|ITR|' + ref + '|1|' + c['documento']) if c else r['observation_document'],
                     'meses_esperados_propostos': c['meses'] if c else r['revenue_growth_expected_months'],
                     'efeito': prop})
    pl.DataFrame(rows).write_csv(OUT / 'efeito_esperado_tenda.csv')
    print(json.dumps(rows, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
