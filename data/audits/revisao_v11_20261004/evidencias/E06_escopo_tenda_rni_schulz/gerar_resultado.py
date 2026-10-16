"""E06: monta resultado.json a partir das tabelas desta pasta. Rodar da raiz do projeto, por último."""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
REL = OUT.relative_to(ROOT).as_posix()


def main():
    cls = pl.read_csv(OUT / 'a_escopo/documentos_55_classificados.csv', infer_schema_length=0)
    ef = pl.read_csv(OUT / 'a_escopo/efeito_esperado_escopo.csv', infer_schema_length=0)
    pol = json.loads((OUT / 'escopo_proposto.json').read_text(encoding='utf8'))
    itens = []
    for r in cls.to_dicts():
        did = r['document_key'].split('|')[-1]
        e = ef.filter(pl.col('observation_document') == r['document_key'])
        curto = {'candidata a entrar na principal': 'candidata na principal', 'candidata a entrar só': 'candidata só no cenário de operando',
                 'sem efeito: continua': 'segue excluída por mercado', 'sem efeito direto': 'formação antes de 03/2013 (só maturação)',
                 'sem efeito (documento': 'sem efeito'}
        def resume(t):
            return next((v for k, v in curto.items() if t.startswith(k)), t)
        efeito = '; '.join(f"{x['formation_date']} {resume(x['efeito_esperado'])}" for x in e.to_dicts()) or 'sem linha na base v9'
        wv = pl.read_csv(OUT / 'a_escopo/janelas_restritas.csv', infer_schema_length=0).filter(pl.col('document_key') == r['document_key'])
        janelas = ', '.join(sorted({f"{x['ordem'][:3]} {(x['inicio'] or '')[:7]}..{x['fim'][:7]}" for x in wv.to_dicts()}))
        nivel = {'observacao': 'observação', 'operando': 'operando'}.get(r['nivel'] or '', 'nenhum')
        prop = {'corrigir': 'individual herdado na observação (escopo_proposto.json)',
                'pendente': 'individual equivalente como operando (mecanismo novo; chave desligada, cenário)',
                'limitacao': 'manter a restrição (equivalência parcial)',
                'NA': 'manter a restrição'}[r['decisao']]
        evid = [f"regra documented_scope_absence ({r['n_regras']} regras) do ENET {did}, PDF sha256 {r['fonte_regra_sha256'][:16]}",
                'E06_escopo_tenda_rni_schulz/a_escopo/documentos_55_classificados.csv']
        if r['pdf_local']:
            evid += [p.split('evidencias/')[-1] for p in r['pdf_local'].split(';') if p.endswith('anexo1.pdf')]
        criterio = r['decisao'] in ('corrigir', 'pendente', 'NA')
        itens.append({
            'id': f'E06-a-{did}', 'empresa': r['empresa'], 'company_id': r['company_id'], 'ticker': r['tickers_v9'] or '',
            'data_formacao': (r['formacoes_base_v9'] or '').replace(';', ', '),
            'data_disponibilidade_evidencia': r['evidence_available_date'],
            'achado': (f"{r['document_type']} {r['reference_date']} ({did}, recebido {r['filing_date']}): restrito {janelas}. "
                       f"{r['veredito']}: {r['base_equivalencia']}." + (f" Alerta: {r['alerta']}." if r['alerta'] else '') + f" Base v9: {efeito}."),
            'decisao': r['decisao'], 'evidencias': evid, 'criterio_fechamento_atendido': criterio,
            'valor_original': 'consolidado restrito (zeros documentados)',
            'valor_proposto': prop,
            'observacao': ({'68951': 'sem documento de 2015 no acervo e PDF da regra não preservado: equivalência pela nota revisada e pela DFP 2017 (2016 consolidado = individual)',
                            '99878': 'sem documento de 2018 no acervo e PDF da regra não preservado: equivalência pela nota revisada e pelos ITR 2020 (2019 1T-3T consolidado = individual)'}.get(did)
                           or ''),
        })
    for it in itens:
        if not it.get('observacao'):
            it.pop('observacao', None)
    tenda = json.loads((OUT / 'b_tenda/resumo_tenda.json').read_text(encoding='utf8'))
    itens.append({
        'id': 'E06-b-tenda-125703', 'empresa': 'CONSTRUTORA TENDA S.A.', 'company_id': 'BR_CVM_021148', 'ticker': 'TEND3',
        'data_formacao': '2023-06-30, 2023-09-30, 2023-12-31', 'data_disponibilidade_evidencia': '2023-05-03',
        'achado': ('O 125703 está no índice dfp_cia_aberta_2023 como DFP com DT_REFER 2023-03-31, recebido em 2023-05-03, mesmo dia do ITR 125713. '
                   'Coluna ÚLTIMO = 1T23 (janela 2023-01-01..2023-03-31): 906 de 992 linhas iguais ao ITR 125713, com DRE (receita 651.443 mil, lucro -43.685 mil), BPA, DMPL e DVA idênticos e a DFC com o mesmo multiconjunto de 40 valores em outra ordem; '
                   'coluna PENÚLTIMO = exercício 2022: 994 de 1.011 linhas iguais à DFP 124040 (receita 2.412.586 mil, lucro -555.713 mil). O PDF anexo do 125703 é o release do 1T23 (sha256 idêntico ao do 125713) e as demonstrações de 31/03/2023 (texto difere do 125713 em 1 linha de 2.139). '
                   'Efeito na v9: formação 2023-06-30 com documento 125703 excluída (crescimento e ativo médio ausentes, documentos ambíguos); a inferência fiscal leu exercício encerrado em março: '
                   'formação 2023-09-30 usa crescimento do trimestre (13,33%, meses esperados 3, alerta irregular) e formação 2023-12-31 fica com crescimento NA (janela abr-set não publicada).'),
        'decisao': 'corrigir',
        'evidencias': [f'{REL}/b_tenda/regra_documental_125703.json', f'{REL}/b_tenda/comparacao_resumo.csv', f'{REL}/b_tenda/comparacao_conta_a_conta.csv',
                       f'{REL}/b_tenda/contas_chave.csv', f'{REL}/b_tenda/indice_cvm_tenda_2022_2023.csv', f'{REL}/b_tenda/efeito_esperado_tenda.csv',
                       f'{REL}/fontes/125703.zip', f'{REL}/fontes/125703_anexo0.pdf', f'{REL}/fontes/125703_anexo1.pdf', f'{REL}/fontes/125713.zip',
                       'https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento=125703',
                       'data/raw/cvm/dfp/dfp_cia_aberta_2023.zip', 'data/raw/cvm/itr/itr_cia_aberta_2023.zip', 'data/research/round3/raw/dfp_cia_aberta_2022.zip'],
        'criterio_fechamento_atendido': True,
        'valor_original': 'documento de observação de 2023-03-31 = DFP 125703; exercício fiscal inferido = março',
        'valor_proposto': ('125703 fora da escolha de documento e da inferência fiscal (evidence_available_date 2023-05-03); observação 2023-03-31 = ITR 125713 (crescimento 1T23 12,04%, candidata +1); '
                           f"crescimento da formação 2023-09-30 = 12,71% (6M23/6M22) e da 2023-12-31 = 20,59% (9M23/9M22)"),
        'observacao': 'regra proposta com status pending e campo novo changes.exclude_from (o catálogo atual só corrige datas de contas)',
    })
    arit = {r['company_id']: r for r in json.loads((OUT / 'c_rni_schulz/aritmetica_comparativos.json').read_text(encoding='utf8'))}
    prop = {p['company_id']: p for p in json.loads((OUT / 'c_rni_schulz/proposta_metadado.json').read_text(encoding='utf8'))['propostas']}
    for cid, nome, tk, doc, form, ini, ok, rec, rec_ant, cres in [
            ('BR_CVM_020451', 'RNI NEGÓCIOS IMOBILIÁRIOS S.A.', 'RDNI3', '81209', '2019-03-31', '2017-12-01 -> 2017-01-01', '2019-03-14', '182.606', '289.715', '-36,97%'),
            ('BR_CVM_014664', 'SCHULZ S.A.', 'SHUL4', '91218', '2020-03-31', '2018-01-31 -> 2018-01-01', '2020-02-27', '1.060.404', '946.587', '12,02%')]:
        a, p = arit[cid], prop[cid]
        def n(x):
            return f"{float(x):,.0f}".replace(',', '.') if x is not None else 'NA'
        c, b, t5 = a['comparativo_no_documento'], a['balancos'], a['T5']
        k = sorted(b)
        caixa = {kk[-10:]: b[kk] for kk in k if kk.startswith('caixa')}
        aplic = {kk[-10:]: b[kk] for kk in k if kk.startswith('aplicacoes')}
        pl_ = {kk[-10:]: b[kk] for kk in k if kk.startswith('PL')}
        d0, d1 = sorted(caixa)
        soma = any(t['teste'].startswith('T2a') and '1.01.02' in t['detalhe'].split('confere com')[-1] for t in a['testes'])
        cx = (lambda d: float(caixa[d]) + (float(aplic[d]) if soma and aplic.get(d) is not None else 0))
        testes = (f"DFC: saldo inicial {n(c['dfc_saldo_inicial_6.05.01'])} = caixa{' + aplicações' if soma else ''} em {d0} ({n(cx(d0))}) e saldo final {n(c['dfc_saldo_final_6.05.02'])} = caixa{' + aplicações' if soma else ''} em {d1} ({n(cx(d1))}); "
                  f"lucro da DFC {n(c['dfc_lucro_6.01.01.01'])} = lucro da DRE {n(c['lucro_3.11'])}; DMPL: saldo inicial {n(c['dmpl_saldo_inicial_5.01'])} = PL em {d0} e final {n(c['dmpl_saldo_final_5.07'])} = PL em {d1}; "
                  f"ITR do exercício com acumulados desde 01/01; receita anual {n(t5['receita_comparativa'])} - 9M {n(t5['receita_9m_itr'])} = 4º trimestre {n(t5['q4_implicito'])}, perto da média trimestral dos ITR")
        itens.append({
            'id': f'E06-c-{doc}', 'empresa': nome, 'company_id': cid, 'ticker': tk, 'data_formacao': form, 'data_disponibilidade_evidencia': ok,
            'achado': (f"DFP {doc}: DT_INI_EXERC da coluna PENÚLTIMO errado na fonte ({ini}); a DFP anterior ({p['documento_anterior'].split('|')[-1]}) repete o erro. "
                       f"Os 9 testes aritméticos passam ({sum(t['resultado'] for t in a['testes'])}/9): {testes}. Na v9 o crescimento ({cres} = {rec}/{rec_ant} mil - 1) já é anual sobre anual, mas "
                       f"revenue_growth_comparative_months = {p['efeito_base_v9'][0]['revenue_growth_comparative_months']:.0f} e o alerta de período irregular está ligado, porque revenue_growth_period lê economic_starts bruto. "
                       f"O catálogo documentary_metadata_v2 já tem {p['regras_de_conta_ja_aprovadas']['quantidade']} regras de conta aprovadas para os dois documentos" + (f"; faltam {p['contas_sem_regra_aprovada']} linhas de conta (DFC 6.02.01), propostas como regras pendentes." if p['contas_sem_regra_aprovada'] else ', que cobrem todas as contas candidatas com o início errado.')),
            'decisao': 'corrigir',
            'evidencias': [f'{REL}/c_rni_schulz/testes_aritmeticos.csv', f'{REL}/c_rni_schulz/aritmetica_comparativos.json', f'{REL}/c_rni_schulz/proposta_metadado.json',
                           f'{REL}/c_rni_schulz/efeito_base_v9.csv', 'data/audits/v10b_20260930/documentary_metadata_v2.json',
                           'data/research/round3/raw/dfp_cia_aberta_2017.zip, dfp_cia_aberta_2018.zip, dfp_cia_aberta_2019.zip, itr_cia_aberta_2017.zip, itr_cia_aberta_2018.zip'],
            'criterio_fechamento_atendido': True,
            'valor_original': f"economic_starts {p['economic_starts_atual']}; meses do comparativo {p['efeito_base_v9'][0]['revenue_growth_comparative_months']:.0f}; irregular True",
            'valor_proposto': f"economic_starts {p['economic_starts_proposto']}; meses do comparativo 12; irregular False; revenue_growth_pct inalterado ({cres})",
            'observacao': 'correção só de metadado; valores, contas e escopo inalterados; evidência conhecida antes da formação',
        })
    pad = pl.read_csv(OUT / 'd_padtec/correcoes_valor.csv', infer_schema_length=0)
    for ref, form, giro, ttm in [('2017-03-31', '2017-06-30', '-0,270973', '-43.848.000'), ('2017-06-30', '2017-09-30', '-0,663139', '-96.923.000')]:
        ev = pad.filter((pl.col('reference_date') == ref) & (pl.col('variable') == 'asset_turnover_ttm'))['evidence'][0]
        itens.append({
            'id': f'E06-d-padtec-{ref}', 'empresa': 'PADTEC HOLDING S.A.', 'company_id': 'BR_CVM_018414', 'ticker': 'PDTC3', 'data_formacao': form,
            'data_disponibilidade_evidencia': pad.filter(pl.col('reference_date') == ref)['evidence_available_date'][0],
            'achado': ev, 'decisao': 'NA',
            'evidencias': [f'{REL}/d_padtec/correcoes_valor.csv', f'{REL}/d_padtec/aritmetica_padtec.json', f'{REL}/d_padtec/painel_padtec_2015_2017.csv', f'{REL}/d_padtec/base_v9_padtec.csv'],
            'criterio_fechamento_atendido': True,
            'valor_original': f'asset_turnover_ttm = {giro} (revenue_ttm = {ttm} R$)',
            'valor_proposto': 'asset_turnover_ttm = NA e revenue_ttm = NA (action na), sem imputar; winsorizadas recalculadas por último',
            'observacao': 'referência do painel; a formação é o trimestre seguinte',
        })
    files = sorted(p.relative_to(ROOT).as_posix() for p in OUT.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.parent.name != 'fontes')
    files.append(f'{REL}/resultado.json')
    nf = [p for p in (OUT / 'fontes').iterdir() if p.is_file()]
    files.append(f"{REL}/fontes/ ({len(nf)} arquivos: {sum(p.suffix == '.zip' for p in nf)} pacotes ENET .zip, {sum(p.suffix == '.pdf' for p in nf)} PDFs e {sum(p.suffix == '.txt' for p in nf)} textos; lista e sha256 em fontes.json)")
    files = sorted(set(files))
    ex = pol['expected_effect']
    res = {
        'tema': 'E06_escopo_tenda_rni_schulz',
        'resumo': (
            f"(a) Os 55 documentos com consolidado ausente e documentado (18 companhias; categoria documented_scope_absence, 11.927 regras) foram listados e testados. "
            f"Individual equivalente em 49: 10 no nível da observação (decisão corrigir: TIM 2024-2025 e Rio Paranapanema 2024-2025, controlada incorporada; consumíveis pela política de escopo com lista explícita) "
            f"e 39 só no nível de operando (decisão pendente: comparativos de períodos sem controladas, mas o motor não tem o mecanismo); 3 limitações (CELGPAR 124728 e 135185, Bemobi 97800) e 3 NA (Movida). "
            f"Proposta em escopo_proposto.json (formato da política, carrega no ScopePolicy). Efeito esperado: 5 linhas da TIM candidatas na principal (formações 2024-06-30, 2024-09-30, 2024-12-31, 2025-03-31 e 2026-03-31); "
            f"20 linhas de 7 companhias candidatas só com o mecanismo de operando (cenário); as outras 22 das 47 linhas seguem excluídas (mercado, formação antes de 2013 ou documento não elegível). "
            f"(b) Tenda 125703 é o 1T23 entregue no formulário DFP no mesmo dia do ITR 125713 (contas iguais e o mesmo PDF); regra documental de exclusão da escolha de documento e da inferência fiscal, evidence_available_date 2023-05-03; efeito +1 candidata (2023-06-30) e crescimento corrigido em 2023-09-30 (12,71%) e 2023-12-31 (20,59%). "
            f"(c) RNI 81209 e Schulz 91218: 9 de 9 testes aritméticos (DFC, DMPL, ITR) provam comparativos anuais; as regras de conta já existem aprovadas, falta corrigir economic_starts no inventário (meses 1 e 11 -> 12; alerta irregular desliga; crescimento inalterado). "
            f"(d) Padtec: TTM misto reproduzido ao real (-43.848.000 e -96.923.000); NA em asset_turnover_ttm e revenue_ttm nas referências 2017-03-31 e 2017-06-30 (correcoes_valor.csv)."),
        'itens': itens,
        'regra_proposta': (
            '1) Escopo: herdar o individual quando o consolidado do documento estiver ausente e documentado no próprio protocolo (quadro só com zeros de preenchimento) e o individual for equivalente, '
            'isto é, sem controladas na janela (o documento original do período tem só individual, ou a companhia publica consolidado = individual, ou a controlada única foi incorporada antes da janela); '
            'lista explícita de document_key com evidence_available_date em escopo_proposto.json; no nível da observação quando o consolidado falta no período corrente (10 documentos), no nível de operando quando falta só no comparativo (39, mecanismo novo, cenário). '
            'Coligadas não impedem a equivalência; holding com operação em controladas nunca é equivalente. '
            '2) Documento tipado como DFP cuja data de referência não é fim de exercício e cujas colunas reproduzem o ITR do mesmo dia e a DFP anterior sai da escolha do documento e da inferência do exercício fiscal (regra documental, data de disponibilidade = recebimento). '
            '3) DT_INI_EXERC errado em coluna anual é corrigido só com prova aritmética no próprio pacote (DFC: saldos inicial e final = caixa dos balanços; DMPL: saldos = PL; lucro da DFC = DRE; ITR do exercício começando em 01/01), e o inventário de documentos deriva economic_starts depois das regras aprovadas conhecidas no corte. '
            '4) TTM que soma anual reapresentado com acumulado original de base diferente vira NA, com motivo, sem imputação.'),
        'arquivos_gravados': files,
        'pendencias': [
            'Mecanismo de operando (KnowledgeQuarters filtra todas as linhas pelo escopo da observação): 39 documentos e 20 linhas candidatas dependem dele; propor como chave desligada e cenário.',
            'ScopePolicy.resolve precisa consumir documented_consolidated_absence (o código atual ignora a chave; o arquivo carrega e muda o digest).',
            'A política nova muda scope_policy_sha256 de todas as observações e a exportação analítica recusa mistura de políticas: a rodada contábil v11 tem de ser completa com a política nova, sem reaproveitar partições v10g só das afetadas (como fez run_affected.json).',
            'TIM ITR 2026 (156650 e 159696): comparativos 2025 consolidados zerados e consolidado de volta em 2026 (receita 1,006-1,009 do individual); fora dos 55; a formação 2026-06-30 segue excluída; exige regra documental nova lida no PDF.',
            'CELGPAR 124728/135185: data da alienação da CelgT em 2022 não conferida (PDF não preservado); sem efeito na base (liquidez).',
            'Bemobi 97800: equivalência só para fluxos até 30/09/2020; sem linha na base.',
            '52 dos 55 PDFs citados nas regras não estão mais no disco (limpezas); URL e sha256 seguem nas regras; re-baixados só os 5 da TIM com efeito na principal e os 2 da Tenda.',
            'Regra da Tenda usa campo novo (changes.exclude_from); precisa ser consumida na montagem dos documentos v11, em QuarterlyResearch.observations, em KnowledgeQuarters.fiscal_year_end_month e em revenue_growth_period.',
            'RNI/Schulz: 4 linhas DFC 6.02.01 da Schulz sem regra aprovada (regras pendentes propostas em proposta_metadado.json).',
            'Padtec 2016-12-31 (formação 2017-03-31): giro 0,0043 com receita anual reapresentada (só continuadas) sobre ativo médio que inclui 2015 com a Padtec operacional; mesma mistura de bases, não negativo; não corrigido aqui.',
            'Raia 2012-03-31 e EMAE 2011: formações anteriores a 03/2013, contam só para a maturação.',
        ],
        'usou_rede': True,
    }
    (OUT / 'resultado.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf8')
    print(len(itens), 'itens;', len(files), 'arquivos')


if __name__ == '__main__':
    main()
