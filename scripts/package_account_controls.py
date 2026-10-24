"""Package the new panel, comparisons and bounded documentary findings."""
from pathlib import Path
import json,shutil
import polars as pl
from marketdata.utils.files import compute_file_sha256 as sha
OUT=Path('data/exports/mestrado_20260916_200025/painel_validado_v3')
BASE=OUT.parent/'painel_corrigido_v2'
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,default=str),encoding='utf8')
def table(df):return '| '+' | '.join(df.columns)+' |\n|'+'|'.join(['---']*df.width)+'|\n'+''.join('| '+' | '.join(str(v) for v in r)+' |\n' for r in df.iter_rows())
def main():
    summary=json.loads((OUT/'resumo_correcao.json').read_text(encoding='utf8'))
    controls=json.loads((OUT/'controles_manifesto.json').read_text(encoding='utf8'))
    rules=json.loads((OUT/'correcoes_documentadas_v1.json').read_text(encoding='utf8'))['rules']
    panel=pl.read_parquet(OUT/'painel_integrado.parquet');changes=pl.read_parquet(OUT/'alteracoes_indicadores.parquet')
    prior=pl.read_parquet(BASE/'painel_integrado.parquet')
    for var,period in [('revenue_ttm_yoy','2023-09-30'),('revenue_quarter','2022-12-31')]:
        assert panel.filter((pl.col('company_id')=='BR_CVM_014826')&(pl.col('reference_date')==period))[var][0] is None
    for var in ['return_yahoo_adj_3m','return_yahoo_adj_6m','return_yahoo_adj_12m']:
        assert panel[var].equals(prior[var])
    for name in ['dicionario_indicadores.parquet','motivos_indisponibilidade.parquet','cobertura_retornos.parquet','cobertura_liquidez.parquet']:
        shutil.copy2(BASE/name,OUT/name)
    # Full cell comparison includes unchanged/null cells, not only changed values.
    keys=['company_id','reference_date','variable']
    before=pl.scan_parquet(BASE/'indicadores_restricoes_longos.parquet').select(keys+['value','formula'])
    after=pl.scan_parquet(OUT/'indicadores_restricoes_longos.parquet').select(keys+['value','formula','status','reasons'])
    allcells=after.join(before,on=keys,validate='1:1',suffix='_before')
    # The formula column also records validation/derivation branches. Their
    # labels legitimately change after a component becomes restricted.
    formula_changes=allcells.filter(pl.col('formula')!=pl.col('formula_before')).collect()
    formula_changes.write_parquet(OUT/'alteracoes_ramo_calculo.parquet')
    allcells.sink_parquet(OUT/'comparacao_todas_celulas.parquet')
    review=pl.read_parquet(OUT/'revisao_dez_companhias.parquet')
    changes.with_columns([pl.col(c).map_elements(lambda x:json.dumps(x.to_list(),ensure_ascii=False),return_dtype=pl.String).alias(c) for c,t in changes.schema.items() if isinstance(t,pl.List)]).write_csv(OUT/'comparacao_antes_depois.csv',null_value='')
    corrected=[r for r in rules if r.get('action')!='restrict']
    evidence=pl.DataFrame([{'company_id':r['match']['company_id'],'document':r['match']['document_id'],'account':r['match']['account_code'],'consolidated':r['match']['consolidated'],'start':r['match']['start_date'],'end':r['match']['end_date'],'original':float(r['expected_normalized_value']),'treated':float(r['corrected_value']),'page':r['source_location'],'source_url':r['source_url'],'sha256':r['source_sha256']} for r in corrected])
    evidence.write_parquet(OUT/'correcoes_corroboradas.parquet')
    priorbook=json.loads((BASE/'excel_data.json').read_text(encoding='utf8'))
    dictionary=next(x for x in priorbook if x['name']=='Dicionario')
    fields=[r[0] for r in dictionary['rows']];labels=[r[1] for r in dictionary['rows']]
    formats=next(x for x in priorbook if x['name']=='Painel')['formats']
    sheets=[]
    def add(name,df,formats=None):
        df=df.with_columns([pl.col(c).map_elements(lambda x:'; '.join(str(v) for v in x),return_dtype=pl.String).alias(c) for c,t in df.schema.items() if isinstance(t,pl.List)])
        sheets.append({'name':name,'columns':df.columns,'rows':df.rows(),'formats':formats or ['General']*df.width})
    add('Leia primeiro',pl.DataFrame({'Tema':['Universo','Controles','Correções','Escala','Cobertura','Retornos','Disponibilidade','Limite'], 'Descrição':[
        '277 companhias e 14.106 observações mantidas. Sem novos filtros de empresas, liquidez ou outliers.',
        'Conciliações por documento, versão, regime e período. Falta de componentes é não verificável.',
        'Sete valores exatos corroborados em anexos oficiais. As demais contas com unidade documental em conflito permanecem restritas quando não corroboradas.',
        'Neogrid e Odontoprev: conflito confirmado. Oito outras companhias: alerta reproduzido, alcance documental inconclusivo. Nenhum fator automático.',
        '; '.join(str(x['values'])+' '+x['change'] for x in summary['values']),
        'Retornos Yahoo e alertas B3, incluindo MAPT4, inalterados. Não comprovam execução em mercado.',
        'Evidência do próprio protocolo é aplicada no corte original. Informação posterior não preenche o passado.',
        'Testes e conciliações não certificam integralmente a base. Linhagem completa e todas as células comparadas estão nos Parquet.']}))
    add('Painel',panel.select(fields).rename(dict(zip(fields,labels))),formats);sheets.append(dictionary)
    add('Alteracoes por indicador',pl.read_parquet(OUT/'alteracoes_por_indicador.parquet'))
    add('Cobertura indicadores',pl.read_parquet(OUT/'cobertura_variavel.parquet'))
    joint=pl.read_parquet(OUT/'cobertura_conjunta.parquet');add('Conjuntos e liquidez',joint.filter(~pl.col('set').is_in(fields)).drop('variables'))
    add('Conciliacoes',pl.read_parquet(OUT/'conciliacoes.parquet').group_by('control','status').len().sort('control','status'))
    add('Correcao documental',evidence,['@','@','@','General','yyyy-mm-dd','yyyy-mm-dd','"R$ "#,##0.00','"R$ "#,##0.00','General','General','@'])
    review_display=review.with_columns(pl.col('original_normalized').cast(pl.Float64))
    add('Revisao escala',review_display,['yyyy-mm-dd' if c in {'prior_date','reference_date'} else '"R$ "#,##0.00' if c in {'original_normalized','audit_value'} else '@' if c in {'company_id','document_id'} else 'General' for c in review_display.columns])
    alerts=pl.read_parquet(OUT/'alertas_retornos_sem_negocio.parquet').select('company_id','reference_date','ticker','horizon_months','return_yahoo_adj','entry_b3_business_observed','exit_b3_business_observed','quality_alerts')
    add('Alertas retornos',alerts,['@','yyyy-mm-dd','@','0','0.00%','General','General','General'])
    add('Empresas',pl.read_parquet(OUT/'empresas_277.parquet'));add('Excluidas',pl.read_parquet(OUT/'excluidas_60.parquet'))
    dump(OUT/'excel_data.json',sheets)
    report=f'''# Controles contábeis e painel derivado — versão 3

## Resultado e preservação

Mantidas 277 companhias, 14.106 observações e 109 variáveis. Nenhuma empresa, cenário de liquidez ou outlier foi excluído. Definições e variantes não foram recalibradas. O campo de linhagem `formula` também descreve o ramo de validação: {formula_changes.height} rótulos mudaram após o tratamento dos componentes, registrados em `alteracoes_ramo_calculo.parquet`; isso não representa novas fórmulas de indicadores. As fontes CVM, B3 e Yahoo permanecem separadas. Retornos e metadados do painel foram comparados exatamente, e os arquivos de retornos têm o mesmo SHA-256. GPA continua restrito nos dois casos anteriores; os alertas de MAPT4 permanecem.

{table(pl.DataFrame(summary['values']))}

Afetadas {summary['affected_observations']} observações de {summary['affected_companies']} companhias. Contagens de células não são observações estatísticas.

{table(pl.DataFrame(summary['any_fundamental']))}

## Implementação genérica

`AccountingControls` verifica balanço, atribuição do lucro, tributos com sinal, operações descontinuadas e lucro bruto por chave documental completa. Ausência de componentes é não verificável; divergência restringe apenas participantes da equação. A falta de componentes não invalida o documento inteiro. Total e filhos não são somados em duplicidade. O dado original fica intacto.

Regra externa exige identidade, versão, período, conta, regime, precondição do valor original e evidência. Conflitos são explícitos. Reaplicação não multiplica ajustes. Estados por disponibilidade alimentam o mesmo motor trimestral/TTM no corte de cada observação. Cache incorpora o hash dos controles. Trimestre diretamente reportado válido não é bloqueado apenas porque uma alternativa acumulada é inválida. Não houve alteração das fórmulas.

Tolerância documentada em `docs/ACCOUNTING_CONTROLS.md`: precisão decimal original e centavo mínimo; escala MIL não presume arredondamento a milhares. Alerta multivariado de escala não gera multiplicação nem exclusão. Correções aprovadas preservam moeda/escala originais, fator aplicado e escala analítica separada.

## Evidências reais e diagnóstico das fontes

Sete linhas foram reproduzidas independentemente dos CSVs originais com `csv.DictReader`, sem chamar o parser produtivo. A normalização reproduz exatamente o CSV: os casos confirmados são inconsistências dos valores/metadados da fonte estruturada frente aos anexos do mesmo protocolo, não erro aritmético de multiplicação do extrator. A lacuna funcional corrigida era a ausência de controles cruzados e de tratamento documental propagável.

Foram obtidos três documentos oficiais CVM, com URL, data, cabeçalhos, hash e anexos preservados. Textos dos PDFs foram extraídos sem OCR. Páginas relevantes foram também renderizadas e inspecionadas: Cemig protocolo 109865, anexo1 p.5; Neogrid 107648, anexo0 p.5; Odontoprev 106749, anexo2 p.16. `validacao_documental_piloto.json`, `validacao_csv_original.json` e `evidencias/pdf_manifest.json` conservam o vínculo.

{table(evidence.select('company_id','document','account','consolidated','original','treated','page'))}

Cemig: no trimestre julho–setembro/2021, o PDF informa lucro total R$421.477.000, controladores R$421.051.000 e não controladores R$426.000. A soma é exata. O CSV havia colocado R$426.000 no total e zero nos controladores. Não se estendeu essa substituição a outros períodos/contas.

Neogrid e Odontoprev: caixa e aplicações selecionadas foram corroborados nas colunas consolidadas indicadas; caixa individual Odontoprev foi verificado separadamente. Os PDFs declaram milhares de reais, enquanto o CSV declara UNIDADE. Somente sete linhas receberam correção numérica no conjunto dos três casos. {len(rules)-len(corrected)} outras linhas monetárias não nulas/não zero dos dois protocolos com declaração conflitante receberam restrição documental preventiva, sem fator inferido e sem afirmar que cada valor esteja errado. Valores por ação e zeros explícitos não foram multiplicados. Essa restrição pode reduzir indicadores dependentes até que a abrangência seja comprovada linha a linha.

As evidências corrigidas integram o mesmo protocolo/versão original. A revisão foi feita retrospectivamente em 17/09/2026; a disponibilidade dos números é a do documento original. Evidência nova posterior usaria sua data posterior, conforme testes. Não foi usado número de reapresentação futura para completar observações passadas.

## Dez companhias com alertas de escala

{table(review.select('name','classification').unique().sort('name'))}

As 20 transições da auditoria foram confrontadas com valores e metadados locais por chave estável. A tabela `revisao_dez_companhias` conserva documento, período, valor auditado, valor original e concordância. Nas oito demais companhias, a reprodução do salto e dos metadados não prova erro de escala: situação documental inconclusiva, nenhuma correção automática e nenhuma exclusão. Podem existir mudanças econômicas legítimas; precisam de documentos que distingam mudança real, declaração incorreta e abrangência. Nenhum alerta foi declarado descartado sem evidência.

## Cobertura dos controles

{table(pl.DataFrame(controls['controls']))}

Essas são conciliações documentais, não companhias aprovadas. O processamento percorreu as 30 partições CVM locais selecionadas, recuperando as contas necessárias às equações e às regras, em ambos os regimes. Contas não participantes não são certificadas. `controles/*_accounts.parquet` preserva original e tratado; `conciliacoes.parquet` inclui componentes, diferenças, tolerâncias, estados e data de disponibilidade. `account_controls.parquet` contém somente IDs alterados/restritos usados no reprocessamento incremental.

## Testes e limitações

112 testes de regressão dos componentes afetados aprovados. Incluem zeros versus ausência, precisão, versões/regimes, conflito, idempotência, dependências, evidência posterior ao corte e proteção do trimestre reportado válido. CLI e nova interface executadas sobre 7.198 contas reais dos três protocolos: tabelas iguais, exportação repetida idêntica e download invalidado após mudar filtros. A exportação analítica existente também produziu o mesmo CSV de GPA pela interface e CLI sobre o novo painel. Método: Streamlit AppTest, não inspeção visual em navegador. O Excel é verificado contra toda a matriz exportada e prévias de todas as abas são inspecionadas; resultado em `validacao_excel.json`.

A verificação integral da linhagem encontrou zero origens futuras e zero origens sem data nas dependências utilizadas. A retomada reutilizou 277 checkpoints em cada uma das três etapas, sem duplicar chaves. Dois trimestres recuperados foram reproduzidos independentemente do CSV local: BR_CVM_000701, setembro/2025, lucro total R$2.131.000; BR_CVM_001562, junho/2025, lucro dos controladores R$5.101.000. São confirmações da extração do trimestre reportado, não novas comprovações por PDF. A recuperação preserva o trimestre reportado válido quando apenas a alternativa acumulada foi rejeitada; seus resultados dependentes são recalculados. Detalhes em `validacao_recuperacoes_csv.json` e `validacao_painel.json`.

Testes aprovados não são comprovação documental de todos os valores. Conciliações aprovadas não detectam necessariamente escala uniforme errada. As oito companhias e as linhas monetárias ainda não corroboradas de Neogrid/Odontoprev permanecem pendentes. Não houve revisão metodológica, imputação, winsorização, novos retornos ou regressões.

## Produtos e reprodução

Painel completo em `painel_integrado.parquet`, CSV e `PAINEL_MESTRADO_CORRIGIDO.xlsx`. `comparacao_todas_celulas.parquet` compara todas as 1.537.554 células analíticas com a versão 2; `alteracoes_indicadores.parquet` e `comparacao_antes_depois.csv` registram somente valores corrigidos, restringidos e recuperados. Coberturas por variável, ano, companhia e conjuntos/cenários de liquidez estão nos respectivos Parquet. Linhagem e restrições completas: `indicadores_restricoes_longos.parquet`. Regras: `correcoes_documentadas_v1.json`.

Na interface, abra **Extração → Consistência das contas**, carregue Parquet de contas e regras opcionais. Consulte original/tratado, controles, fontes e dependências e exporte o ZIP. Indicadores atualizados podem ser abertos na exportação analítica existente. Não é preciso conhecer os diretórios da pesquisa para usar os controles genéricos.

```powershell
.test_runs/round11_env/Scripts/python.exe -m marketdata.services.accounting_controls contas.parquet saida --rules regras.json --mode all
.test_runs/round11_env/Scripts/python.exe scripts/prepare_account_controls.py
.test_runs/round11_env/Scripts/python.exe scripts/rebuild_panel_basis.py --baseline {BASE.as_posix()} --account-controls {OUT.as_posix()}/account_controls.parquet --output {OUT.as_posix()}
.test_runs/round11_env/Scripts/python.exe scripts/finish_panel_basis.py --baseline {BASE.as_posix()} --output {OUT.as_posix()}
.test_runs/round11_env/Scripts/python.exe scripts/package_account_controls.py
```

Os comandos de reprocessamento usam apenas dados locais. Checkpoints conferem assinatura e hash de cada partição, permitindo retomar. A reconstrução do Excel usa `scripts/panel_basis_excel.mjs` com a pasta de saída como argumento. O manifesto registra hashes das entradas e saídas. Originais e versões anteriores foram preservados; nenhum commit foi criado.
'''
    (OUT/'LEIA_ME_VALIDACAO.md').write_text(report,encoding='utf8')
    dump(OUT/'manifesto_entrega.json',{'baseline':str(BASE),'selected_companies':277,'observations':14106,'variables':109,'documentary_numeric_corrections':len(corrected),'documentary_restrictions':len(rules)-len(corrected),'code_files':{str(p):sha(p) for p in [Path('marketdata/services/accounting_controls.py'),Path('marketdata/analytics/knowledge_quarters.py'),Path('marketdata/services/quarterly_research.py'),Path('marketdata/services/advanced_research.py'),Path('ui/app_pages/9_controles_contabeis.py')]},'outputs':{p.name:sha(p) for p in OUT.iterdir() if p.is_file() and p.name not in {'manifesto_entrega.json','excel_data.json'}}})
    print(json.dumps(summary,ensure_ascii=False))
if __name__=='__main__':main()

