"""E06 (a): classifica os 55 documentos (equivalência individual x consolidado) e gera escopo_proposto.json.

Entradas (desta pasta): documentos_55.csv, janelas_restritas.csv, cons_vs_ind_18.csv, observacoes_afetadas.csv
(01_levantar_55.py) e ../fontes.json (pacotes ENET da TIM baixados por ../baixar_documentos.py).
Saídas: documentos_55_classificados.csv, efeito_esperado_escopo.csv, escopo_proposto.json.
Critério de equivalência por janela restrita: (i) o documento original do período (mesma data de referência)
só tem demonstração individual, ou a própria companhia publicou consolidado = individual na janela, e (ii) a nota
revisada do documento (regra aprovada) data a primeira consolidação depois da janela ou a incorporação da única
controlada antes dela. Só controladas importam: coligadas são avaliadas por equivalência nos dois escopos.
Rodar da raiz do projeto.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
E06 = OUT.parent

EQ, PARCIAL, NAP = 'equivalente', 'equivalente_so_fluxos_ou_saldos', 'nao_aplicavel'
OBS, OPE = 'observacao', 'operando'

V = {
    # Raia Drogasil
    '15392': (EQ, OPE, 'corrigir', 'DFP 2010 (5053) só individual; notas do 15392: 2010 só Controladora, Raia incorporada em 10/11/2011; individual 2010 = entidade sem controladas',
              'incorporação da Raia em 10/11/2011 (2011 consolidado inclui a Raia); o release traz 2010 combinado só como suplemento'),
    '53458': (EQ, OPE, 'corrigir', 'DFP 2014 (44313) só individual; consolidação desde o 4T2015 (aquisição da 4Bio em 10/2015)',
              'aquisição da 4Bio em 10/2015; o combinado pró-forma do release não é usado'),
    '58482': (EQ, OPE, 'corrigir', 'ITR 2T15 (49342) só individual; individual comparativo = original (4.154.427 e 2.186.860 mil)', 'aquisição da 4Bio em 10/2015'),
    '60212': (EQ, OPE, 'corrigir', 'ITR 3T15 (51182) só individual; individual comparativo = original (2.285.168 mil)', 'aquisição da 4Bio em 10/2015'),
    # Unipar
    '64774': (EQ, OPE, 'corrigir', 'DFP 2015 (54529) só individual; nota 2: primeiras demonstrações consolidadas em 31/12/2016, após aquisição da Indupa', 'aquisição da Indupa em 2016'),
    # Sabesp
    '136948': (EQ, OPE, 'corrigir', 'ITR 1T23 (126363) só individual; individual comparativo = original (5.698.369 mil); Olímpia iniciou em 11/12/2023', 'nova controlada (Olímpia) desde 11/12/2023'),
    '140663': (EQ, OPE, 'corrigir', 'ITR 2T23 (130075) só individual; individual comparativo = original (11.852.906 mil)', 'nova controlada (Olímpia) desde 11/12/2023'),
    # EMAE
    '10847': (EQ, OPE, 'corrigir', 'sem ITR 2010 no acervo local; a DFP 2011 (15265) publica 2010 consolidado = individual (receita 142.781 mil, lucro 13.974 mil); Pirapora constituída em 22/12/2010', ''),
    '12724': (EQ, OPE, 'corrigir', 'idem 10847 (Pirapora constituída em 22/12/2010; DFP 2011 com 2010 consolidado = individual)', ''),
    # Rio Paranapanema
    '56199': (EQ, OPE, 'corrigir', 'ITR 1T15 (47020) só individual; consolidação desde o 2T2015 (receita consolidada/individual depois ≈ 1,02)', 'controlada desde o 2T2015 (cerca de 2% da receita)'),
    '136629': (EQ, OBS, 'corrigir', 'incorporação da única controlada em dez/2023 (justificativas dos quadros consolidados); ITR 2025-2026 da companhia já só individual', 'TTM de 03, 06 e 09/2024 soma trimestres individuais de 2023 pré-incorporação (cerca de 2% abaixo do consolidado)'),
    '141161': (EQ, OBS, 'corrigir', 'idem 136629', 'idem 136629'),
    '143167': (EQ, OBS, 'corrigir', 'idem 136629', 'idem 136629'),
    '145123': (EQ, OBS, 'corrigir', 'idem 136629 (exercício 2024 inteiro após a incorporação)', ''),
    '156115': (EQ, OBS, 'corrigir', 'idem 136629; exercício 2025 e comparativo 2024 sem controladas', ''),
    # CSU Digital
    '136781': (EQ, OPE, 'corrigir', 'ITR 1T23 (126069) só individual; consolidado só em 2024', 'controlada nova em 2024'),
    '140536': (EQ, OPE, 'corrigir', 'ITR 2T23 (129935) só individual', 'controlada nova em 2024'),
    '142642': (EQ, OPE, 'corrigir', 'ITR 3T23 (131956) só individual', 'controlada nova em 2024'),
    # CELGPAR
    '124728': (PARCIAL, OBS, 'limitacao', 'saldos de 31/12/2022 sem controladas (CelgT alienada em 2022); fluxos de 2022 incluem a CelgT até a alienação: os ITR de 2022 só têm individual e o lucro do 1T22 (705.970 mil) indica o ganho da venda, mas a data exata não foi conferida (PDF do protocolo não preservado); em 2021 a receita consolidada era 55,8 vezes a individual',
               'sem efeito na base (excluída por liquidez)'),
    '135185': (PARCIAL, OPE, 'limitacao', 'comparativo 2022: mesma situação do 124728', 'sem efeito na base (liquidez)'),
    '137231': (EQ, OPE, 'corrigir', 'ITR 1T23 (126623) só individual; CelgT alienada em 2022; controle de Firminópolis em 01/06/2023', 'sem efeito na base (liquidez)'),
    # Hidrovias
    '17827': (EQ, OPE, 'corrigir', 'ITR 1T11 (13330) só individual; nos ITR 2T11 e 3T11 a própria companhia publica consolidado = individual (fase pré-operacional)', 'sem efeito na base (liquidez)'),
    # Locamerica / Companhia de Locação das Américas
    '67276': (EQ, OPE, 'corrigir', 'ITR 2T16 (58680) só individual; consolidação desde 11/05/2017 (Auto Ricci); a investida Agile não era operacional', 'aquisição da Auto Ricci em 11/05/2017'),
    '69260': (EQ, OPE, 'corrigir', 'ITR 3T16 (60190) só individual; idem 67276', 'aquisição da Auto Ricci em 11/05/2017'),
    '72888': (EQ, OPE, 'corrigir', 'DFP 2016 (65995) só individual; nota 2.1(c): consolidação desde 11/05/2017', 'aquisição da Auto Ricci em 11/05/2017'),
    '77086': (EQ, OPE, 'corrigir', 'ITR 1T17 (64636) só individual; nota: não havia empresas consolidadas em 31/03/2017', 'aquisição de 2018'),
    # Unicasa
    '38137': (EQ, OPE, 'corrigir', 'ITR 3T12 (22403) só individual; única controlada constituída em 08/10/2012', ''),
    # Movida
    '53149': (NAP, None, 'NA', 'companhia constituída em 01/10/2014: as janelas de 2014 antecedem a entidade e o individual também é zero; holding (receita individual 0 contra consolidada 60.263 mil no 4T14 e 1.213.502 mil em 2015), individual nunca equivalente', 'manter a restrição'),
    '53150': (NAP, None, 'NA', 'idem 53149', 'manter a restrição'),
    '53151': (NAP, None, 'NA', 'idem 53149', 'manter a restrição'),
    # Priner
    '68951': (EQ, OPE, 'corrigir', 'sem documento 2015 no acervo; Priner Locação constituída em 18/03/2016; a DFP 2017 (73032) publica 2016 consolidado = individual (204.112 mil)', ''),
    # TIM
    '100058': (EQ, OPE, 'corrigir', 'DFP 2019 (91425) só individual; em 2020 consolidado = individual; FiberCo constituída em dez/2020', 'sem efeito na base (liquidez)'),
    '123456': (EQ, OPE, 'corrigir', 'DFP 2021 (112106) só individual; ITR 1T21-3T21 com consolidado = individual (I-Systems/FiberCo sem efeito na receita e no lucro); em 31/12/2021 não havia controladas', 'Cozani consolidada de 30/04/2022 a 31/03/2023 (receita consolidada/individual 2022 = 1,037)'),
    '125935': (EQ, OPE, 'corrigir', 'ITR 1T22 (114219) só individual; Cozani adquirida em 20/04/2022', 'Cozani consolidada desde 30/04/2022'),
    '136514': (EQ, OBS, 'corrigir', 'PDF do 136514 (fontes/136514_anexo1.txt, l.1330): em 1º/04/2023 a Cozani foi incorporada, "não havendo mais empresa controlada"; 2T23-4T23 com consolidado = individual; ITR 2025 já só individual; I-Systems é coligada (equivalência nos dois escopos)', ''),
    '140072': (EQ, OBS, 'corrigir', 'PDF do 140072 (l.1344): idem 136514', ''),
    '142522': (EQ, OBS, 'corrigir', 'PDF do 142522 (l.1359): idem 136514', ''),
    '144695': (EQ, OBS, 'corrigir', 'PDF do 144695 (l.122): "a partir desta data, não há mais balanços consolidados"', ''),
    '154688': (EQ, OBS, 'corrigir', 'PDF do 154688 (l.22, l.900-908): grupo = TIM e coligada I-Systems (49%), sem controladas em 2024-2025', 'os ITR 2026 voltam a ter consolidado (receita 1,006-1,009 do individual); comparativos 2025 zerados neles ficam fora dos 55'),
    # Petz
    '109529': (EQ, OPE, 'corrigir', 'ITR 3T20 (97878) só individual; primeiras aquisições depois de 30/06/2021 (CDSG em 30/07/2021)', 'aquisições a partir de 07/2021'),
    '113174': (EQ, OPE, 'corrigir', 'DFP 2020 (109623) só individual; idem', 'aquisições a partir de 07/2021'),
    '116827': (EQ, OPE, 'corrigir', 'ITR 1T21 (114426) só individual; idem', 'aquisições a partir de 07/2021'),
    '119485': (EQ, OPE, 'corrigir', 'ITR 2T21 (119471) só individual; idem', 'aquisições a partir de 07/2021'),
    # Méliuz
    '98612': (EQ, OPE, 'corrigir', 'sem ITR 2019 no acervo; DFP 2019 (96797) só individual; Gana controlada desde 07/2020 e consolidada desde 22/08/2020', 'sem efeito na base (liquidez)'),
    '102488': (EQ, OPE, 'corrigir', 'DFP 2019 (96797) só individual; nota 2.1: sem controladas em 2019', 'sem efeito na base (liquidez)'),
    '104391': (EQ, OPE, 'corrigir', 'ITR 1T20 (96795) só individual; investidas adquiridas depois de 03/2020', 'sem efeito na base (liquidez)'),
    '107957': (EQ, OPE, 'corrigir', 'ITR 2T20 (96796) só individual; Gana controlada só desde 07/2020', 'sem efeito na base (liquidez)'),
    # Sendas
    '99878': (EQ, OPE, 'corrigir', 'sem documento 2018 no acervo; nota 2: consolidado só para 2019, após o controle do Éxito em 27/11/2019; os ITR 2020 publicam 2019 (1T-3T) com consolidado = individual', 'Éxito consolidado desde 27/11/2019; sem linha na base'),
    # Bemobi
    '97800': (PARCIAL, OPE, 'limitacao', 'aquisição em 30/09/2020: fluxos até 30/09/2020 sem controladas (individual equivalente), mas o balanço consolidado de 30/09/2020 inclui as adquiridas (receita consolidada/individual 1,18 em 2020 e 1,8 em 2021); a herança na observação trocaria também o balanço',
              'só no nível de operando, para fluxos; sem linha na base'),
    '102392': (EQ, OPE, 'corrigir', 'DFP 2019 (97790) só individual; nota 2.3: comparativos 2019 zerados por anteceder a aquisição de 30/09/2020', 'sem efeito na base (liquidez)'),
    '104115': (EQ, OPE, 'corrigir', 'ITR 1T20 (97791) só individual', 'sem efeito na base (liquidez)'),
    '108065': (EQ, OPE, 'corrigir', 'ITR 2T20 (97792) só individual', 'sem efeito na base (liquidez)'),
    '109845': (EQ, OPE, 'corrigir', 'janela até 30/09/2020: fluxos do ITR 3T20 (97800) só individual; aquisição no último dia', 'sem efeito na base (liquidez)'),
    # Boa Safra
    '124603': (EQ, OPE, 'corrigir', 'DFP 2021 (113253) só individual; consolidado só em 2022', 'controlada nova em 2022'),
    '126389': (EQ, OPE, 'corrigir', 'ITR 1T22 (115318) só individual', 'controlada nova em 2022'),
}
CONTABEIS = {'missing_or_invalid_feature', 'feature_not_known_at_signal', 'invalid_denominator', 'core_internal_gap_in_feature', 'mixed_scope_feature'}


def main():
    docs = pl.read_csv(OUT / 'documentos_55.csv', infer_schema_length=0)
    wins = pl.read_csv(OUT / 'janelas_restritas.csv', infer_schema_length=0)
    obs = pl.read_csv(OUT / 'observacoes_afetadas.csv', infer_schema_length=0)
    fontes = json.loads((E06 / 'fontes.json').read_text(encoding='utf8')) if (E06 / 'fontes.json').exists() else []
    assert set(V) == set(d.split('|')[-1] for d in docs['document_key']), 'veredito para cada um dos 55'
    # Equivalência comprovada no nível de operando, mas o mecanismo não existe no motor: decisão 'pendente'
    for k, (ver, nivel, dec, base, alerta) in list(V.items()):
        if nivel == OPE and dec == 'corrigir':
            V[k] = (ver, nivel, 'pendente', base, alerta)
    rows = []
    for d in docs.to_dicts():
        did = d['document_key'].split('|')[-1]
        ver, nivel, dec, base, alerta = V[did]
        w = wins.filter(pl.col('document_key') == d['document_key'])
        orig_ind = [x for x in w['original_so_individual'].to_list() if x is not None]
        pdfs = [f['arquivo'] for f in fontes if f.get('document_id') == did and f['arquivo'].endswith('.pdf')]
        o = obs.filter(pl.col('observation_document') == d['document_key'])
        rows.append({**{k: d[k] for k in ['company_id', 'empresa', 'tickers_v9', 'document_key', 'document_type', 'reference_date', 'filing_date',
                                          'n_regras', 'ordens_restritas', 'janelas_restritas', 'motivo_regra', 'evidence_available_date']},
                     'veredito': ver, 'nivel': nivel, 'decisao': dec, 'base_equivalencia': base, 'alerta': alerta,
                     'original_do_periodo_so_individual': (all(x == 'true' for x in orig_ind) if orig_ind else None),
                     'pdf_local': ';'.join(pdfs) if pdfs else None,
                     'fonte_regra': d['source_url'], 'fonte_regra_sha256': d['source_sha256'], 'localizacao_regra': d['localizacao'],
                     'pdf_regra_preservado_localmente': d['fonte_local_confere_sha256'],
                     'linhas_base_v9': o.height,
                     'formacoes_base_v9': ';'.join(sorted(set(x[:10] for x in o['formation_date'].to_list()))) if o.height else None})
    cls = pl.DataFrame(rows)
    cls.write_csv(OUT / 'documentos_55_classificados.csv')

    # Efeito esperado nas linhas da base v9
    ef = []
    for r in obs.to_dicts():
        did = r['observation_document'].split('|')[-1]
        ver, nivel, dec, _, _ = V[did]
        reasons = set((r['exclusion_reasons'] or '').split(';')) - {''}
        so_contabil = bool(reasons) and reasons <= CONTABEIS
        if dec not in ('corrigir', 'pendente'):
            efeito = 'sem efeito (documento não elegível)'
        elif r['formation_date'][:10] < '2013-03-31':
            efeito = 'sem efeito direto: formação anterior a 03/2013 (fora das datas da base; conta só para a maturação)'
        elif not so_contabil:
            efeito = 'sem efeito: continua excluída por motivo de mercado (' + r['primary_exclusion'] + ')'
        elif nivel == OBS:
            efeito = 'candidata a entrar na principal com a política na observação (herança do individual)'
        else:
            efeito = 'candidata a entrar só com o mecanismo de operando (comparativo individual equivalente); cenário'
        ef.append({'company_id': r['company_id'], 'empresa': r['name'], 'ticker': r['ticker'], 'reference_date': r['reference_date'],
                   'formation_date': r['formation_date'][:10], 'observation_document': r['observation_document'], 'nivel': nivel, 'decisao_documento': dec,
                   'included_main_v9': r['included_main'], 'primary_exclusion_v9': r['primary_exclusion'], 'exclusion_reasons_v9': r['exclusion_reasons'],
                   'so_motivos_contabeis': so_contabil, 'efeito_esperado': efeito})
    ef = pl.DataFrame(ef).sort('company_id', 'formation_date')
    ef.write_csv(OUT / 'efeito_esperado_escopo.csv')

    def entry(r):
        w = wins.filter(pl.col('document_key') == r['document_key'])
        return {'document_key': r['document_key'], 'company_id': r['company_id'], 'empresa': r['empresa'],
                'restricted_windows': [{'exercise_order': x['ordem'], 'start_date': x['inicio'], 'end_date': x['fim'], 'statements': x['quadros']} for x in w.to_dicts()],
                'equivalence': r['veredito'], 'basis': r['base_equivalencia'], 'comparability_alert': r['alerta'] or None,
                'evidence_available_date': r['evidence_available_date'],
                'evidence': {'rules': 'data/audits/heranca_escopo_final_B_20260926/documentary_control_rules_v2.json (category documented_scope_absence)',
                             'source_url': r['fonte_regra'], 'source_sha256': r['fonte_regra_sha256'], 'source_location': r['localizacao_regra'],
                             'local_pdf': r['pdf_local'], 'mechanical': 'E06 a_escopo/janelas_restritas.csv e cons_vs_ind_18.csv'}}
    c = cls.to_dicts()
    obs_list = [entry(r) for r in c if r['decisao'] == 'corrigir' and r['nivel'] == OBS]
    ope_list = [entry(r) for r in c if r['decisao'] == 'pendente' and r['nivel'] == OPE]
    lim_list = [entry(r) for r in c if r['decisao'] == 'limitacao']
    na_list = [entry(r) for r in c if r['decisao'] == 'NA']
    cand_obs = ef.filter(pl.col('efeito_esperado').str.starts_with('candidata a entrar na principal'))
    cand_ope = ef.filter(pl.col('efeito_esperado').str.starts_with('candidata a entrar só'))
    policy = {
        'schema_version': 1,
        'version': 'individual-inheritance-documented-absence-v2',
        'mode': 'individual_if_no_consolidated_at_period',
        'assumption': ('Inventário CVM local conhecido no corte, como na v1. Além disso, nos documentos listados em '
                       'documented_consolidated_absence o quadro consolidado existe só como preenchimento com zeros e a ausência de '
                       'consolidado está documentada no próprio protocolo; a lista vale a partir de evidence_available_date e só para '
                       'documentos em que o individual é equivalente (sem controladas na janela).'),
        'documented_consolidated_absence': obs_list,
        'operand_level_individual_equivalent': {
            'status': 'proposto; exige mecanismo novo no motor; chave desligada na principal e cenário próprio',
            'documents': ope_list},
        'not_eligible': {'limitacao': lim_list, 'nao_aplicavel': na_list},
        'implementation': {
            'observation_level': ('ScopePolicy.resolve (marketdata/analytics/scope_policy.py): antes do ramo '
                                  "elif any(True in d['regimes'] for d in known), tratar como sem consolidado (regimes sem True) os documentos "
                                  'cujo document_key esteja em documented_consolidated_absence e cujo evidence_available_date <= corte. '
                                  'O código atual ignora as chaves novas (o digest muda, a validação não falha).'),
            'operand_level': ('KnowledgeQuarters filtra todas as linhas pelo escopo da observação (self.rows/self.history com '
                              "r['consolidated'] == self.consolidated); a política por observação nunca troca um comparativo. Seria preciso permitir, só "
                              'nas janelas listadas, o operando individual do mesmo documento no lugar do consolidado restrito, com marca '
                              'scope_operand_individual_equivalent e sem relaxar a regra de não misturar escopos fora da lista.'),
            'cli': 'regenerate-derived <config> --scope-policy <este arquivo> ou chave scope_policy na configuração',
        },
        'expected_effect': {
            'documents': {'observacao': len(obs_list), 'operando': len(ope_list), 'limitacao': len(lim_list), 'nao_aplicavel': len(na_list)},
            'base_v9_rows_with_observation_document_among_55': ef.height,
            'candidates_main_observation_level': cand_obs.select('company_id', 'ticker', 'reference_date', 'formation_date').to_dicts(),
            'candidates_operand_level_scenario': cand_ope.select('company_id', 'ticker', 'reference_date', 'formation_date').to_dicts(),
            'note': 'candidatas: linhas excluídas na v9 só por motivos contábeis; a entrada depende do recálculo dos demais indicadores e filtros',
        },
    }
    (E06 / 'escopo_proposto.json').write_text(json.dumps(policy, ensure_ascii=False, indent=1), encoding='utf8')
    print(cls.group_by('decisao', 'nivel').agg(pl.len(), pl.col('company_id').n_unique().alias('companhias')).sort('decisao', 'nivel'))
    print(ef.group_by('efeito_esperado').agg(pl.len()).sort('len', descending=True))
    print(cand_obs.select('empresa', 'reference_date', 'formation_date'))
    print(cand_ope.group_by('empresa').agg(pl.len(), pl.col('formation_date').sort().str.join(',')))


if __name__ == '__main__':
    main()
