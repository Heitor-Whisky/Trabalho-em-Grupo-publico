"""E06 (c): proposta de correção de metadado (RNI 81209 e Schulz 91218).

- confere a cobertura das regras já aprovadas em data/audits/v10b_20260930/documentary_metadata_v2.json
  (contas candidatas dos três escopos de projeção v10g com início errado);
- lê os períodos econômicos do inventário documents_v10g.parquet (usados por revenue_growth_period);
- grava proposta_metadado.json (correção em nível de documento, com as regras de conta existentes e
  eventuais regras faltantes no formato do catálogo) e efeito esperado na base v9.
Rodar da raiz do projeto.
"""
import hashlib
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
CAT = ROOT / 'data/audits/v10b_20260930/documentary_metadata_v2.json'
DOCS = ROOT / 'data/audits/v10g_20261003/documents_v10g.parquet'
CANDS = [ROOT / f'data/audits/v10g_20261003/{k}_candidate_accounts_v10g.parquet' for k in ('basic', 'legacy', 'current')]
BASE = ROOT / 'data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet'
ARIT = OUT / 'aritmetica_comparativos.json'

ALVOS = [
    {'company_id': 'BR_CVM_020451', 'empresa': 'RNI NEGÓCIOS IMOBILIÁRIOS S.A.', 'doc': 'BR_CVM_020451|DFP|2018-12-31|1|81209',
     'doc_anterior': 'BR_CVM_020451|DFP|2017-12-31|2|72315', 'errado': '2017-12-01', 'certo': '2017-01-01', 'formacao': '2019-03-31',
     'zip': 'data/research/round3/raw/dfp_cia_aberta_2018.zip'},
    {'company_id': 'BR_CVM_014664', 'empresa': 'SCHULZ S.A.', 'doc': 'BR_CVM_014664|DFP|2019-12-31|1|91218',
     'doc_anterior': 'BR_CVM_014664|DFP|2018-12-31|2|81565', 'errado': '2018-01-31', 'certo': '2018-01-01', 'formacao': '2020-03-31',
     'zip': 'data/research/round3/raw/dfp_cia_aberta_2019.zip'},
]


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def main():
    cat = json.loads(CAT.read_text(encoding='utf8'))
    arit = {r['company_id']: r for r in json.loads(ARIT.read_text(encoding='utf8'))}
    docs = pl.read_parquet(DOCS).filter(pl.col('document_key').is_in([a['doc'] for a in ALVOS] + [a['doc_anterior'] for a in ALVOS]))
    out = {'schema_version': 1, 'version': 'e06-documentary-period-metadata-proposal-20261004',
           'escopo': 'RNI 81209 e Schulz 91218: coluna PENÚLTIMO com DT_INI_EXERC errado na fonte; valores e escopo inalterados',
           'propostas': []}
    tabela = []
    for a in ALVOS:
        rules = [r for r in cat['rules'] if r['match']['document_key'] in (a['doc'], a['doc_anterior'])]
        covered = {r['match']['canonical_id'] for r in rules}
        rows = []
        for p in CANDS:
            rows.append(pl.scan_parquet(p).filter(pl.col('document_key').is_in([a['doc'], a['doc_anterior']]), pl.col('start_date') == a['errado'])
                        .select('canonical_id', 'document_key', 'statement_type', 'account_code', 'consolidated', 'exercise_order', 'start_date',
                                'end_date', 'currency', 'scale', 'filing_version', 'company_id', pl.col('analytic_value').cast(pl.Float64))
                        .collect().with_columns(pl.lit(p.name).alias('arquivo')))
        cand = pl.concat(rows).unique(['canonical_id', 'arquivo'])
        cand = cand.with_columns(pl.col('canonical_id').is_in(list(covered)).alias('coberta_por_regra_aprovada'))
        cand.write_csv(OUT / f"contas_inicio_errado_{a['doc'].split('|')[-1]}_e_{a['doc_anterior'].split('|')[-1]}.csv")
        faltantes = cand.filter(~pl.col('coberta_por_regra_aprovada')).unique('canonical_id')
        d = {r['document_key']: r for r in docs.to_dicts()}
        cur, prev = d[a['doc']], d[a['doc_anterior']]
        base = (pl.scan_parquet(BASE).filter(pl.col('company_id') == a['company_id'], pl.col('observation_document') == a['doc'])
                .select('reference_date', pl.col('formation_date').cast(pl.Date).cast(pl.String), 'included_main', 'revenue_ytd_same_doc',
                        'revenue_ytd_same_doc_prior_year', 'revenue_growth_pct', 'revenue_growth_months', 'revenue_growth_comparative_months',
                        'revenue_growth_expected_months', 'revenue_growth_period_irregular', 'revenue_growth_prior_base_assets_pct',
                        'revenue_growth_small_base')
                .collect().to_dicts())
        src_sha = sha(ROOT / a['zip'])
        novas = []
        for r in faltantes.to_dicts():
            novas.append({'rule_id': f"e06-dfp-annual-start-{r['canonical_id'][:20]}",
                          'match': {'canonical_id': r['canonical_id'], 'company_id': r['company_id'], 'document_key': r['document_key'],
                                    'filing_version': r['filing_version'], 'statement_type': r['statement_type'], 'account_code': r['account_code'],
                                    'consolidated': r['consolidated'], 'currency': r['currency'], 'scale': r['scale'],
                                    'exercise_order': r['exercise_order'], 'start_date': r['start_date'], 'end_date': r['end_date']},
                          'changes': {'start_date': a['certo']}, 'status': 'pending',
                          'reason': 'DT_INI_EXERC da coluna anual errado na fonte; janela anual comprovada por identidades da DFC e da DMPL (E06). Valor, conta e escopo inalterados.',
                          'source': {'uri': 'https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/' + Path(a['zip']).name, 'local_file': a['zip'].replace('/', '\\'),
                                     'sha256': src_sha, 'locator': 'E06 c_rni_schulz/testes_aritmeticos.csv (T2-T4)',
                                     'availability_basis': 'Recebimento CVM do próprio documento'},
                          'evidence_available_date': cur['filing_date'], 'reviewed_at': '2026-10-04'})
        prop = {
            'company_id': a['company_id'], 'empresa': a['empresa'], 'document_key': a['doc'], 'formacao_afetada': a['formacao'],
            'evidence_available_date': cur['filing_date'],
            'conhecida_na_formacao': cur['filing_date'] <= a['formacao'],
            'campo': 'economic_starts (inventário de documentos) e start_date das contas PENÚLTIMO',
            'de': a['errado'], 'para': a['certo'],
            'economic_starts_atual': cur['economic_starts'], 'economic_starts_proposto': sorted({a['certo'] if x == a['errado'] else x for x in cur['economic_starts']}),
            'documento_anterior': a['doc_anterior'], 'economic_starts_documento_anterior': prev['economic_starts'],
            'regras_de_conta_ja_aprovadas': {'arquivo': 'data/audits/v10b_20260930/documentary_metadata_v2.json', 'quantidade': len(rules),
                                             'por_documento': {k: sum(r['match']['document_key'] == k for r in rules) for k in (a['doc'], a['doc_anterior'])},
                                             'evidence_available_date': sorted({r['evidence_available_date'] for r in rules}),
                                             'rule_ids': sorted(r['rule_id'] for r in rules)},
            'contas_candidatas_com_inicio_errado': cand.unique('canonical_id').height,
            'contas_sem_regra_aprovada': faltantes.height,
            'regras_novas_formato_catalogo': novas,
            'evidencia_aritmetica': arit[a['company_id']]['testes'],
            'efeito_base_v9': base,
            'efeito_esperado': 'revenue_growth_comparative_months passa a 12; revenue_growth_period_irregular passa a False; '
                               'revenue_growth_pct inalterado (o valor já era anual sobre anual); revenue_growth_prior_base_assets_pct recalculado com 12 meses.',
        }
        out['propostas'].append(prop)
        for b in base:
            tabela.append({'company_id': a['company_id'], 'empresa': a['empresa'], 'documento': a['doc'], **b,
                           'meses_comparativo_proposto': 12, 'irregular_proposto': False})
    out['implementacao'] = ('As regras de conta já existem e estão aprovadas, conhecidas na formação; o que falta é o inventário: '
                            'revenue_growth_period (estimation_preparation.py) lê documents.economic_starts, que vem bruto do CSV. '
                            'Na preparação dos documentos v11, derivar economic_starts/economic_ends depois de aplicar as regras aprovadas do '
                            'catálogo conhecidas no corte (DocumentaryMetadata.apply_at_cutoff), ou aplicar esta correção de documento.')
    (OUT / 'proposta_metadado.json').write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding='utf8')
    pl.DataFrame(tabela).write_csv(OUT / 'efeito_base_v9.csv')
    for p in out['propostas']:
        print(p['document_key'], 'regras aprovadas', p['regras_de_conta_ja_aprovadas']['quantidade'], p['regras_de_conta_ja_aprovadas']['por_documento'],
              'contas com início errado', p['contas_candidatas_com_inicio_errado'], 'sem regra', p['contas_sem_regra_aprovada'],
              '| economic_starts', p['economic_starts_atual'], '->', p['economic_starts_proposto'], '| conhecida', p['conhecida_na_formacao'])
        print('   base:', p['efeito_base_v9'])


if __name__ == '__main__':
    main()
