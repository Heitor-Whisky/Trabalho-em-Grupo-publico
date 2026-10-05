import json
from collections import Counter
from pathlib import Path

import polars as pl

E = Path('data/audits/revisao_v11_20261004/evidencias/E06_escopo_tenda_rni_schulz')
res = json.loads((E / 'resultado.json').read_text('utf8'))
cls = {r['document_key'].split('|')[-1]: r for r in
       pl.read_csv(E / 'a_escopo/documentos_55_classificados.csv', infer_schema_length=0).iter_rows(named=True)}

ALERTA_GEPA = ("TTM, crescimento same_doc e ativo médio dos ITR/DFP 2024 usam trimestres e saldos individuais de 2023, quando a controlada "
               "ainda operava: receita consolidada/individual de 1,019 a 1,024 em todos os trimestres de 2023 (cons_vs_ind_18.csv). Ex.: FY23 "
               "individual 1.365.524 x consolidado 1.391.868 mil; crescimento FY24 -11,8% (individual) x -13,5% (base consolidada); ativo "
               "31/03/2023 individual 3.693.288 x consolidado 3.695.600 mil (0,06%)")

itens = []
for it in res['itens']:
    i = it['id']
    doc = i.split('-')[-1]
    if i.startswith('E06-a-'):
        c = cls[doc]
        if c['decisao'] == 'pendente':
            origem = ('documento original do período só com individual' if c['original_do_periodo_so_individual'] == 'true'
                      else 'consolidado = individual publicado em documento posterior, ou fluxos só individuais na janela')
            itens.append(dict(
                id=i, veredito='corrigido', decisao_final='limitacao',
                valor_final='restrição documentada mantida na principal (consolidado restrito); sem herança de operando individual na v11',
                motivo=('Classificação de equivalência do comparativo conferida na evidência mecânica gravada (janelas_restritas.csv, cons_vs_ind_18.csv: '
                        + origem + '; base: ' + c['base_equivalencia'][:220] + '). Decisão corrigida de pendente para limitação. O motor não tem '
                        'mecanismo de operando: KnowledgeQuarters filtra self.rows e self.history pelo escopo da observação, e ScopePolicy decide só '
                        'a observação inteira. Esse mecanismo também não está na lista B aprovada do PLANO_V11. Pelo contraponto 8, item que não '
                        'fecha vira limitação documentada; só reabre como cenário se o mecanismo for construído. O PDF da regra não está preservado '
                        'localmente; a URL e o sha256 seguem na regra.')))
        elif c['decisao'] == 'limitacao':
            itens.append(dict(
                id=i, veredito='confirmado', decisao_final='limitacao',
                valor_final='restrição mantida (equivalência só de fluxos ou só de saldos)',
                motivo='Equivalência parcial confirmada nos dados (' + c['base_equivalencia'][:260] + '). Sem efeito na base v9: a linha é excluída por liquidez ou não existe.'))
        elif c['decisao'] == 'NA':
            itens.append(dict(
                id=i, veredito='confirmado', decisao_final='NA',
                valor_final='restrição mantida; o individual nunca é equivalente (holding constituída em 01/10/2014)',
                motivo=('As janelas de 2014 antecedem a entidade, e o individual também é zero. É uma holding com operação nas controladas: '
                        'receita individual 0 contra consolidada de 60.263 mil no 4T14. Sem efeito na principal.')))
        else:  # nível da observação
            if doc == '136514':
                itens.append(dict(
                    id=i, veredito='corrigido', decisao_final='corrigir',
                    valor_final=('herança do individual na observação (lista documented_consolidated_absence, evidence_available_date 2024-05-06), '
                                 'COM alerta de comparabilidade: data_evento_economico 2023-04-01 (incorporação da Cozani) dentro da janela do ativo '
                                 'médio; a linha sai no cenário sem_quebra_comparabilidade'),
                    motivo=('O PDF 136514 (fontes/136514_anexo1.txt l.1330, sha256 conferido) confirma a incorporação da Cozani em 01/04/2023 e '
                            'que não há mais controlada; de 2T23 a 4T23, consolidado = individual. Os fluxos TTM ficam exatos, porque o 1T23 '
                            'individual se cancela (FY23 - 1T23 = 2T a 4T23). O crescimento same_doc usa o 1T23 individual (5.649.267 x 5.640.155 '
                            'mil, diferença de 0,16%). Mas a herança troca TODO o histórico para individual. Assim, '
                            'assets_prior_year_at_current_cutoff passa a ser o balanço individual de 31/03/2023, quando a Cozani ainda era '
                            'controlada: 53.465.472 x 56.592.736 mil consolidado, -5,5% (basic_candidate_accounts_v10g). O ativo médio fica cerca '
                            'de 2,8% menor, e roa_pct, asset_turnover e cfo_assets_pct, cerca de 2,9% maiores. O teste de equivalência proposto só '
                            'olhou as janelas restritas, não os operandos históricos que a troca de escopo altera. O item exige o alerta de '
                            'comparabilidade (inputs.comparability_alerts) e código novo em ScopePolicy.resolve.')))
            elif doc in ('140072', '142522', '144695', '154688'):
                extra = {
                    '140072': 'ativo de 30/06/2023 individual = consolidado (55.706.609 mil); 1S23 individual 11.512.527 x consolidado 11.503.415 mil (0,08%)',
                    '142522': 'ativo de 30/09/2023 individual = consolidado (55.972.967 mil); 9M23 individual x consolidado, 0,05%',
                    '144695': 'ativo de 31/12/2023 individual = consolidado (55.260.156 mil); FY23 individual 23.843.006 x consolidado 23.833.893 mil (0,04%)',
                    '154688': ('exercícios 2024 e 2025 sem controladas; a V8.Tech só foi adquirida em 30/01/2026, depois da data de referência '
                               '(nota 40, eventos subsequentes, fontes/154688_anexo1.txt l.3732 a 3749)'),
                }[doc]
                itens.append(dict(
                    id=i, veredito='confirmado', decisao_final='corrigir',
                    valor_final='herança do individual na observação (lista documented_consolidated_absence; evidence_available_date = recebimento do próprio documento)',
                    motivo=('O PDF re-baixado do RAD, com sha256 conferido em fontes.json, confirma a ausência de controladas: a Cozani foi '
                            'incorporada em 01/04/2023, e a I-Systems é coligada, com o mesmo tratamento nos dois escopos. Todos os operandos da '
                            'observação (TTM, comparativo same_doc e saldo de 12 meses antes) caem em períodos sem controladas: ' + extra + '. '
                            'Na base v9, a linha é excluída só por motivo contábil (core_internal_gap_in_feature ou missing_or_invalid_feature), '
                            'com presença 1,0 e retorno disponível; portanto é candidata na principal. Condição: ScopePolicy.resolve tem de '
                            'consumir a lista; hoje resolve devolve consolidated_present_at_period (conferido).')))
            elif doc in ('136629', '141161', '143167', '145123'):
                itens.append(dict(
                    id=i, veredito='corrigido', decisao_final='corrigir',
                    valor_final='herança do individual na observação, COM alerta de comparabilidade (a incorporação da controlada em dez/2023 cai dentro das janelas de TTM, crescimento e ativo médio)',
                    motivo=('O período corrente não tem controladas: os ITR 2025-2026 só trazem individual, e o balanço consolidado da DFP 2023 '
                            'vem zerado. Porém, ' + ALERTA_GEPA + '. A equivalência não é exata nos operandos de 2023: o perímetro fica cerca de '
                            '2% menor. O PDF da regra não está preservado; só há URL e sha256 na regra. Sem efeito na base: a linha é excluída '
                            'por liquidez.')))
            elif doc == '156115':
                itens.append(dict(
                    id=i, veredito='confirmado', decisao_final='corrigir',
                    valor_final='herança do individual na observação (exercício 2025 e comparativo 2024 sem controladas)',
                    motivo=('Todos os operandos (2024-2025) são posteriores à incorporação de dez/2023, e os ITR 2025-2026 só trazem individual. '
                            'Não há linha na base v9: a DFP foi recebida em 2026-04-09 e a companhia é excluída por liquidez. O PDF da regra não '
                            'está preservado; a conclusão vem da evidência mecânica.')))
    elif i == 'E06-b-tenda-125703':
        itens.append(dict(
            id=i, veredito='corrigido', decisao_final='corrigir',
            valor_final=('125703 retirado do inventário de documentos v11 (documents_v11.parquet) E das linhas das contas candidatas v11 '
                         '(basic, current e legacy), com registro de exclusão (document_key, motivo, evidência, evidence_available_date 2023-05-03). '
                         'A observação 2023-03-31 passa a ser o ITR 125713. revenue_growth_pct: 12,04% (1T23/1T22, formação 2023-06-30), '
                         '12,71% (6M23/6M22, formação 2023-09-30) e 20,59% (9M23/9M22, formação 2023-12-31)'),
            motivo=('Fatos confirmados nas fontes brutas (dfp_cia_aberta_2023.zip e itr_cia_aberta_2023.zip, com os mesmos sha256 da regra). '
                    'O índice da CVM traz o 125703 como DFP com DT_REFER 2023-03-31 e o 125713 como ITR, ambos recebidos em 2023-05-03. A '
                    'coluna ÚLTIMO do 125703 é o 1T23: 3.01 = 651.443, 6.01 = -997, ativo = 4.176.858 e PL = 676.747 mil, iguais ao 125713. A '
                    'DFC tem os mesmos valores não nulos, com códigos trocados (ex.: 6.01.01.02 é D&A no DFP e plano de opções no ITR). O '
                    'release tem sha256 idêntico (988910ff...) e as demonstrações diferem em 1 linha. Crescimentos recalculados: '
                    '651.443/581.412, 1.361.895/1.208.310 e 2.148.207/1.781.487. A v10g confirma o mecanismo do erro: observations() escolhe '
                    'o DFP (no document_key, DFP vem antes de ITR) e marca ambiguous_original_documents, o que zera os operandos fora dos '
                    'documentos concorrentes (ativo médio, crescimento). fiscal_year_end_month lê o DFP de março e fixa fiscal_start em '
                    '2023-04-01: o crescimento sai 13,33% (só o trimestre) em 2023-06-30 e NA em 2023-09-30. Na v9, a linha 2023-03-31 só tem '
                    'motivos contábeis (presença 1,0, retorno de 16,48%): é +1 candidata. CORREÇÃO DO FORMATO: o envelope proposto '
                    '(changes.exclude_from) não é consumível. DocumentaryMetadata rejeita com ValueError "Metadata corrections need exact '
                    'account selectors and only start/end dates" (testado). NÃO existe mecanismo no motor que tire um documento de '
                    'observations() e de fiscal_year_end_month: AccountingControls só corrige ou restringe linhas (o DFP continuaria '
                    'escolhido e continuaria fixando março); DocumentaryMetadata só muda datas de linhas; ambiguous_references exclui a '
                    'observação. Alternativa mínima: filtrar o documento na preparação (preparar_v11.py). O mesmo inventário alimenta '
                    'derived_regeneration/observations, KnowledgeQuarters (allowed, concurrent e document_metadata, que chega a '
                    'fiscal_year_end_month), ScopePolicy e estimation_preparation.revenue_growth_period (inputs.documents). As linhas também '
                    'saem das contas candidatas, porque KnowledgeQuarters.history (usado por AccountingBasis) não é filtrado pelo inventário, '
                    'e a DFC embaralhada concorreria pela janela 2023-01-01..2023-03-31. Alternativa equivalente: código novo que leia '
                    'exclude_from e filtre documentos e linhas nesse mesmo ponto.')))
    elif i == 'E06-c-81209':
        itens.append(dict(
            id=i, veredito='confirmado', decisao_final='corrigir',
            valor_final=('economic_starts de BR_CVM_020451|DFP|2018-12-31|1|81209: [2017-12-01, 2018-01-01] -> [2017-01-01, 2018-01-01]; '
                         'revenue_growth_comparative_months 1 -> 12; revenue_growth_period_irregular False; revenue_growth_pct -36,97% '
                         'inalterado (182.606/289.715)'),
            motivo=('Identidades refeitas da fonte bruta (round3/raw/dfp_cia_aberta_2018.zip, sha256 280dcf5a..., o mesmo das regras). Na '
                    'DFC PENÚLTIMO, 6.05.01 = caixa de 31/12/2016 (199.814 consolidado; 80.488 individual) e 6.05.02 = caixa de 31/12/2017 '
                    '(98.072). Na DMPL, 5.01 = PL de 31/12/2016 (754.110 consolidado; 734.483 individual). O lucro da DFC é igual ao da DRE '
                    '(-93.669). Uma janela iniciada em 01/12/2017 não poderia abrir com os saldos de 31/12/2016: o comparativo é anual. As 27 '
                    'regras aprovadas do 81209 em documentary_metadata_v2.json têm evidence_available_date 2019-03-14, igual ao recebimento; '
                    'não há informação posterior. Falta só o inventário, porque revenue_growth_period lê documents.economic_starts bruto. O '
                    'ajuste estático do inventário só é seguro em ponto no tempo para este documento e para o 91218.')))
    elif i == 'E06-c-91218':
        itens.append(dict(
            id=i, veredito='confirmado', decisao_final='corrigir',
            valor_final=('economic_starts de BR_CVM_014664|DFP|2019-12-31|1|91218: [2018-01-31, 2019-01-01] -> [2018-01-01, 2019-01-01]; '
                         'revenue_growth_comparative_months 11 -> 12; revenue_growth_period_irregular False; revenue_growth_pct 12,02% '
                         'inalterado (1.060.404/946.587)'),
            motivo=('Identidades refeitas da fonte bruta (round3/raw/dfp_cia_aberta_2019.zip, sha256 bc82a116..., o mesmo das regras). Na '
                    'DFC PENÚLTIMO, 6.05.01 = 1.01.01 + 1.01.02 de 31/12/2017 (287.701 = 74.923 + 212.778 no consolidado; 272.505 = 59.727 + '
                    '212.778 no individual) e 6.05.02 = caixa + aplicações de 31/12/2018 (299.123). Na DMPL, 5.01 = PL de 31/12/2017 '
                    '(487.196). O lucro da DFC é igual ao da DRE (70.215): o comparativo é anual. As 31 regras aprovadas do 91218 têm '
                    'evidence_available_date 2020-02-27, igual ao recebimento. As 4 regras novas (DFC 6.02.01) são válidas no formato '
                    'DocumentaryMetadata (testado), mas estão pending, e o motor as ignora. Elas não são necessárias para o metadado do '
                    'crescimento (com as regras aprovadas, o menor início já é 2018-01-01) e não afetam regressoras da base.')))
    elif i.startswith('E06-d-padtec'):
        ref = i.replace('E06-d-padtec-', '')
        nums = {'2017-03-31': ('941.000 + 233.000 - 45.022.000 = -43.848.000', '-43.848.000 / 161.817.000 = -0,27097', '902.000', '2017-06-30'),
                '2017-06-30': ('941.000 + 486.000 - 98.350.000 = -96.923.000', '-96.923.000 / 146.158.000 = -0,66314', '942.000', '2017-09-30')}[ref]
        itens.append(dict(
            id=i, veredito='confirmado', decisao_final='NA',
            valor_final=(f'asset_turnover_ttm = NA e revenue_ttm = NA (action na) em BR_CVM_018414, referência {ref} (formação {nums[3]}). '
                         'Na base, asset_turnover fica NA; como a feature não é obrigatória, a linha permanece. A winsorização é recalculada por último'),
            motivo=(f'Conta refeita nas contas candidatas v10g: TTM = anual 2016 reapresentado (DFP 63713, só continuadas) + acumulado 2017 - '
                    f'acumulado 2016 original = {nums[0]}; giro = {nums[1]}, igual ao painel e à base v9. O acumulado 2016 reapresentado no '
                    f'ITR 2017 e o revenue_ttm_restated ({nums[2]}) mostram a mistura de bases. Formato conferido: correcoes_valor.csv tem '
                    'company_id, reference_date, variable, action=na, reason e evidence (as colunas extras são toleradas); asset_turnover_ttm e '
                    'revenue_ttm existem no painel v10g e no painel_formacao v9. apply_value_corrections rodado a seco no subconjunto da '
                    'Padtec atinge exatamente as 2 linhas e a linhagem de asset_turnover_ttm. Sem imputação e sem informação posterior.')))
    else:
        raise SystemExit('id sem regra: ' + i)

