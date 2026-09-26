"""External research-delivery metadata; the exporter contains no research labels."""
import argparse,json,sys
from pathlib import Path
import polars as pl
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from marketdata.services.quarterly_research import dump,save_table
K=['company_id','reference_date']

TERMS={
'revenue':'Receita líquida','ebit':'EBIT','cfo':'Fluxo de caixa operacional','net_income_total':'Lucro líquido consolidado total',
'net_income_owners':'Lucro atribuível aos controladores','equity_total':'Patrimônio líquido total','equity':'Patrimônio líquido — avançado',
'assets':'Ativo total','debt_short':'Dívida financeira de curto prazo','debt_long':'Dívida financeira de longo prazo',
'lease_inside_short':'Arrendamentos incluídos — curto prazo','lease_inside_long':'Arrendamentos incluídos — longo prazo',
'cash':'Caixa e equivalentes','loans_short':'Empréstimos — curto prazo','loans_long':'Empréstimos — longo prazo',
'debentures_short':'Debêntures — curto prazo','debentures_long':'Debêntures — longo prazo','lease_inside':'Arrendamentos incluídos nos totais',
'gross_debt_reported':'Dívida financeira reportada — totais','gross_debt_without_leases':'Dívida bruta sem arrendamentos',
'lease_outside':'Arrendamentos fora dos totais financeiros','lease_total':'Arrendamentos totais identificados',
'gross_debt_with_leases':'Dívida bruta com arrendamentos','eligible_cash':'Disponibilidades elegíveis',
'net_debt_with_leases':'Dívida líquida com arrendamentos','net_debt_without_leases':'Dívida líquida sem arrendamentos',
'net_debt':'Dívida líquida — política com arrendamentos','invested_capital':'Capital investido — política com arrendamentos',
'profit_before_tax':'Resultado antes dos tributos','income_tax':'Tributos sobre o lucro — sinal reportado',
'dda_dva':'Depreciação e amortização da DVA','dda_dfc_candidate':'D&A da DFC — candidata',
'dda_rou_candidate':'D&A de direito de uso — candidata','discontinued_profit':'Resultado de operações descontinuadas',
'capex':'Capex bruto de caixa','capex_ppe':'Aquisição de imobilizado','capex_intangible':'Aquisição de intangível',
'fcf':'FCF após Capex','dda_income':'D&A compatível com o resultado','ebitda':'EBITDA calculado',
'ebitda_margin':'Margem EBITDA TTM','net_debt_ebitda_with_leases':'Dívida líquida com arrendamentos / EBITDA TTM',
'net_debt_ebitda_without_leases':'Dívida líquida sem arrendamentos / EBITDA TTM',
'net_debt_ebitda':'Dívida identificada líquida / EBITDA — alias da política',
'tax_rate_proxy':'Taxa efetiva total — proxy','operating_tax_ttm':'Tributos operacionais identificados TTM',
'nopat':'NOPAT estrito TTM','nopat_proxy':'NOPAT estimado — proxy TTM','roic':'ROIC estrito — definição preservada',
'roic_proxy':'ROIC proxy — definição preservada','capex_partial_ppe':'Capex parcial — imobilizado',
'ebitda_disclosed':'EBITDA divulgado','ebitda_adjusted_disclosed':'EBITDA ajustado divulgado',
'financial_debt_identified':'Dívida financeira identificada','lease_liabilities_identified':'Passivos de arrendamento identificados',
'net_debt_identified':'Dívida identificada líquida','net_debt_ebitda_identified':'Dívida identificada líquida / EBITDA TTM',
'invested_capital_research':'Capital investido — pesquisa','research_tax_rate':'Taxa tributária — pesquisa',
'nopat_research':'NOPAT — pesquisa TTM','roic_research':'ROIC — pesquisa com taxa efetiva total',
'ebit_margin_ttm':'Margem EBIT TTM','net_margin_ttm':'Margem líquida total TTM','revenue_ttm_yoy':'Crescimento da receita TTM contra ano anterior',
'roa_ttm':'ROA TTM — lucro total','asset_turnover_ttm':'Giro do ativo TTM','roe_total_ttm':'ROE TTM — lucro total',
'cfo_assets_ttm':'FCO TTM / ativo médio'}

