"""Package the bounded documentary scale review without replacing earlier panels."""
from pathlib import Path
from decimal import Decimal
import json, shutil
import polars as pl
from marketdata.utils.files import compute_file_sha256 as sha

OUT=Path('data/exports/mestrado_20260916_200025/painel_validado_v4')
BASE=OUT.parent/'painel_validado_v3'
KEYS=['company_id','reference_date','variable']

def dump(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,default=str),encoding='utf8')

def table(frame):
    return '| '+' | '.join(frame.columns)+' |\n|'+'|'.join(['---']*frame.width)+'|\n'+''.join('| '+' | '.join(str(v).replace('\n',' ') for v in row)+' |\n' for row in frame.iter_rows())

def main():
    summary=json.loads((OUT/'resumo_correcao.json').read_text(encoding='utf8'))
    review=json.loads((OUT/'curadoria_documental_v1.json').read_text(encoding='utf8'))
    rules=json.loads((OUT/'correcoes_documentadas_v2.json').read_text(encoding='utf8'))
    priorrules=json.loads((BASE/'correcoes_documentadas_v1.json').read_text(encoding='utf8'))
    assert rules['rules'][:len(priorrules['rules'])]==priorrules['rules']
    panel=pl.read_parquet(OUT/'painel_integrado.parquet');before=pl.read_parquet(BASE/'painel_integrado.parquet')
    long=pl.scan_parquet(OUT/'indicadores_restricoes_longos.parquet')
    prior=pl.scan_parquet(BASE/'indicadores_restricoes_longos.parquet')
    for variable,date in [('revenue_ttm_yoy','2023-09-30'),('revenue_quarter','2022-12-31')]:
        assert panel.filter((pl.col('company_id')=='BR_CVM_014826')&(pl.col('reference_date')==date))[variable][0] is None
    for var in ['return_yahoo_adj_3m','return_yahoo_adj_6m','return_yahoo_adj_12m']:
        assert panel[var].equals(before[var])
    allcells=long.select(KEYS+['value','status','reasons','formula']).join(prior.select(KEYS+['value','formula']),on=KEYS,validate='1:1',suffix='_before')
    allcells.sink_parquet(OUT/'comparacao_todas_celulas.parquet')
    allcells.filter(pl.col('formula')!=pl.col('formula_before')).sink_parquet(OUT/'alteracoes_ramo_calculo.parquet')
    changes=pl.read_parquet(OUT/'alteracoes_indicadores.parquet')
    changes.with_columns([pl.col(c).map_elements(lambda x:json.dumps(x.to_list(),ensure_ascii=False),return_dtype=pl.String).alias(c) for c,t in changes.schema.items() if isinstance(t,pl.List)]).write_csv(OUT/'comparacao_antes_depois.csv',null_value='')
    for name in ['dicionario_indicadores.parquet','motivos_indisponibilidade.parquet','cobertura_retornos.parquet','cobertura_liquidez.parquet']:
        shutil.copy2(BASE/name,OUT/name)
    accounts=pl.read_parquet(OUT/'accounts.parquet');merged=pl.read_parquet(OUT/'account_controls.parquet')
    old=pl.read_parquet(BASE/'account_controls.parquet')
    oldids=[r['rule_id'] for r in priorrules['rules'] if r.get('action')!='restrict']
    for rid in oldids:
        assert merged.filter(pl.col('applied_rule_ids').list.contains(rid)).select('canonical_id','analytic_value','treatment_timeline').equals(old.filter(pl.col('applied_rule_ids').list.contains(rid)).select('canonical_id','analytic_value','treatment_timeline'))
    evidence=[]
    for rule in rules['rules'][len(priorrules['rules']):]:
        if rule['action']!='correct':continue
        row=accounts.filter(pl.col('applied_rule_ids').list.contains(rule['rule_id'])).row(0,named=True)
        expected=Decimal(rule['documentary_value'])
        assert row['value_treated']==expected and row['value_original_canonical']*Decimal(row['effective_normalization_factor'])==expected
        evidence.append(dict(company_id=row['company_id'],document_id=row['document_id'],account_code=row['account_code'],consolidated=row['consolidated'],reference_date=row['reference_date'],original=float(row['raw_analytic_value']),treated=float(expected),page=rule['source_location'],source_url=rule['source_url'],sha256=rule['source_sha256'],canonical_id=row['canonical_id']))
    evidence=pl.DataFrame(evidence);evidence.write_parquet(OUT/'correcoes_corroboradas.parquet')
    reg=pl.read_parquet(OUT/'revisao_documento_conta.parquet')
    docs=[]
    for d in review['documents']:
        subset=reg.filter(pl.col('document_id')==d['document_id'])
        docs.append(dict(company_id=d['company_id'],document_id=d['document_id'],reference_date=d['reference_date'],version=d['filing_version'],status=d['status'],corrected=subset.filter(pl.col('decision')=='corrected_exact_documentary_value').height,restricted=subset.filter(pl.col('decision')=='restricted_confirmed_unit_scope_value_unverified').height,pending=subset.filter(pl.col('decision')=='pending_documentary_scope').height,unit_page=d['unit_page'],pdf=d['pdf'],note=d['review_note']))
    docframe=pl.DataFrame(docs);docframe.write_parquet(OUT/'revisao_documentos.parquet');docframe.write_csv(OUT/'revisao_documentos.csv')
    audit=json.loads((OUT/'auditoria_recebida.json').read_text(encoding='utf8'))
    transitions=[]
    selected_docs=pl.read_parquet(OUT/'documentos_revisao.parquet')
    for record in audit['Escala'][5:]:
        if not record[0]:continue
        cid,name,old_date,new_date,_,old_value,new_value,factor=record
        old_date=str(old_date)[:10];new_date=str(new_date)[:10]
        endpoints=[]
        for date in [old_date,new_date]:
            endpoint_docs=selected_docs.filter((pl.col('company_id')==cid)&(pl.col('reference_date')==date))['document_id'].unique().to_list()
            conclusions=docframe.filter(pl.col('document_id').is_in(endpoint_docs)).select('document_id','status','corrected','restricted','pending').to_dicts()
            previous=before.filter((pl.col('company_id')==cid)&(pl.col('reference_date')==date))['assets'][0]
            current=panel.filter((pl.col('company_id')==cid)&(pl.col('reference_date')==date))['assets'][0]
            assert previous==float(old_value if date==old_date else new_value)
            endpoints.append(dict(date=date,documents=endpoint_docs,review=conclusions,assets_before=previous,assets_after=current))
        transitions.append(dict(company_id=cid,name=name,prior_date=old_date,reference_date=new_date,audit_factor=factor,endpoints=json.dumps(endpoints,ensure_ascii=False),conclusion='See exact endpoint scope; no correction inferred from magnitude alone'))
    pl.DataFrame(transitions).write_parquet(OUT/'revisao_transicoes_auditoria.parquet')
    pl.DataFrame(transitions).write_csv(OUT/'revisao_transicoes_auditoria.csv')
    reg.filter(pl.col('decision').is_in(['restricted_confirmed_unit_scope_value_unverified','pending_documentary_scope'])).write_parquet(OUT/'pendencias_documento_conta.parquet')
    serena=long.filter((pl.col('company_id')=='BR_CVM_023426')&(pl.col('reference_date')=='2023-09-30')).collect()
    for var in ['cash','eligible_cash']:assert serena.filter(pl.col('variable')==var)['value'][0]==607696000
    for var in ['invested_capital','net_debt_identified']:assert serena.filter(pl.col('variable')==var)['value'][0] is None
    serena.write_parquet(OUT/'serena_202309_dependencias.parquet')
    rebuild=json.loads((OUT/'reprocessamento_manifesto.json').read_text(encoding='utf8'))
    stages=rebuild['stages']
    assert all(s['checkpoint_reused']==277 for s in stages)
    for path,digest in rebuild['inputs'].items():assert sha(Path(path))==digest,path
    # Audit the availability of every lineage component used by a numeric result.
    used=long.filter(pl.col('value').is_not_null()).select('knowledge_date','canonical_components').explode('canonical_components',empty_as_null=True).rename({'canonical_components':'canonical_id'}).filter(pl.col('canonical_id').is_not_null()).unique().collect()
    sources=[]
    for path in [Path('data/research/round6/candidate_accounts.parquet'),Path('data/research/round9/analytics/candidate_accounts.parquet'),Path('data/research/round10/analytics/candidate_accounts.parquet')]:
        if path.exists():sources.append(pl.scan_parquet(path).select('canonical_id','filing_date'))
    lookup=pl.concat(sources).unique().collect()
    assert not lookup['canonical_id'].is_duplicated().any()
    available=used.join(lookup,on='canonical_id',how='left',validate='m:1')
    future=available.filter(pl.col('filing_date')>pl.col('knowledge_date'));missing=available.filter(pl.col('filing_date').is_null())
    assert future.height==0 and missing.height==0,(future.height,missing.height)
    restrictions=pl.DataFrame([dict(canonical_id=r['rule_id'].removeprefix('SCALE-V4-'),evidence_available_date=r['evidence_available_date']) for r in rules['rules'][len(priorrules['rules']):] if r['action']=='restrict'])
    leaks=used.join(restrictions,on='canonical_id').filter(pl.col('knowledge_date')>=pl.col('evidence_available_date'))
    assert leaks.height==0,leaks
    dump(OUT/'validacao_painel.json',dict(observations=panel.height,companies=panel['company_id'].n_unique(),analytical_cells=long.select(pl.len()).collect().item(),prior_exact_rules_preserved=len(oldids),future_origins=future.height,missing_origin_dates=missing.height,restricted_origins_in_available_results=leaks.height,audit_transitions_verified=len(transitions),checkpoint_reused={s['stage']:s['checkpoint_reused'] for s in stages},serena_cash=607696000,serena_unproven_debt_restricted=True,gpa_restrictions_preserved=True,returns_unchanged=True,input_hashes_verified=True))
    oldbook=json.loads((BASE/'excel_data.json').read_text(encoding='utf8'));dictionary=next(x for x in oldbook if x['name']=='Dicionario')
    fields=[r[0] for r in dictionary['rows']];labels=[r[1] for r in dictionary['rows']]
    formats=next(x for x in oldbook if x['name']=='Painel')['formats'];sheets=[]
    def add(name,frame,formats=None):
        frame=frame.with_columns([pl.col(c).map_elements(lambda x:'; '.join(str(v) for v in x),return_dtype=pl.String).alias(c) for c,t in frame.schema.items() if isinstance(t,pl.List)])
        sheets.append(dict(name=name,columns=frame.columns,rows=frame.rows(),formats=formats or ['General']*frame.width))
    add('Leia primeiro',pl.DataFrame({'Tema':['Universo','Serena','Revisão documental','Tratamento','Comparação com v3','Cobertura','Preservação','Limitações'],'Descrição':[
        '277 companhias, 14.106 observações e 109 variáveis, sem novos filtros.',
        'Caixa e disponibilidades elegíveis de setembro/2023: R$ 607.696.000. Dívida e capital investido restritos onde faltou comprovação da escala.',
        '15 protocolos originais, oito companhias; 42 valores exatos corroborados nos PDFs. Technos tem evidência arredondada, sem correção numérica. Ybyrá permanece inconclusiva.',
        '9.469 contas com conflito confirmado e valor ainda não corroborado foram restringidas; não se aplicou fator global. Componentes originais permanecem disponíveis.',
        '; '.join(str(x['values'])+' '+x['change'] for x in summary['values']),
        '11.981 observações de 251 companhias têm algum fundamento, como antes. Células recuperadas e restringidas não são empresas excluídas.',
        'Cemig, Neogrid e Odontoprev preservadas; GPA restrito; retornos Yahoo e alertas de negócio B3, incluindo MAPT4, inalterados.',
        'Confirmação documental limitada às contas e páginas indicadas. Testes aprovados não certificam integralmente a base.']}))
    add('Painel',panel.select(fields).rename(dict(zip(fields,labels))),formats);sheets.append(dictionary)
    add('Alteracoes por indicador',pl.read_parquet(OUT/'alteracoes_por_indicador.parquet'))
    add('Cobertura indicadores',pl.read_parquet(OUT/'cobertura_variavel.parquet'))
    add('Conjuntos e liquidez',pl.read_parquet(OUT/'cobertura_conjunta.parquet').filter(~pl.col('set').is_in(fields)).drop('variables'))
    add('Conciliacoes',pl.read_parquet(OUT/'controls.parquet').group_by('control','status').len().sort('control','status'))
    add('Correcao documental',evidence,['@','@','@','General','yyyy-mm-dd','"R$ "#,##0.00','"R$ "#,##0.00','General','General','@','@'])
    add('Revisao escala',docframe,['@','@','yyyy-mm-dd','0','General','0','0','0','0','General','General'])
    alerts=pl.read_parquet(OUT/'alertas_retornos_sem_negocio.parquet').select('company_id','reference_date','ticker','horizon_months','return_yahoo_adj','entry_b3_business_observed','exit_b3_business_observed','quality_alerts')
    add('Alertas retornos',alerts,['@','yyyy-mm-dd','@','0','0.00%','General','General','General'])
    add('Empresas',pl.read_parquet(OUT/'empresas_277.parquet'));add('Excluidas',pl.read_parquet(OUT/'excluidas_60.parquet'))
    dump(OUT/'excel_data.json',sheets)
    report=f'''# Revisão documental de escala — painel v4

## Resultado

Mantidas 277 companhias, 14.106 observações e 109 variáveis. Nenhum filtro de empresa, liquidez ou outlier foi aplicado. As 60 exclusões anteriores são preservadas em tabela separada. A comparação é com `painel_validado_v3`, preservado integralmente.

{table(pl.DataFrame(summary['values']))}

As alterações atingem {summary['affected_observations']} observações de {summary['affected_companies']} companhias. Permanecem 11.981 observações e 251 companhias com algum fundamento; as demais continuam no painel. Houve ganho líquido de 113 células disponíveis (391 recuperadas menos 278 restringidas), não novas observações ou empresas. Todos os retornos e seus metadados são idênticos: 8.066, 7.859 e 7.434 retornos em 3, 6 e 12 meses. Os 3.882 alertas de extremos sem negócio B3, incluindo MAPT4, foram preservados.

## Implementação

O serviço genérico `AccountingControls` recebe regras externas versionadas, com chave documental exata, precondição, evidência e disponibilidade. Esta revisão reutiliza o serviço e adiciona proteção de regime/moeda/escala também às razões do motor básico (`quarterly_research.ratio`), já existente nas operações compostas. Nenhuma condição por companhia foi incluída no motor e nenhuma fórmula foi recalibrada. Assinaturas de unidade propagam-se aos dependentes.

`correcoes_documentadas_v2.json` herda integralmente as 2.100 regras anteriores. Acrescenta 42 correções numéricas exatas e 9.469 restrições de contas com conflito de unidade confirmado, mas sem valor exato corroborado. Uma restrição não afirma que cada número esteja errado: impede cálculo analítico enquanto a interpretação da unidade não estiver demonstrada. Não houve multiplicação global de documento ou histórico. Zeros explícitos, quantidades e valores por ação não receberam fator indiscriminado. Contas independentes e dados originais continuam disponíveis.

As sete correções anteriores de Cemig, Neogrid e Odontoprev foram comparadas exatamente. GPA mantém receita trimestral de 4T2022 e crescimento TTM de 3T2023 indisponíveis. `all`, `latest` e `as_of` permanecem no serviço compartilhado de CLI/interface; evidência posterior é testada e não preenche observações anteriores.

## Serena e alcance

O protocolo 132164, ITR v1, referência 30/09/2023, contém nas notas p.3 a unidade milhares de reais e p.6 caixa consolidado de 607.696. A regra altera somente a conta consolidada 1.01.01 correspondente: R$607.696 → R$607.696.000. `cash` e `eligible_cash` refletem esse valor. A p.14 apresenta empréstimos cujo perímetro exclui arrendamentos e não coincide com os agregados estruturados; não foram substituídos como se fossem equivalentes. Dívida líquida e capital investido dependentes ficam restritos. Os 109 resultados da observação, seus componentes e motivos estão em `serena_202309_dependencias.parquet`.

Também foram corroborados caixas de cinco outros protocolos Serena, apenas em suas próprias colunas e períodos. O anexo 130096 é imagem: páginas 2 e 6 foram lidas visualmente, sem OCR. Nenhum número comparativo reapresentado foi copiado para documento anterior.

## Revisão dirigida dos oito emissores

{table(docframe.select('company_id','document_id','reference_date','status','corrected','restricted','pending'))}

Arteris: caixa consolidado 1T2019, p.8 das notas, unidade p.1. Biosev: caixa consolidado no exercício encerrado em março/2012, p.22; não se mudou o exercício fiscal. Padtec: balanços de 2024 (p.2–3) e 2025 (p.3–4), contas exatas e composição explícita de empréstimos/arrendamentos. Vamos: balanço consolidado de 2018, p.1; dívida recomposta somente pelos itens correspondentes, sem acrescentar floorplan. Zamp: caixa consolidado de 2016, p.42; não se usou a coluna individual nem os comparativos de outros anos. Em todos esses casos, as correções estão delimitadas por documento, versão, regime e conta.

Technos: o anexo de notas descreve dezembro/2010, não o trimestre solicitado. O release do próprio protocolo, p.1, apresenta receita consolidada de março/2011 arredondada em milhões (46,9), incompatível com R$46.870 no CSV. Apenas a receita desse período foi restringida; não se inventou valor exato com base no arredondamento nem se estendeu a outras contas. Pendência: demonstração detalhada com unidade e valores exatos do período.

Ybyrá: 1T2023 v6 tem divergência de data na DRE e unidade ambígua (p.3–4 e p.9); 2T2023 v5 contém grande cessão de direitos a receber e aumento de capital (p.3). Uma operação econômica real pode explicar parte do salto, mas não prova a escala. Ambos permanecem inconclusivos e sem fator automático. Nenhum alerta foi descartado por conveniência. Os demais campos não corroborados permanecem individualizados por documento/conta, sem exclusão da companhia.

## Evidências, testes e disponibilidade

15 protocolos públicos oficiais foram consultados e preservados em `evidencias`, com URL, data, cabeçalhos e SHA-256. Não houve extração histórica integral. `curadoria_documental_v1.json` registra páginas, escopo, conclusões e precondições. Os 42 valores exatos foram conferidos em PDFs e confrontados separadamente com CSVs locais pelo leitor padrão `csv.DictReader`, sem reutilizar o parser produtivo; os valores estruturados foram reproduzidos, mostrando conflito da fonte/metadados, não erro aritmético do normalizador. A confirmação documental não se estende a toda conta de todo documento.

120 testes direcionados/regressão aprovados (`tests.xml`), incluindo seleção exata, zeros e ausências, precisão, idempotência, cortes, regime/versão, escalas incompatíveis e exportação. CLI e interface executaram os controles sobre 30.442 contas reais: resultados iguais, exportação repetida idêntica e invalidação do download ao mudar parâmetros. A exportação analítica GPA também teve bytes iguais em CLI e interface. Interface testada com Streamlit AppTest, não inspeção visual em navegador.

Retomada reutilizou 277 checkpoints por etapa, sem duplicação. A verificação da linhagem numérica encontrou zero origens futuras e zero origens sem data. Interpretação retrospectiva dos anexos do próprio protocolo usa a disponibilidade desse documento; números publicados em reapresentação posterior não foram antecipados. Hashes de todas as entradas do reprocessamento foram conferidos. O Excel tem validação célula a célula e prévias de todas as abas; consulte `validacao_excel.json` e `visual/`.

## Produtos e uso

`PAINEL_MESTRADO_CORRIGIDO.xlsx`, `painel_integrado.parquet` e CSV contêm o painel atualizado. `comparacao_todas_celulas.parquet` confronta as 1.537.554 células; `alteracoes_indicadores.parquet` e `comparacao_antes_depois.csv` detalham as 720 células alteradas. `alteracoes_ramo_calculo.parquet` registra mudanças de ramo/validação, que não são novas fórmulas. Cobertura por companhia, variável, ano e conjuntos/liquidez permanece separada. `indicadores_restricoes_longos.parquet` preserva linhagem e restrições.

`revisao_documentos` resume os 15 protocolos; `revisao_documento_conta.parquet` registra as 30.442 contas consultadas; `pendencias_documento_conta.parquet` individualiza restrições e pendências. `accounts.parquet` mantém original/tratado; `controls.parquet` distingue aprovação, divergência e falta de componentes. `correcoes_corroboradas.parquet` contém as 42 correções exatas, fontes e páginas. Evidências anteriores continuam em v3.

Na interface, use **Extração → Consistência das contas** com um Parquet e as regras opcionais; consulte/exporte original, tratado, controles, fontes e dependências. Para o painel, abra a exportação analítica e selecione `indicadores_restricoes_longos.parquet`. Os serviços não dependem dos diretórios da pesquisa.

```powershell
.test_runs/round11_env/Scripts/python.exe -m marketdata.services.accounting_controls contas.parquet saida --rules regras.json --mode all
.test_runs/round11_env/Scripts/python.exe scripts/apply_scale_review.py
.test_runs/round11_env/Scripts/python.exe scripts/rebuild_panel_basis.py --baseline {BASE.as_posix()} --account-controls {OUT.as_posix()}/account_controls.parquet --previous-controls {BASE.as_posix()}/account_controls.parquet --recheck-mixed-scale-ratios --output {OUT.as_posix()}
.test_runs/round11_env/Scripts/python.exe scripts/finish_panel_basis.py --baseline {BASE.as_posix()} --output {OUT.as_posix()}
.test_runs/round11_env/Scripts/python.exe scripts/verify_account_source_rows.py --output {OUT.as_posix()}
.test_runs/round11_env/Scripts/python.exe scripts/package_scale_review.py
node --max-old-space-size=8192 scripts/panel_basis_excel.mjs {OUT.as_posix()}
.test_runs/round11_env/Scripts/python.exe scripts/verify_panel_basis_excel.py --output {OUT.as_posix()}
```

Os comandos de reconstrução usam os arquivos já preservados e checkpoints; não baixam novamente documentos. A coleta pontual, se necessária, é separada em `review_scale_documents.py --download`. Não houve commit, publicação, novos retornos, regressões ou escolha definitiva de amostra. Testes aprovados e conciliações não equivalem a certificação universal da base.
'''
    (OUT/'LEIA_ME_ESCALA.md').write_text(report,encoding='utf8')
    dump(OUT/'manifesto_entrega.json',dict(baseline=str(BASE),companies=277,observations=14106,variables=109,new_documentary_numeric_corrections=evidence.height,new_documentary_restrictions=sum(r['action']=='restrict' for r in rules['rules'][len(priorrules['rules']):]),source_review=str(OUT/'curadoria_documental_v1.json'),code_files={str(p):sha(p) for p in [Path('marketdata/services/accounting_controls.py'),Path('marketdata/services/quarterly_research.py'),Path('scripts/rebuild_panel_basis.py'),Path('scripts/apply_scale_review.py')]},outputs={p.name:sha(p) for p in OUT.iterdir() if p.is_file() and p.name not in {'manifesto_entrega.json','excel_data.json'}}))
    print(json.dumps(summary,ensure_ascii=False))

if __name__=='__main__':main()