assert len(itens) == len(res['itens']) == 60 and len({x['id'] for x in itens}) == 60
assert {x['id'] for x in itens} == {x['id'] for x in res['itens']}

lacunas = [
    ("ScopePolicy.resolve ignora documented_consolidated_absence: testado, a TIM 136514 continua consolidated_present_at_period com "
     "escopo_proposto.json. É preciso implementar, antes do ramo consolidated_present_at_period, que documento listado com "
     "evidence_available_date <= corte conta como sem consolidado. A mudança altera o sha256 de scope_policy.py, que entra no run_id de "
     "derived_regeneration e em QuarterlyResearch.code. Com a política v1, os resultados v4 a v9 continuam iguais, mas uma nova execução "
     "exige pasta de saída nova."),
    ("Higiene do arquivo de política: escopo_proposto.json carrega operand_level_individual_equivalent, not_eligible, implementation e "
     "expected_effect. ScopePolicy aceita (o digest inclui tudo), mas qualquer edição de documentação muda scope_policy_sha256 de todas as "
     "observações. Usar um arquivo enxuto (schema_version, version, mode, assumption e documented_consolidated_absence) e deixar o resto na "
     "evidência."),
    ("A política nova muda scope_policy_sha256 de todas as observações, e analytical_export recusa mistura de políticas. Por isso, a rodada "
     "contábil v11 tem de ser completa com a política nova, como o tema já diz."),
    ("TIM 136514 e GEPA 136629, 141161, 143167 e 145123: a herança na observação troca também o histórico (TTM, comparativo e saldo de 12 "
     "meses antes). É preciso registrar o alerta de comparabilidade (inputs.comparability_alerts -> quebra_comparabilidade, "
     "data_evento_economico). Na TIM, o evento é 2023-04-01 (ativo individual de 31/03/2023 5,5% abaixo do consolidado); na GEPA, o evento de "
     "dez/2023 (receita individual de 2023 cerca de 2% abaixo). A data exata da incorporação da GEPA não foi conferida em fonte primária, "
     "porque o PDF não está preservado."),
    ("Tenda: não há mecanismo no motor para excluir um documento. A regra proposta (changes.exclude_from) é rejeitada por "
     "DocumentaryMetadata e não pode ir para documentary_metadata_v3.json. Alternativa mínima, na preparação: retirar o 125703 de "
     "documents_v11.parquet e das três *_candidate_accounts_v11.parquet, com registro de exclusão e com exceção explícita à trava "
     "'linhas v10g intactas' de preparar_v11.py."),
    ("Restrição dura para a base v11: inputs.documents da configuração de estimação v11 tem de apontar para o inventário corrigido (sem o "
     "125703 e com o economic_starts de 81209 e 91218 corrigido). A v9 usa documents_v10g.parquet, que manteria o DFP de março (year_end de "
     "revenue_growth_period) e os inícios errados. Se inputs.documents for uma lista, a correção tem de estar em todos os arquivos: "
     "revenue_growth_period aborta se o mesmo document_key tiver economic_starts diferentes entre tabelas."),
    ("RNI e Schulz: corrigir o economic_starts só dos dois documentos (81209 e 91218), cujas regras ficam disponíveis no próprio recebimento. "
     "NÃO re-derivar o inventário inteiro aplicando todas as regras aprovadas. As do 72315 (DFP 2017 da RNI, recebida em 2018-03-15) só ficam "
     "disponíveis em 2018-11-07, e as do 81565 (DFP 2018 da Schulz, recebida em 2019-03-27), em 2019-11-13. Um inventário estático "
     "corrigido anteciparia informação nas formações 2018-03-31 e 2019-03-31, hoje fora da base por outros motivos. Se for preciso "
     "derivar, que seja por corte de observação."),
    ("montar_catalogos.py procura E06_escopo_tenda_rni_schulz/regras_metadados_v11.json, que não existe: as 4 regras da Schulz estão "
     "aninhadas em c_rni_schulz/proposta_metadado.json, com status pending. Assim, nenhuma regra de metadado do E06 entra no catálogo v3, e "
     "nenhuma é necessária para o efeito proposto. Se forem incluídas, precisam de status approved e do arquivo no formato esperado."),
    ("Padtec, CFO (fora da lista D aprovada, que cobre só os giros): o mesmo sintoma de mistura aparece em cfo_ttm nas referências "
     "2017-03-31 e 2017-06-30. Valores PIT x numa só base: -169.945.000 x -199.931.000 e -174.293.000 x -286.524.000. Os acumulados de 2016 "
     "da DFC foram reapresentados nos ITR 2017: 1T16 de -10.316 para 19.670 mil; 1S16 de -15.625 para 96.606 mil. cfo_assets_pct é "
     "regressora (-105% e -119% na base v9). O mesmo vale para ebit_ttm (121,8 x 97,9 milhões; 171,5 x 135,1 milhões), que não é "
     "regressora. Falta decisão do usuário: NA pelo mesmo critério, ou limitação."),
    ("Padtec 2016-12-31 (formação 2017-03-31): giro de 0,0043, com receita anual só de continuadas sobre ativo médio que inclui 2015 "
     "consolidado. É mistura de perímetro, não corrigida; registrar como limitação."),
    ("52 dos 55 PDFs das regras não estão no disco. Os itens de operando e os da GEPA dependem da URL e do sha256 nas regras e da evidência "
     "mecânica gravada. Só os 5 da TIM e os 2 da Tenda foram baixados de novo; os sha256 dos 50 registros de fontes.json foram conferidos "
     "(50 de 50)."),
    ("ITR 2026 da TIM (156650 e 159696), fora dos 55: o consolidado volta com a V8.Tech (adquirida em 30/01/2026), e os comparativos 2025 "
     "consolidados vêm zerados sem regra documentada. A formação 2026-06-30 continua excluída."),
    ("CELGPAR: a data da venda da CelgT em 2022 não foi conferida. Bemobi 97800: o balanço consolidado de 30/09/2020 inclui as adquiridas. "
     "Nenhum dos dois tem efeito na base."),
]

