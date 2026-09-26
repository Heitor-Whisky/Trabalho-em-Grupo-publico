"""External presentation metadata for the evidence-priority closure."""
import argparse, json, shutil, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import polars as pl
from scripts.document_policy_comparison import document


def dump(p,v): p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')


def prepare(config, parent):
    cfg=json.loads(config.read_text());out=Path(cfg['output']);root=out.parent
    catalog=json.loads((parent/'configs/indicator_metadata_pt_ab.json').read_text(encoding='utf8'))
    catalog['version']='readable-metadata-ab-closure-3'
    aliases={'ebitda':'ebitda_ttm','capex':'capex_ttm','fcf':'fcf_ttm',
        'net_debt_ebitda':'net_debt_ebitda_identified',
        'financial_debt_identified':'gross_debt_reported',
        'capex_partial_ppe_quarter':'capex_ppe_quarter','capex_partial_ppe_ttm':'capex_ppe_ttm'}
    variables={r['technical'] for r in catalog['indicators']}
    aliases={k:v for k,v in aliases.items() if k in variables and v in variables}
    for r in catalog['indicators']:
        key=r['technical'];r['alias_of']=aliases.get(key,'')
        r['relationship_pt']=('Alias da mesma célula analítica: '+aliases[key]) if key in aliases else (
            'Variante legada preservada; não presumir equivalência ao componente atual' if key.startswith('round7__') else
            'Componente ou variante própria; consultar período, fórmula e abrangência')
        r['equivalence_basis']=('Atribuição explícita no motor; definição e configuração congeladas, não igualdade observada de valores.' if key in aliases else
            'Sem equivalência automática declarada com outras colunas.')
        if key=='net_debt_ebitda': r['equivalence_basis']+=' Nesta configuração, independent_financial_debt=true.'
    catalog_path=root/'configs/indicator_metadata_pt_closure.json';dump(catalog_path,catalog)
    document(config,catalog_path)
    presentation=json.loads((out/'compartilhamento_config.json').read_text(encoding='utf8'))
    for sheet in presentation['sheets']:
        if sheet['name']=='Dicionário':
            sheet['columns'].extend([{'field':'alias_of','label':'Alias de','width':40},
                {'field':'relationship_pt','label':'Relação entre variáveis','width':85},
                {'field':'equivalence_basis','label':'Base da classificação','width':100}])
    frozen=Path(cfg['prior_documentary_baseline']).parent
    for name in ['glossario.json','selecao_etapas.json','exclusoes_pendencias.parquet','excluidas_60.parquet',
                 'empresas_277.parquet','instrumentos_historicos.parquet','referencia_companhias_congelada.parquet']:
        shutil.copyfile(frozen/name,out/name)
    def col(f,l,w=25,fmt=None):return {'field':f,'label':l,'width':w,**({'format':fmt} if fmt else {})}
    presentation['sheets'] += [
        {'name':'Seleção','source':'selecao_etapas.json','columns':[col('etapa','Etapa',45),col('entrada','Entrada',16,'0'),col('saida','Saída',16,'0'),col('criterio','Critério e significado',100),col('data','Data da decisão ou referência',65),col('fonte','Artefato preservado',60)],'wrap':True,'row_height':75},
        {'name':'Exclusões e pendências','source':'exclusoes_pendencias.parquet','columns':[col('nome','Companhia',50),col('company_id','Identificador',26,'@'),col('etapa','Etapa',40),col('status','Situação',35),col('motivo','Motivo',100),col('evidencia','Evidência',100)],'wrap':True,'row_height':75},
        {'name':'Glossário','source':'glossario.json','columns':[col('Termo','Termo',30),col('Significado','Significado',110)],'wrap':True,'row_height':65},
        {'name':'Prioridade de evidências','source':'evidence_changes.parquet','columns':[col('company_id','Companhia',27,'@'),col('reference_date','Referência',18,'yyyy-mm-dd'),col('variable','Variável',42),col('value','Valor preservado',25,'#,##0.########'),col('evidence_before','Evidência anterior',42),col('evidence_after','Evidência após revisão',42),col('route_before','Rota anterior',65),col('route_after','Rota selecionada',65)],'wrap':True,'row_height':48,'preview_columns':6}]
    start=json.loads((out/'comece_aqui.json').read_text(encoding='utf8'))
    for r in start:
        if r['topic']=='Documentação':r['description']='Leia ../RELATORIO_FECHAMENTO_AB.md. A entrega anterior, os painéis v4/v5 e a metodologia foram preservados. O reprocessamento foi delimitado por inspeção da linhagem e hashes.'
        if r['topic']=='Política A':r['description']='Exige evidência positiva. Partições sem possibilidade de alteração pela revisão do seletor foram reutilizadas com certificado e hashes; não se afirma que foram recalculadas.'
    start += [
        {'topic':'Variáveis e aliases','description':'109 colunas analíticas incluem componentes, variantes e aliases; não são 109 conceitos independentes. Consulte Alias de e Relação entre variáveis no Dicionário. Variantes legadas não são automaticamente equivalentes.'},
        {'topic':'EBITDA divulgado','description':'A importação documental cobre somente Suzano/2023, anual. EBITDA calculado, divulgado e ajustado divulgado permanecem separados. Não há cobertura importada para outras companhias/períodos.'},
        {'topic':'ROIC','description':'ROIC estrito, proxy e research não são intercambiáveis. Research usa a convenção e hipótese tributária identificadas no dicionário, sem preencher o estrito.'},
        {'topic':'Painéis completos','description':'Os 14.106 registros de cada política estão em painel_A e painel_B (Parquet/CSV). Este Excel é uma consulta documentada de cobertura e qualidade; não contém todas as contas ou a linhagem detalhada.'}]
    dump(out/'comece_aqui.json',start);dump(out/'compartilhamento_config.json',presentation)
    # Definition-based aliases are checked against both canonical panels too.
    checks=[]
    for policy in ['A','B']:
        frame=pl.read_parquet(out/f'painel_{policy}.parquet')
        for alias,target in aliases.items():
            equal=frame[alias].equals(frame[target],check_names=False)
            assert equal,(policy,alias,target)
            checks.append({'policy':policy,'alias':alias,'target':target,'all_values_and_nulls_equal':equal})
    dump(out/'alias_validation.json',checks)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('config',type=Path);p.add_argument('parent',type=Path)
    a=p.parse_args();prepare(a.config,a.parent)
