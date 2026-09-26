"""Extend the existing productive export using external, versioned metadata."""
from pathlib import Path
import json,os
import polars as pl
O=Path(__file__).parent.resolve();P=O.parent/'recuperacao_cobertura_B_20260926';ROOT=O.parents[2]

def main():
    cfg=json.loads((P/'exportacao_documentada.json').read_text('utf8'))
    summary=json.loads((O/'delivery_summary.json').read_text('utf8'))
    joint=pl.read_parquet(O/'cobertura_conjunta.parquet').filter((pl.col('version')=='Nova candidata')&(pl.col('scenario')=='95%')&(pl.col('horizon')==12))
    est=joint.filter(pl.col('specification')=='Seis estimados + lucro total').row(0,named=True)
    n=5
    while (ROOT/f'PAINEL_FUNDAMENTOS_MESTRADO_v{n}.xlsx').exists():n+=1
    cfg['workbook']=str(ROOT/f'PAINEL_FUNDAMENTOS_MESTRADO_v{n}.xlsx')
    start=json.loads((P/'comece_aqui.json').read_text('utf8'))
    remove={'Ganhos e perdas','Continuidade ainda limitada','Validação e pendências','Rastreabilidade e reprodução','Resultados finais'}
    start=[r for r in start if r['assunto'] not in remove]
    start += [
      dict(assunto='Cenário de tolerância',orientacao='Aceita até quatro unidades da escala de origem por comparação: R$ 4, R$ 4 mil ou R$ 4 milhões, conforme a publicação. Não altera as contas originais. Convenção autorizada para a pesquisa, não prova de que toda diferença seja arredondamento.'),
      dict(assunto='EBITDA estimado',orientacao='Os oito novos campos estimados não substituem os campos validados. Usam EBIT e uma única fonte de D&A na mesma janela, sob hipótese explícita de abrangência quando esta não estiver comprovada. Não somam DFC e DVA, não acrescentam novamente direito de uso e preservam conflitos conhecidos.'),
      dict(assunto='Cobertura conjunta validada',orientacao=f"No cenário de presença 95%, seis indicadores, lucro total e retorno de 12 meses estão disponíveis em {summary['joint95_12m']['observations']} observações de {summary['joint95_12m']['companies']} companhias. A versão v4 tinha 441 observações de 50 companhias."),
      dict(assunto='Cobertura conjunta estimada',orientacao=f"Substituindo apenas EBITDA, margem EBITDA e seu múltiplo pela variante estimada separada, são {est['observations']} observações de {est['companies']} companhias. Esta é outra especificação, com hipótese adicional; não são novos valores documentalmente validados."),
      dict(assunto='TTM',orientacao='São avaliados total anual exato, quatro trimestres compatíveis e anual anterior + acumulado atual − comparativo. Trimestres em linhas históricas podem ter usado versões distintas. A falta de TTM remanescente deve ser lida com os componentes e o corte atual, não resolvida por soma cega das linhas.'),
      dict(assunto='Plausibilidade histórica',orientacao='A evolução da D&A estimada fica em diagnóstico separado, sem remover extremos ou selecionar uma fonte por ela produzir um resultado mais estável. Semelhança com o histórico não comprova abrangência econômica.'),
      dict(assunto='Reprodução e limites',orientacao='Configuração, manifesto, testes e relatórios: data/audits/flexibilidade_fundamentos_B_20260926. Programa: regenerate-derived e export-documented. Sem novos downloads, imputação, regressões ou alterações dos retornos e da liquidez. Ler o relatório antes de decidir entre definições validadas e estimadas.')]
    leading=['Entrega','Cenário de tolerância','EBITDA estimado','Cobertura conjunta validada','Cobertura conjunta estimada','Como usar']
    start=[next(r for r in start if r['assunto']==name) for name in leading]+[r for r in start if r['assunto'] not in leading]
    (O/'comece_aqui.json').write_text(json.dumps(start,ensure_ascii=False,indent=2),'utf8')
    dictionary={r['variable']:r for r in pl.read_parquet(O/'dicionario.parquet').to_dicts()}
    excluded={'Ganho por etapa'}
    sheets=[]
    for sheet in cfg['sheets']:
        if sheet['name'] in excluded:continue
        source=(P/sheet['source']).resolve()
        candidate=O/source.name
        if candidate.exists():source=candidate
        elif sheet['name'] in {'Lacunas intermediárias','Continuidade antes e depois','Rotas TTM recuperadas'}:
            csv=O/(source.stem+'.csv')
            if not csv.exists():continue
            candidate.write_text(json.dumps(pl.read_csv(csv).to_dicts(),ensure_ascii=False,indent=2),'utf8');source=candidate
        sheet['source']=os.path.relpath(source,O)
        if sheet['name'] in {'Painel de Fundamentos','Cenário 95'}:
            existing={c['field'] for c in sheet['columns']}
            for v,r in dictionary.items():
                if v in existing:continue
                fmt='0.00%' if 'margin' in v else '0.00" x"' if v.startswith('net_debt_') else '#,##0.00;[Red](#,##0.00)'
                sheet['columns'].append(dict(field=v,label=r['label']+' ['+v+']',format=fmt,width=30))
        for col in sheet['columns']:
            if col['label']=='Orientacao':col['label']='Orientação'
            if col['field']=='hypothesis_values':col['label']='Valores sob hipótese de continuidade e/ou abrangência de D&A'
        sheets.append(sheet)
    panel_spec=next(s for s in sheets if s['name']=='Painel de Fundamentos')
    fields=['company_id','name','reference_date','knowledge_date','liquidity_95',
            'ebit_quarter','ebit_ttm','dda_income_quarter','dda_income_ttm',
            'dda_estimated_quarter','dda_estimated_ttm','ebitda_quarter','ebitda_ttm',
            'ebitda_estimated_quarter','ebitda_estimated_ttm','ebitda_margin',
            'ebitda_margin_estimated','net_debt_ebitda_identified',
            'net_debt_ebitda_estimated_identified']
    order={c['field']:c for c in panel_spec['columns']}
    sheets.insert(3,dict(name='EBITDA validado e estimado',source='painel_fundamentos.parquet',
        columns=[order[c] for c in fields],keys=['company_id','reference_date'],
        freeze_columns=2,header_height=90))
    columns=[('company_id','Companhia (ID)','@',24),('reference_date','Data de referência','yyyy-mm-dd',19),
        ('variable','Variável técnica','@',32),('previous_value','Valor anterior (R$)','#,##0.00;[Red](#,##0.00)',24),
        ('quarter_sum','Soma dos quatro trimestres (R$)','#,##0.00;[Red](#,##0.00)',28),
        ('annual_ytd','Anual + acumulado − comparativo (R$)','#,##0.00;[Red](#,##0.00)',28),
        ('difference','Diferença entre rotas (R$)','#,##0.00',24),('tolerance','Limite aplicado (R$)','#,##0.00',24),
        ('reason','Motivo técnico','@',45),('explanation','Explicação','@',65)]
    sheets.append(dict(name='Novas restrições TTM',source='basic_new_restrictions_summary.parquet',
        columns=[dict(field=f,label=l,format=t,width=w) for f,l,t,w in columns],
        keys=['company_id','reference_date','variable'],freeze_columns=2,wrap=True,row_height=60,header_height=70))
    cfg['sheets']=sheets
    (O/'exportacao_documentada.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2),'utf8')
    print(cfg['workbook'],len(sheets),flush=True)
if __name__=='__main__':main()
