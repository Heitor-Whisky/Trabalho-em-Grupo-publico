"""E06 (a): levanta os 55 documentos com consolidado ausente e documentado (18 companhias).

Somente leitura dos insumos do projeto; grava apenas nesta pasta.
Rodar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E06_escopo_tenda_rni_schulz/a_escopo/01_levantar_55.py

Saídas (nesta pasta):
- documentos_55.csv          um documento por linha: regras, janelas restritas, explicações, fonte
- janelas_restritas.csv      um (documento, janela restrita) por linha, com o documento original do período
- cons_vs_ind_18.csv         DRE 3.01 e 3.11, consolidado x individual, em todas as janelas dos documentos das 18
- observacoes_afetadas.csv   linhas da base v9 (observacoes_auditadas) cujo documento de observação é um dos 55
- fontes_regras.csv          arquivo-fonte de cada regra (existência local e sha256)
"""
import collections
import hashlib
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
RULES = ROOT / 'data/audits/heranca_escopo_final_B_20260926/documentary_control_rules_v2.json'
DOCS = ROOT / 'data/audits/v10g_20261003/documents_v10g.parquet'
CAND = ROOT / 'data/audits/v10g_20261003/current_candidate_accounts_v10g.parquet'
OBS = ROOT / 'data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet'
CATEGORY = 'documented_scope_absence'


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    rules = json.loads(RULES.read_text(encoding='utf8'))
    rs = [r for r in rules['rules'] if r['category'] == CATEGORY]
    groups = collections.defaultdict(list)
    for r in rs:
        groups[(r['match']['company_id'], r['match']['document_id'])].append(r)
    companies = sorted({c for c, _ in groups})
    assert len(groups) == 55 and len(companies) == 18, (len(groups), len(companies))

    docs = pl.scan_parquet(DOCS).filter(pl.col('company_id').is_in(companies)).collect()
    dmeta = {(d['company_id'], d['document_id']): d for d in docs.to_dicts()}

    obs = (pl.scan_parquet(OBS).filter(pl.col('company_id').is_in(companies))
           .select('company_id', 'name', 'ticker', 'reference_date', 'formation_date', 'observation_document',
                   'scope_reason', 'included_main', 'primary_exclusion', 'exclusion_reasons',
                   'feature_internal_gap_causes', 'net_income_total_ttm__gap_cause', 'revenue_ttm__gap_cause',
                   'revenue_ttm_yoy__gap_cause', 'complete_ampliado')
           .collect())
    names = {r['company_id']: r['name'] for r in obs.select('company_id', 'name').unique('company_id').to_dicts()}
    tickers = {c: ';'.join(sorted(set(g['ticker'].drop_nulls().to_list())))
               for (c,), g in obs.group_by(['company_id'])}

    # Contas de controle da DRE nos dois escopos (candidatas do painel v10g)
    cand = (pl.scan_parquet(CAND)
            .filter(pl.col('company_id').is_in(companies), pl.col('statement_type') == 'DRE',
                    pl.col('account_code').is_in(['3.01', '3.11']))
            .select('company_id', 'document_key', 'document_id', 'document_type', 'reference_date', 'filing_date',
                    'consolidated', 'account_code', 'exercise_order', 'start_date', 'end_date',
                    pl.col('analytic_value').cast(pl.Float64), 'quality_status')
            .collect())
    piv = (cand.with_columns(pl.concat_str([pl.col('account_code'), pl.when(pl.col('consolidated')).then(pl.lit('cons')).otherwise(pl.lit('ind'))], separator='_').alias('k'))
           .pivot(on='k', index=['company_id', 'document_key', 'document_id', 'document_type', 'reference_date', 'filing_date', 'exercise_order', 'start_date', 'end_date'],
                  values='analytic_value', aggregate_function='first')
           .sort('company_id', 'reference_date', 'document_key', 'end_date', 'start_date'))
    for c in ['3.01_cons', '3.01_ind', '3.11_cons', '3.11_ind']:
        if c not in piv.columns:
            piv = piv.with_columns(pl.lit(None, pl.Float64).alias(c))
    piv = piv.with_columns(
        (pl.col('3.01_cons') / pl.col('3.01_ind')).alias('receita_cons_sobre_ind'),
        (pl.col('3.11_cons') - pl.col('3.11_ind')).alias('lucro_cons_menos_ind'),
    )
    restricted_keys = set()
    for (cid, did), v in groups.items():
        for r in v:
            m = r['match']
            restricted_keys.add((cid, did, m['exercise_order'], m['start_date'], m['end_date']))
    piv = piv.with_columns(pl.struct('company_id', 'document_id', 'exercise_order', 'start_date', 'end_date')
                           .map_elements(lambda s: (s['company_id'], s['document_id'], s['exercise_order'], s['start_date'], s['end_date']) in restricted_keys,
                                         return_dtype=pl.Boolean).alias('janela_restrita_documentada'))
    piv.insert_column(1, pl.col('company_id').replace_strict(names, default=None).alias('empresa'))
    piv.write_csv(OUT / 'cons_vs_ind_18.csv')
    pidx = {}
    for r in piv.to_dicts():
        pidx[(r['document_id'], r['exercise_order'], r['start_date'], r['end_date'])] = r

    # Fontes das regras
    fontes = {}
    for (cid, did), v in groups.items():
        for r in v:
            sf = r.get('source_file') or r.get('source_path')
            if sf and sf not in fontes:
                p = ROOT / sf.replace('\\', '/')
                ok = p.exists()
                fontes[sf] = {'company_id': cid, 'document_id': did, 'source_file': sf, 'existe_local': ok,
                              'sha256_regra': r['source_sha256'], 'sha256_local': sha256(p) if ok else None}
    fr = pl.DataFrame(list(fontes.values())).with_columns((pl.col('sha256_regra') == pl.col('sha256_local')).alias('sha256_confere'))
    fr.write_csv(OUT / 'fontes_regras.csv')
    fonte_ok = collections.defaultdict(list)
    for f in fontes.values():
        fonte_ok[(f['company_id'], f['document_id'])].append(bool(f['existe_local'] and f['sha256_regra'] == f['sha256_local']))

    docrows, winrows = [], []
    by_company_ref = collections.defaultdict(list)
    for d in docs.to_dicts():
        by_company_ref[(d['company_id'], d['reference_date'])].append(d)
    for (cid, did), v in sorted(groups.items(), key=lambda kv: (kv[0][0], dmeta[kv[0]]['reference_date'])):
        d = dmeta[(cid, did)]
        wins = collections.defaultdict(lambda: collections.Counter())
        for r in v:
            m = r['match']
            wins[(m['exercise_order'], m['start_date'], m['end_date'])][m['statement_type']] += 1
        expl = list(dict.fromkeys(r['explanation'] for r in v))
        locs = list(dict.fromkeys(r['source_location'] for r in v))
        urls = list(dict.fromkeys(r['source_url'] for r in v))
        shas = list(dict.fromkeys(r['source_sha256'] for r in v))
        evid = sorted({r['evidence_available_date'] for r in v})
        reasons = sorted({r['reason'] for r in v})
        orders = sorted({w[0] for w in wins})
        docrows.append({
            'company_id': cid, 'empresa': names.get(cid), 'tickers_v9': tickers.get(cid), 'document_key': d['document_key'],
            'document_type': d['document_type'], 'reference_date': d['reference_date'], 'filing_date': d['filing_date'],
            'regimes_documento': ';'.join(str(x) for x in d['regimes']), 'n_regras': len(v),
            'ordens_restritas': ';'.join(orders),
            'janelas_restritas': ' | '.join(f"{o} {s or '-'}..{e} [{','.join(f'{k}:{n}' for k, n in sorted(c.items()))}]" for (o, s, e), c in sorted(wins.items(), key=lambda kv: (kv[0][0], kv[0][2], kv[0][1] or ''))),
            'motivo_regra': ';'.join(reasons), 'evidence_available_date': ';'.join(evid),
            'explicacao_revisada': ' || '.join(expl), 'localizacao': ' || '.join(locs), 'source_url': ' '.join(urls),
            'source_sha256': ';'.join(shas), 'fonte_local_confere_sha256': all(fonte_ok[(cid, did)]) if fonte_ok[(cid, did)] else None,
            'rule_id_exemplo': v[0]['rule_id'],
        })
        for (o, s, e), c in sorted(wins.items(), key=lambda kv: (kv[0][0], kv[0][2], kv[0][1] or '')):
            orig = [x for x in by_company_ref.get((cid, e), []) if x['has_original']]
            orig_desc = ' ; '.join(f"{x['document_key']} regimes={x['regimes']} recebido={x['filing_date']}" for x in sorted(orig, key=lambda x: x['document_key']))
            orig_only_ind = bool(orig) and all(set(x['regimes']) == {False} for x in orig)
            vals = pidx.get((did, o, s, e), {}) if s else {}
            # mesmo período no documento original do período (se houver e tiver DRE na janela)
            ov = {}
            for x in orig:
                ov = pidx.get((x['document_id'], 'ÚLTIMO', s, e), {}) if s else {}
                if ov:
                    break
            winrows.append({
                'company_id': cid, 'empresa': names.get(cid), 'document_key': d['document_key'], 'ordem': o,
                'inicio': s, 'fim': e, 'quadros': ','.join(f'{k}:{n}' for k, n in sorted(c.items())), 'n_regras': sum(c.values()),
                'docs_originais_do_periodo': orig_desc or None,
                'original_so_individual': orig_only_ind if orig else None,
                'receita_cons_restrita': vals.get('3.01_cons'), 'receita_ind_mesmo_doc': vals.get('3.01_ind'),
                'lucro_cons_restrito': vals.get('3.11_cons'), 'lucro_ind_mesmo_doc': vals.get('3.11_ind'),
                'receita_cons_doc_original': ov.get('3.01_cons'), 'receita_ind_doc_original': ov.get('3.01_ind'),
                'lucro_cons_doc_original': ov.get('3.11_cons'), 'lucro_ind_doc_original': ov.get('3.11_ind'),
            })
    pl.DataFrame(docrows).write_csv(OUT / 'documentos_55.csv')
    pl.DataFrame(winrows).write_csv(OUT / 'janelas_restritas.csv')

    keys = [r['document_key'] for r in docrows]
    aff = (obs.filter(pl.col('observation_document').is_in(keys))
           .with_columns(pl.col('exclusion_reasons').list.join(';'), pl.col('formation_date').cast(pl.Date))
           .sort('company_id', 'reference_date', 'formation_date'))
    aff.write_csv(OUT / 'observacoes_afetadas.csv')
    print(json.dumps({'documentos': len(docrows), 'companhias': len(companies), 'janelas': len(winrows),
                      'regras': len(rs), 'linhas_base_v9_com_doc_observacao_entre_os_55': aff.height,
                      'incluidas_main': int(aff['included_main'].sum()),
                      'fontes_regras': fr.height, 'fontes_sha_ok': int(fr['sha256_confere'].sum())}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
