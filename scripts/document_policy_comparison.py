"""Prepare external presentation tables for the shared documented exporter."""
import argparse,json,sys
from pathlib import Path
import polars as pl
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from marketdata.exporting.metadata import load_catalog,explain_restrictions
K=['company_id','reference_date','variable']

def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def document(config,catalog_path):
    cfg=json.loads(Path(config).read_text(encoding='utf8'));out=Path(cfg['output']);catalog=load_catalog(catalog_path)
    summary=json.loads((out/'comparison_validation.json').read_text(encoding='utf8'))
    dictionary=pl.DataFrame(catalog['indicators'],infer_schema_length=None);dictionary.write_parquet(out/'dicionario.parquet')
    names=dictionary.select(pl.col('technical').alias('variable'),pl.col('label').alias('label'))
    cov=pl.read_parquet(out/'cobertura_variavel.parquet').join(names,on='variable',validate='m:1')
    a=cov.filter(pl.col('policy')=='A').drop('policy');b=cov.filter(pl.col('policy')=='B').drop('policy','label')
    cov=a.join(b,on='variable',suffix='_B',validate='1:1').with_columns((pl.col('available_B')-pl.col('available')).alias('gain'),
        (pl.col('available')/pl.col('total')).alias('fraction_A'),(pl.col('available_B')/pl.col('total_B')).alias('fraction_B'))
    cov.write_parquet(out/'consulta_cobertura.parquet')
    comp=pl.read_parquet(out/'empresas.parquet')
    av=pl.scan_parquet(out/'disponibilidade.parquet')
    for p in ['A','B']:
        counts=av.filter((pl.col('policy')==p)&pl.col('available')).group_by('company_id').agg(pl.len().alias('cells_'+p),pl.struct('company_id','reference_date').n_unique().alias('observations_'+p)).collect()
        comp=comp.join(counts,on='company_id',how='left',validate='1:1').with_columns(pl.col('cells_'+p,'observations_'+p).fill_null(0))
    comp.write_parquet(out/'consulta_empresas.parquet')
    quarters=pl.read_parquet(out/'cobertura_trimestre.parquet').join(names,on='variable',validate='m:1');quarters.write_parquet(out/'consulta_trimestres.parquet')
    joint=pl.read_parquet(out/'cobertura_conjunta.parquet').filter(pl.col('set').is_in(list(cfg['joint_sets'])))
    joint.write_parquet(out/'consulta_conjuntos.parquet')
    sample=pl.read_parquet(out/'amostra_resumo.parquet').join(comp.select('company_id','name'),on='company_id',validate='m:1').join(names,on='variable',validate='m:1')
    sample=sample.join(dictionary.select(pl.col('technical').alias('variable'),'unit_pt'),on='variable',validate='m:1')
    sample=sample.with_columns(pl.col('verification').replace_strict({
        'aritmetica_decimal_reproduzida':'Cálculo reproduzido independentemente',
        'restricao_preservada_com_motivo':'Restrição mantida, com motivo registrado',
        'avaliador_independente_sem_suporte':'Cálculo não reproduzido por este verificador'},default='Verificar registro técnico').alias('verification_pt'))
    sample=sample.with_columns(pl.col('sample_strata').list.join('; '));sample.write_parquet(out/'consulta_amostra.parquet')
    reasons=[]
    for p in ['A','B']:
        table=pl.scan_parquet(Path(cfg['scenarios'][p])/'analytical_long.parquet').filter(pl.col('value').is_null()).select('reasons').explode('reasons').filter(pl.col('reasons').is_not_null()).group_by('reasons').len().collect()
        for r in table.to_dicts():
            e=explain_restrictions([r['reasons']],catalog)[0]
            reasons.append({'policy':p,'reason':r['reasons'],'cells':r['len'],'explanation':e['explanation_pt'],'reviewed':e['explanation_reviewed']})
    pl.DataFrame(reasons).write_parquet(out/'consulta_restricoes.parquet')
    classes=[{'code':'reported','meaning':'Valor diretamente reportado para a janela exata, com controles vigentes.'},
      {'code':'externally_reported','meaning':'Medida divulgada em documento importado e validado no escopo exato; não preenche o calculado.'},
      {'code':'documentary_supported_derivation','meaning':'Derivação sustentada por conferência documental delimitada.'},
      {'code':'derived_with_component_evidence','meaning':'Derivação sustentada pelos componentes e controles estruturados; não é certificação econômica integral.'},
      {'code':'continuity_hypothesis','meaning':'Resultado depende de hipótese de continuidade da política B. Notas/perímetro fora dos escopos curados não foram revisados integralmente.'},
      {'code':'unavailable','meaning':'Sem valor analítico; razões e componentes preservados. Não implica exclusão da companhia.'}]
    dump(out/'classes.json',classes)
    start=[{'topic':'Status','description':'Cenário experimental A/B; nenhum painel anterior foi substituído ou promovido.'},
      {'topic':'Unidade de observação','description':f"{summary['companies']} companhias; {summary['observations']} observações companhia–período; {summary['variables']} variáveis por política. Não contar células como observações."},
      {'topic':'Política A','description':'Exige evidência positiva de compatibilidade entre documentos. Usa o catálogo documental mais recente e o mesmo código de B.'},
      {'topic':'Política B','description':'Só supre a falta de ligação positiva por hipótese explícita. Não dispensa dados essenciais, conflitos, reapresentações não reconciliadas, corte temporal ou abrangência de D&A.'},
      {'topic':'O que foi consultado','description':'Histórico estruturado local conhecido no corte e catálogo documental delimitado. Ausência de consulta às notas não foi interpretada como consulta sem achados.'},
      {'topic':'Como ler','description':'Cobertura compara valores disponíveis; Conjuntos cruza os indicadores indicados com retornos congelados. Horizonte zero significa apenas fundamentos. Nenhum novo filtro foi aplicado.'},
      {'topic':'Hipóteses e restrições','description':'Parquet longo de cada política contém classe de evidência, hipóteses, verificações pendentes, documentos e componentes. Não preencher nulos de A com B nem misturar variantes de ROIC, dívida ou EBITDA.'},
      {'topic':'Fontes','description':'CVM: contas e documentos oficiais locais; B3/Yahoo: liquidez e retornos congelados. Retorno Yahoo não é prova de negócio executável. Alertas B3, inclusive MAPT4, foram preservados.'},
      {'topic':'Arquivos completos','description':'painel_A.parquet e painel_B.parquet/CSV nesta pasta; analytical_long.parquet em ../A_release e ../B_release. comparacao_celulas.parquet contém todas as células; alteracoes contém só diferenças.'},
      {'topic':'Documentação','description':'Leia ../RELATORIO_POLITICAS_AB.md e ../CONTRATO_ANTES_EXECUCAO.md. A aritmética amostral não comprova comparabilidade; as verificações documentais têm escopo delimitado.'},
      {'topic':'Setores','description':'Classificação já existente na referência congelada; não é reconstrução setorial ponto a ponto no tempo.'},
      {'topic':'Ausências','description':'Célula vazia não é zero. Falta de indicador/retorno não exclui empresa. Nenhum preenchimento, winsorização ou regressão.'}]
    dump(out/'comece_aqui.json',start)
    def col(f,l,w=24,fmt=None):return {'field':f,'label':l,'width':w,**({'format':fmt} if fmt else {})}
    sheets=[{'name':'Comece aqui','source':'comece_aqui.json','columns':[col('topic','Assunto',30),col('description','Orientação',115)],'wrap':True,'row_height':68,'table':False},
      {'name':'Cobertura','source':'consulta_cobertura.parquet','keys':['variable'],'columns':[col('label','Indicador',55),col('available','Observações A',18,'#,##0'),col('available_B','Observações B',18,'#,##0'),col('gain','Diferença B − A',19,'#,##0'),col('companies','Empresas A',16,'0'),col('companies_B','Empresas B',16,'0'),col('hypothesis_available_B','B sob hipótese',20,'#,##0'),col('fraction_A','Cobertura A',16,'0.0%'),col('fraction_B','Cobertura B',16,'0.0%'),col('variable','Nome técnico',42)],'freeze_columns':1},
      {'name':'Conjuntos','source':'consulta_conjuntos.parquet','keys':['policy','set','horizon_months','year'],'columns':[col('policy','Política',12),col('set','Conjunto',61),col('horizon_months','Horizonte (meses)',20,'0'),col('year','Ano',14,'@'),col('observations','Observações',18,'#,##0'),col('companies','Empresas',16,'0'),col('variables','Variantes utilizadas',110)],'wrap':True,'row_height':35,'preview_columns':6},
      {'name':'Trimestres','source':'consulta_trimestres.parquet','keys':['policy','quarter','variable'],'columns':[col('policy','Política',12),col('quarter','Trimestre do calendário',23,'0'),col('label','Indicador',55),col('available','Observações disponíveis',24,'#,##0'),col('companies','Empresas',16,'0'),col('hypothesis_available','Sob hipótese',20,'#,##0'),col('variable','Nome técnico',42)]},
      {'name':'Empresas','source':'consulta_empresas.parquet','keys':['company_id'],'columns':[col('name','Companhia',52),col('company_id','Identificador',25,'@'),col('codigo_cvm','Código CVM',17,'@'),col('cnpj_digits','CNPJ',23,'@'),col('sector','Setor da referência',50),col('observations_A','Períodos com algum valor A',28,'0'),col('observations_B','Períodos com algum valor B',28,'0'),col('cells_A','Células disponíveis A',23,'#,##0'),col('cells_B','Células disponíveis B',23,'#,##0')],'freeze_columns':1},
      {'name':'Dicionário','source':'dicionario.parquet','keys':['technical'],'columns':[col('label','Indicador',50),col('definition_pt','Definição',85),col('formula_pt','Fórmula ou rota',90),col('unit_pt','Unidade',25),col('period_pt','Período',48),col('components_pt','Componentes',90),col('scope_pt','Abrangência e política',110),col('unavailable_pt','Motivos de indisponibilidade',105),col('technical','Nome técnico',45),col('variant_id','Variante',48)],'wrap':True,'row_height':115,'preview_columns':4},
      {'name':'Evidência','source':'classes.json','columns':[col('code','Código da classe',43),col('meaning','Significado',115)],'wrap':True,'row_height':65},
      {'name':'Amostra','source':'consulta_amostra.parquet','keys':K,'columns':[col('name','Companhia',40),col('reference_date','Referência',17,'yyyy-mm-dd'),col('label','Indicador',53),col('value','Valor B (unidade do dicionário)',31,'#,##0.########'),col('unit_pt','Unidade do valor',28),col('verification_pt','Verificação aritmética',46),col('hypothesis_dependent','Depende de hipótese',24),col('compatibility_conclusion','Limite da conclusão',48),col('sample_strata','Seleção amostral',42),col('company_id','Identificador',25,'@'),col('variable','Nome técnico',42)],'wrap':True,'row_height':48,'preview_columns':6},
      {'name':'Restrições','source':'consulta_restricoes.parquet','columns':[col('policy','Política',12),col('explanation','Explicação',105),col('cells','Ocorrências sobrepostas',25,'#,##0'),col('reason','Código técnico',65),col('reviewed','Explicação revisada',23)],'wrap':True,'row_height':65,'preview_columns':3}]
    dump(out/'compartilhamento_config.json',{'workbook':cfg.get('workbook','COMPARACAO_POLITICAS_AB.xlsx'),'sheets':sheets})
    print(json.dumps({'sheets':len(sheets),'dictionary':dictionary.height,'rows':{'companies':comp.height,'joint':joint.height,'sample':sample.height}},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('config');p.add_argument('catalog');a=p.parse_args();document(a.config,a.catalog)