def friendly(v):
    if v.startswith('round7__'):return friendly(v[8:])+' — básico'
    if v in TERMS:return TERMS[v]
    for suffix,label in [('_prior_year_at_current_cutoff',' — ano anterior no corte atual'),('_prior_year',' — ano anterior'),('_average',' — média dos extremos anuais'),('_quarter',' — trimestre'),('_ttm',' — TTM')]:
        if v.endswith(suffix):return friendly(v[:-len(suffix)])+label
    raise ValueError('Missing explicit label: '+v)

def theme(v):
    if any(t in v for t in ['roic','nopat','capital','tax']):return '5. Capital e tributação'
    if any(t in v for t in ['debt','lease','loans','debentures','cash']):return '4. Dívida e disponibilidades'
    if any(t in v for t in ['capex','cfo','fcf']):return '3. Fluxos de caixa'
    if any(t in v for t in ['revenue','ebit','income','profit','dda','margin']):return '2. Resultado'
    return '6. Patrimônio e rentabilidade'

def document(out):
    data=pl.scan_parquet(out/'analytical_long.parquet')
    meta=data.group_by('variable').agg(pl.col('unit').drop_nulls().unique().sort().alias('units'),
        pl.col('formula').drop_nulls().unique().sort().alias('routes'),pl.col('definition_id').drop_nulls().unique().sort().alias('definitions'),
        pl.col('definition_limitation').drop_nulls().unique().sort().alias('limits')).collect()
    basic=json.loads(Path('data/research/round6/indicator_dictionary_v1.json').read_text(encoding='utf8'))
    recipes={r['variable']:r for r in basic['ratios']}
    rows=[];fields=[]
    for r in meta.sort('variable').to_dicts():
        v=r['variable'];label=friendly(v);unit='; '.join(r['units']) or ('ratio' if v in recipes else 'BRL')
        multiple=('net_debt_ebitda' in v or v=='asset_turnover_ttm')
        fmt='0.00"x"' if multiple else '0.00%' if 'ratio' in unit else '#,##0.00'
        if v in ['roic','roic_proxy','roic_research','research_tax_rate','tax_rate_proxy']:fmt='0.00%'
        basev=v.replace('round7__','');recipe=recipes.get(basev)
        definition=label+'. Escopo consolidado, no corte da observação; somente componentes válidos.'
        if '_quarter' in v:definition+=' Fluxo do trimestre isolado, reportado ou derivado com comparabilidade comprovada.'
        elif '_ttm' in v or v in ['ebitda','capex','fcf']:definition+=' Fluxos usados cobrem doze meses; o motor prioriza componentes reportados válidos para essa janela.'
        if 'fcf' in v:definition+=' FCO menos Capex bruto de caixa; não é automaticamente FCFF ou FCFE.'
        if v=='roic_research':definition='NOPAT estimado pela taxa efetiva total / capital investido médio da pesquisa; hipótese tributária uniforme, não dado reportado.'
        if v=='roic':definition='NOPAT com tributo operacional documentado / capital investido médio; variante estrita preservada, sem preenchimento por proxy.'
        if v=='roic_proxy':definition='EBIT ajustado pela taxa efetiva total / capital investido médio com a política de dívida da definição preservada; aproximação explícita.'
        if 'disclosed' in v:definition+=' Divulgação não mapeada permanece nula; não substituir pelo EBITDA calculado.'
        dependency=(recipe['numerator']+'; '+recipe['denominator']) if recipe else 'Componentes e pesos em calculation_json; contas em canonical_components; regras nos dicionários anexos.'
        formula=recipe['formula'] if recipe else '; '.join(r['routes'])
        limits='; '.join(r['limits']) or 'Ausência e restrição são nulos; não pressupor comparabilidade entre documentos. Ver motivos por célula.'
        if 'lease' in v or 'debt' in v or 'capital' in v:limits+=' Escopo de arrendamentos explicitado pela variante; desconhecido não equivale a zero.'
        rows.append({'technical':v,'label':label+(' (R$)' if fmt=='#,##0.00' else ''),'theme':theme(v),'definition':definition,'formula_or_route':formula,'unit':'vezes' if multiple else unit,
            'source':'CVM ITR/DFP; serviços e dicionários congelados','dependencies':dependency,'variant':'; '.join(r['definitions']),
            'limitations':limits,'provenance':'indicadores_restricoes_longos.parquet; mesma companhia, período e variable'})
        fields.append({'field':v,'label':label+(' (R$)' if fmt=='#,##0.00' else ''),'group':theme(v),'format':fmt,'width':25})
    assert len({x['label'] for x in fields})==len(fields)
    panel=pl.read_parquet(out/'painel_integrado.parquet');companies=pl.read_parquet(out/'empresas_documentadas.parquet')
    friendlypanel=panel.join(companies.select('company_id','name','codigo_cvm','cnpj_digits'),on='company_id',validate='m:1',maintain_order='left')
    save_table(out/'painel_consulta.parquet',friendlypanel)
    save_table(out/'dicionario_compartilhamento.parquet',pl.DataFrame(rows))
    dump(out/'metadados_exportacao_v1.json',{'version':'candidate-v5-sharing-1','variables':rows,'panel_columns':fields})
    def col(field,label=None,fmt='General',width=28):return dict(field=field,label=label or field,format=fmt,width=width)
    identifiers=[col('company_id','Identificador da companhia','@'),col('name','Companhia','@',50),col('codigo_cvm','Código CVM','@',15),col('cnpj_digits','CNPJ','@',22),col('reference_date','Período contábil','dd/mm/yyyy',18),col('knowledge_date','Data de recebimento','dd/mm/yyyy',18),col('document_type','Documento','@',14),col('filing_version','Versão','0',12)]
    market=[col('ticker','Ação representativa','@',20),col('provider_symbol','Símbolo Yahoo','@',20),col('instrument_id','Ocorrência instrumental','@',35),col('isin','ISIN','@',24),col('first_version_missing_alert','Primeira versão documental ausente','General',25),col('same_day_multiple_documents_alert','Múltiplos documentos na mesma data','General',25),col('presence','Presença anterior','0.00%',18),col('coverage_fraction','Cobertura da janela anterior','0.00%',22),col('mean_daily_volume','Volume financeiro médio diário (R$)','#,##0.00',25)]
    for t in [50,80,95]:market.append(col('liquidity_'+str(t),f'Cenário presença {t}%','General',20))
    for h in [3,6,12]:
        market.extend([col(f'return_yahoo_adj_{h}m',f'Retorno Yahoo ajustado — {h} meses','0.00%',24),col(f'entry_{h}m',f'Entrada — {h} meses','dd/mm/yyyy',18),col(f'exit_{h}m',f'Saída — {h} meses','dd/mm/yyyy',18),col(f'entry_b3_business_observed_{h}m',f'Negócio B3 observado na entrada — {h} meses','General',25),col(f'exit_b3_business_observed_{h}m',f'Negócio B3 observado na saída — {h} meses','General',25),col(f'reasons_{h}m',f'Restrições do retorno — {h} meses','@',45)])
    for c in identifiers+market:
        v=c['field'];market_field=c in market
        source='Seleção e metadados documentais congelados' if not market_field else 'Instrumento/medidas B3 e produtos Yahoo congelados; fonte discriminada no nome do campo'
        definition=c['label']+'. Campo preservado do painel v4; sem novo cálculo ou seleção nesta entrega.'
        if v.startswith('return_yahoo'):definition='Adjusted Close de saída / Adjusted Close de entrada − 1. Datas e ocorrência congeladas; não é retorno total auditado independentemente.'
        if v=='knowledge_date':definition='Data de recebimento armazenada da CVM usada como corte de conhecimento; não é data de referência nem horário intradiário.'
        if v=='reference_date':definition='Fim do período contábil da observação; pode anteceder a data de recebimento.'
        if v.startswith('liquidity_'):definition='Cenário provisório de presença anterior. Verdadeiro/falso quando avaliável; nulo se desconhecido. Nenhuma exclusão aplicada.'
        rows.append({'technical':v,'label':c['label'],'theme':'Identificação e dados congelados','definition':definition,'formula_or_route':'Campo congelado; ver configuracao_retornos_preservada.json e retornos_por_horizonte.parquet',
            'unit':'fração apresentada em %' if c['format']=='0.00%' else 'data' if 'yyyy' in c['format'] else 'R$' if c['format']=='#,##0.00' else 'identificador, contagem ou estado conforme campo',
            'source':source,'dependencies':'Mesma companhia, período, instrumento e datas do v4','variant':'Sem alteração nesta candidata',
            'limitations':'Não interpretar cotação Yahoo como prova de negócio B3; nulo não equivale a zero ou falso.','provenance':'painel_integrado.parquet; retornos_por_horizonte.parquet'})
    save_table(out/'dicionario_compartilhamento.parquet',pl.DataFrame(rows))
    intro=[{'Assunto':a,'Orientação':b} for a,b in [
        ('Objetivo','Base candidata para consulta e compartilhamento de fundamentos CVM, indicadores existentes e retornos Yahoo. Não é uma seleção definitiva de modelo.'),
        ('Unidade de observação','Uma linha por companhia e período contábil. As 277 companhias e 14.106 observações foram preservadas, inclusive com valores indisponíveis.'),
        ('Período','Referências contábeis de 2011 a 2025. Recebimentos podem ocorrer depois do encerramento; preços e retornos respeitam a cobertura local congelada.'),
        ('Como começar','Use os filtros da aba Painel por companhia e período. Consulte o Dicionário pelo rótulo ou nome técnico. Colunas estão agrupadas por tema, sem somar variantes.'),
        ('Unidades e ausências','Valores monetários em reais; taxas em percentual na apresentação e fração no Parquet/CSV; múltiplos em vezes. Célula vazia significa indisponível, nunca zero.'),
        ('Versão e status','Candidata v5, sem substituir o painel validado v4. Há restrições de comparabilidade e documentação pendente; testes não certificam todos os valores economicamente.'),
        ('Bloqueio analítico','EBITDA TTM, margem EBITDA TTM e múltiplos dívida/EBITDA não têm valores disponíveis nesta candidata. A D&A mantém exigências de abrangência por trimestre; não se flexibilizou essa regra.'),
        ('Disponibilidade trimestral','Os controles positivos de comparabilidade restringem muitas derivações. Totais anuais válidos podem fornecer TTM com Q4 ainda nulo. Consulte Cobertura trimestral antes de desenhar um painel trimestral.'),
        ('Fontes separadas','Contas CVM, negócios e liquidez B3, preços ajustados e retornos Yahoo permanecem identificados. Ajustes Yahoo não foram integralmente auditados.'),
        ('Retornos','Preços exatos e instrumento congelados. Existência de cotação Yahoo não comprova negócio executável na B3; alertas nos extremos foram preservados, inclusive MAPT4.'),
        ('Seleção','486 refere-se à referência externa; 337 foram selecionadas nela; 277 mantidas e 60 em revisão. Não é um censo de todas as empresas B3. A contagem 428 não foi reconciliada como etapa.'),
        ('Arquivos completos','painel_integrado.parquet e CSV: nomes técnicos estáveis. indicadores_restricoes_longos.parquet: valores, variantes, motivos e linhagem. disponibilidade.parquet: todas as células; nenhuma foi truncada para caber no Excel.'),
        ('Evidências auxiliares','comparacao_celulas_v4.parquet detalha todas as diferenças; correcoes_documentadas_v2.json preserva regras/fontes; instrumentos_historicos.parquet preserva intervalos. Consulte LEIA_ME_CANDIDATO.md.'),
        ('Reprodução','Configurações de regeneração e compartilhamento acompanham a entrega. Não atualizar o Excel original nem recalcular fórmulas na planilha; gere uma nova saída pelo programa.')]]
    dump(out/'comece_aqui.json',intro)
    glossary=[{'Termo':k,'Significado':v} for k,v in {'CVM':'Comissão de Valores Mobiliários; fonte das demonstrações estruturadas.','B3':'Bolsa brasileira; fonte das cotações e negócios locais.', 'DFP':'Demonstrações financeiras padronizadas, geralmente anuais. A duração efetiva é conferida.','ITR':'Informações trimestrais; fluxos podem ser acumulados no exercício.','TTM':'Últimos doze meses; exige janela exata ou trimestres compatíveis.','Q4':'Quarto trimestre isolado; um anual válido não prova a validade da subtração do acumulado de nove meses.','EBIT':'Resultado antes do resultado financeiro e dos tributos.','EBITDA':'EBIT mais depreciação/amortização compatível com o resultado; não confundir com EBITDA ajustado divulgado.','D&A':'Depreciação, amortização e componentes de exaustão conforme abrangência validada.','DVA / DFC':'Demonstração do valor adicionado / dos fluxos de caixa; não são fontes intercambiáveis sem verificação.','Capex':'Desembolsos para aquisição de imobilizado e intangível; não é todo o fluxo de investimentos.','FCF':'Fluxo de caixa operacional menos Capex bruto; não é automaticamente FCFF ou FCFE.','NOPAT / ROIC':'Lucro operacional após tributos / retorno sobre capital investido. Variantes estrita, proxy e pesquisa permanecem separadas.','Consolidado':'Demonstração do grupo econômico; não substituída silenciosamente por individual.','Corte temporal':'Data de conhecimento da observação, baseada no recebimento armazenado. Não antecipa reapresentações futuras.','Proxy':'Aproximação identificada; não é um dado diretamente reportado.','Reapresentação':'Nova versão ou comparação revisada; exige cuidado com disponibilidade e abrangência.','Arrendamento':'Obrigação/ativo de direito de uso; variantes de dívida indicam o escopo sustentado.','Adjusted Close':'Preço ajustado fornecido pelo Yahoo; não equivale ao preço bruto COTAHIST.','Liquidez anterior':'Medidas na janela anterior ao corte. Cenários 50%, 80% e 95% são flags, não filtros definitivos.','Nulo':'Dado ausente ou restrito; não significa valor zero nem exclusão da companhia.','Linhagem':'Contas, documentos, versões, regras e operações que sustentam cada valor.'}.items()]
    dump(out/'glossario.json',glossary)
    quality=[{'Controle':k,'Tratamento e limitação':v} for k,v in [
      ('Estado','Candidata v5; aprovação metodológica e promoção dependem de revisão humana.'),('AUD-01','Comparabilidade exige evidência positiva. Falta de evidência restringe derivação, sem declarar automaticamente erro econômico do valor antigo.'),('Rotas TTM','Reportado exato válido priorizado; Q4 independente; duas rotas válidas divergentes geram conflito.'),('AUD-02','Pacotes CVM validados estruturalmente; isso não certifica cobertura universal de documentos.'),('AUD-03','Diagnósticos Yahoo não reparam preços; valores/retornos congelados foram preservados.'),('AUD-04','Reportado, derivado, variante e produto de provedor documentados separadamente.'),('Regras documentais v4','Correções e restrições com protocolo, conta, versão, fonte e corte preservadas. Sem nova regra por empresa nesta entrega.'),('Histórico','v4: revisão documental de escala. Auditoria posterior: contexto positivo. Revisão TTM: recuperação de janela anual reportada. v5: aplicação completa dos motores.'),('Disponibilidade pública','Data de recebimento não fornece horário intradiário nem reconstrói versões ausentes.'),('Cobertura','Consulte distribuição por trimestre; quantidade total de células não demonstra adequação estatística.'),('Rastreabilidade extensa','Detalhes por célula ficam nos Parquet; exclusões de companhias e restrições de indicadores estão em tabelas distintas.'),('Sem alterações de pesquisa','Sem novos filtros, retornos, regressões, imputação ou winsorização.')]]
    dump(out/'qualidade_versoes.json',quality)
    sheets=[]
    def sheet(name,source,columns,**kw):sheets.append({'name':name,'source':source,'columns':columns,**kw})
    sheet('Comece aqui','comece_aqui.json',[col('Assunto',width=26),col('Orientação',width=110)],wrap=True,row_height=68,table=False,freeze_rows=0)
    sheet('Painel','painel_consulta.parquet',identifiers+sorted(fields,key=lambda c:(c['group'],c['label']))+market,keys=K,freeze_columns=2)
    sheet('Dicionário','dicionario_compartilhamento.parquet',[col('technical','Nome técnico',width=40),col('label','Rótulo português',width=43),col('theme','Tema',width=25),col('definition','Definição',width=75),col('formula_or_route','Fórmula ou rota',width=65),col('unit','Unidade',width=18),col('source','Fonte',width=45),col('dependencies','Dependências',width=65),col('variant','Variante',width=45),col('limitations','Limitações',width=75),col('provenance','Linhagem',width=55)],wrap=True,row_height=100)
    sheet('Seleção','selecao_etapas.json',[col('etapa','Etapa',width=42),col('entrada','Entrada','0',15),col('saida','Saída','0',15),col('data','Data / referência',width=50),col('criterio','Critério e significado',width=75),col('fonte','Fonte',width=55)],wrap=True,row_height=82)
    sheet('Empresas','empresas_documentadas.parquet',[col('company_id','Identificador','@',25),col('name','Companhia','@',55),col('codigo_cvm','Código CVM','@',15),col('cnpj_digits','CNPJ','@',22),col('external_company_id','Identificador externo','@',25),col('included','Mantida na seleção'),col('tickers','Instrumentos históricos',width=60),col('historical_intervals','Intervalos','0'),col('itr_years','Exercícios ITR originais',width=65),col('dfp_years','Exercícios DFP originais',width=65)],wrap=True,row_height=64,keys=['company_id'])
    sheet('Exclusões e pendências','exclusoes_pendencias.parquet',[col('company_id','Identificador','@'),col('nome','Companhia',width=50),col('etapa','Etapa',width=32),col('status','Situação',width=36),col('motivo','Motivo',width=75),col('evidencia','Evidência',width=60)],wrap=True,row_height=65)
    for name,file,dims in [('Cobertura','cobertura_variavel.parquet',['variable']),('Cobertura por empresa','cobertura_companhia_variavel.parquet',['company_id','variable']),('Cobertura trimestral','cobertura_ano_trimestre.parquet',['variable','year','quarter'])]:
        sheet(name,file,[col(d,{'variable':'Variável técnica','company_id':'Companhia','year':'Ano','quarter':'Trimestre'}[d],width=40 if d=='variable' else 24) for d in dims]+[col('cells','Células esperadas','#,##0'),col('available','Disponíveis','#,##0'),col('fraction','Disponibilidade','0.00%'),col('negative_values','Negativos preservados','#,##0'),col('explicit_zeros','Zeros explícitos','#,##0')])
    sheet('Glossário','glossario.json',[col('Termo',width=28),col('Significado',width=110)],wrap=True,row_height=62)
    sheet('Qualidade e versões','qualidade_versoes.json',[col('Controle',width=28),col('Tratamento e limitação',width=110)],wrap=True,row_height=62)
    dump(out/'compartilhamento_config.json',{'version':'documented-export-1','workbook':'PAINEL_CANDIDATO_V5.xlsx','sheets':sheets})
    print('External metadata:',len(rows),'fields including identifiers;',len(sheets),'worksheets',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);document(p.parse_args().output)