parecer = (
    "Nenhum item foi refutado. O tema se sustenta nos fatos, mas três pontos de implementação mudam. "
    "(1) A herança do individual na observação também troca o histórico. Por isso, a equivalência tem de valer nos operandos (TTM, "
    "comparativo e saldo de 12 meses antes), não só nas janelas restritas. Na TIM, 4 das 5 linhas candidatas são exatas. A da formação "
    "2024-06-30 usa o ativo individual de 31/03/2023, 5,5% abaixo do consolidado porque a Cozani ainda era controlada, e entra com alerta "
    "de comparabilidade. Na GEPA, os documentos de 2024 misturam cerca de 2% de perímetro e também levam alerta; como a GEPA é excluída por "
    "liquidez, não há efeito na base. Hoje ScopePolicy carrega o arquivo, mas ignora a lista: o código precisa mudar. "
    "(2) Tenda: os fatos foram confirmados nas fontes brutas, com crescimentos de 12,04%, 12,71% e 20,59% e uma linha candidata a mais. Mas "
    "o formato proposto é rejeitado por DocumentaryMetadata, e o motor não tem mecanismo de exclusão de documento. A saída mínima é tirar o "
    "125703 do inventário v11 e das contas candidatas na preparação, e apontar inputs.documents da base v11 para esse inventário. "
    "(3) Os 39 documentos de operando passam de pendente a limitação, porque o mecanismo não existe nem está no plano. "
    "RNI e Schulz foram confirmados por identidades da DFC e da DMPL refeitas na fonte bruta. A correção fica só no economic_starts dos "
    "dois documentos, sem re-derivar o inventário inteiro, para não antecipar as regras do 72315 e do 81565. "
    "Padtec foi confirmada: a conta é exata, apply_value_corrections consome o formato (testado) e as variáveis existem. Fica a lacuna da "
    "mistura de bases no cfo_ttm, que depende de decisão do usuário. "
    "Nada usa informação posterior: todas as datas de evidência são iguais ou anteriores ao recebimento usado na formação.")

out = {'tema': 'E06_escopo_tenda_rni_schulz', 'itens': itens, 'lacunas': lacunas, 'parecer': parecer}
(E / 'verificacao.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf8')
print(Counter((x['veredito'], x['decisao_final']) for x in itens))
